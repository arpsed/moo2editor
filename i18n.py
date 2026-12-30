"""Bahasa tampilan, memakai gettext.

Teks asli di kode berbahasa Indonesia. Terjemahannya ada di locale/<kode>/LC_MESSAGES
dan dirawat dengan translations.py.
"""

import gettext
from pathlib import Path

DOMAIN = "editor"
LOCALES = Path(__file__).resolve().parent / "locale"
SOURCE_LANGUAGE = "id"

_active = gettext.NullTranslations()


def N_(text):
    """Tandai teks untuk diterjemahkan nanti, saat ditampilkan dengan tr()."""
    return text


def tr(text, **values):
    """Terjemahkan teks, lalu isi {nama} di dalamnya dengan nilai yang diberikan."""
    if text:  # teks kosong adalah kunci keterangan katalog di gettext
        text = _active.gettext(text)
    return text.format(**values) if values else text


def _load(code):
    return gettext.translation(DOMAIN, LOCALES, [code], fallback=code == SOURCE_LANGUAGE)


def use(code):
    """Pilih bahasa. Bahasa yang tidak tersedia diganti dengan bahasa asli."""
    global _active
    _active = _load(code if code in languages() else SOURCE_LANGUAGE)


def languages():
    """{kode: nama} semua bahasa. Tiap katalog menerjemahkan nama bahasanya sendiri."""
    name = N_("Bahasa Indonesia")
    found = {SOURCE_LANGUAGE: name}
    for path in sorted(LOCALES.glob(f"*/LC_MESSAGES/{DOMAIN}.mo")):
        code = path.parent.parent.name
        found[code] = _load(code).gettext(name)
    return found
