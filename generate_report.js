const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  AlignmentType, BorderStyle, WidthType, ShadingType,
  VerticalAlign, LevelFormat, Header, Footer, SimpleField
} = require('docx');
const fs = require('fs');

const data = JSON.parse(fs.readFileSync('/tmp/report_data.json', 'utf8'));

// ── Helpers ───────────────────────────────────────────────────────────────────
const BORDER    = { style: BorderStyle.SINGLE, size: 1, color: "DDDDDD" };
const BORDERS   = { top: BORDER, bottom: BORDER, left: BORDER, right: BORDER };
const NO_BORDER = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const NO_BORDERS= { top: NO_BORDER, bottom: NO_BORDER, left: NO_BORDER, right: NO_BORDER };

const cell = (text, opts = {}) => new TableCell({
  borders: opts.noBorder ? NO_BORDERS : BORDERS,
  width: { size: opts.width || 2340, type: WidthType.DXA },
  shading: opts.fill ? { fill: opts.fill, type: ShadingType.CLEAR } : undefined,
  verticalAlign: VerticalAlign.CENTER,
  margins: { top: 100, bottom: 100, left: 140, right: 140 },
  children: [new Paragraph({
    alignment: opts.align || AlignmentType.LEFT,
    children: [new TextRun({
      text: String(text), bold: opts.bold || false,
      size: opts.size || 20, color: opts.color || "111827", font: "Arial"
    })]
  })]
});

const hcell = (text, opts = {}) =>
  cell(text, { fill: "1E3A5F", bold: true, color: "FFFFFF", size: 19, ...opts });

const spacer = (pts = 120) =>
  new Paragraph({ spacing: { before: pts, after: 0 }, children: [new TextRun({ text: "" })] });

const sectionHeader = (text) => [
  spacer(240),
  new Paragraph({
    spacing: { before: 0, after: 100 },
    border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: "1E3A5F", space: 2 } },
    children: [new TextRun({ text, bold: true, size: 26, color: "1E3A5F", font: "Arial" })]
  }),
  spacer(100)
];

const alertBox = (text, borderColor = "F97316", fillColor = "FFF7ED", textColor = "92400E") =>
  new Paragraph({
    spacing: { before: 80, after: 80 },
    indent: { left: 180, right: 180 },
    shading: { fill: fillColor, type: ShadingType.CLEAR },
    border: { left: { style: BorderStyle.SINGLE, size: 20, color: borderColor } },
    children: [new TextRun({ text, size: 19, color: textColor, font: "Arial", bold: true })]
  });

