"""Offline format checks for US government identifiers: NPI, CAGE/NCAGE, UEI and USDOT.

Every check works on the string alone. Nothing here contacts a registry, so a
number that passes is well formed, not necessarily issued or active.
"""

from .core import (
    Result,
    detect,
    npi_check_digit,
    validate,
    validate_cage,
    validate_npi,
    validate_uei,
    validate_usdot,
    KINDS,
)

__all__ = [
    "Result",
    "detect",
    "npi_check_digit",
    "validate",
    "validate_cage",
    "validate_npi",
    "validate_uei",
    "validate_usdot",
    "KINDS",
]

__version__ = "1.0.0"
