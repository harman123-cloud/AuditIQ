import json
import os
from accuracy_engine import compute_audit_accuracy

# ── Expanded HSN/SAC → GST Rate Database (80 codes) ──────────────────────────
# Source: GST Council rate schedule
HSN_GST_RATES = {
    # Transport & Logistics
    "9965": 18, "9966": 18, "9967": 18, "9968": 18,

    # Professional & Business Services
    "9983": 18, "998311": 18, "998312": 18, "998313": 18, "998314": 18,
    "998315": 18, "998316": 18, "998317": 18,

    # Marketing, Advertising & PR
    "998361": 18, "998362": 18, "998363": 18, "998364": 18,
    "998365": 18, "998366": 18, "998367": 18,
    "998371": 18, "998372": 18, "998373": 18,
    "998386": 18, "998399": 18,

    # Manpower / Labour Supply
    "998511": 18, "998512": 18, "998513": 18, "998514": 18,

    # Steel & Iron Products
    "7208": 18, "7209": 18, "7210": 18, "7211": 18,
    "7212": 18, "7213": 18, "7214": 18, "7215": 18,
    "7216": 18, "7217": 18, "7219": 18, "7220": 18,

    # Aluminium Products
    "7604": 18, "7606": 18, "7608": 18, "7610": 18,

    # Paper & Packaging
    "4819": 12, "4818": 12, "4820": 12, "4821": 12, "4823": 12,

    # Plastic Products
    "3923": 18, "3920": 18, "3921": 18, "3926": 18,

    # Electronics & IT Hardware
    "8471": 18, "8473": 18, "8517": 12, "8518": 18, "8523": 18,
    "8528": 18, "8536": 18, "8544": 18,

    # Textiles & Bags
    "6305": 5, "6306": 5, "6307": 5, "6309": 5,

    # Construction Materials
    "6810": 28, "6811": 18, "7308": 18, "7312": 18,

    # Chemicals & Detergents
    "2804": 18, "2814": 18, "3402": 18, "3405": 18,

    # Food & Agri (low GST)
    "1006": 5, "1101": 5, "1701": 5, "2106": 18,

    # Printed Matter
    "4901": 0, "4902": 0, "4911": 12,
}

_seen_invoices = {}


def reset_duplicate_store():
    global _seen_invoices
    _seen_invoices = {}


def load_all_contracts():
    try:
        from rate_card_manager import load_rate_cards
        return load_rate_cards()
    except Exception:
        contract_path = os.path.join(os.path.dirname(__file__), "data", "contracts.json")
        with open(contract_path, "r") as f:
            return json.load(f)


def find_vendor_contract(vendor_name, contracts):
    if not vendor_name:
        return None
    vendor_lower = vendor_name.lower().strip()
    for name, details in contracts.get("vendors", {}).items():
        for alias in details.get("aliases", []):
            if alias.lower() in vendor_lower or vendor_lower in alias.lower():
                return {**details, "name": name}
        if len(set(name.lower().split()) & set(vendor_lower.split())) >= 1:
            return {**details, "name": name}
    return None


