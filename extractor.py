import pdfplumber
import json
import re
import io
import os
import base64
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

EXTRACTION_PROMPT = """
You are a highly accurate invoice data extraction engine. Your job is to extract EVERY piece of data from the invoice with 100% accuracy.

Extract and return ONLY a valid JSON object. No markdown, no explanation, no backticks.

Required JSON structure:
{
    "vendor_name": "exact company name as printed",
    "invoice_number": "exact invoice number",
    "invoice_date": "date as printed",
    "due_date": "due date if present, else null",
    "bill_to": "billing address",
    "line_items": [
        {
            "description": "exact line item description",
            "hsn_code": "HSN/SAC code if present, else null",
            "quantity": numeric_value,
            "unit": "unit of measure if present, else null",
            "unit_price": numeric_value,
            "amount": numeric_value
        }
    ],
    "subtotal": numeric_value,
    "discount": numeric_value_or_0,
    "cgst_rate": numeric_value_or_0,
    "sgst_rate": numeric_value_or_0,
    "igst_rate": numeric_value_or_0,
    "gst_rate": total_gst_percentage_as_number,
    "cgst_amount": numeric_value_or_0,
    "sgst_amount": numeric_value_or_0,
    "igst_amount": numeric_value_or_0,
    "gst_amount": total_gst_amount_as_number,
    "total_amount": numeric_value,
    "hsn_codes": ["list", "of", "all", "hsn", "codes"],
    "payment_terms": "payment terms if stated, else null",
    "currency": "detect from invoice — INR, USD, EUR, etc."
}

IMPORTANT RULES:
- All monetary values must be plain numbers (no commas, no currency symbols)
- If a field is not present, use null for strings, 0 for numbers
- Extract HSN/SAC codes exactly as printed
- For GST: gst_rate = cgst_rate + sgst_rate (or igst_rate if interstate)
- For gst_amount: total of all GST components
- Extract ALL line items — do not skip any
- quantity and unit_price must always be numbers
- Detect currency from the invoice — do not assume INR

Return ONLY the JSON object.
"""

# ── Supported MIME types ──────────────────────────────────────────────────────
IMAGE_MIME_TYPES = {
    "image/png", "image/jpeg", "image/jpg",
    "image/webp", "image/tiff", "image/bmp", "image/gif"
}

SUPPORTED_FORMATS = ["pdf", "png", "jpg", "jpeg", "webp", "tiff", "bmp", "xlsx", "xls", "docx", "doc"]


def extract_text_from_pdf(file_bytes):
    """Extract text from text-based PDF using pdfplumber. Returns (text, page_count)."""
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            pages_text = []
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    pages_text.append(text)
                tables = page.extract_tables()
                for table in tables:
                    for row in table:
                        if row:
                            pages_text.append(" | ".join(str(cell) for cell in row if cell))
            return "\n".join(pages_text), len(pdf.pages)
    except Exception:
        return "", 0


def pdf_page_to_image(file_bytes, page_num=1):
    """Convert a PDF page to base64 PNG. Returns (b64_string, error_message)."""
    # Method 1: pdf2image (best quality)
    try:
        from pdf2image import convert_from_bytes
        images = convert_from_bytes(file_bytes, dpi=200, first_page=page_num, last_page=page_num)
        img_bytes = io.BytesIO()
        images[0].save(img_bytes, format="PNG")
        return base64.b64encode(img_bytes.getvalue()).decode("utf-8"), None
    except ImportError:
        pass
    except Exception as e:
        pass

    # Method 2: pymupdf (fitz) — faster, no system deps
    try:
        import fitz
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        page = doc[page_num - 1]
        mat = fitz.Matrix(2.0, 2.0)  # 2x zoom = ~144dpi
        pix = page.get_pixmap(matrix=mat)
        img_bytes = pix.tobytes("png")
        return base64.b64encode(img_bytes).decode("utf-8"), None
    except ImportError:
        pass
    except Exception as e:
        pass

    # Method 3: pypdfium2
    try:
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(file_bytes)
        page = doc[page_num - 1]
        bitmap = page.render(scale=2)
        pil_img = bitmap.to_pil()
        img_bytes = io.BytesIO()
        pil_img.save(img_bytes, format="PNG")
        return base64.b64encode(img_bytes.getvalue()).decode("utf-8"), None
    except ImportError:
        pass
    except Exception as e:
        pass

    return None, "Cannot convert scanned PDF to image. Install: pip install pymupdf"