const stripRs = (s) => {
  if (!s) return "Rs. 0";
  const n = parseFloat(String(s).replace(/[₹,Rs. ]/g,'')) || 0;
  return `Rs. ${n.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;
};

const today = new Date().toLocaleDateString('en-IN', { day: '2-digit', month: 'long', year: 'numeric' });
const summary  = data.summary  || {};
const invoices = data.invoices || [];
const patterns = data.patterns || {};
const history  = data.history_analytics || [];

const children = [];

// ══════════════════════════════════════════════════════════════════════════════
// COVER PAGE
// ══════════════════════════════════════════════════════════════════════════════
children.push(
  spacer(800),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 0, after: 160 },
    children: [new TextRun({ text: "INVOICE AUDIT", bold: true, size: 64, color: "1E3A5F", font: "Arial" })]
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 0, after: 160 },
    children: [new TextRun({ text: "SUMMARY REPORT", bold: true, size: 64, color: "1E3A5F", font: "Arial" })]
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 0, after: 80 },
    border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: "CBD5E1", space: 4 } },
    children: [new TextRun({ text: "", size: 8 })]
  }),
  spacer(160),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 0, after: 80 },
    children: [new TextRun({ text: "Finance Team Action Report", size: 28, color: "475569", font: "Arial" })]
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 0, after: 80 },
    children: [new TextRun({ text: `Generated: ${today}`, size: 22, color: "94A3B8", font: "Arial" })]
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 0, after: 0 },
    children: [new TextRun({ text: `Audit Period: ${data.audit_period || today}`, size: 22, color: "94A3B8", font: "Arial" })]
  }),
  spacer(600)
);

// ══════════════════════════════════════════════════════════════════════════════
// EXECUTIVE SUMMARY
// ══════════════════════════════════════════════════════════════════════════════
children.push(...sectionHeader("EXECUTIVE SUMMARY"));

// KPI Table — row 1
children.push(
  new Table({
    width: { size: 9360, type: WidthType.DXA },
    columnWidths: [2340, 2340, 2340, 2340],
    rows: [
      new TableRow({ children: [
        hcell("Invoices Audited", { width: 2340 }),
        hcell("Total Billed",     { width: 2340 }),
        hcell("Total Overcharge", { width: 2340 }),
        hcell("Overcharge Rate",  { width: 2340 }),
      ]}),
      new TableRow({ children: [
        cell(String(summary.total_invoices || 0),            { width: 2340, bold: true, size: 32, align: AlignmentType.CENTER, fill: "F8FAFF" }),
        cell(stripRs(summary.total_billed),                  { width: 2340, bold: true, size: 24, align: AlignmentType.CENTER, fill: "F8FAFF" }),
        cell(stripRs(summary.total_overcharge),              { width: 2340, bold: true, size: 24, align: AlignmentType.CENTER, fill: "FFF1F2", color: "BE123C" }),
        cell(summary.overcharge_rate || "0%",                { width: 2340, bold: true, size: 32, align: AlignmentType.CENTER, fill: "FFF1F2", color: "BE123C" }),
      ]}),
    ]
  }),
  spacer(120)
);

// KPI Table — row 2
children.push(
  new Table({
    width: { size: 9360, type: WidthType.DXA },
    columnWidths: [2340, 2340, 2340, 2340],
    rows: [
      new TableRow({ children: [
        hcell("Flagged Invoices",   { width: 2340 }),
        hcell("Clean Invoices",     { width: 2340 }),
        hcell("Total Issues",       { width: 2340 }),
        hcell("Avg Audit Accuracy", { width: 2340 }),
      ]}),
      new TableRow({ children: [
        cell(String(summary.flagged_invoices || 0), { width: 2340, bold: true, size: 32, align: AlignmentType.CENTER, fill: "FFF1F2", color: "BE123C" }),
        cell(String(summary.clean_invoices   || 0), { width: 2340, bold: true, size: 32, align: AlignmentType.CENTER, fill: "F0FDF4", color: "15803D" }),
        cell(String(summary.total_issues     || 0), { width: 2340, bold: true, size: 32, align: AlignmentType.CENTER, fill: "FFF1F2", color: "BE123C" }),
        cell(summary.avg_accuracy || "—",           { width: 2340, bold: true, size: 32, align: AlignmentType.CENTER, fill: "F8FAFF" }),
      ]}),
    ]
  }),
  spacer(160)
);

// Payment hold alert
const overchargeNum = parseFloat(String(summary.total_overcharge||'0').replace(/[₹,Rs. ]/g,'')) || 0;
if (overchargeNum > 0) {
  children.push(
    alertBox(
      `  PAYMENT HOLD REQUIRED — Total overcharge of ${stripRs(summary.total_overcharge)} detected across ${summary.flagged_invoices} invoice(s). Do not release payment until all disputes are resolved with vendors.`,
      "DC2626", "FFF1F2", "991B1B"
    ),
    spacer(120)
  );
}

// ══════════════════════════════════════════════════════════════════════════════
// IMMEDIATE ACTIONS
// ══════════════════════════════════════════════════════════════════════════════
children.push(...sectionHeader("IMMEDIATE ACTIONS REQUIRED"));

let hasActions = false;
for (const inv of invoices) {
  const highFlags = (inv.issues||[]).filter(i => i.severity === "HIGH" && i.type !== "Unknown Vendor");
  const medFlags  = (inv.issues||[]).filter(i => i.severity === "MEDIUM" && i.type !== "Unknown Vendor");

  if (highFlags.length > 0) {
    hasActions = true;
    children.push(
      new Paragraph({
        spacing: { before: 120, after: 60 },
        children: [
          new TextRun({ text: `DISPUTE — ${inv.vendor}`, bold: true, size: 22, color: "991B1B", font: "Arial" }),
          new TextRun({ text: `  |  Invoice #${inv.invoice_no}  |  ${inv.date}`, size: 20, color: "666666", font: "Arial" })
        ]
      })
    );
    children.push(
      new Table({
        width: { size: 9360, type: WidthType.DXA },
        columnWidths: [480, 2000, 1800, 1800, 900, 1380],
        rows: [
          new TableRow({ children: [
            hcell("Sev.", { width: 480 }),
            hcell("Issue Type", { width: 2000 }),
            hcell("Item", { width: 1800 }),
            hcell("Expected", { width: 1800 }),
            hcell("Charged", { width: 900 }),
            hcell("Overcharge", { width: 1380 }),
          ]}),
          ...highFlags.map(f => new TableRow({ children: [
            cell("HIGH", { width: 480, bold: true, color: "BE123C", fill: "FFF1F2" }),
            cell(f.type||"—", { width: 2000, fill: "FAFAFA" }),
            cell(f.item||"—", { width: 1800, fill: "FAFAFA" }),
            cell(f.expected||"—", { width: 1800, fill: "FAFAFA", size: 18 }),
            cell(f.charged||"—", { width: 900, fill: "FAFAFA" }),
            cell(stripRs(f.overcharge), { width: 1380, bold: true, color: "BE123C", fill: "FFF1F2" }),
          ]}))
        ]
      }),
      spacer(80)
    );
    highFlags.forEach((f, i) => {
      children.push(new Paragraph({
        spacing: { before: 40, after: 40 },
        indent: { left: 360 },
        children: [new TextRun({
          text: `${i+1}. Raise debit note for ${stripRs(f.overcharge)} on "${f.item}". Expected: ${f.expected}. Charged: ${f.charged}. Do NOT release payment until vendor confirms correction in writing.`,
          size: 18, color: "991B1B", font: "Arial"
        })]
      }));
    });
    children.push(spacer(80));
  }

  if (medFlags.length > 0) {
    hasActions = true;
    medFlags.forEach(f => {
      children.push(
        alertBox(
          `  REVIEW — ${f.type} · ${inv.vendor} (Invoice #${inv.invoice_no}) · ${f.item}: charged ${f.charged}. Request written justification from vendor. Hold ${stripRs(f.overcharge)} in dispute.`,
          "F59E0B", "FFFBEB", "92400E"
        ),
        spacer(60)
      );
    });
  }
}

