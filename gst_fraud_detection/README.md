# GST Fraud Detection & Reconciliation System

## Overview

A Python-based audit tool designed to detect GST fraud through 3-way reconciliation of:
1. **Marg JSON Export** - Source of truth (what was actually collected from clients)
2. **GSTR-1 PDF** - Sales reported to government
3. **GSTR-3B PDF** - Tax payment return

## Business Problem

This system addresses a real fraud scenario where employees:
1. Collected GST from clients
2. Deposited money into their own accounts
3. Manipulated GST filings by:
   - Uploading sales in GSTR-1
   - Editing tax amounts to zero/lower
   - Paying partial/zero tax in GSTR-3B

## Installation

```bash
# Clone/download the project
cd gst_fraud_detection

# Install dependencies
pip install -r requirements.txt
```

### Dependencies
- `pdfplumber` - PDF parsing
- `pandas` - Data analysis
- `openpyxl` - Excel report generation
- `python-dateutil` - Date handling

## Usage

### Basic Usage

```bash
python main.py /path/to/gst_folder
```

### File Structure Required

```
GSTFolder/
├── returns_*.json     ← Marg accounting export
├── GSTR1_*.pdf        ← Filed GSTR-1 return
└── GSTR3B_*.pdf       ← Filed GSTR-3B return
```

### Output

The system generates `gst_fraud_report_YYYYMMDD_HHMMSS.xlsx` with:
- **Summary Sheet** - Overall risk status and key metrics
- **Reconciliation Sheet** - 3-way comparison table
- **Fraud Flags Sheet** - Detailed list of detected issues
- **JSON Data Sheet** - Raw values from Marg export
- **GSTR-1 Data Sheet** - Raw values from GSTR-1
- **GSTR-3B Data Sheet** - Raw values from GSTR-3B

## Fraud Detection Rules

### Critical Checks (ERROR level)

| Check | Description | Fraud Indicator |
|-------|-------------|-----------------|
| GST Not Paid | JSON tax > Paid tax | Embezzlement |
| Tax Zeroed | JSON IGST > GSTR-1 IGST | Tax manipulation |
| Sales Suppression | JSON taxable > GSTR-1 taxable | Underreporting |
| Invoice Suppression | JSON invoices > GSTR-1 invoices | Hidden sales |
| Partial Payment | Payable > Cash + ITC | Non-payment |

### Warning Checks (WARNING level)

| Check | Description | Concern |
|-------|-------------|---------|
| Late Fee | Late fee > 0 | Late filing |
| Interest | Interest > 0 | Previous default |
| HSN Mismatch | HSN total ≠ Invoice total | Misclassification |
| Minor Variances | Small differences | Rounding errors |

## Project Structure

```
gst_fraud_detection/
├── main.py                    # Entry point
├── requirements.txt           # Dependencies
├── README.md                  # This file
│
├── parsers/
│   ├── __init__.py
│   ├── json_parser.py        # Marg JSON parser
│   ├── gstr1_parser.py       # GSTR-1 PDF parser
│   └── gstr3b_parser.py      # GSTR-3B PDF parser
│
├── fraud_detection/
│   ├── __init__.py
│   └── detector.py           # Fraud detection engine
│
└── report/
    ├── __init__.py
    └── report_generator.py   # Excel report generator
```

## Technical Details

### JSON Parser (json_parser.py)

Extracts from Marg export:
- B2B invoices with tax details
- B2CS summary
- HSN-wise totals
- Document issuance summary

### GSTR-1 Parser (gstr1_parser.py)

Extracts from GSTR-1 PDF:
- Table 4A: B2B supplies
- Table 7: B2CS supplies
- Table 12: HSN summary
- Table 13: Document count
- Total liability

### GSTR-3B Parser (gstr3b_parser.py)

Extracts from GSTR-3B PDF:
- Table 3.1(a): Outward supplies
- Table 4: ITC claimed
- Table 6.1: Tax payment breakdown
- Interest and late fee

### Fraud Detector (detector.py)

Performs:
- JSON ↔ GSTR-1 reconciliation
- GSTR-1 ↔ GSTR-3B reconciliation
- Tax payment analysis
- Compliance checks
- Risk classification

### Report Generator (report_generator.py)

Generates:
- Color-coded Excel report
- Risk-based formatting
- Human-readable summaries
- Audit trail data

## Tolerance Levels

- **Absolute tolerance**: ₹1 (for rounding differences)
- **Percentage tolerance**: 1% (for large value comparisons)

## Risk Levels

| Level | Meaning | Action |
|-------|---------|--------|
| OK | All values match | No action needed |
| WARNING | Minor discrepancies | Review required |
| ERROR | Major discrepancies | Immediate investigation |

## Sample Output

```
══════════════════════════════════════════════════════════════════════
      GST FRAUD DETECTION & RECONCILIATION SYSTEM
══════════════════════════════════════════════════════════════════════

────────────────────────────────────────────────────────────────
  STEP 4: Results
────────────────────────────────────────────────────────────────

  🟢 OVERALL STATUS: OK
     No fraud detected. All reconciliations match.

  Issues Found: 0
    → Critical Errors: 0
    → Warnings: 0
```

## Limitations

- Assumes text-based PDFs (not scanned images)
- Designed for standard GST portal PDF formats
- Single period analysis (no multi-period trends)

## For Auditors & Legal Teams

This tool is designed for:
- Internal audit teams
- External auditors
- Forensic accountants
- Legal compliance teams

All outputs are:
- Traceable to source documents
- Formatted for legal proceedings
- Include raw data for verification

## Support

For issues or enhancements, contact the development team.

## Disclaimer

This tool is for audit and compliance purposes only. It does not constitute legal advice. All findings should be verified by qualified professionals before taking action.
