"""
GST Fraud Detection System
Marg JSON Parser - Parses invoice-level data from Marg accounting exports

This module extracts:
- B2B invoice details (registered buyer transactions)
- B2CS summary (unregistered buyer transactions)
- HSN-wise totals
- Invoice count and document summary
"""

import json
from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class MargData:
    """Data structure to hold parsed Marg JSON data"""
    gstin: str = ""
    period: str = ""
    
    # B2B Totals
    b2b_taxable_value: float = 0.0
    b2b_igst: float = 0.0
    b2b_cgst: float = 0.0
    b2b_sgst: float = 0.0
    b2b_cess: float = 0.0
    b2b_invoice_count: int = 0
    
    # B2CS Totals (unregistered buyers)
    b2cs_taxable_value: float = 0.0
    b2cs_igst: float = 0.0
    b2cs_cgst: float = 0.0
    b2cs_sgst: float = 0.0
    b2cs_cess: float = 0.0
    
    # HSN Summary
    hsn_b2b_taxable: float = 0.0
    hsn_b2b_igst: float = 0.0
    hsn_b2c_taxable: float = 0.0
    hsn_b2c_igst: float = 0.0
    hsn_total_taxable: float = 0.0
    hsn_total_igst: float = 0.0
    
    # Document Summary
    doc_total_issued: int = 0
    doc_total_cancelled: int = 0
    doc_net_issued: int = 0
    
    # Combined Totals
    total_taxable_value: float = 0.0
    total_igst: float = 0.0
    total_cgst: float = 0.0
    total_sgst: float = 0.0
    total_cess: float = 0.0
    
    # Raw invoice details for audit trail
    invoices: list = field(default_factory=list)
    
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
            'doc_net_issued': self.doc_net_issued
        }


