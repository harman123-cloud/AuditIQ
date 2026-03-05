import json
import os
from datetime import datetime

HISTORY_FILE = "data/audit_history.json"

def _ensure_file():
    try:
        os.makedirs("data", exist_ok=True)
        if not os.path.exists(HISTORY_FILE):
            with open(HISTORY_FILE, "w") as f:
                json.dump([], f)
    except Exception:
        pass  # Cloud: filesystem may be read-only

def load_history():
    try:
        _ensure_file()
        with open(HISTORY_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return []  # Cloud fallback — start with empty history

def save_entry(vendor, invoice_no, date, total, overcharge, issues, file_name, flags, extracted_data=None):
    _ensure_file()
    history = load_history()
    entry = {
        "id": f"{invoice_no}_{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "audited_at": datetime.now().strftime("%d-%b-%Y %H:%M"),
        "vendor": vendor,
        "invoice_no": invoice_no,
        "date": date,
        "total": total,
        "overcharge": overcharge,
        "issues": issues,
        "file": file_name,
        "flag_types": list(set(f["type"] for f in flags)) if flags else [],
        # Store line item rates for historical price comparison
        "line_items": [
            {
                "description": item.get("description",""),
                "unit_price": item.get("unit_price", 0),
                "quantity": item.get("quantity", 0),
                "amount": item.get("amount", 0)
            }
            for item in (extracted_data.get("line_items", []) if extracted_data else [])
        ],
        "gst_rate": extracted_data.get("gst_rate", 0) if extracted_data else 0,
        "subtotal": extracted_data.get("subtotal", 0) if extracted_data else 0,
    }

    # Check for duplicate invoice number
    existing_invoice_nos = [h.get("invoice_no") for h in history]
    if invoice_no not in existing_invoice_nos:
        history.append(entry)
        try:
            with open(HISTORY_FILE, "w") as f:
                json.dump(history, f, indent=2)
        except Exception:
            pass  # Cloud: write best-effort, session state handles memory
    return history

def clear_history():
    try:
        with open(HISTORY_FILE, "w") as f:
            json.dump([], f)
    except Exception:
        pass

# ── Pattern Detection ─────────────────────────────────────────────────────────

def detect_duplicate_invoices(history):
    """Find invoices with same invoice number or same amount from same vendor on same date."""
    duplicates = []
    seen_nos = {}
    seen_combos = {}

    for h in history:
        inv_no = h.get("invoice_no", "").strip().lower()
        vendor = h.get("vendor", "")
        total = h.get("total", 0)
        date = h.get("date", "")
        combo_key = f"{vendor.lower()}_{total}_{date}"

        # Same invoice number
        if inv_no and inv_no != "—":
            if inv_no in seen_nos:
                duplicates.append({
                    "type": "Duplicate Invoice Number",
                    "invoice_no": h.get("invoice_no"),
                    "vendor": vendor,
                    "amount": f"₹{total:,.0f}",
                    "first_seen": seen_nos[inv_no],
                    "duplicate_on": h.get("audited_at"),
                    "severity": "HIGH"
                })
            else:
                seen_nos[inv_no] = h.get("audited_at")

        # Same vendor + amount + date (possible duplicate with different invoice number)
        if combo_key in seen_combos:
            duplicates.append({
                "type": "Possible Duplicate (Same Vendor + Amount + Date)",
                "invoice_no": h.get("invoice_no"),
                "vendor": vendor,
                "amount": f"₹{total:,.0f}",
                "first_seen": seen_combos[combo_key],
                "duplicate_on": h.get("audited_at"),
                "severity": "MEDIUM"
            })
        else:
            seen_combos[combo_key] = h.get("audited_at")

    return duplicates

def detect_price_patterns(history):
    """
    Detect historical pricing patterns per vendor per item.
    Returns alerts when current prices deviate significantly from historical average.
    """
    # Build item price history per vendor
    vendor_item_prices = {}
    for h in history:
        vendor = h.get("vendor", "Unknown")
        for item in h.get("line_items", []):
            desc = item.get("description", "").strip()
            price = item.get("unit_price", 0)
            if not desc or not price:
                continue
            key = f"{vendor}||{desc}"
            if key not in vendor_item_prices:
                vendor_item_prices[key] = []
            vendor_item_prices[key].append({
                "price": price,
                "date": h.get("date"),
                "invoice_no": h.get("invoice_no"),
                "audited_at": h.get("audited_at")
            })

    patterns = []
    for key, price_history in vendor_item_prices.items():
        if len(price_history) < 2:
            continue
        vendor, item = key.split("||", 1)
        prices = [p["price"] for p in price_history]
        avg_price = sum(prices[:-1]) / len(prices[:-1])  # avg excluding latest
        latest = price_history[-1]
        latest_price = latest["price"]
        pct_change = ((latest_price - avg_price) / avg_price * 100) if avg_price > 0 else 0

        if abs(pct_change) > 10:  # flag if >10% deviation
            patterns.append({
                "vendor": vendor,
                "item": item,
                "historical_avg": f"₹{avg_price:,.0f}",
                "latest_price": f"₹{latest_price:,.0f}",
                "change_pct": f"{pct_change:+.1f}%",
                "invoices_compared": len(price_history),
                "latest_invoice": latest.get("invoice_no", "—"),
                "severity": "HIGH" if abs(pct_change) > 20 else "MEDIUM"
            })

    return sorted(patterns, key=lambda x: abs(float(x["change_pct"].replace("%","").replace("+","")), ), reverse=True)

def detect_vendor_patterns(history):
    """Detect recurring overcharge patterns per vendor."""
    vendor_data = {}
    for h in history:
        v = h.get("vendor", "Unknown")
        if v not in vendor_data:
            vendor_data[v] = {
                "invoices": 0, "overcharged": 0,
                "flag_types": {}, "total_overcharge": 0,
                "total_billed": 0
            }
        vendor_data[v]["invoices"] += 1
        vendor_data[v]["total_billed"] += h.get("total", 0)
        vendor_data[v]["total_overcharge"] += h.get("overcharge", 0)
        if h.get("overcharge", 0) > 0:
            vendor_data[v]["overcharged"] += 1
        for ft in h.get("flag_types", []):
            vendor_data[v]["flag_types"][ft] = vendor_data[v]["flag_types"].get(ft, 0) + 1

    patterns = []
    for vendor, d in vendor_data.items():
        if d["invoices"] < 2:
            continue
        overcharge_rate = d["overcharged"] / d["invoices"]
        if overcharge_rate >= 0.5:  # overcharged in 50%+ of invoices
            top_issue = max(d["flag_types"], key=d["flag_types"].get) if d["flag_types"] else "Unknown"
            patterns.append({
                "vendor": vendor,
                "invoices_audited": d["invoices"],
                "invoices_overcharged": d["overcharged"],
                "overcharge_rate": f"{overcharge_rate*100:.0f}%",
                "total_overcharge": f"₹{d['total_overcharge']:,.0f}",
                "top_issue": top_issue,
                "alert": f"{vendor} has overcharged in {d['overcharged']} of {d['invoices']} invoices ({overcharge_rate*100:.0f}%). Most common issue: {top_issue}."
            })

    return patterns

def get_vendor_analytics(history):
    vendor_data = {}
    for h in history:
        v = h.get("vendor", "Unknown")
        if v not in vendor_data:
            vendor_data[v] = {"invoices": 0, "total_billed": 0, "total_overcharge": 0, "issues": 0, "flag_types": {}}
        vendor_data[v]["invoices"] += 1
        vendor_data[v]["total_billed"] += h.get("total", 0)
        vendor_data[v]["total_overcharge"] += h.get("overcharge", 0)
        vendor_data[v]["issues"] += h.get("issues", 0)
        for ft in h.get("flag_types", []):
            vendor_data[v]["flag_types"][ft] = vendor_data[v]["flag_types"].get(ft, 0) + 1

    analytics = []
    for v, d in vendor_data.items():
        pct = (d["total_overcharge"] / d["total_billed"] * 100) if d["total_billed"] > 0 else 0
        top_issue = max(d["flag_types"], key=d["flag_types"].get) if d["flag_types"] else "None"
        analytics.append({
            "Vendor": v,
            "Invoices Audited": d["invoices"],
            "Total Billed": f"₹{d['total_billed']:,.0f}",
            "Total Overcharge": f"₹{d['total_overcharge']:,.0f}",
            "Overcharge %": f"{pct:.1f}%",
            "Total Issues": d["issues"],
            "Most Common Issue": top_issue,
            "Risk Level": "High" if pct > 5 else "Medium" if pct > 1 else "Low"
        })
    return sorted(analytics, key=lambda x: float(x["Overcharge %"].replace("%", "")), reverse=True)