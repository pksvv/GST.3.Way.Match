"""
GST Fraud Detection System - Fraud Detection Module

This module contains:
- Fraud detection rules engine
- 3-way reconciliation logic
- Risk classification
"""

from .detector import (
    FraudDetector,
    FraudDetectionResult,
    FraudFlag,
    FraudType,
    RiskLevel,
    ReconciliationResult,
    detect_fraud
)

__all__ = [
    'FraudDetector',
    'FraudDetectionResult',
    'FraudFlag',
    'FraudType',
    'RiskLevel',
    'ReconciliationResult',
    'detect_fraud'
]
