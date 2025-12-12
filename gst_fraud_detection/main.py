#!/usr/bin/env python3
"""
GST Fraud Detection & Reconciliation System
============================================

Main entry point for running fraud detection on GST returns.

USAGE:
    python main.py <folder_path>
    
Where folder_path contains:
    - returns_*.json     (Marg export)
    - GSTR1_*.pdf        (Filed GSTR-1)
    - GSTR3B_*.pdf       (Filed GSTR-3B)

OUTPUT:
    gst_fraud_report.xlsx - Comprehensive audit report

FRAUD DETECTION LOGIC:
1. Parse all three data sources
2. Run 3-way reconciliation (JSON ↔ GSTR-1 ↔ GSTR-3B)
3. Detect fraud patterns:
   - GST collected but not paid
   - Sales/invoice suppression
   - Tax amount manipulation
   - Late fee/interest presence
4. Generate audit report

Author: GST Audit Team
Version: 1.0
"""

import sys
import os
import glob
from pathlib import Path
from datetime import datetime

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from parsers import parse_marg_json, parse_gstr1_pdf, parse_gstr3b_pdf
from fraud_detection import detect_fraud
from report import generate_report


def find_files(folder_path: str) -> dict:
    """
    Find required files in the specified folder.
    
    Args:
        folder_path: Path to folder containing GST files
        
    Returns:
        dict: Paths to json, gstr1, and gstr3b files
        
    Raises:
        FileNotFoundError: If required files are not found
    """
    folder = Path(folder_path)
    
    if not folder.exists():
        raise FileNotFoundError(f"Folder not found: {folder_path}")
    
    # Find JSON file (Marg export)
    json_files = list(folder.glob("returns_*.json")) + list(folder.glob("*.json"))
    if not json_files:
        raise FileNotFoundError(f"No JSON file found in {folder_path}")
    json_file = json_files[0]
    
    # Find GSTR-1 PDF
    gstr1_files = list(folder.glob("GSTR1_*.pdf")) + list(folder.glob("*GSTR1*.pdf"))
    if not gstr1_files:
        raise FileNotFoundError(f"No GSTR-1 PDF found in {folder_path}")
    gstr1_file = gstr1_files[0]
    
    # Find GSTR-3B PDF
    gstr3b_files = list(folder.glob("GSTR3B_*.pdf")) + list(folder.glob("*GSTR3B*.pdf"))
    if not gstr3b_files:
        raise FileNotFoundError(f"No GSTR-3B PDF found in {folder_path}")
    gstr3b_file = gstr3b_files[0]
    
    return {
        'json': str(json_file),
        'gstr1': str(gstr1_file),
        'gstr3b': str(gstr3b_file)
    }


def print_header():
    """Print application header"""
    print("=" * 70)
    print("      GST FRAUD DETECTION & RECONCILIATION SYSTEM")
    print("      Audit & Compliance Tool v1.0")
    print("=" * 70)
    print()


def print_section(title: str):
    """Print section header"""
    print(f"\n{'─' * 60}")
    print(f"  {title}")
    print(f"{'─' * 60}")


