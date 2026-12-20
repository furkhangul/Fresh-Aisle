"""Check PO coverage against template.pot and preserve Godot format arguments."""

import argparse
import re
import sys

from catalogue import CATALOGUES, LANGUAGES, read_po

# Godot uses positional argument order. Include widths, precision and escaped percent.
FORMAT = re.compile(r"%%|%[-+0]*(?:\d+|\*)?(?:\.(?:\d+|\*))?[sdioxXfvc]")


def signature(text):
    # A percent sign may precede the number in translation (e.g. Turkish).
    tokens = FORMAT.findall(text)
    return [token for token in tokens if token != "%%"], tokens.count("%%")


def check(directory, languages, verbose=False):
    expected = read_po(directory / "template.pot")
    failed = False
    for language in languages:
        path = directory / f"{language}.po"
        if not path.exists():
            print(f"{language}: missing file {path}")
            failed = True
            continue
        try:
            messages = read_po(path)
        except ValueError as exc:
            print(exc)
            failed = True
            continue
        missing = expected.keys() - messages.keys()
        empty = []
        mismatches = []
        for key in expected:
            if key in missing:
                continue
            value = messages[key]
            if not value.strip():
                empty.append(key)
            elif signature(key) != signature(value):
                mismatches.append(key)
        print(f"{language}: {len(expected)} entries, {len(missing)} missing, "
              f"{len(empty)} untranslated, {len(mismatches)} placeholder mismatches")
        if verbose:
            for key in sorted(missing):
                print(f"  missing {key!r}")
            for key in empty:
                print(f"  untranslated {key!r}")
        for key in mismatches:
            print(f"  placeholders {key!r} -> {messages[key]!r}")
        if missing or empty or mismatches:
            failed = True
    return int(failed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verbose", "-v", action="store_true", help="list missing and empty keys")
    parser.add_argument("languages", nargs="*", help="language codes (default: all)")
    args = parser.parse_args()
    try:
        sys.exit(check(CATALOGUES, args.languages or LANGUAGES, args.verbose))
    except (OSError, ValueError) as error:
        sys.exit(str(error))
