"""Fresh Aisle's singular, context-free gettext catalogues (no dependencies)."""

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOGUES = ROOT / "i18n"
LANGUAGES = ("tr", "de", "fr", "es", "it", "pt_BR", "ru", "ja", "zh_CN", "ko")


def quote(text):
    return json.dumps(text, ensure_ascii=False)


def header(language=""):
    return (
        'msgid ""\nmsgstr ""\n'
        f'"Language: {language}\\n"\n'
        '"MIME-Version: 1.0\\n"\n'
        '"Content-Type: text/plain; charset=UTF-8\\n"\n'
        '"Content-Transfer-Encoding: 8bit\\n"\n'
    )


def read_po(path):
    """Return msgid -> msgstr. Fuzzy entries need review and count as empty."""
    messages = {}
    entry = {}
    fuzzy = False
    field = None

    def finish():
        if entry:
            if set(entry) != {"msgid", "msgstr"}:
                raise ValueError(f"{path}:{number}: incomplete PO entry")
            key = entry["msgid"]
            if key in messages:
                raise ValueError(f"{path}:{number}: duplicate msgid {key!r}")
            messages[key] = "" if fuzzy else entry["msgstr"]
            entry.clear()

    lines = path.read_text(encoding="utf-8-sig").splitlines()
    for number, line in enumerate(lines + [""], 1):
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("msgid "):
            if entry:
                finish()
                fuzzy = False
            field = None
            if not line or line.startswith("#"):
                if line.startswith("#,") and "fuzzy" in line[2:].replace(",", " ").split():
                    fuzzy = True
                continue
        if line.startswith(("msgid ", "msgstr ")):
            field, line = line.split(None, 1)
            if field in entry:
                raise ValueError(f"{path}:{number}: duplicate {field}")
            entry[field] = ""
        if not field or not line.startswith('"'):
            raise ValueError(f"{path}:{number}: unsupported PO syntax {line!r}")
        try:
            entry[field] += ast.literal_eval(line)
        except (SyntaxError, ValueError) as exc:
            raise ValueError(f"{path}:{number}: invalid PO string {line!r}") from exc

    messages.pop("", None)  # Metadata, never a game string.
    return messages