if (!hasActions) {
  children.push(new Paragraph({
    spacing: { before: 60, after: 60 },
    children: [new TextRun({ text: "No immediate actions required. All invoices are within contract terms.", size: 20, color: "15803D", font: "Arial" })]
  }));
}

// Safe to process
const safeInvoices = invoices.filter(inv => parseFloat(String(inv.overcharge||'0').replace(/[₹,Rs. ]/g,''))||0 === 0 && (inv.issues||[]).filter(i=>i.type!=="Unknown Vendor").length === 0);
if (safeInvoices.length > 0) {
  children.push(spacer(120));
  children.push(new Paragraph({
    spacing: { before: 0, after: 80 },
    children: [new TextRun({ text: "Safe to Process:", bold: true, size: 22, color: "15803D", font: "Arial" })]
  }));
  safeInvoices.forEach(inv => {
    children.push(
      alertBox(
        `  ✓ ${inv.file} — ${inv.vendor} · Invoice #${inv.invoice_no} · ${stripRs(inv.total)} — No issues detected. Payment can be processed immediately.`,
        "22C55E", "F0FDF4", "15803D"
      ),
      spacer(60)
    );
  });
}

// ══════════════════════════════════════════════════════════════════════════════
// INVOICE BREAKDOWN
// ══════════════════════════════════════════════════════════════════════════════
children.push(...sectionHeader("INVOICE-BY-INVOICE BREAKDOWN"));

