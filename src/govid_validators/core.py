"""Validators. Standard library only."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional

KINDS = ("npi", "cage", "uei", "usdot")

# CAGE, NCAGE and UEI never use the letters I and O (they look like 1 and 0).
_ALNUM_NO_IO = "0-9A-HJ-NP-Z"


@dataclass
class Result:
    kind: str
    input: str
    value: str
    valid: bool
    errors: List[str] = field(default_factory=list)
    info: Dict[str, str] = field(default_factory=dict)

    def __bool__(self) -> bool:  # lets you write `if validate_npi(x):`
        return self.valid

    def to_dict(self) -> dict:
        return asdict(self)


def _clean(raw: object) -> str:
    text = "" if raw is None else str(raw)
    return re.sub(r"[\s\-]", "", text).upper()


# ---------------------------------------------------------------- NPI

_NPI_PREFIX = "80840"  # ISO card issuer prefix CMS uses for the NPI check digit


def npi_check_digit(first_nine: str) -> int:
    """Return the check digit for the first 9 digits of an NPI.

    CMS computes it with the Luhn formula over "80840" + the 9 digits, which is
    the same as adding the constant 24 to the Luhn sum of the 9 digits alone.
    """
    if not re.fullmatch(r"\d{9}", first_nine or ""):
        raise ValueError("first_nine must be exactly 9 digits")
    total = 0
    # Walk right to left over prefix + 9 digits; the (missing) check digit sits
    # to the right, so the rightmost given digit is doubled.
    digits = _NPI_PREFIX + first_nine
    for pos, ch in enumerate(reversed(digits)):
        d = int(ch)
        if pos % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return (10 - total % 10) % 10


def validate_npi(raw: object) -> Result:
    original = "" if raw is None else str(raw)
    value = _clean(raw)
    if value.startswith(_NPI_PREFIX) and len(value) == 15:
        value = value[len(_NPI_PREFIX):]  # card form 80840 + NPI
    errors: List[str] = []
    info: Dict[str, str] = {}
    if not value:
        errors.append("empty")
    elif not value.isdigit():
        errors.append("NPI must contain digits only")
    elif len(value) != 10:
        errors.append("NPI must be 10 digits, got %d" % len(value))
    else:
        if value[0] not in "12":
            errors.append("NPI must start with 1 or 2")
        expected = npi_check_digit(value[:9])
        if int(value[9]) != expected:
            errors.append("check digit is %s, expected %d" % (value[9], expected))
    return Result("npi", original, value, not errors, errors, info)


# ---------------------------------------------------------------- CAGE / NCAGE

_US_CAGE = re.compile(r"^[0-9][%s]{3}[0-9]$" % _ALNUM_NO_IO)
_NCAGE = re.compile(r"^[A-HJ-NP-Z][%s]{4}$" % _ALNUM_NO_IO)


def validate_cage(raw: object) -> Result:
    original = "" if raw is None else str(raw)
    value = _clean(raw)
    errors: List[str] = []
    info: Dict[str, str] = {}
    if not value:
        errors.append("empty")
    elif len(value) != 5:
        errors.append("CAGE code must be 5 characters, got %d" % len(value))
    elif not value.isalnum() or not value.isascii():
        errors.append("CAGE code must be letters and digits only")
    elif "I" in value or "O" in value:
        errors.append("CAGE codes never use the letters I or O")
    elif _US_CAGE.match(value):
        info["type"] = "US CAGE"
    elif _NCAGE.match(value):
        info["type"] = "NCAGE (assigned outside the US)"
    else:
        errors.append("US CAGE codes start and end with a digit; NCAGE codes start with a letter")
    return Result("cage", original, value, not errors, errors, info)


# ---------------------------------------------------------------- UEI

_UEI = re.compile(r"^[1-9A-HJ-NP-Z][%s]{11}$" % _ALNUM_NO_IO)


def validate_uei(raw: object) -> Result:
    """Format check for the 12 character SAM.gov Unique Entity ID.

    Rules checked: 12 characters, digits and letters without I and O, does not
    start with 0, and no run of 9 digits (so it cannot be mistaken for a DUNS
    number or a TIN). The 12th character is a check character whose formula
    GSA does not publish, so it is not verified here.
    """
    original = "" if raw is None else str(raw)
    value = _clean(raw)
    errors: List[str] = []
    if not value:
        errors.append("empty")
    elif len(value) != 12:
        errors.append("UEI must be 12 characters, got %d" % len(value))
    elif not value.isalnum() or not value.isascii():
        errors.append("UEI must be letters and digits only")
    elif "I" in value or "O" in value:
        errors.append("UEI never uses the letters I or O")
    elif value[0] == "0":
        errors.append("UEI never starts with 0")
    elif re.search(r"\d{9}", value):
        errors.append("UEI never contains 9 digits in a row")
    elif not _UEI.match(value):
        errors.append("not a UEI")
    return Result("uei", original, value, not errors, errors, {})


# ---------------------------------------------------------------- USDOT

_DOT_PREFIX = re.compile(r"^(US)?DOT(NO\.?|NUMBER|#|:)?", re.I)
USDOT_MAX = 99_999_999


def validate_usdot(raw: object, max_value: Optional[int] = None) -> Result:
    """Format check for a USDOT number: 1 to 8 digits, greater than zero.

    Prefixes like "USDOT", "DOT#" and "USDOT No." are stripped, as are leading
    zeros. Pass max_value to reject numbers above the highest one you expect
    to exist (for example the latest number you have seen in a census file).
    """
    original = "" if raw is None else str(raw)
    value = _DOT_PREFIX.sub("", _clean(raw))
    value = value.lstrip("#:.")
    errors: List[str] = []
    if not value:
        errors.append("empty")
    elif not value.isdigit():
        errors.append("USDOT number must contain digits only")
    else:
        stripped = value.lstrip("0") or "0"
        if len(stripped) > 8:
            errors.append("USDOT number has at most 8 digits, got %d" % len(stripped))
        else:
            number = int(stripped)
            if number <= 0:
                errors.append("USDOT number must be greater than 0")
            elif max_value is not None and number > max_value:
                errors.append("USDOT number is above %d" % max_value)
        value = stripped
    return Result("usdot", original, value, not errors, errors, {})


# ---------------------------------------------------------------- dispatch

_VALIDATORS = {
    "npi": validate_npi,
    "cage": validate_cage,
    "ncage": validate_cage,
    "uei": validate_uei,
    "usdot": validate_usdot,
    "dot": validate_usdot,
}


def validate(kind: str, raw: object) -> Result:
    try:
        fn = _VALIDATORS[kind.lower()]
    except KeyError:
        raise ValueError("unknown kind %r, use one of %s" % (kind, ", ".join(KINDS)))
    return fn(raw)


def detect(raw: object) -> List[Result]:
    """Run every validator that could apply and return the ones that pass.

    The guess is by shape: 10 digits is tried as NPI, 5 characters as CAGE,
    12 characters as UEI, up to 8 digits (or a DOT prefix) as USDOT. A short
    number can be a valid USDOT and a valid CAGE at the same time, so more
    than one result can come back.
    """
    value = _clean(raw)
    candidates: List[Result] = []
    if re.fullmatch(r"\d{10}|80840\d{10}", value):
        candidates.append(validate_npi(raw))
    if len(value) == 5:
        candidates.append(validate_cage(raw))
    if len(value) == 12:
        candidates.append(validate_uei(raw))
    if _DOT_PREFIX.match(value) or re.fullmatch(r"\d{1,8}", value):
        candidates.append(validate_usdot(raw))
    return [r for r in candidates if r.valid]
