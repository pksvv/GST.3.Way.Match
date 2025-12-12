"""
GST Fraud Detection System - Report Module

This module contains:
- Excel report generator
- Report formatting utilities
"""

from .report_generator import ExcelReportGenerator, generate_report

__all__ = ['ExcelReportGenerator', 'generate_report']