for (const inv of invoices) {
  const overchargeAmt = parseFloat(String(inv.overcharge||'0').replace(/[₹,Rs. ]/g,''))||0;
  children.push(
    new Paragraph({
      spacing: { before: 140, after: 40 },
      children: [
        new TextRun({ text: inv.file, bold: true, size: 24, color: "1E3A5F", font: "Arial" }),
        new TextRun({ text: `  ${overchargeAmt > 0 ? "⚠ ISSUES FOUND" : "✓ CLEAN"}`, bold: true, size: 20, color: overchargeAmt > 0 ? "BE123C" : "15803D", font: "Arial" })
      ]
    }),
    new Paragraph({
      spacing: { before: 0, after: 100 },
      children: [new TextRun({ text: `${inv.vendor||"—"}  |  Invoice #${inv.invoice_no||"—"}  |  Date: ${inv.date||"—"}  |  Accuracy: ${inv.accuracy||"—"}`, size: 18, color: "6B7280", font: "Arial" })]
    }),
    new Table({
      width: { size: 9360, type: WidthType.DXA },
      columnWidths: [1872, 1872, 1872, 1872, 1872],
      rows: [
        new TableRow({ children: [
          hcell("Subtotal",       { width: 1872 }),
          hcell("GST",            { width: 1872 }),
          hcell("Total Billed",   { width: 1872 }),
          hcell("Overcharge",     { width: 1872 }),
          hcell("Correct Amount", { width: 1872 }),
        ]}),
        new TableRow({ children: [
          cell(stripRs(inv.subtotal),       { width: 1872, align: AlignmentType.CENTER, fill: "FAFAFA" }),
          cell(stripRs(inv.gst_amount),     { width: 1872, align: AlignmentType.CENTER, fill: "FAFAFA" }),
          cell(stripRs(inv.total),          { width: 1872, align: AlignmentType.CENTER, fill: "FAFAFA", bold: true }),
          cell(stripRs(inv.overcharge),     { width: 1872, align: AlignmentType.CENTER, fill: overchargeAmt > 0 ? "FFF1F2" : "F0FDF4", color: overchargeAmt > 0 ? "BE123C" : "15803D", bold: true }),
          cell(stripRs(inv.correct_amount), { width: 1872, align: AlignmentType.CENTER, fill: "F0FDF4", color: "15803D", bold: true }),
        ]}),
      ]
    }),
    spacer(80)
  );

  if ((inv.issues||[]).length > 0) {
    children.push(
      new Paragraph({ spacing: { before: 60, after: 40 }, children: [new TextRun({ text: "Issues:", bold: true, size: 20, color: "1E3A5F", font: "Arial" })] }),
      new Table({
        width: { size: 9360, type: WidthType.DXA },
        columnWidths: [480, 1800, 1800, 1800, 800, 800, 880],
        rows: [
          new TableRow({ children: [
            hcell("Sev.",       { width: 480 }),
            hcell("Type",       { width: 1800 }),
            hcell("Item",       { width: 1800 }),
            hcell("Expected",   { width: 1800 }),
            hcell("Charged",    { width: 800 }),
            hcell("Conf.",      { width: 800 }),
            hcell("Overcharge", { width: 880 }),
          ]}),
          ...(inv.issues||[]).map(f => new TableRow({ children: [
            cell(f.severity||"—", { width: 480, bold: true, color: f.severity==="HIGH"?"BE123C":"92400E", fill: f.severity==="HIGH"?"FFF1F2":"FFFBEB" }),
            cell(f.type||"—",     { width: 1800, fill: "FAFAFA", size: 18 }),
            cell(f.item||"—",     { width: 1800, fill: "FAFAFA", size: 18 }),
            cell(f.expected||"—", { width: 1800, fill: "FAFAFA", size: 17 }),
            cell(f.charged||"—",  { width: 800,  fill: "FAFAFA", size: 18 }),
            cell(f.confidence ? `${f.confidence}%` : "—", { width: 800, fill: "FAFAFA", size: 18, align: AlignmentType.CENTER }),
            cell(stripRs(f.overcharge), { width: 880, bold: true, color: "BE123C", fill: "FFF1F2" }),
          ]}))
        ]
      }),
      spacer(100)
    );
  } else {
    children.push(
      new Paragraph({
        spacing: { before: 60, after: 80 },
        children: [new TextRun({ text: "No discrepancies found. Invoice matches contract terms. Safe to process payment.", size: 20, color: "15803D", font: "Arial" })]
      })
    );
  }
  children.push(new Paragraph({ border: { bottom: { style: BorderStyle.SINGLE, size: 2, color: "E5E7EB" } }, spacing: { before: 100, after: 0 }, children: [new TextRun({ text: "" })] }));
}