class MargJSONParser:
    """
    Parser for Marg accounting system JSON exports.
    
    These exports contain invoice-level details and serve as the 
    SOURCE OF TRUTH for what GST was actually collected from clients.
    
    FRAUD DETECTION SIGNIFICANCE:
    - This data shows what was ACTUALLY collected from customers
    - Any mismatch with GSTR-1/GSTR-3B indicates potential manipulation
    """
    
    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        self.data = MargData()
        self.raw_data: Dict = {}
        
    def parse(self) -> MargData:
        """
        Parse the JSON file and extract all relevant GST data.
        
        Returns:
            MargData: Structured data object with all extracted values
        """
        if not self.file_path.exists():
            raise FileNotFoundError(f"JSON file not found: {self.file_path}")
        
        with open(self.file_path, 'r', encoding='utf-8') as f:
            self.raw_data = json.load(f)
        
        # Extract header info
        self.data.gstin = self.raw_data.get('gstin', '')
        self.data.period = self.raw_data.get('fp', '')
        
        # Parse each section
        self._parse_b2b()
        self._parse_b2cs()
        self._parse_hsn()
        self._parse_doc_issue()
        
        # Calculate totals
        self._calculate_totals()
        
        return self.data
    
    def _parse_b2b(self):
        """
        Parse B2B (Business to Business) transactions.
        
        These are sales to registered GST dealers.
        Each entry contains:
        - CTIN: Buyer's GSTIN
        - inv: Array of invoices
        """
        b2b_data = self.raw_data.get('b2b', [])
        
        for buyer in b2b_data:
            ctin = buyer.get('ctin', '')
            invoices = buyer.get('inv', [])
            
            for inv in invoices:
                inv_num = inv.get('inum', '')
                inv_date = inv.get('idt', '')
                inv_value = float(inv.get('val', 0))
                
                # Store invoice for audit trail
                self.data.invoices.append({
                    'type': 'B2B',
                    'ctin': ctin,
                    'invoice_num': inv_num,
                    'invoice_date': inv_date,
                    'invoice_value': inv_value
                })
                
                self.data.b2b_invoice_count += 1
                
                # Parse item details
                items = inv.get('itms', [])
                for item in items:
                    item_det = item.get('itm_det', {})
                    
                    # Extract tax values
                    txval = float(item_det.get('txval', 0))
                    igst = float(item_det.get('iamt', 0))
                    cgst = float(item_det.get('camt', 0))
                    sgst = float(item_det.get('samt', 0))
                    cess = float(item_det.get('csamt', 0))
                    
                    # Accumulate B2B totals
                    self.data.b2b_taxable_value += txval
                    self.data.b2b_igst += igst
                    self.data.b2b_cgst += cgst
                    self.data.b2b_sgst += sgst
                    self.data.b2b_cess += cess
    
    def _parse_b2cs(self):
        """
        Parse B2CS (Business to Consumer Small) transactions.
        
        These are sales to unregistered customers or consumers.
        Usually summarized by rate and state.
        """
        b2cs_data = self.raw_data.get('b2cs', [])
        
        for entry in b2cs_data:
            txval = float(entry.get('txval', 0))
            igst = float(entry.get('iamt', 0))
            cgst = float(entry.get('camt', 0)) if 'camt' in entry else 0
            sgst = float(entry.get('samt', 0)) if 'samt' in entry else 0
            cess = float(entry.get('csamt', 0))
            
            self.data.b2cs_taxable_value += txval
            self.data.b2cs_igst += igst
            self.data.b2cs_cgst += cgst
            self.data.b2cs_sgst += sgst
            self.data.b2cs_cess += cess
    
    def _parse_hsn(self):
        """
        Parse HSN (Harmonized System of Nomenclature) summary.
        
        HSN totals should match invoice totals.
        FRAUD FLAG: If HSN totals don't match invoice totals, it indicates
        manipulation at the HSN level.
        """
        hsn_data = self.raw_data.get('hsn', {})
        
        # Parse B2B HSN
        hsn_b2b = hsn_data.get('hsn_b2b', [])
        for item in hsn_b2b:
            self.data.hsn_b2b_taxable += float(item.get('txval', 0))
            self.data.hsn_b2b_igst += float(item.get('iamt', 0))
        
        # Parse B2C HSN
        hsn_b2c = hsn_data.get('hsn_b2c', [])
        for item in hsn_b2c:
            self.data.hsn_b2c_taxable += float(item.get('txval', 0))
            self.data.hsn_b2c_igst += float(item.get('iamt', 0))
        
        # Calculate HSN totals
        self.data.hsn_total_taxable = self.data.hsn_b2b_taxable + self.data.hsn_b2c_taxable
        self.data.hsn_total_igst = self.data.hsn_b2b_igst + self.data.hsn_b2c_igst
    
    def _parse_doc_issue(self):
        """
        Parse document issuance summary.
        
        This tracks how many invoices were issued, cancelled, and net issued.
        FRAUD FLAG: If net_issued doesn't match invoice count, it indicates
        invoice suppression or manipulation.
        """
        doc_issue = self.raw_data.get('doc_issue', {})
        doc_det = doc_issue.get('doc_det', [])
        
        for doc in doc_det:
            docs_list = doc.get('docs', [])
            for d in docs_list:
                self.data.doc_total_issued += int(d.get('totnum', 0))
                self.data.doc_total_cancelled += int(d.get('cancel', 0))
                self.data.doc_net_issued += int(d.get('net_issue', 0))
    
    def _calculate_totals(self):
        """Calculate combined totals across all sections"""
        self.data.total_taxable_value = self.data.b2b_taxable_value + self.data.b2cs_taxable_value
        self.data.total_igst = self.data.b2b_igst + self.data.b2cs_igst
        self.data.total_cgst = self.data.b2b_cgst + self.data.b2cs_cgst
        self.data.total_sgst = self.data.b2b_sgst + self.data.b2cs_sgst
        self.data.total_cess = self.data.b2b_cess + self.data.b2cs_cess


def parse_marg_json(file_path: str) -> MargData:
    """
    Convenience function to parse a Marg JSON file.
    
    Args:
        file_path: Path to the JSON file
        
    Returns:
        MargData: Parsed data structure
    """
    parser = MargJSONParser(file_path)
    return parser.parse()


if __name__ == "__main__":
    # Test with sample file
    import sys
    if len(sys.argv) > 1:
        data = parse_marg_json(sys.argv[1])
        print(f"GSTIN: {data.gstin}")
        print(f"Period: {data.period}")
        print(f"B2B Taxable: {data.b2b_taxable_value}")
        print(f"B2B IGST: {data.b2b_igst}")
        print(f"B2B Invoices: {data.b2b_invoice_count}")
        print(f"B2CS Taxable: {data.b2cs_taxable_value}")
        print(f"B2CS IGST: {data.b2cs_igst}")
        print(f"Total Taxable: {data.total_taxable_value}")
        print(f"Total IGST: {data.total_igst}")
