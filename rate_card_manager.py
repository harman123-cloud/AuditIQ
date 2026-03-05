import json
import os
import re
import base64
import io
import pandas as pd
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

RATE_CARD_FILE = "data/custom_rate_cards.json"

EXTRACTION_PROMPT = """
You are a vendor contract and rate card extraction engine.

Read this document and extract all vendor pricing information.
Return ONLY a valid JSON object — no markdown, no explanation.

Required structure:
{
    "vendor_name": "exact vendor/company name",
    "aliases": ["short name", "common abbreviation", "other variations"],
    "gst_rate": 18,
    "items": [
        {
            "name": "exact item or service name",
            "unit_price": 15000
        }
    ]
}

Rules:
- vendor_name: the supplier/vendor company name
- aliases: 2-3 variations of the vendor name (lowercase, short forms)
- gst_rate: the GST percentage applicable (number only, e.g. 18)
- items: every line item, service, or product with its agreed rate
- unit_price: must be a number (no symbols, no commas)
- If GST rate is not mentioned, use 18 as default
- If multiple GST rates exist for different items, use the most common one

Return ONLY the JSON object.
"""

def _ensure_file():
    try:
        os.makedirs("data", exist_ok=True)
        if not os.path.exists(RATE_CARD_FILE):
            with open(RATE_CARD_FILE, "w") as f:
                json.dump({}, f)
    except Exception:
        pass  # Cloud: filesystem may be read-only

def load_rate_cards():
    """Load all vendor rate cards from custom_rate_cards.json."""
    _ensure_file()
    try:
        with open(RATE_CARD_FILE, "r") as f:
            custom = json.load(f)
    except Exception:
        custom = {}  # Cloud fallback
    vendors = {}
    for vendor, details in custom.items():
        vendors[vendor] = details
    return {"vendors": vendors}

def extract_rates_with_ai(uploaded_file):
    """
    Use AI to extract vendor rates from ANY file format.
    Returns a dict with vendor_name, aliases, gst_rate, items.
    """
    # Support both Streamlit Cloud secrets and local .env
    api_key = None
    try:
        import streamlit as st
        api_key = st.secrets.get("GROQ_API_KEY")
    except Exception:
        pass
    if not api_key:
        api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY not set. Add it to .streamlit/secrets.toml or .env file.")

    client = Groq(api_key=api_key)
    file_bytes = uploaded_file.read()
    file_type = uploaded_file.type
    file_name = uploaded_file.name.lower()

    # ── CSV / Excel → convert to text ────────────────────────────────────────
    if file_name.endswith(".csv") or file_type == "text/csv":
        try:
            df = pd.read_csv(io.BytesIO(file_bytes))
            text = df.to_string(index=False)
        except:
            text = file_bytes.decode("utf-8", errors="ignore")

        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": EXTRACTION_PROMPT},
                {"role": "user", "content": f"Extract vendor rates from this rate card:\n\n{text}"}
            ],
            max_tokens=1500,
            temperature=0.0
        )

    elif file_name.endswith(".xlsx") or file_name.endswith(".xls"):
        try:
            df = pd.read_excel(io.BytesIO(file_bytes))
            text = df.to_string(index=False)
        except:
            raise ValueError("Could not read Excel file. Please save as CSV and try again.")

        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": EXTRACTION_PROMPT},
                {"role": "user", "content": f"Extract vendor rates from this rate card:\n\n{text}"}
            ],
            max_tokens=1500,
            temperature=0.0
        )

    elif file_type == "application/pdf":
        # Try text extraction first
        try:
            import pdfplumber
            with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        except:
            text = ""

        if text and len(text.strip()) > 50:
            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": EXTRACTION_PROMPT},
                    {"role": "user", "content": f"Extract vendor rates from this rate card:\n\n{text}"}
                ],
                max_tokens=1500,
                temperature=0.0
            )
        else:
            # Scanned PDF — use vision
            b64 = base64.b64encode(file_bytes).decode("utf-8")
            response = client.chat.completions.create(
                model="llama-4-scout-17b-16e-instruct",
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": EXTRACTION_PROMPT},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}
                    ]
                }],
                max_tokens=1500,
                temperature=0.0
            )

    else:
        # Image file
        b64 = base64.b64encode(file_bytes).decode("utf-8")
        response = client.chat.completions.create(
            model="llama-4-scout-17b-16e-instruct",
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": EXTRACTION_PROMPT},
                    {"type": "image_url", "image_url": {"url": f"data:{file_type};base64,{b64}"}}
                ]
            }],
            max_tokens=1500,
            temperature=0.0
        )

    raw = response.choices[0].message.content.strip()
    raw = re.sub(r"```json|```", "", raw).strip()
    return json.loads(raw)

def save_extracted_rate_card(extracted):
    """
    Save AI-extracted rate card to persistent storage.
    extracted: dict with vendor_name, aliases, gst_rate, items
    """
    _ensure_file()

    vendor_name = extracted["vendor_name"].strip()
    aliases = extracted.get("aliases", [vendor_name.lower()])
    gst_rate = float(extracted.get("gst_rate", 18))
    items = extracted.get("items", [])

    rates = {"GST_rate": gst_rate}
    for item in items:
        name = item.get("name", "").strip()
        price = float(str(item.get("unit_price", 0)).replace(",","").replace("₹","").strip() or 0)
        if name:
            rates[name] = price

    vendor_entry = {
        "type": "custom",
        "aliases": [a.lower() for a in aliases if a],
        "rates": rates
    }

    with open(RATE_CARD_FILE, "r") as f:
        custom = json.load(f)

    custom[vendor_name] = vendor_entry

    with open(RATE_CARD_FILE, "w") as f:
        json.dump(custom, f, indent=2)

    return vendor_name, vendor_entry

def get_all_vendors():
    cards = load_rate_cards()
    return list(cards.get("vendors", {}).keys())

def get_custom_vendors():
    _ensure_file()
    with open(RATE_CARD_FILE, "r") as f:
        return json.load(f)

def delete_vendor(vendor_name):
    _ensure_file()
    with open(RATE_CARD_FILE, "r") as f:
        custom = json.load(f)
    if vendor_name in custom:
        del custom[vendor_name]
        with open(RATE_CARD_FILE, "w") as f:
            json.dump(custom, f, indent=2)
        return True
    return False

def vendor_to_dataframe(vendor_name):
    cards = load_rate_cards()
    vendors = cards.get("vendors", {})
    if vendor_name not in vendors:
        return None
    details = vendors[vendor_name]
    rows = []
    for item, price in details["rates"].items():
        if item == "GST_rate":
            continue
        rows.append({
            "Item / Service": item,
            "Agreed Rate (₹)": f"₹{float(price):,.0f}",
            "GST Rate": f"{details['rates'].get('GST_rate', '—')}%"
        })
    return pd.DataFrame(rows) if rows else None