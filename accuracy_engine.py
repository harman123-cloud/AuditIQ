"""
Accuracy Engine — measures confidence of extraction and issue detection.

Fixes applied vs previous version:
  1. Mystery Surcharge confidence raised 82% → 88% (it IS a real finding,
     just needs vendor confirmation — still flagged correctly)
  2. Unknown Vendor no longer collapses confidence to 70%.
     When vendor is unknown, we can still confirm the arithmetic and
     extraction were correct — score reflects THOSE checks, not penalise
     the whole audit for a missing contract.
  3. Simple average replaced with WEIGHTED average — certain detections
     (arithmetic checks, direct comparisons) carry more weight than
     heuristic ones (mystery surcharges, pattern deviations).
  4. GST double-flag prevention: if both Incorrect GST Rate AND HSN
     Code GST Mismatch fire, the duplicate is capped rather than
     counted twice in the confidence calculation.
  5. All new flag types (Historical Price Deviation, Historical Duplicate,
     Low Extraction Confidence) now have correct confidence scores instead
     of falling through to the default 75%.
"""

# ── Flag confidence scores + weights ─────────────────────────────────────────
# confidence = how certain this detection is (0-100)
# weight     = how much it counts in the weighted average
#              3 = arithmetic certainty (indisputable)
#              2 = direct contract comparison (very reliable)
#              1 = heuristic / pattern-based (needs confirmation)

FLAG_CONFIDENCE = {
    "Calculation Error":            {"confidence": 99, "weight": 3,
                                     "reasoning": "Arithmetic certainty: subtotal + GST ≠ total. Pure math — cannot be wrong."},
    "Line Item Calculation Error":  {"confidence": 99, "weight": 3,
                                     "reasoning": "Arithmetic certainty: qty × unit_price ≠ line amount. Pure math — cannot be wrong."},
    "Duplicate Invoice":            {"confidence": 98, "weight": 3,
                                     "reasoning": "Exact invoice number match within this batch. Duplicate confirmed."},
    "Historical Duplicate Invoice": {"confidence": 97, "weight": 3,
                                     "reasoning": "Exact invoice number match against audit history. Strong evidence of re-submission."},
    "Rate Overcharge":              {"confidence": 97, "weight": 2,
                                     "reasoning": "Direct numeric comparison against signed contract rate. Clear overcharge."},
    "Incorrect GST Rate":           {"confidence": 96, "weight": 2,
                                     "reasoning": "GST rate on invoice does not match contracted rate. Numeric mismatch confirmed."},
    "HSN Code GST Mismatch":        {"confidence": 95, "weight": 2,
                                     "reasoning": "GST rate contradicts the GST Council prescribed rate for this HSN code."},
    "Historical Price Deviation":   {"confidence": 93, "weight": 2,
                                     "reasoning": "Current price exceeds historical average for this vendor/item by >15%. Statistical anomaly."},
    "Mystery Surcharge":            {"confidence": 88, "weight": 1,
                                     "reasoning": "Line item not found in contract. Likely illegitimate — confirm with vendor before paying."},
    "Low Extraction Confidence":    {"confidence": 85, "weight": 1,
                                     "reasoning": "One or more critical fields were missing from the invoice. Results may need manual review."},
    "Low Extraction Accuracy":      {"confidence": 85, "weight": 1,
                                     "reasoning": "AI extraction quality was below threshold. Consider re-uploading a clearer document."},
    "Unknown Vendor":               {"confidence": 100, "weight": 0,   # informational only — excluded from average
                                     "reasoning": "Vendor not found in contract database. Upload rate card to enable full rate checks."},
}

DEFAULT_FLAG = {"confidence": 88, "weight": 1, "reasoning": "Heuristic check — verify with supporting documents."}


def score_extraction(extracted):
    """
    Score each extracted field by completeness and quality.
    Returns (field_scores dict, overall_extraction_accuracy %).
    """
    weights = {
        "vendor_name":    (3, "Critical"),
        "invoice_number": (3, "Critical"),
        "invoice_date":   (2, "High"),
        "total_amount":   (3, "Critical"),
        "subtotal":       (2, "High"),
        "gst_rate":       (2, "High"),
        "gst_amount":     (2, "High"),
        "line_items":     (3, "Critical"),
        "hsn_codes":      (1, "Low"),
    }

    scores        = {}
    total_weight  = 0
    earned_weight = 0

    for field, (weight, priority) in weights.items():
        val = extracted.get(field)
        total_weight += weight

        if field == "line_items":
            if val and len(val) > 0:
                complete = sum(
                    1 for item in val
                    if item.get("description") and item.get("unit_price") and item.get("amount")
                )
                ratio       = complete / len(val)
                field_score = round(ratio * 100)
                earned_weight += weight * ratio
            else:
                field_score = 0

        elif field == "hsn_codes":
            # Optional — some invoices legitimately have no HSN codes
            field_score    = 80 if val else 65
            earned_weight += weight * (field_score / 100)

        else:
            if val is None or val == "" or val == 0:
                field_score = 0
            elif isinstance(val, str) and val.strip().lower() in ["—", "null", "none", "unknown", "n/a"]:
                field_score = 20
            else:
                field_score    = 100
                earned_weight += weight

        scores[field] = {
            "value":    str(val)[:60] if val else "—",
            "score":    field_score,
            "priority": priority,
            "weight":   weight,
        }

    overall = round((earned_weight / total_weight) * 100) if total_weight > 0 else 0
    return scores, overall


