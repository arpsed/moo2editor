"""Rawat katalog bahasa di folder locale. Cukup memakai Python, tanpa alat gettext.

    python translations.py          perbarui editor.pot, semua editor.po, dan editor.mo
    python translations.py new de   buat katalog baru, misalnya bahasa Jerman

Jalankan setelah teks di kode berubah atau setelah mengubah file .po. File .po bisa diubah
dengan Poedit atau editor teks biasa.
"""

import argparse
import ast
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

from i18n import DOMAIN, LOCALES, SOURCE_LANGUAGE

SOURCES = Path(__file__).resolve().parent
TEMPLATE = LOCALES / f"{DOMAIN}.pot"
MARKERS = ("tr", "N_")
HEADER = """\
Project-Id-Version: MOO2 Save Editor
Language: {language}
MIME-Version: 1.0
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit
"""
ESCAPES = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\t": "\\t", "\r": "\\r"}
UNESCAPES = {escaped[1]: char for char, escaped in ESCAPES.items()}


class CatalogError(Exception):
    pass


@dataclass
class Entry:
    text: str = ""
    comments: list = field(default_factory=list)  # catatan penerjemah, baris "# ..."
    fuzzy: bool = False


def collect(folder=SOURCES):
    """{teks: [file, ...]} semua teks yang ditandai tr() atau N_(), urut kemunculan."""
    found = {}
    for path in sorted(folder.glob("*.py")):
        if path.name.startswith("test_"):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), path.name)
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name) and node.func.id in MARKERS and node.args]
        for call in sorted(calls, key=lambda node: (node.lineno, node.col_offset)):
            text = call.args[0]
            if isinstance(text, ast.JoinedStr):
                raise CatalogError(f"{path.name}:{call.lineno}: f-string tidak bisa "
                                   'diterjemahkan, pakai tr("... {nama}", nama=nilai)')
            if isinstance(text, ast.Constant) and text.value:
                files = found.setdefault(text.value, [])
                if path.name not in files:
                    files.append(path.name)
    return found


def _quote(text):
    return '"' + "".join(ESCAPES.get(char, char) for char in text) + '"'


def _field(keyword, text):
    lines = text.splitlines(keepends=True)
    if len(lines) < 2:
        return f"{keyword} {_quote(text)}"
    return "\n".join([f'{keyword} ""', *map(_quote, lines)])


def _unquote(text, where):
    if len(text) < 2 or text[0] != '"' or text[-1] != '"':
        raise CatalogError(f"{where}: teks harus diapit tanda kutip")
    return re.sub(r"\\(.)", lambda match: UNESCAPES.get(match[1], match[1]), text[1:-1])


def read_po(path):
    """{msgid: Entry} isi file .po. Kunci "" adalah keterangan katalog."""
    entries = {}
    entry, key, target = Entry(), None, None

    def finish():
        nonlocal entry, key, target
        if key is not None:
            entries[key] = entry
            entry, key, target = Entry(), None, None

    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line, where = line.strip(), f"{path}:{number}"
        if not line or line.startswith("#"):
            finish()
            if line.startswith("#,"):
                entry.fuzzy = "fuzzy" in line
            elif line == "#" or line.startswith("# "):
                entry.comments.append(line)
        elif line.startswith("msgid "):
            finish()
            key, target = _unquote(line[6:].strip(), where), "id"
        elif line.startswith("msgstr ") and target == "id":
            entry.text, target = _unquote(line[7:].strip(), where), "str"
        elif line.startswith('"') and target == "id":
            key += _unquote(line, where)
        elif line.startswith('"') and target == "str":
            entry.text += _unquote(line, where)
        else:
            raise CatalogError(f"{where}: baris tidak dikenali: {line}")
    finish()
    return entries


def format_po(texts, language="", entries=None):
    """Isi file .po untuk teks dari collect(), dengan terjemahan lama yang masih terpakai."""
    entries = entries or {}
    header = entries.get("") or Entry(HEADER.format(language=language))
    blocks = [[*header.comments, 'msgid ""', _field("msgstr", header.text)]]
    for text, files in texts.items():
        entry = entries.get(text) or Entry()
        flags = (["fuzzy"] if entry.fuzzy else []) + (
            ["python-brace-format"] if re.search(r"\{\w+\}", text) else [])
        blocks.append([*entry.comments, f"#: {' '.join(files)}",
                       *([f"#, {', '.join(flags)}"] if flags else []),
                       _field("msgid", text), _field("msgstr", entry.text)])
    return "\n\n".join("\n".join(block) for block in blocks) + "\n"


def format_mo(entries):
    """Isi file .mo. Teks yang kosong atau masih "fuzzy" dilewati, jadi tampil apa adanya."""
    pairs = sorted((key.encode(), entry.text.encode()) for key, entry in entries.items()
                   if entry.text and not entry.fuzzy)
    tables, data = [[], []], b""
    start = 28 + 16 * len(pairs)
    for column, table in enumerate(tables):
        for pair in pairs:
            table += [len(pair[column]), start + len(data)]
            data += pair[column] + b"\0"
    header = struct.pack("<7I", 0x950412DE, 0, len(pairs), 28, 28 + 8 * len(pairs), 0, start)
    return header + struct.pack(f"<{4 * len(pairs)}I", *tables[0], *tables[1]) + data


def problems(entries):
    """Terjemahan yang memakai {nama} yang tidak ada di teks asli; ini membuat program gagal."""
    return [f"{key!r} -> {entry.text!r}" for key, entry in entries.items() if key
            and not set(re.findall(r"\{.*?\}", entry.text)) <= set(re.findall(r"\{.*?\}", key))]


def catalogs():
    return sorted(LOCALES.glob(f"*/LC_MESSAGES/{DOMAIN}.po"))


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def update():
    texts = collect()
    _write(TEMPLATE, format_po(texts))
    print(f"{TEMPLATE.name}: {len(texts)} teks")
    for path in catalogs():
        old = read_po(path)
        wrong = problems(old)
        if wrong:
            raise CatalogError(f"{path}: isian {{...}} tidak cocok:\n  " + "\n  ".join(wrong))
        _write(path, format_po(texts, path.parent.parent.name, old))
        entries = read_po(path)
        path.with_suffix(".mo").write_bytes(format_mo(entries))
        done = sum(bool(entries[text].text) and not entries[text].fuzzy for text in texts)
        print(f"{path.parent.parent.name}: {done} dari {len(texts)} teks diterjemahkan")


def create(language):
    path = LOCALES / language / "LC_MESSAGES" / f"{DOMAIN}.po"
    if not re.fullmatch(r"[a-z]{2,3}(_[A-Z]{2})?", language) or language == SOURCE_LANGUAGE:
        raise CatalogError(f"Kode bahasa tidak bisa dipakai: {language}")
    if path.exists():
        raise CatalogError(f"Katalog sudah ada: {path}")
    _write(path, format_po(collect(), language))
    print(f"Dibuat: {path}")


def main():
    parser = argparse.ArgumentParser(description="Perbarui katalog bahasa editor.")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("new", help="buat katalog bahasa baru").add_argument("language")
    arguments = parser.parse_args()
    try:
        if arguments.command == "new":
            create(arguments.language)
        update()
    except (CatalogError, OSError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