def extract_from_excel(file_bytes, filename):
    """Extract invoice data from Excel files by converting to text."""
    try:
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
        rows = []
        for sheet in wb.worksheets:
            for row in sheet.iter_rows(values_only=True):
                row_text = " | ".join(str(c) for c in row if c is not None and str(c).strip())
                if row_text.strip():
                    rows.append(row_text)
        return "\n".join(rows)
    except Exception:
        pass

    try:
        import xlrd
        wb = xlrd.open_workbook(file_contents=file_bytes)
        rows = []
        for sheet in wb.sheets():
            for i in range(sheet.nrows):
                row_text = " | ".join(str(sheet.cell_value(i, j)) for j in range(sheet.ncols) if sheet.cell_value(i, j))
                if row_text.strip():
                    rows.append(row_text)
        return "\n".join(rows)
    except Exception:
        return ""


def extract_from_docx(file_bytes):
    """Extract invoice data from Word documents."""
    try:
        import docx as python_docx
        doc = python_docx.Document(io.BytesIO(file_bytes))
        lines = []
        for para in doc.paragraphs:
            if para.text.strip():
                lines.append(para.text.strip())
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    lines.append(row_text)
        return "\n".join(lines)
    except ImportError:
        raise ValueError("Install python-docx to read Word files: pip install python-docx")
    except Exception as e:
        raise ValueError(f"Could not read Word document: {e}")


def convert_image_format(file_bytes, from_mime):
    """Convert TIFF/BMP/GIF/WEBP to PNG for Groq compatibility."""
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(file_bytes))
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        out = io.BytesIO()
        img.save(out, format="PNG")
        return base64.b64encode(out.getvalue()).decode("utf-8"), "image/png"
    except ImportError:
        # Try sending as-is — Groq may still handle it
        return base64.b64encode(file_bytes).decode("utf-8"), from_mime
    except Exception:
        return base64.b64encode(file_bytes).decode("utf-8"), from_mime


def call_llm_with_text(client, text):
    """Use Groq LLM to extract structured data from text."""
    # Truncate very long text to avoid token limits (keep first ~12000 chars)
    if len(text) > 12000:
        text = text[:12000] + "\n[... truncated ...]"

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": EXTRACTION_PROMPT},
            {"role": "user", "content": f"Extract all invoice data from the following text:\n\n{text}"}
        ],
        max_tokens=2000,
        temperature=0.0
    )
    return response.choices[0].message.content.strip()


def call_llm_with_image(client, image_b64, mime_type):
    """Use Groq vision model for image-based invoices."""
    response = client.chat.completions.create(
        model="llama-4-scout-17b-16e-instruct",
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": EXTRACTION_PROMPT},
                    {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_b64}"}}
                ]
            }
        ],
        max_tokens=2000,
        temperature=0.0
    )
    return response.choices[0].message.content.strip()


def parse_and_validate(raw_text):
    """
    Parse JSON from LLM response with multiple fallback strategies.
    Never crashes — always returns a dict.
    """
    if not raw_text or not raw_text.strip():
        return _empty_invoice()

    # Strategy 1: Strip markdown fences and parse
    clean = re.sub(r"```json|```", "", raw_text).strip()
    clean = re.sub(r'(\d),(\d{3})', r'\1\2', clean)  # fix number commas

    try:
        data = json.loads(clean)
        return _normalise(data)
    except json.JSONDecodeError:
        pass

    # Strategy 2: Extract first {...} block
    match = re.search(r'\{.*\}', clean, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group())
            return _normalise(data)
        except json.JSONDecodeError:
            pass

    # Strategy 3: Fix common LLM JSON mistakes
    try:
        fixed = clean
        fixed = re.sub(r',\s*}', '}', fixed)       # trailing commas
        fixed = re.sub(r',\s*]', ']', fixed)        # trailing commas in arrays
        fixed = re.sub(r':\s*undefined', ': null', fixed)
        fixed = re.sub(r"'([^']*)'", r'"\1"', fixed)  # single → double quotes
        data = json.loads(fixed)
        return _normalise(data)
    except Exception:
        pass

    # Strategy 4: Last resort — return empty with warning
    return _empty_invoice(parse_failed=True)


def _empty_invoice(parse_failed=False):
    """Return a safe empty invoice structure."""
    return {
        "vendor_name": None,
        "invoice_number": None,
        "invoice_date": None,
        "due_date": None,
        "bill_to": None,
        "line_items": [],
        "subtotal": 0,
        "discount": 0,
        "cgst_rate": 0, "sgst_rate": 0, "igst_rate": 0,
        "gst_rate": 0,
        "cgst_amount": 0, "sgst_amount": 0, "igst_amount": 0,
        "gst_amount": 0,
        "total_amount": 0,
        "hsn_codes": [],
        "payment_terms": None,
        "currency": "INR",
        "_parse_warning": "AI response could not be parsed. Please re-upload a clearer document." if parse_failed else None
    }


