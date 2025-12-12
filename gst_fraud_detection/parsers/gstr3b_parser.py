"""
GST Fraud Detection System
GSTR-3B PDF Parser - Parses filed GSTR-3B returns

GSTR-3B is the monthly summary return for TAX PAYMENT.
This is where actual tax is paid to the government.

FRAUD DETECTION SIGNIFICANCE:
- GSTR-3B shows ACTUAL TAX PAID to government
- If collected GST (from JSON) != paid GST (in 3B), it's FRAUD
- Late fee/interest presence indicates late filing or underreporting

Key sections:
- Table 3.1(a): Outward taxable supplies (tax liability)
- Table 4: ITC claimed
- Table 6.1: Tax payment details (cash + ITC + interest + late fee)
"""

import pdfplumber
import re
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class GSTR3BData:
    """Data structure to hold parsed GSTR-3B data"""
    gstin: str = ""
    period: str = ""
    legal_name: str = ""
    trade_name: str = ""
    arn: str = ""
    arn_date: str = ""
    
    # Table 3.1(a): Outward taxable supplies (OTHER than zero/nil/exempt)
    outward_taxable_value: float = 0.0
    outward_igst: float = 0.0
    outward_cgst: float = 0.0
    outward_sgst: float = 0.0
    outward_cess: float = 0.0
    
    # Table 3.1(b): Zero rated supplies
    zero_rated_taxable: float = 0.0
    zero_rated_igst: float = 0.0
    
    # Table 3.1(d): Inward supplies liable to reverse charge
    reverse_charge_taxable: float = 0.0
    reverse_charge_igst: float = 0.0
    reverse_charge_cgst: float = 0.0
    reverse_charge_sgst: float = 0.0
    
    # Table 4: Eligible ITC
    itc_igst: float = 0.0
    itc_cgst: float = 0.0
    itc_sgst: float = 0.0
    itc_cess: float = 0.0
    
    # Table 6.1: Payment of tax - CRITICAL FOR FRAUD DETECTION
    # Tax payable
    payable_igst: float = 0.0
    payable_cgst: float = 0.0
    payable_sgst: float = 0.0
    payable_cess: float = 0.0
    
    # Tax paid through ITC
    paid_itc_igst: float = 0.0
    paid_itc_cgst: float = 0.0
    paid_itc_sgst: float = 0.0
    paid_itc_cess: float = 0.0
    
    # Tax paid in cash
    paid_cash_igst: float = 0.0
    paid_cash_cgst: float = 0.0
    paid_cash_sgst: float = 0.0
    paid_cash_cess: float = 0.0
    
    # Interest paid - FRAUD FLAG if > 0
    interest_igst: float = 0.0
    interest_cgst: float = 0.0
    interest_sgst: float = 0.0
    interest_cess: float = 0.0
    
    # Late fee paid - FRAUD FLAG if > 0
    late_fee_cgst: float = 0.0
    late_fee_sgst: float = 0.0
    
    # Total paid (ITC + cash)
    total_paid_igst: float = 0.0
    total_paid_cgst: float = 0.0
    total_paid_sgst: float = 0.0
    total_paid_cess: float = 0.0
    
    # Outstanding liability (if any)
    outstanding_igst: float = 0.0
    outstanding_cgst: float = 0.0
    outstanding_sgst: float = 0.0
    outstanding_cess: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for reporting"""
        return {
            'gstin': self.gstin,
            'period': self.period,
            'outward_taxable_value': self.outward_taxable_value,
            'outward_igst': self.outward_igst,
            'payable_igst': self.payable_igst,
            'paid_cash_igst': self.paid_cash_igst,
            'paid_itc_igst': self.paid_itc_igst,
            'total_paid_igst': self.total_paid_igst,
            'interest_igst': self.interest_igst,
            'late_fee_cgst': self.late_fee_cgst,
            'late_fee_sgst': self.late_fee_sgst,
            'itc_igst': self.itc_igst
        }


class GSTR3BParser:
    """
    Parser for GSTR-3B PDF returns filed on GST portal.
    
    CRITICAL SECTIONS FOR FRAUD DETECTION:
    - 3.1(a): Tax liability declared
    - 6.1: Tax payment breakdown (cash vs ITC)
    - Interest/Late fee: Indicates compliance issues
    
    FRAUD PATTERNS DETECTED:
    1. payable != (cash + ITC) → Tax not fully paid
    2. GSTR-1 tax != 3B tax → Tax amount manipulated after reporting
    3. Interest > 0 → Late payment or short payment
    4. Late fee > 0 → Late filing
    """
    
    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        self.data = GSTR3BData()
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
    
    def parse(self) -> GSTR3BData:
        """
        Parse the GSTR-3B PDF and extract all relevant data.
        
        Returns:
            GSTR3BData: Structured data object with all extracted values
        """
        if not self.file_path.exists():
            raise FileNotFoundError(f"GSTR-3B PDF not found: {self.file_path}")
        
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
        self._parse_table_3_1_outward()
        self._parse_table_4_itc()
        self._parse_table_6_1_payment()
        self._parse_interest_late_fee()
        
        # Calculate totals
        self._calculate_totals()
        
        return self.data
    
    def _parse_header(self):
        """Extract header information: GSTIN, period, legal name, etc."""
        # GSTIN
        gstin_match = re.search(r'GSTIN.*?supplier\s*(\d{2}[A-Z]{5}\d{4}[A-Z]\d[A-Z\d][A-Z])', 
                                self.full_text, re.IGNORECASE)
        if gstin_match:
            self.data.gstin = gstin_match.group(1)
        
        # Period
        period_match = re.search(r'Period\s+(\w+)', self.full_text, re.IGNORECASE)
        if period_match:
            self.data.period = period_match.group(1)
        
        # Legal name
        name_match = re.search(r'Legal\s*name.*?person\s*([A-Z\s]+)', self.full_text, re.IGNORECASE)
        if name_match:
            self.data.legal_name = name_match.group(1).strip()
        
        # ARN
        arn_match = re.search(r'ARN\s*([A-Z]{2}\d+[A-Z\d]+)', self.full_text, re.IGNORECASE)
        if arn_match:
            self.data.arn = arn_match.group(1)
    
    def _parse_table_3_1_outward(self):
        """
        Parse Table 3.1(a): Outward taxable supplies.
        
        Format:
        (a) Outward taxable supplies (other than zero rated, nil rated...)
        [taxable_value] [igst] [cgst] [sgst] [cess]
        """
        # Pattern for Table 3.1(a)
        pattern = r'\(a\)\s*Outward\s*taxable\s*supplies.*?([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)'
        match = re.search(pattern, self.full_text, re.IGNORECASE | re.DOTALL)
        
        if match:
            self.data.outward_taxable_value = self._clean_number(match.group(1))
            self.data.outward_igst = self._clean_number(match.group(2))
            self.data.outward_cgst = self._clean_number(match.group(3))
            self.data.outward_sgst = self._clean_number(match.group(4))
            self.data.outward_cess = self._clean_number(match.group(5))
        else:
            # Alternative: look for specific row format
            alt_pattern = r'Outward\s*taxable\s*supplies\s*\(other\s*than.*?\n.*?([\d,]+\.?\d*)\s+([\d,]+\.?\d*)'
            alt_match = re.search(alt_pattern, self.full_text, re.IGNORECASE | re.DOTALL)
            if alt_match:
                self.data.outward_taxable_value = self._clean_number(alt_match.group(1))
                self.data.outward_igst = self._clean_number(alt_match.group(2))
    
    def _parse_table_4_itc(self):
        """
        Parse Table 4: Eligible ITC.
        
        ITC (Input Tax Credit) is the credit for tax already paid on inputs.
        If ITC claimed > ITC available, it's a fraud flag.
        """
        # Look for Net ITC available row
        pattern = r'Net\s*ITC\s*available.*?([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)'
        match = re.search(pattern, self.full_text, re.IGNORECASE | re.DOTALL)
        
        if match:
            self.data.itc_igst = self._clean_number(match.group(1))
            self.data.itc_cgst = self._clean_number(match.group(2))
            self.data.itc_sgst = self._clean_number(match.group(3))
            self.data.itc_cess = self._clean_number(match.group(4))
    
    def _parse_table_6_1_payment(self):
        """
        Parse Table 6.1: Payment of tax.
        
        CRITICAL TABLE FOR FRAUD DETECTION.
        Shows:
        - Tax payable (liability)
        - Tax paid through ITC
        - Tax paid in cash
        - Interest paid
        - Late fee paid
        
        FRAUD CHECK: payable = ITC_used + cash_paid
        
        Table 6.1 Format (columns):
        Tax | Adjustment | Net | ITC(IGST) | ITC(CGST) | ITC(SGST) | ITC(Cess) | Cash | Interest | Late fee
        """
        # Look for Table 6.1 section and extract Integrated tax row
        # The actual PDF format has "Integrated" then numbers, then "tax" on next line:
        # Integrated 26400.00 0.00 26400.00 0.00 0.00 0.00 - 26400.00 0.00 -
        # tax
        #
        # Columns: payable | adj | net | itc_igst | itc_cgst | itc_sgst | cess(-) | cash | interest | late_fee(-)
        
        # Primary pattern: "Integrated" followed by numbers (with "tax" after)
        # Group 1=payable, 2=adj, 3=net, 4=itc_igst, 5=itc_cgst, 6=itc_sgst, 7=cash, 8=interest
        igst_pattern = r'Integrated\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+[-]\s+([\d,\.]+)\s+([\d,\.]+)\s+[-]\s*\n?tax'
        igst_match = re.search(igst_pattern, self.full_text, re.IGNORECASE | re.DOTALL)
        
        if igst_match:
            self.data.payable_igst = self._clean_number(igst_match.group(1))
            # Net payable = group 3
            self.data.paid_itc_igst = self._clean_number(igst_match.group(4))
            self.data.paid_cash_igst = self._clean_number(igst_match.group(7))
            self.data.interest_igst = self._clean_number(igst_match.group(8))
        else:
            # Alternative: Look for "(A) Other than reverse charge" section
            alt_pattern = r'\(A\)\s*Other\s*than\s*reverse\s*charge\s*Integrated\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+[-]\s+([\d,\.]+)\s+([\d,\.]+)'
            alt_match = re.search(alt_pattern, self.full_text, re.IGNORECASE | re.DOTALL)
            
            if alt_match:
                self.data.payable_igst = self._clean_number(alt_match.group(1))
                self.data.paid_itc_igst = self._clean_number(alt_match.group(4))
                self.data.paid_cash_igst = self._clean_number(alt_match.group(7))
                self.data.interest_igst = self._clean_number(alt_match.group(8))
            else:
                # Fallback: Simpler pattern just looking for IGST row numbers
                # Format: Integrated <numbers> tax
                fallback_pattern = r'Integrated\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+[\d,\.\s]+[-]\s+([\d,\.]+)'
                fallback_match = re.search(fallback_pattern, self.full_text, re.IGNORECASE)
                
                if fallback_match:
                    self.data.payable_igst = self._clean_number(fallback_match.group(1))
                    self.data.paid_cash_igst = self._clean_number(fallback_match.group(4))
        
        # Parse CGST row
        cgst_pattern = r'Central\s*\n?tax\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+[-]\s+[-]\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)'
        cgst_match = re.search(cgst_pattern, self.full_text, re.IGNORECASE)
        
        if cgst_match:
            self.data.payable_cgst = self._clean_number(cgst_match.group(1))
            self.data.paid_cash_cgst = self._clean_number(cgst_match.group(6))
            self.data.interest_cgst = self._clean_number(cgst_match.group(7))
            self.data.late_fee_cgst = self._clean_number(cgst_match.group(8))
        
        # Parse SGST row
        sgst_pattern = r'State/UT\s*\n?tax\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)\s+[-]\s+([\d,\.]+)\s+[-]\s+([\d,\.]+)\s+([\d,\.]+)\s+([\d,\.]+)'
        sgst_match = re.search(sgst_pattern, self.full_text, re.IGNORECASE)
        
        if sgst_match:
            self.data.payable_sgst = self._clean_number(sgst_match.group(1))
            self.data.paid_cash_sgst = self._clean_number(sgst_match.group(6))
            self.data.interest_sgst = self._clean_number(sgst_match.group(7))
            self.data.late_fee_sgst = self._clean_number(sgst_match.group(8))
    
    def _parse_interest_late_fee(self):
        """
        Parse interest and late fee amounts.
        
        FRAUD FLAGS:
        - Interest > 0: Indicates late payment or short payment in previous periods
        - Late fee > 0: Indicates late filing of the return
        
        Both are indicators of compliance issues that may accompany fraud.
        """
        # Interest pattern
        interest_pattern = r'Interest\s*Paid\s*([\d,\.]+)\s*([\d,\.]+)\s*([\d,\.]+)'
        interest_match = re.search(interest_pattern, self.full_text, re.IGNORECASE)
        
        if interest_match:
            self.data.interest_igst = self._clean_number(interest_match.group(1))
            self.data.interest_cgst = self._clean_number(interest_match.group(2))
            self.data.interest_sgst = self._clean_number(interest_match.group(3))
        
        # Late fee pattern
        late_fee_pattern = r'Late\s*fee\s*[-]\s*([\d,\.]+)\s*([\d,\.]+)'
        late_fee_match = re.search(late_fee_pattern, self.full_text, re.IGNORECASE)
        
        if late_fee_match:
            self.data.late_fee_cgst = self._clean_number(late_fee_match.group(1))
            self.data.late_fee_sgst = self._clean_number(late_fee_match.group(2))
        else:
            # Alternative pattern
            alt_pattern = r'Late\s*fee.*?(\d+\.?\d*)\s+(\d+\.?\d*)'
            alt_match = re.search(alt_pattern, self.full_text, re.IGNORECASE)
            if alt_match:
                self.data.late_fee_cgst = self._clean_number(alt_match.group(1))
                self.data.late_fee_sgst = self._clean_number(alt_match.group(2))
    
    def _calculate_totals(self):
        """Calculate total payments and check for outstanding liability"""
        # Total tax paid = ITC + Cash
        self.data.total_paid_igst = self.data.paid_itc_igst + self.data.paid_cash_igst
        self.data.total_paid_cgst = self.data.paid_itc_cgst + self.data.paid_cash_cgst
        self.data.total_paid_sgst = self.data.paid_itc_sgst + self.data.paid_cash_sgst
        self.data.total_paid_cess = self.data.paid_itc_cess + self.data.paid_cash_cess
        
        # Outstanding = Payable - Paid
        self.data.outstanding_igst = self.data.payable_igst - self.data.total_paid_igst
        self.data.outstanding_cgst = self.data.payable_cgst - self.data.total_paid_cgst
        self.data.outstanding_sgst = self.data.payable_sgst - self.data.total_paid_sgst
        self.data.outstanding_cess = self.data.payable_cess - self.data.total_paid_cess


def parse_gstr3b_pdf(file_path: str) -> GSTR3BData:
    """
    Convenience function to parse a GSTR-3B PDF file.
    
    Args:
        file_path: Path to the GSTR-3B PDF file
        
    Returns:
        GSTR3BData: Parsed data structure
    """
    parser = GSTR3BParser(file_path)
    return parser.parse()


if __name__ == "__main__":
    # Test with sample file
    import sys
    if len(sys.argv) > 1:
        data = parse_gstr3b_pdf(sys.argv[1])
        print(f"GSTIN: {data.gstin}")
        print(f"Period: {data.period}")
        print(f"Outward Taxable: {data.outward_taxable_value}")
        print(f"Outward IGST: {data.outward_igst}")
        print(f"Payable IGST: {data.payable_igst}")
        print(f"Paid Cash IGST: {data.paid_cash_igst}")
        print(f"Interest: {data.interest_igst}")
        print(f"Late Fee CGST: {data.late_fee_cgst}")
        print(f"Late Fee SGST: {data.late_fee_sgst}")
