"""
Report Generator — pure Python, no Node.js dependency.
Generates a professional .docx audit report using python-docx.
Cloud-compatible: works on Streamlit Cloud, Heroku, Railway, etc.
"""

import io
from datetime import datetime
from docx import Document
from docx.shared import Pt, RGBColor, Inches, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

# ── Colours ───────────────────────────────────────────────────────────────────
C_DARK  = RGBColor(0x0A, 0x0F, 0x1E)
C_BLUE  = RGBColor(0x1A, 0x56, 0xDB)
C_RED   = RGBColor(0xDC, 0x26, 0x26)
C_AMBER = RGBColor(0xD9, 0x77, 0x06)
C_GREEN = RGBColor(0x05, 0x96, 0x69)
C_GRAY  = RGBColor(0x64, 0x74, 0x8B)
C_LGRAY = RGBColor(0xF1, 0xF5, 0xF9)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_BLACK = RGBColor(0x0D, 0x13, 0x21)


def _hex(rgb): return f"{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def _cell_bg(cell, rgb):
    tc = cell._tc; tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear'); shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), _hex(rgb)); tcPr.append(shd)


def _cell_border(cell, rgb, sz=6):
    tc = cell._tc; tcPr = tc.get_or_add_tcPr()
    tcB = OxmlElement('w:tcBorders')
    b   = OxmlElement('w:bottom')
    b.set(qn('w:val'), 'single'); b.set(qn('w:sz'), str(sz))
    b.set(qn('w:space'), '0'); b.set(qn('w:color'), _hex(rgb))
    tcB.append(b); tcPr.append(tcB)