def _normalise(data):
    """Clean and normalise all fields in extracted data."""
    # Numeric top-level fields
    for field in ["subtotal", "gst_rate", "gst_amount", "total_amount",
                  "cgst_rate", "sgst_rate", "igst_rate",
                  "cgst_amount", "sgst_amount", "igst_amount", "discount"]:
        if field in data:
            try:
                data[field] = float(
                    str(data[field]).replace(",", "").replace("₹", "")
                    .replace("Rs.", "").replace("$", "").replace("€", "").strip() or 0
                )
            except Exception:
                data[field] = 0

    # Line items
    for item in data.get("line_items", []):
        for num_field in ["quantity", "unit_price", "amount"]:
            if num_field in item:
                try:
                    item[num_field] = float(
                        str(item[num_field]).replace(",", "").replace("₹", "").strip() or 0
                    )
                except Exception:
                    item[num_field] = 0

        # Recalculate amount if clearly wrong
        if item.get("quantity") and item.get("unit_price"):
            expected = round(item["quantity"] * item["unit_price"], 2)
            if item.get("amount") and abs(item["amount"] - expected) > 1:
                item["amount"] = expected

    # Derive gst_rate if missing
    if not data.get("gst_rate"):
        data["gst_rate"] = (
            (data.get("cgst_rate") or 0) +
            (data.get("sgst_rate") or 0) +
            (data.get("igst_rate") or 0)
        )

    # Derive gst_amount if missing
    if not data.get("gst_amount"):
        data["gst_amount"] = (
            (data.get("cgst_amount") or 0) +
            (data.get("sgst_amount") or 0) +
            (data.get("igst_amount") or 0)
        )

    # Collect HSN codes from line items if top-level list is empty
    if not data.get("hsn_codes"):
        data["hsn_codes"] = list(set(
            str(item["hsn_code"]) for item in data.get("line_items", [])
            if item.get("hsn_code")
        ))

    return data


# ── Main entry point ──────────────────────────────────────────────────────────

def extract_invoice_data(uploaded_file):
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

    client     = Groq(api_key=api_key)
    file_bytes = uploaded_file.read()
    file_type  = uploaded_file.type or ""
    filename   = getattr(uploaded_file, "name", "").lower()

    # ── PDF ───────────────────────────────────────────────────────────────────
    if file_type == "application/pdf" or filename.endswith(".pdf"):
        text, page_count = extract_text_from_pdf(file_bytes)

        if text and len(text.strip()) > 100:
            # Text-based PDF
            raw = call_llm_with_text(client, text)
        else:
            # Scanned PDF — convert to image
            img_b64, err = pdf_page_to_image(file_bytes, page_num=1)
            if img_b64:
                raw = call_llm_with_image(client, img_b64, "image/png")
            elif text and len(text.strip()) > 20:
                # Last resort: use whatever sparse text pdfplumber got
                raw = call_llm_with_text(client, text)
            else:
                raise ValueError(
                    f"Cannot read this scanned PDF. {err or ''}\n"
                    "Fix: pip install pymupdf  OR  pip install pdf2image"
                )

    # ── Excel ─────────────────────────────────────────────────────────────────
    elif file_type in ("application/vnd.ms-excel",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") \
         or filename.endswith((".xlsx", ".xls")):
        text = extract_from_excel(file_bytes, filename)
        if not text.strip():
            raise ValueError("Could not extract data from this Excel file. Ensure it contains invoice data.")
        raw = call_llm_with_text(client, text)

    # ── Word Document ─────────────────────────────────────────────────────────
    elif file_type in ("application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                       "application/msword") \
         or filename.endswith((".docx", ".doc")):
        text = extract_from_docx(file_bytes)
        if not text.strip():
            raise ValueError("Could not extract data from this Word document.")
        raw = call_llm_with_text(client, text)

    # ── Images (PNG, JPG, WEBP, TIFF, BMP, GIF) ──────────────────────────────
    elif file_type in IMAGE_MIME_TYPES or any(filename.endswith(f".{ext}") for ext in ["png","jpg","jpeg","webp","tiff","tif","bmp","gif"]):
        # Normalise exotic formats to PNG for Groq compatibility
        if file_type not in ("image/png", "image/jpeg"):
            img_b64, norm_mime = convert_image_format(file_bytes, file_type)
        else:
            img_b64  = base64.b64encode(file_bytes).decode("utf-8")
            norm_mime = file_type

        raw = call_llm_with_image(client, img_b64, norm_mime)

    else:
        raise ValueError(
            f"Unsupported file type: {file_type or filename}\n"
            f"Supported formats: PDF, PNG, JPG, JPEG, WEBP, TIFF, BMP, XLSX, XLS, DOCX"
        )

    result = parse_and_validate(raw)

    # Surface parse warning as a visible field
    if result.get("_parse_warning"):
        raise ValueError(result["_parse_warning"])

    return result