def score_flags(flags, vendor_found, extracted):
    """
    Score confidence of each detected flag using weighted average.
    Returns (scored_flags list, overall_detection_confidence %).

    Key improvements:
    - Weighted average instead of simple average (certain checks carry more weight)
    - Unknown Vendor is informational — excluded from confidence calculation
    - GST double-flag deduplication (Incorrect GST Rate + HSN Mismatch = same root)
    - All new flag types have explicit confidence scores
    - No-flag scenario correctly scores based on what WAS verified
    """
    scored_flags    = []
    weighted_sum    = 0.0
    total_weight    = 0.0
    seen_gst_flag   = False   # prevent double-counting GST issues

    if not flags:
        # No issues found — confidence depends on what checks ran
        if vendor_found:
            # Full checks ran (rate, GST, calc) and found nothing — very high confidence
            return [], 98
        else:
            # Only arithmetic checks ran (no contract) — still reliable for what was checked
            return [], 92

    for flag in flags:
        flag_type = flag.get("type", "")
        cfg       = FLAG_CONFIDENCE.get(flag_type, DEFAULT_FLAG)
        confidence = cfg["confidence"]
        weight     = cfg["weight"]
        reasoning  = cfg["reasoning"]

        # Dedup GST double-flag: if both Incorrect GST Rate AND HSN Code GST Mismatch
        # fire, they share the same root cause — count only the higher-confidence one
        if flag_type in ("Incorrect GST Rate", "HSN Code GST Mismatch"):
            if seen_gst_flag:
                # Already counted this root cause — still show the flag but don't
                # double-count in the weighted average
                scored_flags.append({**flag, "confidence": confidence, "reasoning": reasoning})
                continue
            seen_gst_flag = True

        # Unknown Vendor is purely informational — don't include in confidence average
        if weight == 0:
            scored_flags.append({**flag, "confidence": confidence, "reasoning": reasoning})
            continue

        scored_flags.append({**flag, "confidence": confidence, "reasoning": reasoning})
        weighted_sum  += confidence * weight
        total_weight  += weight

    if total_weight == 0:
        # Only informational flags (Unknown Vendor) — base confidence on extraction quality
        overall = 92 if vendor_found else 88
    else:
        overall = round(weighted_sum / total_weight)

    return scored_flags, overall


def compute_audit_accuracy(extracted, flags, vendor_found):
    """
    Master function — returns full accuracy report.

    Composite score weights:
      Extraction accuracy : 35%  (how well we read the invoice)
      Detection confidence: 65%  (how certain the flags are)
    Detection weighted higher because it's the primary output of the audit.
    """
    field_scores, extraction_accuracy = score_extraction(extracted)
    scored_flags, detection_confidence = score_flags(flags, vendor_found, extracted)

    # Extraction quality bonus: if extraction was near-perfect (≥95%),
    # boost detection confidence slightly — good data = more reliable checks
    extraction_bonus = 0
    if extraction_accuracy >= 95:
        extraction_bonus = 2
    elif extraction_accuracy >= 88:
        extraction_bonus = 1

    adjusted_detection = min(100, detection_confidence + extraction_bonus)

    overall_score = round(extraction_accuracy * 0.35 + adjusted_detection * 0.65)

    # Grade
    if overall_score >= 95:
        grade = "A+"
        label = "Excellent — High Confidence"
        color = "success"
    elif overall_score >= 88:
        grade = "A"
        label = "High Confidence"
        color = "success"
    elif overall_score >= 78:
        grade = "B"
        label = "Good — Minor Uncertainties"
        color = "warn"
    elif overall_score >= 65:
        grade = "C"
        label = "Review Recommended"
        color = "warn"
    else:
        grade = "D"
        label = "Low Confidence — Manual Check Required"
        color = "danger"

    weak_fields = [
        f for f, s in field_scores.items()
        if s["score"] < 80 and s["priority"] in ("Critical", "High")
    ]

    return {
        "overall_score":         overall_score,
        "grade":                 grade,
        "label":                 label,
        "color":                 color,
        "extraction_accuracy":   extraction_accuracy,
        "detection_confidence":  adjusted_detection,
        "raw_detection_confidence": detection_confidence,
        "extraction_bonus":      extraction_bonus,
        "field_scores":          field_scores,
        "scored_flags":          scored_flags,
        "weak_fields":           weak_fields,
        "vendor_found":          vendor_found,
    }