def main(folder_path: str = None, output_path: str = None):
    """
    Main function to run fraud detection.
    
    Args:
        folder_path: Path to folder with GST files
        output_path: Path for output Excel report (optional)
    """
    print_header()
    
    # Use current directory if no folder specified
    if folder_path is None:
        folder_path = os.getcwd()
    
    # Generate output path
    if output_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(folder_path, f"gst_fraud_report_{timestamp}.xlsx")
    
    try:
        # Step 1: Find files
        print_section("STEP 1: Locating Files")
        files = find_files(folder_path)
        print(f"  ✓ JSON:    {Path(files['json']).name}")
        print(f"  ✓ GSTR-1:  {Path(files['gstr1']).name}")
        print(f"  ✓ GSTR-3B: {Path(files['gstr3b']).name}")
        
        # Step 2: Parse files
        print_section("STEP 2: Parsing Documents")
        
        print("  Parsing Marg JSON export...")
        json_data = parse_marg_json(files['json'])
        print(f"    → GSTIN: {json_data.gstin}")
        print(f"    → Period: {json_data.period}")
        print(f"    → B2B Invoices: {json_data.b2b_invoice_count}")
        print(f"    → Total Taxable: ₹{json_data.total_taxable_value:,.2f}")
        print(f"    → Total IGST: ₹{json_data.total_igst:,.2f}")
        
        print("\n  Parsing GSTR-1 PDF...")
        gstr1_data = parse_gstr1_pdf(files['gstr1'])
        print(f"    → B2B Invoices: {gstr1_data.b2b_invoice_count}")
        print(f"    → Total Taxable: ₹{gstr1_data.total_taxable_value:,.2f}")
        print(f"    → Total IGST: ₹{gstr1_data.total_igst:,.2f}")
        
        print("\n  Parsing GSTR-3B PDF...")
        gstr3b_data = parse_gstr3b_pdf(files['gstr3b'])
        print(f"    → Outward Taxable: ₹{gstr3b_data.outward_taxable_value:,.2f}")
        print(f"    → Outward IGST: ₹{gstr3b_data.outward_igst:,.2f}")
        print(f"    → IGST Payable: ₹{gstr3b_data.payable_igst:,.2f}")
        print(f"    → Cash Paid: ₹{gstr3b_data.paid_cash_igst:,.2f}")
        
        # Step 3: Run fraud detection
        print_section("STEP 3: Running Fraud Detection")
        print("  Performing 3-way reconciliation...")
        print("  Checking fraud patterns...")
        
        fraud_result = detect_fraud(json_data, gstr1_data, gstr3b_data)
        
        # Step 4: Display results
        print_section("STEP 4: Results")
        
        # Overall status
        risk = fraud_result.overall_risk.value
        if risk == "OK":
            print(f"\n  🟢 OVERALL STATUS: {risk}")
            print("     No fraud detected. All reconciliations match.")
        elif risk == "WARNING":
            print(f"\n  🟡 OVERALL STATUS: {risk}")
            print("     Minor discrepancies found. Review required.")
        else:
            print(f"\n  🔴 OVERALL STATUS: {risk}")
            print("     FRAUD DETECTED! Immediate investigation required.")
        
        # Flags summary
        error_count = sum(1 for f in fraud_result.flags if f.risk_level.value == "ERROR")
        warning_count = sum(1 for f in fraud_result.flags if f.risk_level.value == "WARNING")
        
        print(f"\n  Issues Found: {len(fraud_result.flags)}")
        print(f"    → Critical Errors: {error_count}")
        print(f"    → Warnings: {warning_count}")
        
        # Show flags
        if fraud_result.flags:
            print("\n  Detected Issues:")
            for i, flag in enumerate(fraud_result.flags, 1):
                emoji = "🚨" if flag.risk_level.value == "ERROR" else "⚠️"
                print(f"    {i}. {emoji} [{flag.risk_level.value}] {flag.fraud_type.value}")
                print(f"       {flag.description}")
        
        # Step 5: Generate report
        print_section("STEP 5: Generating Report")
        generate_report(json_data, gstr1_data, gstr3b_data, fraud_result, output_path)
        print(f"\n  ✓ Report saved: {output_path}")
        
        # Final summary
        print_section("AUDIT COMPLETE")
        print(f"\n  {fraud_result.summary}")
        print()
        
        return fraud_result
        
    except FileNotFoundError as e:
        print(f"\n  ❌ Error: {e}")
        print("  Please ensure all required files are present:")
        print("    - returns_*.json (Marg export)")
        print("    - GSTR1_*.pdf (Filed GSTR-1)")
        print("    - GSTR3B_*.pdf (Filed GSTR-3B)")
        sys.exit(1)
        
    except Exception as e:
        print(f"\n  ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    # Get folder path from command line or use current directory
    if len(sys.argv) > 1:
        folder = sys.argv[1]
    else:
        folder = os.getcwd()
    
    # Optional: specify output path
    output = sys.argv[2] if len(sys.argv) > 2 else None
    
    main(folder, output)