def _rule(doc, rgb=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after  = Pt(2)
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement('w:pBdr')
    bot  = OxmlElement('w:bottom')
    bot.set(qn('w:val'), 'single'); bot.set(qn('w:sz'), '4')
    bot.set(qn('w:space'), '1')
    bot.set(qn('w:color'), _hex(rgb or C_LGRAY))
    pBdr.append(bot); pPr.append(pBdr)


def _para(doc, text, size=10, bold=False, color=None,
          align=WD_ALIGN_PARAGRAPH.LEFT, sb=0, sa=4):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(sb)
    p.paragraph_format.space_after  = Pt(sa)
    r = p.add_run(text)
    r.font.size = Pt(size); r.font.bold = bold
    r.font.color.rgb = color or C_BLACK
    return p


def _kv_table(doc, rows, col_w=(2.8, 3.2)):
    tbl = doc.add_table(rows=len(rows), cols=2)
    tbl.style = 'Table Grid'
    for i, (k, v, vc) in enumerate(rows):
        row = tbl.rows[i]
        row.height = Cm(0.65)
        kc = row.cells[0]; kc.text = str(k)
        kc.paragraphs[0].runs[0].font.size = Pt(8.5)
        kc.paragraphs[0].runs[0].font.color.rgb = C_GRAY
        _cell_bg(kc, C_LGRAY)
        _cell_border(kc, RGBColor(0xE2, 0xE8, 0xF0))
        vc2 = row.cells[1]; vc2.text = str(v)
        vc2.paragraphs[0].runs[0].font.size = Pt(9)
        vc2.paragraphs[0].runs[0].font.bold = True
        vc2.paragraphs[0].runs[0].font.color.rgb = vc or C_BLACK
        _cell_border(vc2, RGBColor(0xE2, 0xE8, 0xF0))
        row.cells[0].width = Inches(col_w[0])
        row.cells[1].width = Inches(col_w[1])
    return tbl


def _issues_table(doc, issues):
    if not issues: return
    hdrs = ["Severity", "Issue Type", "Item", "Expected", "Charged", "Overcharge"]
    tbl  = doc.add_table(rows=1+len(issues), cols=len(hdrs))
    tbl.style = 'Table Grid'
    for i, h in enumerate(hdrs):
        c = tbl.rows[0].cells[i]
        _cell_bg(c, C_DARK)
        p = c.paragraphs[0]; p.clear()
        r = p.add_run(h)
        r.font.size = Pt(8); r.font.bold = True
        r.font.color.rgb = C_WHITE
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    widths = [Inches(w) for w in [0.75, 1.4, 1.5, 1.2, 1.2, 0.85]]
    for ri, issue in enumerate(issues):
        row  = tbl.rows[ri+1]
        sev  = issue.get("severity","")
        bg   = RGBColor(0xFF,0xF1,0xF2) if sev=="HIGH" else RGBColor(0xFF,0xFB,0xEB)
        vals = [
            sev,
            issue.get("type","—"),
            issue.get("item","—")[:38],
            issue.get("expected","—")[:24],
            issue.get("charged","—")[:24],
            issue.get("overcharge","₹0"),
        ]
        for ci, val in enumerate(vals):
            c = row.cells[ci]; _cell_bg(c, bg)
            _cell_border(c, RGBColor(0xE2,0xE8,0xF0), 4)
            p = c.paragraphs[0]; p.clear()
            run = p.add_run(str(val))
            run.font.size = Pt(8)
            if ci == 0:
                run.font.bold = True
                run.font.color.rgb = C_RED if sev=="HIGH" else C_AMBER
            elif ci == 5:
                run.font.bold = True; run.font.color.rgb = C_RED
            else:
                run.font.color.rgb = C_BLACK
            c.width = widths[ci]


# ══════════════════════════════════════════════════════════════════════════════

def build_report_data(batch_results, history_analytics, patterns, audit_period=None):
    valid        = [r for r in batch_results if "error" not in r]
    audit_period = audit_period or datetime.now().strftime("%d %B %Y")
    total_billed = sum(r["extracted"].get("total_amount",0) or 0 for r in valid)
    total_over   = sum(r["audit"]["total_overcharge"] for r in valid)
    total_issues = sum(len(r["audit"]["flags"]) for r in valid)
    flagged      = sum(1 for r in valid if r["audit"]["total_overcharge"]>0)
    avg_acc      = round(sum(r["audit"].get("accuracy",{}).get("overall_score",0)
                             for r in valid)/len(valid)) if valid else 0
    oc_pct = f"{(total_over/total_billed*100):.1f}%" if total_billed>0 else "0%"

    invoices = []
    for r in sorted(valid, key=lambda x: x["audit"]["total_overcharge"], reverse=True):
        ext=r["extracted"]; aud=r["audit"]; oc=aud["total_overcharge"]
        tot=ext.get("total_amount",0) or 0
        invoices.append({
            "file":           r["file"],
            "vendor":         ext.get("vendor_name","—"),
            "invoice_no":     ext.get("invoice_number","—"),
            "date":           ext.get("invoice_date","—"),
            "subtotal":       f"₹{ext.get('subtotal',0) or 0:,.0f}",
            "gst_amount":     f"₹{ext.get('gst_amount',0) or 0:,.0f}",
            "gst_rate":       f"{ext.get('gst_rate',0) or 0}%",
            "total":          f"₹{tot:,.0f}",
            "overcharge":     f"₹{oc:,.0f}",
            "correct_amount": f"₹{tot-oc:,.0f}",
            "accuracy":       f"{aud.get('accuracy',{}).get('overall_score','—')}% "
                              f"(Grade {aud.get('accuracy',{}).get('grade','—')})",
            "issues": [{
                "severity":   fl.get("severity","—"),
                "type":       fl.get("type","—"),
                "item":       fl.get("item","—"),
                "expected":   fl.get("expected","—"),
                "charged":    fl.get("charged","—"),
                "overcharge": fl.get("overcharge","₹0"),
                "confidence": fl.get("confidence","—"),
            } for fl in aud["flags"]]
        })

    return {
        "audit_period": audit_period,
        "summary": {
            "total_invoices":   len(valid),
            "total_billed":     f"₹{total_billed:,.0f}",
            "total_overcharge": f"₹{total_over:,.0f}",
            "total_issues":     total_issues,
            "flagged_invoices": flagged,
            "clean_invoices":   len(valid)-flagged,
            "avg_accuracy":     f"{avg_acc}%",
            "overcharge_rate":  oc_pct,
        },
        "invoices":          invoices,
        "history_analytics": history_analytics or [],
        "patterns": {
            "duplicates":       patterns.get("duplicates",[]),
            "price_deviations": patterns.get("price_deviations",[]),
            "vendor_patterns":  patterns.get("vendor_patterns",[]),
        }
    }


def generate_docx(report_data) -> bytes:
    """Generate Word report — returns raw bytes, no Node.js needed."""
    doc   = Document()
    today = report_data.get("audit_period", datetime.now().strftime("%d %B %Y"))
    s     = report_data.get("summary", {})
    invs  = report_data.get("invoices", [])

    # Page margins
    for sec in doc.sections:
        sec.top_margin=Cm(2); sec.bottom_margin=Cm(2)
        sec.left_margin=Cm(2.5); sec.right_margin=Cm(2.5)

    # ── Title ──────────────────────────────────────────────────────────────
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run("AUDITIQ — INVOICE AUDIT REPORT")
    r.font.size=Pt(22); r.font.bold=True; r.font.color.rgb=C_DARK

    p2 = doc.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    r2 = p2.add_run(f"Mosaic Wellness Pvt. Ltd.  ·  Audit Period: {today}")
    r2.font.size=Pt(9); r2.font.color.rgb=C_GRAY
    _rule(doc, C_BLUE)

    # ── Executive Summary ──────────────────────────────────────────────────
    _para(doc, "Executive Summary", size=13, bold=True, color=C_DARK, sb=8, sa=4)

    try:   oc_num = float(s.get("total_overcharge","0").replace("₹","").replace(",",""))
    except: oc_num = 0
    n_issues  = s.get("total_issues", 0)
    n_flagged = s.get("flagged_invoices", 0)

    _kv_table(doc, [
        ("Invoices Processed",     s.get("total_invoices",0),     None),
        ("Total Billed",           s.get("total_billed","—"),      None),
        ("Total Overcharge Found",  s.get("total_overcharge","—"), C_RED if oc_num>0 else C_GREEN),
        ("Overcharge Rate",        s.get("overcharge_rate","—"),   C_RED if oc_num>0 else C_GREEN),
        ("Issues Detected",        n_issues,                       C_AMBER if n_issues>0 else C_GREEN),
        ("Invoices Flagged",       n_flagged,                      C_RED if n_flagged>0 else C_GREEN),
        ("Clean Invoices",         s.get("clean_invoices",0),      C_GREEN),
        ("Average Audit Accuracy", s.get("avg_accuracy","—"),      C_BLUE),
    ])
    doc.add_paragraph()

    # ── Per-Invoice ────────────────────────────────────────────────────────
    _para(doc, "Invoice-by-Invoice Breakdown", size=13, bold=True, color=C_DARK, sb=12, sa=4)

    for inv in invs:
        _rule(doc)
        p = doc.add_paragraph()
        p.paragraph_format.space_before=Pt(5); p.paragraph_format.space_after=Pt(2)
        r  = p.add_run(f"{inv.get('vendor','—')}  ")
        r.font.size=Pt(11); r.font.bold=True; r.font.color.rgb=C_DARK
        r2 = p.add_run(f"Invoice #{inv.get('invoice_no','—')}  ·  {inv.get('date','—')}")
        r2.font.size=Pt(9); r2.font.color.rgb=C_GRAY

        _kv_table(doc, [
            ("Subtotal",       inv.get("subtotal","—"),       None),
            ("GST",            f"{inv.get('gst_amount','—')} @ {inv.get('gst_rate','—')}", None),
            ("Total Billed",   inv.get("total","—"),          None),
            ("Overcharge",     inv.get("overcharge","₹0"),    C_RED),
            ("Correct Amount", inv.get("correct_amount","—"), C_GREEN),
            ("Audit Accuracy", inv.get("accuracy","—"),       C_BLUE),
        ])

        issues = inv.get("issues", [])
        if issues:
            _para(doc, "Issues Detected", size=9, bold=True, color=C_RED, sb=5, sa=3)
            _issues_table(doc, issues)
            _para(doc, "Recommended Actions", size=9, bold=True, color=C_DARK, sb=5, sa=2)
            for i, fl in enumerate(issues):
                sev = fl.get("severity","")
                if sev == "HIGH":
                    txt = (f"{i+1}. Dispute '{fl.get('type','')}' on {fl.get('item','')} "
                           f"— raise debit note for {fl.get('overcharge','₹0')}. "
                           f"Do not release payment until vendor provides written correction.")
                else:
                    txt = (f"{i+1}. Review '{fl.get('type','')}' — {fl.get('item','')}. "
                           f"Request justification. Hold {fl.get('overcharge','₹0')} in dispute.")
                bp = doc.add_paragraph(txt, style='List Bullet')
                bp.paragraph_format.space_before=Pt(1); bp.paragraph_format.space_after=Pt(1)
                for run in bp.runs:
                    run.font.size=Pt(8.5)
                    run.font.color.rgb = C_RED if sev=="HIGH" else C_AMBER
        else:
            _para(doc, "✓ No discrepancies — invoice matches contract terms.",
                  size=9, color=C_GREEN, sb=3)
        doc.add_paragraph()

    # ── Vendor Risk ────────────────────────────────────────────────────────
    analytics = report_data.get("history_analytics", [])
    if analytics:
        _rule(doc, C_BLUE)
        _para(doc, "Vendor Risk Summary", size=13, bold=True, color=C_DARK, sb=10, sa=4)
        hdrs = list(analytics[0].keys())
        tbl  = doc.add_table(rows=1+len(analytics), cols=len(hdrs))
        tbl.style = 'Table Grid'
        for i, h in enumerate(hdrs):
            c=tbl.rows[0].cells[i]; _cell_bg(c, C_DARK)
            p=c.paragraphs[0]; p.clear()
            r=p.add_run(h); r.font.size=Pt(8); r.font.bold=True
            r.font.color.rgb=C_WHITE; p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        for ri, row_d in enumerate(analytics):
            for ci, val in enumerate(row_d.values()):
                c=tbl.rows[ri+1].cells[ci]
                _cell_bg(c, C_LGRAY if ri%2==0 else C_WHITE)
                p=c.paragraphs[0]; p.clear()
                r=p.add_run(str(val)); r.font.size=Pt(8); r.font.color.rgb=C_BLACK
        doc.add_paragraph()

    # ── Footer ─────────────────────────────────────────────────────────────
    _rule(doc, C_LGRAY)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"Generated by AuditIQ  ·  {today}  ·  Confidential")
    r.font.size=Pt(8); r.font.color.rgb=C_GRAY

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()