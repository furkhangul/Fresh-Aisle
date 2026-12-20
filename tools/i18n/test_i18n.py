"""Run with python3 -B -m unittest discover -s tools/i18n."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from catalogue import LANGUAGES, header, read_po
from check import check, signature
from extract import data_keys, script_keys, write_catalogues


class ExtractionTests(unittest.TestCase):
    def test_literals_and_comments(self):
        code = '''
# tr("Comment")
var text := 'tr("String")'
var s := tr(
    "Line\\n\\"quoted\\""
)
tr('Level %d') % n
tr(&"Sale!")
tr("Too " + adj)
tr(dynamic)
str("Number")
'''
        self.assertEqual(list(script_keys(code)), [
            ('Line\n"quoted"', 4), ("Level %d", 7), ("Sale!", 8),
        ])

    def test_dynamic_tables(self):
        code = 'const TEMPLATES := {"price": ["Too much for %s."]}\nvar id := "other"'
        self.assertEqual(list(script_keys(code, "review_writer.gd")), [("Too much for %s.", 1)])
        code = 'const DAYS := ["Mon"]\nconst SEASONS := ["Summer"]'
        self.assertEqual(list(script_keys(code, "clock.gd")), [("Mon", 1), ("Summer", 2)])

    def test_json_text_fields(self):
        data = [{"name": "Tea", "id": "tea", "visual": {"label": "TEA"}},
                {"title": "First sale", "description": "Sell one item."},
                {"news": ["Market opens"], "review": {"text": "Great!"}}]
        self.assertEqual(list(data_keys(data)), [
            "Tea", "First sale", "Sell one item.", "Market opens", "Great!",
        ])


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.po = self.directory / "tr.po"

    def test_sync_and_coverage(self):
        refs = {"Total %d": {"test.gd:1"}}
        write_catalogues(refs, self.directory, True)
        for language in LANGUAGES:
            self.assertEqual(read_po(self.directory / f"{language}.po"), {"Total %d": ""})
        self.po.write_text(header("tr") + '\nmsgid "Total %d"\nmsgstr "Toplam %d"\n')
        with redirect_stdout(io.StringIO()):
            self.assertEqual(check(self.directory, ["tr"]), 0)
            self.assertEqual(check(self.directory, ["de"]), 1)
            refs["Open"] = {"test.gd:2"}
            write_catalogues(refs, self.directory, False)
            self.assertEqual(check(self.directory, ["tr"]), 1)
        write_catalogues(refs, self.directory, True)
        before = self.po.read_bytes()
        write_catalogues(refs, self.directory, True)
        self.assertEqual(before, self.po.read_bytes())
        self.assertEqual(read_po(self.po), {"Total %d": "Toplam %d", "Open": ""})

    def test_multiline_fuzzy_and_mismatch(self):
        write_catalogues({"Total %d": set(), "Yes": set()}, self.directory, False)
        self.po.write_text(header("tr") + '''
msgid ""
"Total "
"%d"
msgstr "Toplam %s"

#, fuzzy
msgid "Yes"
msgstr "Evet"
''')
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(check(self.directory, ["tr"]), 1)
        self.assertIn("0 missing, 1 untranslated, 1 placeholder mismatches", output.getvalue())

    def test_placeholders(self):
        self.assertEqual(signature("%.1f%%"), signature("%%%.1f"))
        self.assertNotEqual(signature("%s %d"), signature("%d %s"))
        self.assertNotEqual(signature("%.1f"), signature("%.2f"))
        self.assertNotEqual(signature("%s %s"), signature("%s"))
        self.assertNotEqual(signature("%%s"), signature("%s"))
