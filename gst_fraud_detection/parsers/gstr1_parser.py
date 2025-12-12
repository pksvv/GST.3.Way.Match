"""
GST Fraud Detection System
GSTR-1 PDF Parser - Parses filed GSTR-1 returns

GSTR-1 is the monthly/quarterly return showing outward supplies (sales).
This module extracts:
- Table 4A: B2B taxable supplies to registered persons
- Table 7: B2CS supplies to unregistered persons
- Table 12: HSN summary
- Table 13: Document summary (invoice count)

FRAUD DETECTION SIGNIFICANCE:
- GSTR-1 shows what was REPORTED to the government
- Mismatch with Marg JSON indicates invoice suppression or manipulation
- Mismatch with GSTR-3B indicates tax liability manipulation
"""

import pdfplumber
import re
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class GSTR1Data:
    """Data structure to hold parsed GSTR-1 data"""
    gstin: str = ""
    period: str = ""
    legal_name: str = ""
    trade_name: str = ""
    arn: str = ""
    arn_date: str = ""
    
    # Table 4A: B2B Regular (sales to registered persons)
    b2b_invoice_count: int = 0
    b2b_taxable_value: float = 0.0
    b2b_igst: float = 0.0
    b2b_cgst: float = 0.0
    b2b_sgst: float = 0.0
    b2b_cess: float = 0.0
    
    # Table 7: B2CS (sales to unregistered persons)
    b2cs_taxable_value: float = 0.0
    b2cs_igst: float = 0.0
    b2cs_cgst: float = 0.0
    b2cs_sgst: float = 0.0
    b2cs_cess: float = 0.0
    
    # Table 12: HSN Summary
    hsn_total_count: int = 0
    hsn_total_taxable: float = 0.0
    hsn_total_igst: float = 0.0
    hsn_b2b_taxable: float = 0.0
    hsn_b2b_igst: float = 0.0
    hsn_b2c_taxable: float = 0.0
    hsn_b2c_igst: float = 0.0
    
    # Table 13: Document Summary
    doc_net_issued: int = 0
    
    # Combined totals
    total_taxable_value: float = 0.0
    total_igst: float = 0.0
    total_cgst: float = 0.0
    total_sgst: float = 0.0
    total_cess: float = 0.0
    
    # Total Liability row
    liability_taxable: float = 0.0
    liability_igst: float = 0.0
    liability_cgst: float = 0.0
    liability_sgst: float = 0.0
    liability_cess: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for reporting"""
        return {
            'gstin': self.gstin,
            'period': self.period,
            'b2b_taxable_value': self.b2b_taxable_value,
            'b2b_igst': self.b2b_igst,
            'b2b_invoice_count': self.b2b_invoice_count,
            'b2cs_taxable_value': self.b2cs_taxable_value,
            'b2cs_igst': self.b2cs_igst,
            'hsn_total_taxable': self.hsn_total_taxable,
            'hsn_total_igst': self.hsn_total_igst,
            'total_taxable_value': self.total_taxable_value,
            'total_igst': self.total_igst,
            'liability_taxable': self.liability_taxable,
            'liability_igst': self.liability_igst,
            'doc_net_issued': self.doc_net_issued
        }


class GSTR1Parser:
    """
    Parser for GSTR-1 PDF returns filed on GST portal.
    
    CRITICAL TABLES:
    - Table 4A: B2B supplies (sales to registered dealers)
    - Table 7: B2CS supplies (sales to unregistered persons)
    - Table 12: HSN summary
    - Table 13: Document issuance summary
    - Total Liability: Final tax amounts
    """
    
    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        self.data = GSTR1Data()
        self.full_text = ""
        
    def _clean_number(self, text: str) -> float:
        """
        Clean and convert a number string to float.
        Handles Indian number format with commas and special characters.
        """
        if not text or text.strip() in ['-', '', 'NA', 'N/A']:
            return 0.0
        
        # Remove currency symbols, commas, and whitespace
        cleaned = re.sub(r'[₹,\s]', '', str(text))
        
        # Handle parentheses for negative numbers
        if cleaned.startswith('(') and cleaned.endswith(')'):
            cleaned = '-' + cleaned[1:-1]
        
        try:
            return float(cleaned)
        except ValueError:
            return 0.0
    
    def _extract_pattern(self, pattern: str, text: str = None, group: int = 1) -> str:
        """Extract a value using regex pattern"""
        if text is None:
            text = self.full_text
        match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            return match.group(group).strip()
        return ""
    
    def parse(self) -> GSTR1Data:
        """
        Parse the GSTR-1 PDF and extract all relevant data.
        
        Returns:
            GSTR1Data: Structured data object with all extracted values
        """
        if not self.file_path.exists():
            raise FileNotFoundError(f"GSTR-1 PDF not found: {self.file_path}")
        
        # Extract text from all pages
        with pdfplumber.open(self.file_path) as pdf:
            pages_text = []
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    pages_text.append(text)
            self.full_text = "\n".join(pages_text)
        
        # Parse header information
        self._parse_header()
        
        # Parse tax tables
        self._parse_table_4a_b2b()
        self._parse_table_7_b2cs()
        self._parse_table_12_hsn()
        self._parse_table_13_docs()
        self._parse_total_liability()
        
        # Calculate combined totals
        self._calculate_totals()
        
        return self.data
    
    def _parse_header(self):
        """Extract header information: GSTIN, period, legal name, etc."""
        # GSTIN pattern: 2-digit state code + PAN + checksum
        gstin_match = re.search(r'GSTIN\s*(\d{2}[A-Z]{5}\d{4}[A-Z]\d[A-Z\d][A-Z])', self.full_text, re.IGNORECASE)
        if gstin_match:
            self.data.gstin = gstin_match.group(1)
        
        # Period extraction
        period_match = re.search(r'Tax\s*period\s*(\w+)', self.full_text, re.IGNORECASE)
        if period_match:
            self.data.period = period_match.group(1)
        
        # Legal name
        name_match = re.search(r'Legal\s*name.*?registered\s*person\s*([A-Z\s]+)', self.full_text, re.IGNORECASE)
        if name_match:
            self.data.legal_name = name_match.group(1).strip()
        
        # ARN
        arn_match = re.search(r'ARN\s*([A-Z]{2}\d+[A-Z\d]+)', self.full_text, re.IGNORECASE)
        if arn_match:
            self.data.arn = arn_match.group(1)
    
    def _parse_table_4a_b2b(self):
        """
        Parse Table 4A: B2B Regular supplies.
        
        Format in PDF:
        4A - Taxable outward supplies made to registered persons...
        Total [count] Invoice [value] [igst] [cgst] [sgst] [cess]
        """
        # Look for 4A table with B2B Regular
        pattern = r'4A.*?B2B\s*Regular\s*Total\s+(\d+)\s+Invoice\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)'
        match = re.search(pattern, self.full_text, re.IGNORECASE | re.DOTALL)
        
        if match:
            self.data.b2b_invoice_count = int(match.group(1))
            self.data.b2b_taxable_value = self._clean_number(match.group(2))
            self.data.b2b_igst = self._clean_number(match.group(3))
            self.data.b2b_cgst = self._clean_number(match.group(4))
            self.data.b2b_sgst = self._clean_number(match.group(5))
            self.data.b2b_cess = self._clean_number(match.group(6))
        else:
            # Alternative pattern - simpler format
            alt_pattern = r'4A.*?Total\s+(\d+)\s+Invoice\s+([\d,\.]+)\s+([\d,\.]+)'
            alt_match = re.search(alt_pattern, self.full_text, re.IGNORECASE | re.DOTALL)
            if alt_match:
                self.data.b2b_invoice_count = int(alt_match.group(1))
                self.data.b2b_taxable_value = self._clean_number(alt_match.group(2))
                self.data.b2b_igst = self._clean_number(alt_match.group(3))
    
    def _parse_table_7_b2cs(self):
        """
        Parse Table 7: B2CS supplies (to unregistered persons).
        
        Format in PDF:
        7- Taxable supplies...to unregistered persons...B2CS (Others)
        Total [count] Net Value [value] [igst] [cgst] [sgst] [cess]
        """
        # Look for Table 7 B2CS
        pattern = r'7-?\s*Taxable.*?B2CS.*?Total\s+\d+\s+Net\s*Value\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)'
        match = re.search(pattern, self.full_text, re.IGNORECASE | re.DOTALL)
        
        if match:
            self.data.b2cs_taxable_value = self._clean_number(match.group(1))
            self.data.b2cs_igst = self._clean_number(match.group(2))
            self.data.b2cs_cgst = self._clean_number(match.group(3))
            self.data.b2cs_sgst = self._clean_number(match.group(4))
            self.data.b2cs_cess = self._clean_number(match.group(5))
        else:
            # Alternative: simpler pattern
            alt_pattern = r'Total\s+1\s+Net\s*Value\s+([\d,]+\.?\d*)\s+([\d,]+\.?\d*)'
            alt_match = re.search(alt_pattern, self.full_text)
            if alt_match:
                self.data.b2cs_taxable_value = self._clean_number(alt_match.group(1))
                self.data.b2cs_igst = self._clean_number(alt_match.group(2))
    
    def _parse_table_12_hsn(self):
        """
        Parse Table 12: HSN-wise summary.
        
        Format:
        12 - HSN-wise summary of outward supplies
        Total [count] NA [total_value] [igst] [cgst] [sgst] [cess]
        B2B Total [count] NA [value] [igst]...
        B2C Total [count] NA [value] [igst]...
        """
        # HSN Total
        total_pattern = r'12\s*-?\s*HSN.*?Total\s+(\d+)\s+NA\s+([\d,\.]+)\s+([\d,\.]+)'
        total_match = re.search(total_pattern, self.full_text, re.IGNORECASE | re.DOTALL)
        
        if total_match:
            self.data.hsn_total_count = int(total_match.group(1))
            self.data.hsn_total_taxable = self._clean_number(total_match.group(2))
            self.data.hsn_total_igst = self._clean_number(total_match.group(3))
        
        # B2B HSN
        b2b_pattern = r'B2B\s*Total\s+(\d+)\s+NA\s+([\d,\.]+)\s+([\d,\.]+)'
        b2b_match = re.search(b2b_pattern, self.full_text, re.IGNORECASE)
        
        if b2b_match:
            self.data.hsn_b2b_taxable = self._clean_number(b2b_match.group(2))
            self.data.hsn_b2b_igst = self._clean_number(b2b_match.group(3))
        
        # B2C HSN
        b2c_pattern = r'B2C\s*Total\s+(\d+)\s+NA\s+([\d,\.]+)\s+([\d,\.]+)'
        b2c_match = re.search(b2c_pattern, self.full_text, re.IGNORECASE)
        
        if b2c_match:
            self.data.hsn_b2c_taxable = self._clean_number(b2c_match.group(2))
            self.data.hsn_b2c_igst = self._clean_number(b2c_match.group(3))
    
    def _parse_table_13_docs(self):
        """
        Parse Table 13: Document issuance summary.
        
        Shows how many invoices were issued during the period.
        FRAUD FLAG: Should match invoice count from JSON/internal records.
        """
        pattern = r'13\s*-?\s*Documents?\s*issued.*?Net\s*issued\s*documents?\s+(\d+)'
        match = re.search(pattern, self.full_text, re.IGNORECASE | re.DOTALL)
        
        if match:
            self.data.doc_net_issued = int(match.group(1))
        else:
            # Alternative pattern
            alt_pattern = r'Net\s*issued\s*documents?\s+(\d+)'
            alt_match = re.search(alt_pattern, self.full_text, re.IGNORECASE)
            if alt_match:
                self.data.doc_net_issued = int(alt_match.group(1))
    
    def _parse_total_liability(self):
        """
        Parse Total Liability row.
        
        This is the final tax liability declared in GSTR-1.
        CRITICAL: This should match GSTR-3B liability.
        """
        # Look for Total Liability row
        pattern = r'Total\s*Liability.*?Outward\s*supplies.*?Reverse\s*charge.*?([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)'
        match = re.search(pattern, self.full_text, re.IGNORECASE | re.DOTALL)
        
        if match:
            self.data.liability_taxable = self._clean_number(match.group(1))
            self.data.liability_igst = self._clean_number(match.group(2))
            self.data.liability_cgst = self._clean_number(match.group(3))
            self.data.liability_sgst = self._clean_number(match.group(4))
            self.data.liability_cess = self._clean_number(match.group(5))
        else:
            # Alternative pattern for Total Liability
            alt_pattern = r'Total\s*Liability.*?([\d,]+\.?\d*)\s+([\d,]+\.?\d*)\s+([\d,]+\.?\d*)\s+([\d,]+\.?\d*)\s+([\d,]+\.?\d*)'
            alt_match = re.search(alt_pattern, self.full_text, re.IGNORECASE | re.DOTALL)
            if alt_match:
                self.data.liability_taxable = self._clean_number(alt_match.group(1))
                self.data.liability_igst = self._clean_number(alt_match.group(2))
    
    def _calculate_totals(self):
        """Calculate combined totals from individual tables"""
        self.data.total_taxable_value = self.data.b2b_taxable_value + self.data.b2cs_taxable_value
        self.data.total_igst = self.data.b2b_igst + self.data.b2cs_igst
        self.data.total_cgst = self.data.b2b_cgst + self.data.b2cs_cgst
        self.data.total_sgst = self.data.b2b_sgst + self.data.b2cs_sgst
        self.data.total_cess = self.data.b2b_cess + self.data.b2cs_cess


def parse_gstr1_pdf(file_path: str) -> GSTR1Data:
    """
    Convenience function to parse a GSTR-1 PDF file.
    
    Args:
        file_path: Path to the GSTR-1 PDF file
        
    Returns:
        GSTR1Data: Parsed data structure
    """
    parser = GSTR1Parser(file_path)
    return parser.parse()


if __name__ == "__main__":
    # Test with sample file
    import sys
    if len(sys.argv) > 1:
        data = parse_gstr1_pdf(sys.argv[1])
        print(f"GSTIN: {data.gstin}")
        print(f"Period: {data.period}")
        print(f"B2B Taxable: {data.b2b_taxable_value}")
        print(f"B2B IGST: {data.b2b_igst}")
        print(f"B2B Invoices: {data.b2b_invoice_count}")
        print(f"B2CS Taxable: {data.b2cs_taxable_value}")
        print(f"B2CS IGST: {data.b2cs_igst}")
        print(f"Total Taxable: {data.total_taxable_value}")
        print(f"Total IGST: {data.total_igst}")
        print(f"Documents Issued: {data.doc_net_issued}")
