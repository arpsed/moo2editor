"""Komponen tampilan yang dipakai bersama oleh semua tab."""

import tkinter as tk
from tkinter import ttk

from i18n import tr

ERROR_COLOR = "#c00000"
HINT_COLOR = "#555555"


class NumberField:
    """Kotak angka yang menulis ke save setiap kali isinya valid."""

    def __init__(self, parent, label, row, on_change, width=12, restore=False):
        self.on_change = on_change
        self.restore = restore  # isian yang salah mengembalikan nilai semula
        self.start = None
        self.target = None
        self.error = ""
        self.loading = False
        self.var = tk.StringVar()
        self.var.trace_add("write", self._edited)
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        self.entry = ttk.Entry(parent, textvariable=self.var, width=width)
        self.entry.grid(row=row, column=1, sticky="w", padx=8)
        self.note = ttk.Label(parent, foreground=ERROR_COLOR)
        self.note.grid(row=row, column=2, sticky="w")

    def show(self, record, field):
        self.target = (record, field)
        self.start = getattr(record, field)
        self.entry.state(["!disabled"])
        self.loading = True
        self.var.set(str(getattr(record, field)))
        self.loading = False
        self._set_error("")

    def clear(self):
        """Kosongkan dan nonaktifkan, misalnya saat beberapa baris dipilih."""
        self.target = None
        self.var.set("")
        self.entry.state(["disabled"])
        self._set_error("")

    def _edited(self, *_):
        if self.loading or not self.target:
            return
        try:
            setattr(*self.target, self.parse(self.var.get()))
            self._set_error("")
        except ValueError as error:
            if self.restore:
                setattr(*self.target, self.start)
            self._set_error(str(error))
        self.on_change()

    @staticmethod
    def parse(text):
        try:
            return int(text.strip())
        except ValueError:
            raise ValueError(tr("Isi dengan angka bulat")) from None

    def _set_error(self, text):
        self.error = text
        self.note["text"] = text


class TextField(NumberField):
    """Kotak teks dengan perilaku yang sama."""

    @staticmethod
    def parse(text):
        return text


class ChoiceField:
    """Kotak pilihan berisi teks yang mewakili nilai di file save."""

    def __init__(self, parent, label, row, choices, on_choose, width=18):
        self.on_choose = on_choose
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        self.box = ttk.Combobox(parent, state="readonly", width=width)
        self.box.grid(row=row, column=1, sticky="w", padx=8)
        self.box.bind("<<ComboboxSelected>>", self._chosen)
        self.set_choices(choices)

    def set_choices(self, choices):
        self.choices = dict(choices)
        self.box["values"] = list(self.choices.values())

    def show(self, values, names=None, enabled=True):
        """Tampilkan nilai, atau kosong kalau baris yang dipilih berbeda-beda."""
        values = set(values)
        value = values.pop() if len(values) == 1 else None
        text = {**(names or {}), **self.choices}.get(value, "" if value is None else str(value))
        self.box.set(text)
        self.box.state(["!disabled" if enabled else "disabled"])

    def _chosen(self, _):
        value = list(self.choices)[self.box.current()]
        self.box.selection_clear()
        self.on_choose(value)


class CheckGrid(ttk.Frame):
    """Sekumpulan kotak centang yang bisa mewakili beberapa baris sekaligus."""

    def __init__(self, parent, items, columns, on_toggle):
        super().__init__(parent)
        self.on_toggle = on_toggle
        self.boxes = {}
        items = sorted(items.items(), key=lambda item: item[1])
        rows = -(-len(items) // columns)
        for number, (key, label) in enumerate(items):
            box = ttk.Checkbutton(self, text=label, command=lambda k=key: self._toggled(k))
            box.grid(row=number % rows, column=number // rows, sticky="w", padx=(0, 14))
            self.boxes[key] = box

    def show(self, states, enabled=True):
        """states(key) mengembalikan daftar benar/salah untuk baris yang dipilih."""
        for key, box in self.boxes.items():
            found = states(key)
            flags = ["selected" if found and all(found) else "!selected",
                     "alternate" if any(found) and not all(found) else "!alternate",
                     "!disabled" if enabled else "disabled"]
            box.state(flags)

    def _toggled(self, key):
        self.on_toggle(key, self.boxes[key].instate(["selected"]))


def make_list(parent, columns, mode="browse", height=10):
    """Daftar dengan kolom (kunci, judul yang ditandai N_, lebar)."""
    frame = ttk.Frame(parent)
    frame.pack(side="top", fill="both", expand=True)
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings",
                        selectmode=mode, height=height)
    for key, title, width in columns:
        tree.heading(key, text=tr(title), anchor="w")
        tree.column(key, width=width, minwidth=40, anchor="w")
    bar = ttk.Scrollbar(frame, command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    tree.pack(side="left", fill="both", expand=True)
    return tree