// ══════════════════════════════════════════════════════════════════════════════
// VENDOR RISK TABLE
// ══════════════════════════════════════════════════════════════════════════════
if (history.length > 0) {
  children.push(...sectionHeader("VENDOR RISK ANALYSIS"));
  children.push(
    new Table({
      width: { size: 9360, type: WidthType.DXA },
      columnWidths: [2000, 900, 1400, 1600, 900, 1400, 760],
      rows: [
        new TableRow({ children: [
          hcell("Vendor",           { width: 2000 }),
          hcell("Invoices",         { width: 900 }),
          hcell("Total Billed",     { width: 1400 }),
          hcell("Total Overcharge", { width: 1600 }),
          hcell("Rate",             { width: 900 }),
          hcell("Top Issue",        { width: 1400 }),
          hcell("Risk",             { width: 760 }),
        ]}),
        ...history.map(h => {
          const risk = h['Risk Level'] || 'Low';
          const rc = risk==='High'?"BE123C":risk==='Medium'?"92400E":"15803D";
          const rf = risk==='High'?"FFF1F2":risk==='Medium'?"FFFBEB":"F0FDF4";
          return new TableRow({ children: [
            cell(h['Vendor']||"—",                               { width: 2000, bold: true }),
            cell(String(h['Invoices Audited']||0),               { width: 900,  align: AlignmentType.CENTER }),
            cell(stripRs(h['Total Billed']),                     { width: 1400 }),
            cell(stripRs(h['Total Overcharge']),                 { width: 1600, color: "BE123C" }),
            cell(h['Overcharge %']||"0%",                        { width: 900,  align: AlignmentType.CENTER }),
            cell(h['Most Common Issue']||"None",                 { width: 1400, size: 17 }),
            cell(risk, { width: 760, bold: true, color: rc, fill: rf, align: AlignmentType.CENTER }),
          ]});
        })
      ]
    }),
    spacer(160)
  );
}

// ══════════════════════════════════════════════════════════════════════════════
// PATTERN ALERTS
// ══════════════════════════════════════════════════════════════════════════════
if ((patterns.duplicates||[]).length > 0) {
  children.push(...sectionHeader("DUPLICATE INVOICE ALERTS"));
  (patterns.duplicates||[]).forEach(d => {
    children.push(
      alertBox(`  [${d.type}] ${d.vendor} — Invoice ${d.invoice_no} (${d.amount}) first seen ${d.first_seen}, resubmitted ${d.duplicate_on}. DO NOT PAY TWICE.`, "DC2626", "FFF1F2", "991B1B"),
      spacer(80)
    );
  });
}