def audit_invoice(extracted_data, history=None):
    contracts        = load_all_contracts()
    flags            = []
    vendor           = extracted_data.get("vendor_name", "")
    invoice_number   = extracted_data.get("invoice_number", "")
    total_amount     = extracted_data.get("total_amount", 0) or 0
    subtotal         = extracted_data.get("subtotal", 0) or 0
    gst_amount       = extracted_data.get("gst_amount", 0) or 0
    gst_rate         = extracted_data.get("gst_rate", 0) or 0
    line_items       = extracted_data.get("line_items", [])
    total_overcharge = 0.0
    contract         = find_vendor_contract(vendor, contracts)

    # ── 0. Pre-check: Accuracy Warning ───────────────────────────────────────
    # Run a quick pre-accuracy check on critical fields before auditing
    critical_missing = []
    if not vendor:            critical_missing.append("vendor_name")
    if not invoice_number:    critical_missing.append("invoice_number")
    if not total_amount:      critical_missing.append("total_amount")
    if not line_items:        critical_missing.append("line_items")

    if len(critical_missing) >= 2:
        flags.append({
            "type": "Low Extraction Confidence",
            "severity": "MEDIUM",
            "item": "Invoice extraction quality",
            "expected": "All critical fields present",
            "charged": f"Missing: {', '.join(critical_missing)}",
            "overcharge": "₹0"
        })

    # ── 1. Duplicate Detection (current batch) ────────────────────────────────
    if invoice_number:
        key = invoice_number.strip().lower()
        if key in _seen_invoices:
            flags.append({
                "type": "Duplicate Invoice", "severity": "HIGH",
                "item": f"Invoice #{invoice_number}",
                "expected": "Unique invoice number",
                "charged": "Already processed in this batch",
                "overcharge": f"₹{total_amount:,.0f}"
            })
            total_overcharge += total_amount
        else:
            _seen_invoices[key] = True

    # ── 2. Historical Duplicate Detection ────────────────────────────────────
    if history and invoice_number:
        hist_invoice_nos = [h.get("invoice_no", "").strip().lower() for h in history]
        if invoice_number.strip().lower() in hist_invoice_nos:
            original = next(
                (h for h in history if h.get("invoice_no", "").strip().lower() == invoice_number.strip().lower()),
                None
            )
            flags.append({
                "type": "Historical Duplicate Invoice", "severity": "HIGH",
                "item": f"Invoice #{invoice_number}",
                "expected": "Unique invoice number",
                "charged": f"Previously audited on {original.get('audited_at', 'unknown date') if original else 'unknown date'}",
                "overcharge": f"₹{total_amount:,.0f}"
            })
            total_overcharge += total_amount

    # ── 3. Historical Price Deviation ────────────────────────────────────────
    if history and line_items:
        for item in line_items:
            desc          = item.get("description", "").lower()
            current_price = item.get("unit_price", 0) or 0
            if not current_price:
                continue
            hist_prices = []
            for h in history:
                if h.get("vendor", "").lower() != vendor.lower():
                    continue
                for hi in h.get("line_items", []):
                    hi_desc  = hi.get("description", "").lower()
                    hi_price = hi.get("unit_price", 0) or 0
                    desc_words = set(desc.split())
                    hi_words   = set(hi_desc.split())
                    if len(desc_words & hi_words) >= max(1, len(desc_words) // 2) and hi_price > 0:
                        hist_prices.append(hi_price)

            if len(hist_prices) >= 2:
                avg      = sum(hist_prices) / len(hist_prices)
                pct_diff = ((current_price - avg) / avg * 100) if avg > 0 else 0
                if pct_diff > 15:
                    overcharge_amt = round((current_price - avg) * (item.get("quantity", 1) or 1), 2)
                    total_overcharge += overcharge_amt
                    flags.append({
                        "type": "Historical Price Deviation", "severity": "HIGH",
                        "item": item.get("description", desc),
                        "expected": f"₹{avg:,.0f}/unit (historical avg over {len(hist_prices)} invoices)",
                        "charged": f"₹{current_price:,.0f}/unit ({pct_diff:+.1f}% above avg)",
                        "overcharge": f"₹{overcharge_amt:,.0f}"
                    })

    if contract:
        for item in line_items:
            desc         = item.get("description", "")
            charged_rate = item.get("unit_price", 0) or 0
            qty          = item.get("quantity", 1) or 1
            amount       = item.get("amount", 0) or 0
            matched      = False

            # ── 4. Rate Overcharge ────────────────────────────────────────────
            for rate_name, rate_value in contract["rates"].items():
                if rate_name == "GST_rate":
                    continue
                if (set(rate_name.lower().split()) & set(desc.lower().split())) or rate_name.lower() in desc.lower():
                    matched = True
                    if charged_rate > rate_value * 1.02:
                        overcharge = round((charged_rate - rate_value) * qty, 2)
                        total_overcharge += overcharge
                        flags.append({
                            "type": "Rate Overcharge", "severity": "HIGH", "item": desc,
                            "expected": f"₹{rate_value:,.0f}/unit (contract rate)",
                            "charged": f"₹{charged_rate:,.0f}/unit",
                            "overcharge": f"₹{overcharge:,.0f}"
                        })
                    break

            # ── 5. Mystery Surcharge ──────────────────────────────────────────
            if not matched:
                skip = ["gst", "cgst", "sgst", "igst", "tax", "round", "discount", "subtotal"]
                if not any(k in desc.lower() for k in skip):
                    total_overcharge += amount
                    flags.append({
                        "type": "Mystery Surcharge", "severity": "MEDIUM", "item": desc,
                        "expected": "Not found in contract",
                        "charged": f"₹{amount:,.0f}",
                        "overcharge": f"₹{amount:,.0f}"
                    })

        # ── 6. GST Rate Verification ──────────────────────────────────────────
        expected_gst = contract["rates"].get("GST_rate", 0)
        if gst_rate and expected_gst and abs(gst_rate - expected_gst) > 0.5:
            gst_diff = subtotal * (gst_rate - expected_gst) / 100
            if gst_diff > 0:
                total_overcharge += gst_diff
            flags.append({
                "type": "Incorrect GST Rate", "severity": "HIGH", "item": "GST on invoice",
                "expected": f"{expected_gst}% (per contract)",
                "charged": f"{gst_rate}%",
                "overcharge": f"₹{max(gst_diff, 0):,.0f}"
            })
    else:
        flags.append({
            "type": "Unknown Vendor", "severity": "MEDIUM", "item": vendor or "Unidentified",
            "expected": "Registered vendor",
            "charged": "Not in contract database — upload rate card to enable full audit",
            "overcharge": "₹0"
        })

    # ── 7. HSN Code GST Verification (80 codes) ───────────────────────────────
    checked_hsn = set()
    for item in line_items:
        hsn = str(item.get("hsn_code", "")).strip()
        if not hsn or hsn in checked_hsn:
            continue
        checked_hsn.add(hsn)

        # Try exact match first, then prefix match (e.g. "998361" → "9983")
        expected_rate = HSN_GST_RATES.get(hsn)
        if expected_rate is None:
            for prefix_len in [6, 4]:
                expected_rate = HSN_GST_RATES.get(hsn[:prefix_len])
                if expected_rate is not None:
                    break

        if expected_rate is not None and gst_rate and abs(gst_rate - expected_rate) > 0.5:
            diff = subtotal * abs(gst_rate - expected_rate) / 100
            total_overcharge += diff if gst_rate > expected_rate else 0
            flags.append({
                "type": "HSN Code GST Mismatch", "severity": "HIGH",
                "item": f"{item.get('description', '')} (HSN: {hsn})",
                "expected": f"{expected_rate}% GST for HSN {hsn}",
                "charged": f"{gst_rate}% on invoice",
                "overcharge": f"₹{diff if gst_rate > expected_rate else 0:,.0f}"
            })

    # ── 8. Invoice Total Calculation Error ───────────────────────────────────
    if subtotal and gst_amount and total_amount:
        expected_total = round(subtotal + gst_amount, 0)
        if abs(expected_total - total_amount) > 5:
            diff = total_amount - expected_total
            if diff > 0:
                total_overcharge += diff
            flags.append({
                "type": "Calculation Error", "severity": "HIGH",
                "item": "Invoice total mismatch",
                "expected": f"₹{expected_total:,.0f} (subtotal + GST)",
                "charged": f"₹{total_amount:,.0f}",
                "overcharge": f"₹{max(diff, 0):,.0f}"
            })

    # ── 9. Line Item Calculation Error ───────────────────────────────────────
    for item in line_items:
        qty    = item.get("quantity", 0) or 0
        rate   = item.get("unit_price", 0) or 0
        amount = item.get("amount", 0) or 0
        if qty and rate and amount:
            expected = round(qty * rate, 2)
            if abs(expected - amount) > 2:
                diff = amount - expected
                if diff > 0:
                    total_overcharge += diff
                flags.append({
                    "type": "Line Item Calculation Error", "severity": "HIGH",
                    "item": item.get("description", "Unknown item"),
                    "expected": f"₹{expected:,.0f} ({qty} × ₹{rate:,.0f})",
                    "charged": f"₹{amount:,.0f}",
                    "overcharge": f"₹{max(diff, 0):,.0f}"
                })

    # ── Accuracy Scoring ──────────────────────────────────────────────────────
    accuracy = compute_audit_accuracy(extracted_data, flags, contract is not None)

    # ── Surface low-accuracy warning in the UI ────────────────────────────────
    if accuracy["extraction_accuracy"] < 70:
        flags.insert(0, {
            "type": "Low Extraction Accuracy",
            "severity": "MEDIUM",
            "item": "AI extraction quality",
            "expected": "≥70% field accuracy for reliable audit",
            "charged": f"Achieved: {accuracy['extraction_accuracy']}% — results may need manual review",
            "overcharge": "₹0",
            "confidence": accuracy["extraction_accuracy"],
            "reasoning": "One or more critical fields (vendor, total, line items) could not be extracted reliably. Consider re-uploading a clearer image."
        })

    return {
        "flags":              accuracy["scored_flags"],
        "total_overcharge":   round(total_overcharge, 2),
        "vendor_found":       contract is not None,
        "contract_vendor":    contract.get("name", "Unknown") if contract else "Unknown",
        "accuracy":           accuracy
    }