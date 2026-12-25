"""Command line interface: govid-validate."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from typing import Iterable, List, Optional

from . import __version__
from .core import KINDS, Result, detect, validate

EPILOG = """examples:
  govid-validate npi 1234567893
  govid-validate cage 81205 1ABC2
  govid-validate auto 1245319599 81205 "USDOT 1234567"
  govid-validate npi --csv providers.csv --column npi --json
  cat ids.txt | govid-validate uei -
"""


def _read_values(args: argparse.Namespace) -> Iterable[str]:
    if args.csv:
        with open(args.csv, newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if args.column not in (reader.fieldnames or []):
                raise SystemExit("column %r not found in %s (have: %s)" % (
                    args.column, args.csv, ", ".join(reader.fieldnames or [])))
            for row in reader:
                yield row.get(args.column) or ""
        return
    for v in args.values:
        if v == "-":
            for line in sys.stdin:
                line = line.strip()
                if line:
                    yield line
        else:
            yield v


def _check(kind: str, value: str) -> Result:
    if kind == "auto":
        hits = detect(value)
        if hits:
            first = hits[0]
            if len(hits) > 1:
                first.info["also_valid_as"] = ", ".join(h.kind for h in hits[1:])
            return first
        return Result("unknown", value, value.strip(), False, ["does not match NPI, CAGE, UEI or USDOT format"], {})
    return validate(kind, value)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="govid-validate",
        description="Offline format check for NPI, CAGE/NCAGE, UEI and USDOT numbers.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("kind", choices=list(KINDS) + ["auto"], help="identifier type, or auto to guess")
    parser.add_argument("values", nargs="*", help="values to check, - reads one per line from stdin")
    parser.add_argument("--csv", help="read values from this CSV file")
    parser.add_argument("--column", default=None, help="CSV column with the values (default: the kind name)")
    parser.add_argument("--json", action="store_true", help="print JSON lines instead of a table")
    parser.add_argument("--invalid-only", action="store_true", help="print only values that fail")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = parser.parse_args(argv)
    if args.csv and not args.column:
        args.column = args.kind
    if not args.csv and not args.values:
        parser.error("give values, - for stdin, or --csv FILE")

    bad = 0
    total = 0
    for raw in _read_values(args):
        total += 1
        res = _check(args.kind, raw)
        if not res.valid:
            bad += 1
        if args.invalid_only and res.valid:
            continue
        if args.json:
            print(json.dumps(res.to_dict(), ensure_ascii=False))
        else:
            status = "ok " if res.valid else "BAD"
            detail = "; ".join(res.errors) or ", ".join("%s: %s" % kv for kv in res.info.items())
            print("%s  %-6s %-16s %s" % (status, res.kind, res.value or raw, detail))
    if not args.json:
        print("%d checked, %d invalid" % (total, bad), file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
