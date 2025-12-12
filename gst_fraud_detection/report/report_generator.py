"""
GST Fraud Detection System
Excel Report Generator - Creates comprehensive audit report

Generates a multi-sheet Excel report containing:
1. Summary: Overall risk status and key metrics
2. Reconciliation: Side-by-side comparison of all values
3. Fraud Flags: Detailed list of detected issues
4. Raw Data: Source values from each document

Report is designed for auditors and legal professionals.
"""

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.utils import get_column_letter
from datetime import datetime
from pathlib import Path
from typing import Dict, Any


class ExcelReportGenerator:
    """
    Generates Excel report for GST fraud detection results.
    
    Output Structure:
    - Sheet 1 (Summary): Risk status, key numbers, filing info
    - Sheet 2 (Reconciliation): 3-way comparison table
    - Sheet 3 (Fraud Flags): List of all detected issues
    - Sheet 4 (JSON Data): Raw values from Marg export
    - Sheet 5 (GSTR-1 Data): Raw values from GSTR-1
    - Sheet 6 (GSTR-3B Data): Raw values from GSTR-3B
    """
    
    # Color scheme for risk levels
    COLORS = {
        'OK': '92D050',      # Green
        'WARNING': 'FFFF00',  # Yellow
        'ERROR': 'FF0000',    # Red
        'HEADER': '4472C4',   # Blue
        'SUBHEADER': 'D9E2F3', # Light blue
        'WHITE': 'FFFFFF'
    }
    
    def __init__(self, json_data, gstr1_data, gstr3b_data, fraud_result):
        """
        Initialize report generator with all data sources.
        
        Args:
            json_data: Parsed Marg JSON data
            gstr1_data: Parsed GSTR-1 data
            gstr3b_data: Parsed GSTR-3B data
            fraud_result: FraudDetectionResult from detector
        """
        self.json_data = json_data
        self.gstr1_data = gstr1_data
        self.gstr3b_data = gstr3b_data
        self.fraud_result = fraud_result
        self.wb = Workbook()
        
    def generate(self, output_path: str):
        """
        Generate the complete Excel report.
        
        Args:
            output_path: Path for the output Excel file
        """
        # Remove default sheet
        self.wb.remove(self.wb.active)
        
        # Create all sheets
        self._create_summary_sheet()
        self._create_reconciliation_sheet()
        self._create_fraud_flags_sheet()
        self._create_json_data_sheet()
        self._create_gstr1_data_sheet()
        self._create_gstr3b_data_sheet()
        
        # Save workbook
        self.wb.save(output_path)
        print(f"Report saved to: {output_path}")
    
    def _create_summary_sheet(self):
        """Create summary sheet with overall status"""
        ws = self.wb.create_sheet("Summary", 0)
        
        # Title
        ws['A1'] = "GST FRAUD DETECTION REPORT"
        ws['A1'].font = Font(bold=True, size=18, color="FFFFFF")
        ws['A1'].fill = PatternFill("solid", fgColor=self.COLORS['HEADER'])
        ws.merge_cells('A1:F1')
        
        # Report metadata
        ws['A3'] = "Report Generated:"
        ws['B3'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ws['A4'] = "GSTIN:"
        ws['B4'] = self.json_data.gstin
        ws['A5'] = "Period:"
        ws['B5'] = self.json_data.period
        ws['A6'] = "Legal Name:"
        ws['B6'] = self.gstr1_data.legal_name if self.gstr1_data.legal_name else "N/A"
        
        # Overall Risk Status
        ws['A8'] = "OVERALL RISK STATUS"
        ws['A8'].font = Font(bold=True, size=14)
        ws.merge_cells('A8:B8')
        
        risk_level = self.fraud_result.overall_risk.value
        ws['A9'] = risk_level
        ws['A9'].font = Font(bold=True, size=24)
        
        # Color based on risk
        if risk_level == "OK":
            ws['A9'].fill = PatternFill("solid", fgColor=self.COLORS['OK'])
        elif risk_level == "WARNING":
            ws['A9'].fill = PatternFill("solid", fgColor=self.COLORS['WARNING'])
        else:
            ws['A9'].fill = PatternFill("solid", fgColor=self.COLORS['ERROR'])
            ws['A9'].font = Font(bold=True, size=24, color="FFFFFF")
        
        ws.merge_cells('A9:B9')
        
        # Summary text
        ws['A11'] = "Summary:"
        ws['A11'].font = Font(bold=True)
        ws['A12'] = self.fraud_result.summary
        ws.merge_cells('A12:F12')
        
        # Key Metrics
        ws['A14'] = "KEY METRICS"
        ws['A14'].font = Font(bold=True, size=14)
        ws['A14'].fill = PatternFill("solid", fgColor=self.COLORS['SUBHEADER'])
        ws.merge_cells('A14:F14')
        
        # Metrics table
        row = 16
        metrics = [
            ("Total Issues Detected", len(self.fraud_result.flags)),
            ("Critical Errors", sum(1 for f in self.fraud_result.flags if f.risk_level.value == "ERROR")),
            ("Warnings", sum(1 for f in self.fraud_result.flags if f.risk_level.value == "WARNING")),
            ("", ""),
            ("GST Collected (JSON)", f"₹{self.json_data.total_igst:,.2f}"),
            ("GST Reported (GSTR-1)", f"₹{self.gstr1_data.total_igst:,.2f}"),
            ("GST in 3B", f"₹{self.gstr3b_data.outward_igst:,.2f}"),
            ("GST Paid Cash", f"₹{self.gstr3b_data.paid_cash_igst:,.2f}"),
            ("", ""),
            ("Invoice Count (JSON)", self.json_data.b2b_invoice_count),
            ("Invoice Count (GSTR-1)", self.gstr1_data.b2b_invoice_count),
            ("Documents Issued", self.gstr1_data.doc_net_issued),
            ("", ""),
            ("Late Fee Paid", f"₹{self.gstr3b_data.late_fee_cgst + self.gstr3b_data.late_fee_sgst:,.2f}"),
            ("Interest Paid", f"₹{self.gstr3b_data.interest_igst + self.gstr3b_data.interest_cgst + self.gstr3b_data.interest_sgst:,.2f}"),
        ]
        
        for metric, value in metrics:
            ws[f'A{row}'] = metric
            ws[f'B{row}'] = value
            if metric:
                ws[f'A{row}'].font = Font(bold=True)
            row += 1
        
        # Column widths
        ws.column_dimensions['A'].width = 30
        ws.column_dimensions['B'].width = 25
    
    def _create_reconciliation_sheet(self):
        """Create 3-way reconciliation sheet"""
        ws = self.wb.create_sheet("Reconciliation")
        
        # Title
        ws['A1'] = "3-WAY RECONCILIATION"
        ws['A1'].font = Font(bold=True, size=16, color="FFFFFF")
        ws['A1'].fill = PatternFill("solid", fgColor=self.COLORS['HEADER'])
        ws.merge_cells('A1:G1')
        
        # Header row
        headers = ["Metric", "JSON (Source)", "GSTR-1 (Reported)", "GSTR-3B (Paid)", 
                   "JSON vs GSTR1 Diff", "GSTR1 vs 3B Diff", "Status"]
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col, value=header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor=self.COLORS['HEADER'])
            cell.alignment = Alignment(horizontal='center')
        
        # Data rows
        recon_data = [
            ("B2B Taxable Value", 
             self.json_data.b2b_taxable_value,
             self.gstr1_data.b2b_taxable_value,
             "-",
             self.fraud_result.reconciliation.json_gstr1_b2b_taxable_diff,
             "-"),
            ("B2B IGST",
             self.json_data.b2b_igst,
             self.gstr1_data.b2b_igst,
             "-",
             self.fraud_result.reconciliation.json_gstr1_b2b_igst_diff,
             "-"),
            ("B2CS Taxable Value",
             self.json_data.b2cs_taxable_value,
             self.gstr1_data.b2cs_taxable_value,
             "-",
             self.fraud_result.reconciliation.json_gstr1_b2cs_taxable_diff,
             "-"),
            ("B2CS IGST",
             self.json_data.b2cs_igst,
             self.gstr1_data.b2cs_igst,
             "-",
             self.fraud_result.reconciliation.json_gstr1_b2cs_igst_diff,
             "-"),
            ("Total Taxable Value",
             self.json_data.total_taxable_value,
             self.gstr1_data.total_taxable_value,
             self.gstr3b_data.outward_taxable_value,
             self.fraud_result.reconciliation.json_gstr1_taxable_diff,
             self.fraud_result.reconciliation.gstr1_gstr3b_taxable_diff),
            ("Total IGST",
             self.json_data.total_igst,
             self.gstr1_data.total_igst,
             self.gstr3b_data.outward_igst,
             self.fraud_result.reconciliation.json_gstr1_igst_diff,
             self.fraud_result.reconciliation.gstr1_gstr3b_igst_diff),
            ("HSN Total Taxable",
             self.json_data.hsn_total_taxable,
             self.gstr1_data.hsn_total_taxable,
             "-",
             self.fraud_result.reconciliation.json_gstr1_hsn_taxable_diff,
             "-"),
            ("HSN Total IGST",
             self.json_data.hsn_total_igst,
             self.gstr1_data.hsn_total_igst,
             "-",
             self.fraud_result.reconciliation.json_gstr1_hsn_igst_diff,
             "-"),
            ("B2B Invoice Count",
             self.json_data.b2b_invoice_count,
             self.gstr1_data.b2b_invoice_count,
             "-",
             self.fraud_result.reconciliation.json_gstr1_invoice_diff,
             "-"),
            ("Documents Issued",
             self.json_data.doc_net_issued,
             self.gstr1_data.doc_net_issued,
             "-",
             self.json_data.doc_net_issued - self.gstr1_data.doc_net_issued,
             "-"),
        ]
        
        row = 4
        for metric, json_val, gstr1_val, gstr3b_val, diff1, diff2 in recon_data:
            ws.cell(row=row, column=1, value=metric)
            
            # Format numbers
            ws.cell(row=row, column=2, value=json_val if isinstance(json_val, int) else f"₹{json_val:,.2f}")
            ws.cell(row=row, column=3, value=gstr1_val if isinstance(gstr1_val, int) else f"₹{gstr1_val:,.2f}")
            ws.cell(row=row, column=4, value=gstr3b_val if gstr3b_val == "-" else (f"₹{gstr3b_val:,.2f}" if isinstance(gstr3b_val, float) else gstr3b_val))
            
            # Differences with color coding
            diff1_cell = ws.cell(row=row, column=5)
            if diff1 == "-":
                diff1_cell.value = "-"
            else:
                diff1_cell.value = diff1 if isinstance(diff1, int) else f"₹{diff1:,.2f}"
                if abs(diff1) > 1:
                    diff1_cell.fill = PatternFill("solid", fgColor=self.COLORS['ERROR'] if diff1 > 0 else self.COLORS['WARNING'])
            
            diff2_cell = ws.cell(row=row, column=6)
            if diff2 == "-":
                diff2_cell.value = "-"
            else:
                diff2_cell.value = diff2 if isinstance(diff2, int) else f"₹{diff2:,.2f}"
                if abs(diff2) > 1:
                    diff2_cell.fill = PatternFill("solid", fgColor=self.COLORS['ERROR'] if diff2 > 0 else self.COLORS['WARNING'])
            
            # Status
            status = "OK"
            if (diff1 != "-" and abs(diff1) > 1) or (diff2 != "-" and abs(diff2) > 1):
                status = "MISMATCH"
            status_cell = ws.cell(row=row, column=7, value=status)
            if status == "MISMATCH":
                status_cell.fill = PatternFill("solid", fgColor=self.COLORS['ERROR'])
                status_cell.font = Font(color="FFFFFF", bold=True)
            else:
                status_cell.fill = PatternFill("solid", fgColor=self.COLORS['OK'])
            
            row += 1
        
        # Column widths
        col_widths = [25, 18, 18, 18, 18, 18, 12]
        for i, width in enumerate(col_widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = width
    
    def _create_fraud_flags_sheet(self):
        """Create detailed fraud flags sheet"""
        ws = self.wb.create_sheet("Fraud Flags")
        
        # Title
        ws['A1'] = "FRAUD FLAGS & ALERTS"
        ws['A1'].font = Font(bold=True, size=16, color="FFFFFF")
        ws['A1'].fill = PatternFill("solid", fgColor=self.COLORS['HEADER'])
        ws.merge_cells('A1:G1')
        
        # Header row
        headers = ["#", "Risk Level", "Fraud Type", "Description", "Expected", "Actual", "Difference"]
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col, value=header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor=self.COLORS['HEADER'])
            cell.alignment = Alignment(horizontal='center')
        
        # Fraud flags
        if not self.fraud_result.flags:
            ws['A4'] = "No fraud flags detected."
            ws['A4'].font = Font(italic=True)
            ws.merge_cells('A4:G4')
        else:
            row = 4
            for i, flag in enumerate(self.fraud_result.flags, 1):
                ws.cell(row=row, column=1, value=i)
                
                # Risk level with color
                risk_cell = ws.cell(row=row, column=2, value=flag.risk_level.value)
                if flag.risk_level.value == "ERROR":
                    risk_cell.fill = PatternFill("solid", fgColor=self.COLORS['ERROR'])
                    risk_cell.font = Font(color="FFFFFF", bold=True)
                else:
                    risk_cell.fill = PatternFill("solid", fgColor=self.COLORS['WARNING'])
                    risk_cell.font = Font(bold=True)
                
                ws.cell(row=row, column=3, value=flag.fraud_type.value)
                ws.cell(row=row, column=4, value=flag.description)
                ws.cell(row=row, column=5, value=f"₹{flag.expected_value:,.2f}")
                ws.cell(row=row, column=6, value=f"₹{flag.actual_value:,.2f}")
                ws.cell(row=row, column=7, value=f"₹{flag.difference:,.2f}")
                
                row += 1
        
        # Column widths
        col_widths = [5, 12, 30, 60, 15, 15, 15]
        for i, width in enumerate(col_widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = width
    
    def _create_json_data_sheet(self):
        """Create sheet with raw JSON data"""
        ws = self.wb.create_sheet("JSON Data")
        
        ws['A1'] = "MARG JSON EXPORT DATA (Source of Truth)"
        ws['A1'].font = Font(bold=True, size=14, color="FFFFFF")
        ws['A1'].fill = PatternFill("solid", fgColor=self.COLORS['HEADER'])
        ws.merge_cells('A1:C1')
        
        data = [
            ("GSTIN", self.json_data.gstin),
            ("Period", self.json_data.period),
            ("", ""),
            ("B2B TRANSACTIONS", ""),
            ("B2B Taxable Value", f"₹{self.json_data.b2b_taxable_value:,.2f}"),
            ("B2B IGST", f"₹{self.json_data.b2b_igst:,.2f}"),
            ("B2B CGST", f"₹{self.json_data.b2b_cgst:,.2f}"),
            ("B2B SGST", f"₹{self.json_data.b2b_sgst:,.2f}"),
            ("B2B Invoice Count", self.json_data.b2b_invoice_count),
            ("", ""),
            ("B2CS TRANSACTIONS", ""),
            ("B2CS Taxable Value", f"₹{self.json_data.b2cs_taxable_value:,.2f}"),
            ("B2CS IGST", f"₹{self.json_data.b2cs_igst:,.2f}"),
            ("", ""),
            ("HSN SUMMARY", ""),
            ("HSN B2B Taxable", f"₹{self.json_data.hsn_b2b_taxable:,.2f}"),
            ("HSN B2B IGST", f"₹{self.json_data.hsn_b2b_igst:,.2f}"),
            ("HSN B2C Taxable", f"₹{self.json_data.hsn_b2c_taxable:,.2f}"),
            ("HSN B2C IGST", f"₹{self.json_data.hsn_b2c_igst:,.2f}"),
            ("HSN Total Taxable", f"₹{self.json_data.hsn_total_taxable:,.2f}"),
            ("HSN Total IGST", f"₹{self.json_data.hsn_total_igst:,.2f}"),
            ("", ""),
            ("DOCUMENT SUMMARY", ""),
            ("Documents Issued", self.json_data.doc_total_issued),
            ("Documents Cancelled", self.json_data.doc_total_cancelled),
            ("Net Documents", self.json_data.doc_net_issued),
            ("", ""),
            ("TOTALS", ""),
            ("Total Taxable Value", f"₹{self.json_data.total_taxable_value:,.2f}"),
            ("Total IGST", f"₹{self.json_data.total_igst:,.2f}"),
            ("Total CGST", f"₹{self.json_data.total_cgst:,.2f}"),
            ("Total SGST", f"₹{self.json_data.total_sgst:,.2f}"),
        ]
        
        row = 3
        for label, value in data:
            ws.cell(row=row, column=1, value=label)
            ws.cell(row=row, column=2, value=value)
            if label.isupper() and label:
                ws.cell(row=row, column=1).font = Font(bold=True)
                ws.cell(row=row, column=1).fill = PatternFill("solid", fgColor=self.COLORS['SUBHEADER'])
            row += 1
        
        ws.column_dimensions['A'].width = 25
        ws.column_dimensions['B'].width = 20
    
    def _create_gstr1_data_sheet(self):
        """Create sheet with GSTR-1 data"""
        ws = self.wb.create_sheet("GSTR-1 Data")
        
        ws['A1'] = "GSTR-1 RETURN DATA (Reported to Government)"
        ws['A1'].font = Font(bold=True, size=14, color="FFFFFF")
        ws['A1'].fill = PatternFill("solid", fgColor=self.COLORS['HEADER'])
        ws.merge_cells('A1:C1')
        
        data = [
            ("GSTIN", self.gstr1_data.gstin),
            ("Period", self.gstr1_data.period),
            ("ARN", self.gstr1_data.arn),
            ("", ""),
            ("TABLE 4A - B2B REGULAR", ""),
            ("B2B Invoice Count", self.gstr1_data.b2b_invoice_count),
            ("B2B Taxable Value", f"₹{self.gstr1_data.b2b_taxable_value:,.2f}"),
            ("B2B IGST", f"₹{self.gstr1_data.b2b_igst:,.2f}"),
            ("B2B CGST", f"₹{self.gstr1_data.b2b_cgst:,.2f}"),
            ("B2B SGST", f"₹{self.gstr1_data.b2b_sgst:,.2f}"),
            ("", ""),
            ("TABLE 7 - B2CS", ""),
            ("B2CS Taxable Value", f"₹{self.gstr1_data.b2cs_taxable_value:,.2f}"),
            ("B2CS IGST", f"₹{self.gstr1_data.b2cs_igst:,.2f}"),
            ("", ""),
            ("TABLE 12 - HSN SUMMARY", ""),
            ("HSN Total Taxable", f"₹{self.gstr1_data.hsn_total_taxable:,.2f}"),
            ("HSN Total IGST", f"₹{self.gstr1_data.hsn_total_igst:,.2f}"),
            ("HSN B2B Taxable", f"₹{self.gstr1_data.hsn_b2b_taxable:,.2f}"),
            ("HSN B2C Taxable", f"₹{self.gstr1_data.hsn_b2c_taxable:,.2f}"),
            ("", ""),
            ("TABLE 13 - DOCUMENTS", ""),
            ("Net Documents Issued", self.gstr1_data.doc_net_issued),
            ("", ""),
            ("TOTAL LIABILITY", ""),
            ("Liability Taxable", f"₹{self.gstr1_data.liability_taxable:,.2f}"),
            ("Liability IGST", f"₹{self.gstr1_data.liability_igst:,.2f}"),
            ("", ""),
            ("COMPUTED TOTALS", ""),
            ("Total Taxable Value", f"₹{self.gstr1_data.total_taxable_value:,.2f}"),
            ("Total IGST", f"₹{self.gstr1_data.total_igst:,.2f}"),
        ]
        
        row = 3
        for label, value in data:
            ws.cell(row=row, column=1, value=label)
            ws.cell(row=row, column=2, value=value)
            if label.isupper() and label:
                ws.cell(row=row, column=1).font = Font(bold=True)
                ws.cell(row=row, column=1).fill = PatternFill("solid", fgColor=self.COLORS['SUBHEADER'])
            row += 1
        
        ws.column_dimensions['A'].width = 30
        ws.column_dimensions['B'].width = 20
    
    def _create_gstr3b_data_sheet(self):
        """Create sheet with GSTR-3B data"""
        ws = self.wb.create_sheet("GSTR-3B Data")
        
        ws['A1'] = "GSTR-3B RETURN DATA (Tax Payment)"
        ws['A1'].font = Font(bold=True, size=14, color="FFFFFF")
        ws['A1'].fill = PatternFill("solid", fgColor=self.COLORS['HEADER'])
        ws.merge_cells('A1:C1')
        
        data = [
            ("GSTIN", self.gstr3b_data.gstin),
            ("Period", self.gstr3b_data.period),
            ("ARN", self.gstr3b_data.arn),
            ("", ""),
            ("TABLE 3.1(a) - OUTWARD SUPPLIES", ""),
            ("Taxable Value", f"₹{self.gstr3b_data.outward_taxable_value:,.2f}"),
            ("IGST", f"₹{self.gstr3b_data.outward_igst:,.2f}"),
            ("CGST", f"₹{self.gstr3b_data.outward_cgst:,.2f}"),
            ("SGST", f"₹{self.gstr3b_data.outward_sgst:,.2f}"),
            ("", ""),
            ("TABLE 4 - ITC CLAIMED", ""),
            ("ITC IGST", f"₹{self.gstr3b_data.itc_igst:,.2f}"),
            ("ITC CGST", f"₹{self.gstr3b_data.itc_cgst:,.2f}"),
            ("ITC SGST", f"₹{self.gstr3b_data.itc_sgst:,.2f}"),
            ("", ""),
            ("TABLE 6.1 - TAX PAYMENT", ""),
            ("IGST Payable", f"₹{self.gstr3b_data.payable_igst:,.2f}"),
            ("IGST Paid (Cash)", f"₹{self.gstr3b_data.paid_cash_igst:,.2f}"),
            ("IGST Paid (ITC)", f"₹{self.gstr3b_data.paid_itc_igst:,.2f}"),
            ("", ""),
            ("CGST Payable", f"₹{self.gstr3b_data.payable_cgst:,.2f}"),
            ("CGST Paid (Cash)", f"₹{self.gstr3b_data.paid_cash_cgst:,.2f}"),
            ("", ""),
            ("SGST Payable", f"₹{self.gstr3b_data.payable_sgst:,.2f}"),
            ("SGST Paid (Cash)", f"₹{self.gstr3b_data.paid_cash_sgst:,.2f}"),
            ("", ""),
            ("COMPLIANCE INDICATORS", ""),
            ("Interest IGST", f"₹{self.gstr3b_data.interest_igst:,.2f}"),
            ("Interest CGST", f"₹{self.gstr3b_data.interest_cgst:,.2f}"),
            ("Interest SGST", f"₹{self.gstr3b_data.interest_sgst:,.2f}"),
            ("Late Fee CGST", f"₹{self.gstr3b_data.late_fee_cgst:,.2f}"),
            ("Late Fee SGST", f"₹{self.gstr3b_data.late_fee_sgst:,.2f}"),
            ("", ""),
            ("OUTSTANDING LIABILITY", ""),
            ("Outstanding IGST", f"₹{self.gstr3b_data.outstanding_igst:,.2f}"),
            ("Outstanding CGST", f"₹{self.gstr3b_data.outstanding_cgst:,.2f}"),
            ("Outstanding SGST", f"₹{self.gstr3b_data.outstanding_sgst:,.2f}"),
        ]
        
        row = 3
        for label, value in data:
            ws.cell(row=row, column=1, value=label)
            ws.cell(row=row, column=2, value=value)
            if label.isupper() and label:
                ws.cell(row=row, column=1).font = Font(bold=True)
                ws.cell(row=row, column=1).fill = PatternFill("solid", fgColor=self.COLORS['SUBHEADER'])
            row += 1
        
        ws.column_dimensions['A'].width = 30
        ws.column_dimensions['B'].width = 20


def generate_report(json_data, gstr1_data, gstr3b_data, fraud_result, output_path: str):
    """
    Convenience function to generate the fraud report.
    
    Args:
        json_data: Parsed Marg JSON data
        gstr1_data: Parsed GSTR-1 data
        gstr3b_data: Parsed GSTR-3B data
        fraud_result: FraudDetectionResult
        output_path: Path for output Excel file
    """
    generator = ExcelReportGenerator(json_data, gstr1_data, gstr3b_data, fraud_result)
    generator.generate(output_path)
