"""Tes bahasa tampilan. Jalankan dengan: python -m unittest"""

import gettext
import tempfile
import unittest
from pathlib import Path

import i18n
import moo2_save as m
import translations as t

DATA = Path(__file__).resolve().parent / "test_data"


class CatalogTests(unittest.TestCase):
    """Gagal berarti teks di kode sudah berubah: jalankan python translations.py."""

    def test_template_matches_the_sources(self):
        self.assertEqual(t.TEMPLATE.read_text(encoding="utf-8"), t.format_po(t.collect()))

    def test_catalogs_match_the_template_and_are_compiled(self):
        texts = t.collect()
        self.assertTrue(t.catalogs())
        for path in t.catalogs():
            with self.subTest(path.parent.parent.name):
                entries = t.read_po(path)
                self.assertEqual(list(entries), ["", *texts])
                self.assertEqual(t.problems(entries), [])
                with path.with_suffix(".mo").open("rb") as file:
                    compiled = gettext.GNUTranslations(file)
                for text in texts:
                    self.assertEqual(compiled.gettext(text), entries[text].text or text)

    def test_english_is_complete(self):
        entries = t.read_po(t.LOCALES / "en" / "LC_MESSAGES" / "editor.po")
        self.assertEqual([text for text, entry in entries.items()
                          if not entry.text or entry.fuzzy], [])

    def test_po_survives_a_round_trip(self):
        texts = {'Kutip " dan \\': ["a.py"], "Dua\nbaris\n": ["a.py", "b.py"], "{x}": ["b.py"]}
        entries = {'Kutip " dan \\': t.Entry('Quote " and \\', ["# catatan"]),
                   "Dua\nbaris\n": t.Entry("Two\nlines\n", fuzzy=True), "{x}": t.Entry("{x}!")}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "editor.po")
            path.write_text(t.format_po(texts, "en", entries), encoding="utf-8")
            read = t.read_po(path)
        self.assertEqual({key: read[key] for key in texts}, entries)
        self.assertEqual(t.format_po(texts, "en", read), t.format_po(texts, "en", entries))
        self.assertNotIn(b"Two", t.format_mo(read))

    def test_wrong_placeholders_are_found(self):
        self.assertTrue(t.problems({"{name} ada": t.Entry("{nama} exists")}))
        self.assertFalse(t.problems({"{count} {kind}": t.Entry("{count} selected")}))


class LanguageTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(i18n.use, i18n.SOURCE_LANGUAGE)

    def test_languages_have_their_own_name(self):
        languages = i18n.languages()
        self.assertEqual(next(iter(languages)), "id")
        self.assertEqual((languages["id"], languages["en"]), ("Bahasa Indonesia", "English"))

    def test_unknown_language_falls_back_to_indonesian(self):
        i18n.use("en")
        for code in ("xx", "../en", None, 5):
            i18n.use(code)
            self.assertEqual(i18n.tr("Simpan"), "Simpan")

    def test_changes_and_errors_follow_the_language(self):
        save = m.Save(DATA / "early.GAM")
        star = next(star for star in save.stars if star.color != m.BLACK_HOLE)
        old, star.name = star.name, "Testing"
        self.assertEqual(save.changes(), [f"Sistem Testing: nama {old} -> Testing"])
        i18n.use("en")
        self.assertEqual(save.changes(), [f"System Testing: name {old} -> Testing"])
        with self.assertRaisesRegex(ValueError, "The name cannot be empty"):
            star.name = ""


if __name__ == "__main__":
    unittest.main()
