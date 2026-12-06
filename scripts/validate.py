#!/usr/bin/env python3
"""Fail closed: check the data files before the workflow commits them.

Checks every resource in datapackage.json:
  - the file exists and has no HTML / error-page text
  - it parses as CSV and its header equals the schema's field names
  - every row has 2 fields, a valid date (key) and a number or empty price
  - dates are unique and sorted
  - the row count is at least MIN_ROWS and at least FLOOR of the row count
    in the baseline git ref (default HEAD, the last committed data)
  - no date is in the future
  - no date in the baseline has disappeared (history must not shrink), and
    the latest date has not gone backwards

The baseline is read with git from the current directory, so run it from the
repo (--root may point elsewhere, e.g. at files extracted from another
commit). A baseline ref that does not exist is an error; pass
--baseline-ref '' to skip the baseline checks deliberately.

To repair a bad date in the committed history, fix the file by hand and
commit it: the next run compares against that commit.

Exits non-zero on any failure, so the workflow step goes red and nothing is
committed.

usage: python3 scripts/validate.py [--root DIR] [--baseline-ref REF]
"""
import argparse
import csv
import datetime
import io
import json
import re
import subprocess
import sys
from pathlib import Path

FLOOR = 0.9  # new row count must be >= 90% of the baseline's
MAX_REMOVED = 0  # dates that may disappear from the baseline: none

# Absolute minimums, in case the baseline itself is bad.
MIN_ROWS = {
    "daily": 7400,
    "monthly": 350,
    "monthly-processed": 350,
}

# Date format of the key (first) field, per schema type.
DATE_FORMATS = {"date": "%Y-%m-%d", "yearmonth": "%Y-%m"}

# Text that means a server error page was saved as data.
BAD_CONTENT = re.compile(
    r"error code|<html|<!doctype|<body|access denied|too many requests|rate limit",
    re.IGNORECASE,
)


def ref_exists(ref):
    return subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
        capture_output=True,
    ).returncode == 0


def baseline_text(ref, path):
    try:
        return subprocess.run(
            ["git", "show", f"{ref}:{path}"],
            capture_output=True, text=True, check=True,
        ).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def data_rows(text):
    rows = list(csv.reader(io.StringIO(text)))
    return [r for r in rows[1:] if r]


def check_resource(res, root, ref):
    name, path = res["name"], res["path"]
    schema = res["schema"]["fields"]
    fields = [f["name"] for f in schema]
    datefmt = DATE_FORMATS[schema[0]["type"]]
    errors = []
    file = root / path
    if not file.is_file():
        return [f"{path}: missing"]
    text = file.read_text(encoding="utf-8")

    if "﻿" in text:
        errors.append(f"{path}: contains a byte order mark")
    m = BAD_CONTENT.search(text)
    if m:
        errors.append(f"{path}: looks like an error page (found {m.group(0)!r})")

    rows = list(csv.reader(io.StringIO(text)))
    if not rows or rows[0] != fields:
        errors.append(f"{path}: header {rows[0] if rows else None} != schema {fields}")
        return errors
    body = [r for r in rows[1:] if r]

    today = datetime.datetime.now(datetime.timezone.utc).date()
    latest = (today + datetime.timedelta(days=1)).strftime(datefmt)
    keys = []
    for i, row in enumerate(body, start=2):
        if len(row) != len(fields):
            errors.append(f"{path}:{i}: {len(row)} fields, expected {len(fields)}")
        else:
            try:
                datetime.datetime.strptime(row[0], datefmt)
                if row[0] > latest:
                    errors.append(f"{path}:{i}: date {row[0]} is in the future")
            except ValueError:
                errors.append(f"{path}:{i}: bad date {row[0]!r}")
            if row[1]:
                try:
                    float(row[1])
                except ValueError:
                    errors.append(f"{path}:{i}: bad price {row[1]!r}")
            keys.append(row[0])
        if len(errors) > 20:
            errors.append(f"{path}: too many errors, stopping")
            return errors

    key = fields[0]
    seen, dups = set(), set()
    for k in keys:
        (dups if k in seen else seen).add(k)
    if dups:
        errors.append(f"{path}: duplicate {key}: {sorted(dups)[:10]}")
    if keys != sorted(keys):
        errors.append(f"{path}: {key} not sorted")

    n = len(body)
    minimum = MIN_ROWS.get(name, 1)
    if n < minimum:
        errors.append(f"{path}: {n} rows, minimum is {minimum}")
    base = baseline_text(ref, path) if ref else None
    if base is not None:
        brows = data_rows(base)
        b = len(brows)
        if n < FLOOR * b:
            errors.append(f"{path}: {n} rows, below {FLOOR:.0%} of {b} in {ref}")
        old = {r[0] for r in brows}
        removed = sorted(old - seen)
        if removed:
            print(f"     {path}: {len(removed)} {key} values removed since {ref}: {removed[:10]}")
        if len(removed) > MAX_REMOVED * len(old):
            errors.append(f"{path}: {len(removed)} of {len(old)} {key} values removed since {ref} (history must not shrink)")
        if old and keys and max(keys) < max(old):
            errors.append(f"{path}: latest {key} {max(keys)} is older than {max(old)} in {ref}")
    else:
        b = "n/a"

    print(f"{'FAIL' if errors else 'ok  '} {path}: {n} rows (baseline {b})")
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".", help="directory holding datapackage.json and data/")
    ap.add_argument("--baseline-ref", default="HEAD", help="git ref to compare against ('' to skip)")
    args = ap.parse_args()
    root = Path(args.root)
    if args.baseline_ref and not ref_exists(args.baseline_ref):
        print(f"Validation FAILED: baseline ref {args.baseline_ref!r} not found", file=sys.stderr)
        return 1
    pkg = json.loads((root / "datapackage.json").read_text(encoding="utf-8"))

    errors = []
    for res in pkg["resources"]:
        errors += check_resource(res, root, args.baseline_ref)
    if errors:
        print("\nValidation FAILED, not committing:", file=sys.stderr)
        for e in errors:
            print(f"  {e}", file=sys.stderr)
        return 1
    print("Validation passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
