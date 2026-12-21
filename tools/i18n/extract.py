"""Refresh template.pot. Use --sync to append new keys to each translation."""

import argparse
import ast
from collections import defaultdict
import json
import re

from catalogue import CATALOGUES, LANGUAGES, ROOT, header, quote, read_po

# Tokenize strings and comments together so examples inside either are ignored.
TOKEN = re.compile(
    r"""\s+|\#[^\n]*|(?P<string>r?(?P<q>"{3}|'{3}|"|')(?:\\.|(?!(?P=q)).)*?(?P=q))|\w+|.""",
    re.DOTALL,
)
TEXT_FIELDS = {
    "name", "title", "description", "text", "message", "headline", "news",
    "review", "reviews", "hint", "objective", "tooltip", "summary", "label",
}
# These string tables are indexed at runtime before tr() is called. Extract only
# their values, leaving the review categories as internal identifiers.
TABLES = {"clock.gd": {"DAYS", "SEASONS"}, "review_writer.gd": {"TEMPLATES"}}


def script_keys(source, filename=""):
    """Yield the English literal and line for tr("...") calls, including multiline calls."""
    tokens = [m for m in TOKEN.finditer(source)
              if not m[0].isspace() and not m[0].startswith("#")]
    in_table = False
    depth = 0
    for index, call in enumerate(tokens):
        if call[0] == "const" and tokens[index + 1][0] in TABLES.get(filename, ()):
            in_table = True
        if in_table:
            if call[0] in ("[", "{"):
                depth += 1
            elif call[0] in ("]", "}"):
                depth -= 1
                in_table = depth > 0
            elif call["string"] and tokens[index + 1][0] != ":":
                yield ast.literal_eval(call[0]), source.count("\n", 0, call.start()) + 1
            continue
        if call[0] not in ("tr", "translate") or index + 3 >= len(tokens) or tokens[index + 1][0] != "(":
            continue
        arg = index + 2
        if tokens[arg][0] == "&":  # Godot StringName literal.
            arg += 1
        if (arg + 1 < len(tokens) and tokens[arg]["string"]
                and tokens[arg + 1][0] in (")", ",")):
            yield ast.literal_eval(tokens[arg][0]), source.count("\n", 0, call.start()) + 1


def data_keys(value, field=""):
    if isinstance(value, dict):
        for key, child in value.items():
            if key != "visual":  # Baked package artwork, including its label.
                yield from data_keys(child, key)
    elif isinstance(value, list):
        for child in value:
            yield from data_keys(child, field)
    elif isinstance(value, str) and field in TEXT_FIELDS:
        yield value


def collect(root):
    references = defaultdict(set)
    for source in sorted((root / "scripts").rglob("*.gd")):
        for key, line in script_keys(source.read_text(encoding="utf-8"), source.name):
            if key.strip():
                references[key].add(f"{source.relative_to(root)}:{line}")
    for source in sorted((root / "data").glob("*.json")):
        data = json.loads(source.read_text(encoding="utf-8"))
        if source.name == "weather.json":
            for kind in data["kinds"]:
                references[kind.capitalize()].add(str(source.relative_to(root)))
        for key in data_keys(data):
            if key.strip():
                references[key].add(str(source.relative_to(root)))
    return references


def write_catalogues(references, directory, sync):
    directory.mkdir(parents=True, exist_ok=True)
    entries = {key: f'\nmsgid {quote(key)}\nmsgstr ""\n' for key in sorted(references)}
    with (directory / "template.pot").open("w", encoding="utf-8") as template:
        template.write(header())
        for key, entry in entries.items():
            template.write("\n#: " + " ".join(sorted(references[key])) + entry)

    if sync:
        for language in LANGUAGES:
            path = directory / f"{language}.po"
            if not path.exists():
                path.write_text(header(language), encoding="utf-8")
            existing = read_po(path)
            # Preserve translators' formatting, comments, fuzzy flags and work in progress.
            with path.open("a", encoding="utf-8") as output:
                for key, entry in entries.items():
                    if key not in existing:
                        output.write(entry)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sync", action="store_true", help="also append missing PO entries")
    args = parser.parse_args()
    messages = collect(ROOT)
    write_catalogues(messages, CATALOGUES, args.sync)
    print(f"Extracted {len(messages)} unique English strings.")
