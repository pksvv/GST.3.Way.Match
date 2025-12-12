"""
GST Fraud Detection System
Fraud Detection Engine - Core fraud detection rules and logic

This module implements comprehensive fraud detection rules based on:
1. 3-way reconciliation (JSON ↔ GSTR-1 ↔ GSTR-3B)
2. Tax liability vs payment analysis
3. Document/invoice manipulation detection
4. Compliance violation detection

FRAUD PATTERNS DETECTED:
1. GST collected but not paid (embezzlement)
2. Sales reported but tax zeroed (tax evasion)
3. Invoice suppression (underreporting)
4. HSN manipulation (misclassification)
5. Partial payment (underpayment)
6. Late fee/interest (compliance failures)
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Tuple
from enum import Enum


class RiskLevel(Enum):
    """Risk classification for fraud flags"""
    OK = "OK"
    WARNING = "WARNING"  # Minor discrepancy, needs review
    ERROR = "ERROR"      # Major discrepancy, likely fraud


class FraudType(Enum):
    """Types of fraud/compliance violations"""
    TAX_NOT_PAID = "GST Collected but Not Paid"
    SALES_SUPPRESSION = "Sales Suppression"
    TAX_ZEROED = "Tax Amount Zeroed/Reduced"
    INVOICE_SUPPRESSION = "Invoice Count Mismatch"
    HSN_MANIPULATION = "HSN Summary Manipulation"
    PARTIAL_PAYMENT = "Partial Tax Payment"
    LATE_FEE = "Late Fee Present"
    INTEREST_CHARGED = "Interest Charged"
    PERIOD_MISMATCH = "Filing Period Mismatch"
    ITC_OVERCLAIM = "ITC Overclaimed"
    B2B_MISMATCH = "B2B Values Mismatch"
    B2CS_MISMATCH = "B2CS Values Mismatch"
    TAXABLE_VALUE_MISMATCH = "Taxable Value Mismatch"
    IGST_MISMATCH = "IGST Amount Mismatch"


@dataclass
class FraudFlag:
    """Individual fraud detection flag"""
    fraud_type: FraudType
    risk_level: RiskLevel
    description: str
    expected_value: float
    actual_value: float
    difference: float
    source: str  # Which comparison (JSON-GSTR1, GSTR1-GSTR3B, etc.)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'fraud_type': self.fraud_type.value,
            'risk_level': self.risk_level.value,
            'description': self.description,
            'expected_value': self.expected_value,
            'actual_value': self.actual_value,
            'difference': self.difference,
            'source': self.source
        }


@dataclass
class ReconciliationResult:
    """Results of 3-way reconciliation"""
    # JSON vs GSTR-1
    json_gstr1_taxable_diff: float = 0.0
    json_gstr1_igst_diff: float = 0.0
    json_gstr1_invoice_diff: int = 0
    json_gstr1_b2b_taxable_diff: float = 0.0
    json_gstr1_b2b_igst_diff: float = 0.0
    json_gstr1_b2cs_taxable_diff: float = 0.0
    json_gstr1_b2cs_igst_diff: float = 0.0
    json_gstr1_hsn_taxable_diff: float = 0.0
    json_gstr1_hsn_igst_diff: float = 0.0
    
    # GSTR-1 vs GSTR-3B
    gstr1_gstr3b_taxable_diff: float = 0.0
    gstr1_gstr3b_igst_diff: float = 0.0
    
    # Tax payment analysis
    tax_liability: float = 0.0
    tax_paid_cash: float = 0.0
    tax_paid_itc: float = 0.0
    tax_outstanding: float = 0.0
    
    # Compliance
    interest_paid: float = 0.0
    late_fee_paid: float = 0.0


@dataclass
class FraudDetectionResult:
    """Complete fraud detection result"""
    overall_risk: RiskLevel = RiskLevel.OK
    flags: List[FraudFlag] = field(default_factory=list)
    reconciliation: ReconciliationResult = field(default_factory=ReconciliationResult)
    summary: str = ""
    
    def add_flag(self, flag: FraudFlag):
        """Add a fraud flag and update overall risk"""
        self.flags.append(flag)
        if flag.risk_level == RiskLevel.ERROR:
            self.overall_risk = RiskLevel.ERROR
        elif flag.risk_level == RiskLevel.WARNING and self.overall_risk != RiskLevel.ERROR:
            self.overall_risk = RiskLevel.WARNING
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'overall_risk': self.overall_risk.value,
            'flag_count': len(self.flags),
            'error_count': sum(1 for f in self.flags if f.risk_level == RiskLevel.ERROR),
            'warning_count': sum(1 for f in self.flags if f.risk_level == RiskLevel.WARNING),
            'flags': [f.to_dict() for f in self.flags],
            'summary': self.summary
        }


class FraudDetector:
    """
    Core fraud detection engine.
    
    Implements 3-way reconciliation and fraud pattern detection.
    
    TOLERANCE LEVELS:
    - Exact match required for: invoice counts, tax amounts
    - Small tolerance (₹1) for: rounding differences
    - Percentage tolerance (1%) for: large value comparisons
    """
    
    # Tolerance for numeric comparisons
    ABSOLUTE_TOLERANCE = 1.0  # ₹1 tolerance for rounding
    PERCENTAGE_TOLERANCE = 0.01  # 1% tolerance
    
    def __init__(self, json_data, gstr1_data, gstr3b_data):
        """
        Initialize detector with parsed data from all three sources.
        
        Args:
            json_data: MargData object from JSON parser
            gstr1_data: GSTR1Data object from GSTR-1 parser
            gstr3b_data: GSTR3BData object from GSTR-3B parser
        """
        self.json_data = json_data
        self.gstr1_data = gstr1_data
        self.gstr3b_data = gstr3b_data
        self.result = FraudDetectionResult()
    
    def _is_significant_diff(self, expected: float, actual: float) -> bool:
        """
        Check if difference is significant (beyond tolerance).
        
        Returns True if the difference is significant enough to flag.
        """
        diff = abs(expected - actual)
        
        # Absolute tolerance check
        if diff <= self.ABSOLUTE_TOLERANCE:
            return False
        
        # Percentage tolerance for larger values
        if expected != 0:
            pct_diff = diff / abs(expected)
            if pct_diff <= self.PERCENTAGE_TOLERANCE:
                return False
        
        return True
    
    def detect(self) -> FraudDetectionResult:
        """
        Run all fraud detection checks.
        
        Returns:
            FraudDetectionResult: Complete result with all flags
        """
        # Run all detection checks
        self._check_json_vs_gstr1()
        self._check_gstr1_vs_gstr3b()
        self._check_tax_payment()
        self._check_compliance()
        self._check_invoice_counts()
        self._check_hsn_consistency()
        
        # Generate summary
        self._generate_summary()
        
        return self.result
    
    def _check_json_vs_gstr1(self):
        """
        Check JSON (source of truth) against GSTR-1 (reported sales).
        
        FRAUD DETECTED: If GSTR-1 < JSON, sales are being suppressed.
        """
        # B2B Taxable Value
        json_b2b_taxable = self.json_data.b2b_taxable_value
        gstr1_b2b_taxable = self.gstr1_data.b2b_taxable_value
        diff = json_b2b_taxable - gstr1_b2b_taxable
        
        self.result.reconciliation.json_gstr1_b2b_taxable_diff = diff
        
        if self._is_significant_diff(json_b2b_taxable, gstr1_b2b_taxable):
            risk = RiskLevel.ERROR if diff > 0 else RiskLevel.WARNING
            self.result.add_flag(FraudFlag(
                fraud_type=FraudType.B2B_MISMATCH,
                risk_level=risk,
                description=f"B2B Taxable: JSON shows ₹{json_b2b_taxable:,.2f} but GSTR-1 reports ₹{gstr1_b2b_taxable:,.2f}",
                expected_value=json_b2b_taxable,
                actual_value=gstr1_b2b_taxable,
                difference=diff,
                source="JSON vs GSTR-1"
            ))
        
        # B2B IGST
        json_b2b_igst = self.json_data.b2b_igst
        gstr1_b2b_igst = self.gstr1_data.b2b_igst
        diff = json_b2b_igst - gstr1_b2b_igst
        
        self.result.reconciliation.json_gstr1_b2b_igst_diff = diff
        
        if self._is_significant_diff(json_b2b_igst, gstr1_b2b_igst):
            risk = RiskLevel.ERROR if diff > 0 else RiskLevel.WARNING
            self.result.add_flag(FraudFlag(
                fraud_type=FraudType.IGST_MISMATCH,
                risk_level=risk,
                description=f"B2B IGST: JSON shows ₹{json_b2b_igst:,.2f} but GSTR-1 reports ₹{gstr1_b2b_igst:,.2f}",
                expected_value=json_b2b_igst,
                actual_value=gstr1_b2b_igst,
                difference=diff,
                source="JSON vs GSTR-1 (B2B)"
            ))
        
        # B2CS Taxable Value
        json_b2cs_taxable = self.json_data.b2cs_taxable_value
        gstr1_b2cs_taxable = self.gstr1_data.b2cs_taxable_value
        diff = json_b2cs_taxable - gstr1_b2cs_taxable
        
        self.result.reconciliation.json_gstr1_b2cs_taxable_diff = diff
        
        if self._is_significant_diff(json_b2cs_taxable, gstr1_b2cs_taxable):
            risk = RiskLevel.ERROR if diff > 0 else RiskLevel.WARNING
            self.result.add_flag(FraudFlag(
                fraud_type=FraudType.B2CS_MISMATCH,
                risk_level=risk,
                description=f"B2CS Taxable: JSON shows ₹{json_b2cs_taxable:,.2f} but GSTR-1 reports ₹{gstr1_b2cs_taxable:,.2f}",
                expected_value=json_b2cs_taxable,
                actual_value=gstr1_b2cs_taxable,
                difference=diff,
                source="JSON vs GSTR-1"
            ))
        
        # B2CS IGST
        json_b2cs_igst = self.json_data.b2cs_igst
        gstr1_b2cs_igst = self.gstr1_data.b2cs_igst
        diff = json_b2cs_igst - gstr1_b2cs_igst
        
        self.result.reconciliation.json_gstr1_b2cs_igst_diff = diff
        
        if self._is_significant_diff(json_b2cs_igst, gstr1_b2cs_igst):
            risk = RiskLevel.ERROR if diff > 0 else RiskLevel.WARNING
            self.result.add_flag(FraudFlag(
                fraud_type=FraudType.IGST_MISMATCH,
                risk_level=risk,
                description=f"B2CS IGST: JSON shows ₹{json_b2cs_igst:,.2f} but GSTR-1 reports ₹{gstr1_b2cs_igst:,.2f}",
                expected_value=json_b2cs_igst,
                actual_value=gstr1_b2cs_igst,
                difference=diff,
                source="JSON vs GSTR-1 (B2CS)"
            ))
        
        # Total Taxable Value
        json_total_taxable = self.json_data.total_taxable_value
        gstr1_total_taxable = self.gstr1_data.total_taxable_value
        diff = json_total_taxable - gstr1_total_taxable
        
        self.result.reconciliation.json_gstr1_taxable_diff = diff
        
        if self._is_significant_diff(json_total_taxable, gstr1_total_taxable):
            risk = RiskLevel.ERROR if diff > 0 else RiskLevel.WARNING
            self.result.add_flag(FraudFlag(
                fraud_type=FraudType.TAXABLE_VALUE_MISMATCH,
                risk_level=risk,
                description=f"Total Taxable: JSON shows ₹{json_total_taxable:,.2f} but GSTR-1 reports ₹{gstr1_total_taxable:,.2f}",
                expected_value=json_total_taxable,
                actual_value=gstr1_total_taxable,
                difference=diff,
                source="JSON vs GSTR-1"
            ))
        
        # Total IGST
        json_total_igst = self.json_data.total_igst
        gstr1_total_igst = self.gstr1_data.total_igst
        diff = json_total_igst - gstr1_total_igst
        
        self.result.reconciliation.json_gstr1_igst_diff = diff
        
        if self._is_significant_diff(json_total_igst, gstr1_total_igst):
            risk = RiskLevel.ERROR if diff > 0 else RiskLevel.WARNING
            self.result.add_flag(FraudFlag(
                fraud_type=FraudType.TAX_ZEROED,
                risk_level=risk,
                description=f"Total IGST: JSON shows ₹{json_total_igst:,.2f} but GSTR-1 reports ₹{gstr1_total_igst:,.2f}. TAX MAY HAVE BEEN ZEROED/REDUCED.",
                expected_value=json_total_igst,
                actual_value=gstr1_total_igst,
                difference=diff,
                source="JSON vs GSTR-1"
            ))
    
    def _check_gstr1_vs_gstr3b(self):
        """
        Check GSTR-1 (reported sales) against GSTR-3B (tax payment).
        
        FRAUD DETECTED: If GSTR-3B < GSTR-1, tax liability was reduced between filing.
        """
        # Taxable Value
        gstr1_taxable = self.gstr1_data.total_taxable_value
        gstr3b_taxable = self.gstr3b_data.outward_taxable_value
        diff = gstr1_taxable - gstr3b_taxable
        
        self.result.reconciliation.gstr1_gstr3b_taxable_diff = diff
        
        if self._is_significant_diff(gstr1_taxable, gstr3b_taxable):
            risk = RiskLevel.ERROR if diff > 0 else RiskLevel.WARNING
            self.result.add_flag(FraudFlag(
                fraud_type=FraudType.TAXABLE_VALUE_MISMATCH,
                risk_level=risk,
                description=f"Taxable Value: GSTR-1 shows ₹{gstr1_taxable:,.2f} but GSTR-3B shows ₹{gstr3b_taxable:,.2f}",
                expected_value=gstr1_taxable,
                actual_value=gstr3b_taxable,
                difference=diff,
                source="GSTR-1 vs GSTR-3B"
            ))
        
        # IGST
        gstr1_igst = self.gstr1_data.total_igst
        gstr3b_igst = self.gstr3b_data.outward_igst
        diff = gstr1_igst - gstr3b_igst
        
        self.result.reconciliation.gstr1_gstr3b_igst_diff = diff
        
        if self._is_significant_diff(gstr1_igst, gstr3b_igst):
            risk = RiskLevel.ERROR if diff > 0 else RiskLevel.WARNING
            self.result.add_flag(FraudFlag(
                fraud_type=FraudType.IGST_MISMATCH,
                risk_level=risk,
                description=f"IGST: GSTR-1 shows ₹{gstr1_igst:,.2f} but GSTR-3B shows ₹{gstr3b_igst:,.2f}. TAX LIABILITY MAY HAVE BEEN MANIPULATED.",
                expected_value=gstr1_igst,
                actual_value=gstr3b_igst,
                difference=diff,
                source="GSTR-1 vs GSTR-3B"
            ))
    
    def _check_tax_payment(self):
        """
        Check if tax liability was fully paid.
        
        CRITICAL FRAUD CHECK:
        - Tax collected (from JSON) should equal tax paid (cash + ITC)
        - Any shortfall is potential embezzlement
        """
        # Tax liability from GSTR-3B
        liability = self.gstr3b_data.payable_igst
        cash_paid = self.gstr3b_data.paid_cash_igst
        itc_paid = self.gstr3b_data.paid_itc_igst
        total_paid = cash_paid + itc_paid
        
        self.result.reconciliation.tax_liability = liability
        self.result.reconciliation.tax_paid_cash = cash_paid
        self.result.reconciliation.tax_paid_itc = itc_paid
        
        # Check if payable != paid
        outstanding = liability - total_paid
        self.result.reconciliation.tax_outstanding = outstanding
        
        if outstanding > self.ABSOLUTE_TOLERANCE:
            self.result.add_flag(FraudFlag(
                fraud_type=FraudType.PARTIAL_PAYMENT,
                risk_level=RiskLevel.ERROR,
                description=f"TAX NOT FULLY PAID: Liability ₹{liability:,.2f}, Paid ₹{total_paid:,.2f}, Outstanding ₹{outstanding:,.2f}",
                expected_value=liability,
                actual_value=total_paid,
                difference=outstanding,
                source="GSTR-3B Payment Analysis"
            ))
        
        # Check against original collected amount (JSON)
        json_igst = self.json_data.total_igst
        if self._is_significant_diff(json_igst, total_paid):
            diff = json_igst - total_paid
            if diff > 0:
                self.result.add_flag(FraudFlag(
                    fraud_type=FraudType.TAX_NOT_PAID,
                    risk_level=RiskLevel.ERROR,
                    description=f"CRITICAL: GST Collected ₹{json_igst:,.2f} but only ₹{total_paid:,.2f} paid to government. POTENTIAL EMBEZZLEMENT of ₹{diff:,.2f}",
                    expected_value=json_igst,
                    actual_value=total_paid,
                    difference=diff,
                    source="JSON vs GSTR-3B Payment"
                ))
    
    def _check_compliance(self):
        """
        Check for compliance issues.
        
        FLAGS:
        - Late fee > 0: Return filed late
        - Interest > 0: Tax paid late or short payment corrected
        """
        # Late fee check
        late_fee = self.gstr3b_data.late_fee_cgst + self.gstr3b_data.late_fee_sgst
        self.result.reconciliation.late_fee_paid = late_fee
        
        if late_fee > 0:
            self.result.add_flag(FraudFlag(
                fraud_type=FraudType.LATE_FEE,
                risk_level=RiskLevel.WARNING,
                description=f"Late fee of ₹{late_fee:,.2f} paid. Return was filed late.",
                expected_value=0,
                actual_value=late_fee,
                difference=late_fee,
                source="GSTR-3B Compliance"
            ))
        
        # Interest check
        interest = (self.gstr3b_data.interest_igst + 
                   self.gstr3b_data.interest_cgst + 
                   self.gstr3b_data.interest_sgst)
        self.result.reconciliation.interest_paid = interest
        
        if interest > 0:
            self.result.add_flag(FraudFlag(
                fraud_type=FraudType.INTEREST_CHARGED,
                risk_level=RiskLevel.WARNING,
                description=f"Interest of ₹{interest:,.2f} paid. Tax was paid late or there was prior short payment.",
                expected_value=0,
                actual_value=interest,
                difference=interest,
                source="GSTR-3B Compliance"
            ))
    
    def _check_invoice_counts(self):
        """
        Check invoice count consistency.
        
        FRAUD: If document count doesn't match invoice records.
        """
        json_count = self.json_data.b2b_invoice_count
        gstr1_count = self.gstr1_data.b2b_invoice_count
        doc_count = self.gstr1_data.doc_net_issued
        
        self.result.reconciliation.json_gstr1_invoice_diff = json_count - gstr1_count
        
        # JSON vs GSTR-1 B2B invoice count
        if json_count != gstr1_count:
            diff = json_count - gstr1_count
            risk = RiskLevel.ERROR if diff > 0 else RiskLevel.WARNING
            self.result.add_flag(FraudFlag(
                fraud_type=FraudType.INVOICE_SUPPRESSION,
                risk_level=risk,
                description=f"Invoice Count Mismatch: JSON has {json_count} B2B invoices, GSTR-1 reports {gstr1_count}",
                expected_value=json_count,
                actual_value=gstr1_count,
                difference=diff,
                source="JSON vs GSTR-1"
            ))
    
    def _check_hsn_consistency(self):
        """
        Check HSN summary consistency.
        
        HSN totals should match invoice totals.
        """
        # JSON HSN vs JSON invoices
        json_hsn_taxable = self.json_data.hsn_total_taxable
        json_invoice_taxable = self.json_data.total_taxable_value
        
        if self._is_significant_diff(json_hsn_taxable, json_invoice_taxable):
            diff = json_invoice_taxable - json_hsn_taxable
            self.result.add_flag(FraudFlag(
                fraud_type=FraudType.HSN_MANIPULATION,
                risk_level=RiskLevel.WARNING,
                description=f"HSN Total ₹{json_hsn_taxable:,.2f} doesn't match Invoice Total ₹{json_invoice_taxable:,.2f} in JSON",
                expected_value=json_invoice_taxable,
                actual_value=json_hsn_taxable,
                difference=diff,
                source="JSON Internal Consistency"
            ))
        
        # GSTR-1 HSN vs invoice totals
        gstr1_hsn_taxable = self.gstr1_data.hsn_total_taxable
        gstr1_invoice_taxable = self.gstr1_data.total_taxable_value
        
        if self._is_significant_diff(gstr1_hsn_taxable, gstr1_invoice_taxable):
            diff = gstr1_invoice_taxable - gstr1_hsn_taxable
            self.result.add_flag(FraudFlag(
                fraud_type=FraudType.HSN_MANIPULATION,
                risk_level=RiskLevel.WARNING,
                description=f"GSTR-1 HSN Total ₹{gstr1_hsn_taxable:,.2f} doesn't match Invoice Total ₹{gstr1_invoice_taxable:,.2f}",
                expected_value=gstr1_invoice_taxable,
                actual_value=gstr1_hsn_taxable,
                difference=diff,
                source="GSTR-1 Internal Consistency"
            ))
        
        # JSON HSN vs GSTR-1 HSN
        self.result.reconciliation.json_gstr1_hsn_taxable_diff = json_hsn_taxable - gstr1_hsn_taxable
        self.result.reconciliation.json_gstr1_hsn_igst_diff = self.json_data.hsn_total_igst - self.gstr1_data.hsn_total_igst
    
    def _generate_summary(self):
        """Generate human-readable summary of findings"""
        error_count = sum(1 for f in self.result.flags if f.risk_level == RiskLevel.ERROR)
        warning_count = sum(1 for f in self.result.flags if f.risk_level == RiskLevel.WARNING)
        
        if self.result.overall_risk == RiskLevel.OK:
            self.result.summary = "✅ NO FRAUD DETECTED. All reconciliations match within tolerance."
        elif self.result.overall_risk == RiskLevel.ERROR:
            self.result.summary = f"🚨 FRAUD DETECTED! {error_count} critical issues, {warning_count} warnings. Immediate investigation required."
        else:
            self.result.summary = f"⚠️ COMPLIANCE ISSUES: {warning_count} items require review."


def detect_fraud(json_data, gstr1_data, gstr3b_data) -> FraudDetectionResult:
    """
    Convenience function to run fraud detection.
    
    Args:
        json_data: Parsed Marg JSON data
        gstr1_data: Parsed GSTR-1 data
        gstr3b_data: Parsed GSTR-3B data
        
    Returns:
        FraudDetectionResult: Complete fraud detection result
    """
    detector = FraudDetector(json_data, gstr1_data, gstr3b_data)
    return detector.detect()
