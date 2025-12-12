"""
GST Fraud Detection System - Parsers Module

This module contains parsers for:
- Marg JSON exports (source of truth)
- GSTR-1 PDF returns (reported sales)
- GSTR-3B PDF returns (tax payments)
"""

from .json_parser import MargJSONParser, MargData, parse_marg_json
from .gstr1_parser import GSTR1Parser, GSTR1Data, parse_gstr1_pdf
from .gstr3b_parser import GSTR3BParser, GSTR3BData, parse_gstr3b_pdf

__all__ = [
    'MargJSONParser', 'MargData', 'parse_marg_json',
    'GSTR1Parser', 'GSTR1Data', 'parse_gstr1_pdf',
    'GSTR3BParser', 'GSTR3BData', 'parse_gstr3b_pdf'
]