if ((patterns.price_deviations||[]).length > 0) {
  children.push(...sectionHeader("HISTORICAL PRICE DEVIATION ALERTS"));
  children.push(
    new Table({
      width: { size: 9360, type: WidthType.DXA },
      columnWidths: [1900, 2200, 1200, 1200, 1160, 1000, 700],
      rows: [
        new TableRow({ children: [
          hcell("Vendor",      { width: 1900 }),
          hcell("Item",        { width: 2200 }),
          hcell("Hist. Avg",   { width: 1200 }),
          hcell("Latest",      { width: 1200 }),
          hcell("Change",      { width: 1160 }),
          hcell("Invoices",    { width: 1000 }),
          hcell("Risk",        { width: 700 }),
        ]}),
        ...(patterns.price_deviations||[]).map(p => new TableRow({ children: [
          cell(p.vendor,          { width: 1900, bold: true }),
          cell(p.item,            { width: 2200, size: 17 }),
          cell(stripRs(p.historical_avg), { width: 1200 }),
          cell(stripRs(p.latest_price),   { width: 1200 }),
          cell(p.change_pct,      { width: 1160, bold: true, color: (p.change_pct||'').includes('+')?"BE123C":"15803D" }),
          cell(String(p.invoices_compared||"—"), { width: 1000, align: AlignmentType.CENTER }),
          cell(p.severity||"—",   { width: 700, color: p.severity==="HIGH"?"BE123C":"92400E", bold: true, align: AlignmentType.CENTER }),
        ]}))
      ]
    }),
    spacer(160)
  );
}

// ══════════════════════════════════════════════════════════════════════════════
// FOOTER NOTE
// ══════════════════════════════════════════════════════════════════════════════
children.push(
  spacer(400),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    border: { top: { style: BorderStyle.SINGLE, size: 4, color: "CBD5E1" } },
    spacing: { before: 160, after: 60 },
    children: [new TextRun({ text: "Confidential — For Finance Team Use Only", size: 18, color: "94A3B8", font: "Arial", italics: true })]
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: `Generated by Invoice Auditor  ·  ${today}`, size: 16, color: "CBD5E1", font: "Arial" })]
  })
);

// ══════════════════════════════════════════════════════════════════════════════
// BUILD DOC
// ══════════════════════════════════════════════════════════════════════════════
const doc = new Document({
  styles: { default: { document: { run: { font: "Arial", size: 20 } } } },
  numbering: { config: [] },
  sections: [{
    properties: {
      page: {
        size: { width: 12240, height: 15840 },
        margin: { top: 1080, right: 1080, bottom: 1080, left: 1080 }
      }
    },
    headers: {
      default: new Header({
        children: [new Paragraph({
          alignment: AlignmentType.RIGHT,
          border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: "1E3A5F" } },
          spacing: { before: 0, after: 100 },
          children: [new TextRun({ text: "INVOICE AUDIT REPORT  —  CONFIDENTIAL", size: 16, color: "1E3A5F", font: "Arial" })]
        })]
      })
    },
    footers: {
      default: new Footer({
        children: [new Paragraph({
          alignment: AlignmentType.CENTER,
          border: { top: { style: BorderStyle.SINGLE, size: 4, color: "E2E8F0" } },
          spacing: { before: 80, after: 0 },
          children: [
            new TextRun({ text: `Invoice Auditor  |  ${today}  |  Page `, size: 16, color: "94A3B8", font: "Arial" }),
            new SimpleField('PAGE', { size: 16, color: "94A3B8", font: "Arial" })
          ]
        })]
      })
    },
    children
  }]
});

Packer.toBuffer(doc).then(buf => {
  fs.writeFileSync('/tmp/audit_report.docx', buf);
  console.log('OK');
}).catch(err => { console.error(err); process.exit(1); });