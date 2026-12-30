"""Tampilan editor save Master of Orion II. Jalankan: python moo2_editor.py"""

import ctypes
import json
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import i18n
import moo2_save as m
from i18n import N_, tr
from map_tab import MapTab
from planet_tabs import PlanetTab, SystemTab
from widgets import HINT_COLOR, NumberField, make_list
from world_tabs import ColonyTab, DesignTab, ShipTab

APP_NAME = "MOO2 Save Editor"
SETTINGS = Path(__file__).resolve().with_name("settings.json")
MAX_LISTED_CHANGES = 25


def read_settings():
    """Bahasa dan folder terakhir. File yang tidak ada atau rusak dianggap kosong."""
    try:
        settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return settings if isinstance(settings, dict) else {}


def remember(**changes):
    try:
        SETTINGS.write_text(json.dumps(read_settings() | changes, indent=2) + "\n",
                            encoding="utf-8")
    except OSError:
        pass  # misalnya folder program hanya bisa dibaca; pilihan berlaku sampai ditutup


class PlayerTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=12)
        self.app = app
        self.player = None

        numbers = ttk.LabelFrame(self, text=tr("Sumber daya"), padding=10)
        numbers.pack(fill="x")
        self.fields = {
            "bc": NumberField(numbers, tr("Uang (BC)"), 0, app.refresh_state),
            "freighters": NumberField(numbers, tr("Jumlah freighter"), 1, app.refresh_state),
            "research": NumberField(numbers, tr("Progres riset (RP)"), 2, app.refresh_state),
        }

        ttk.Label(numbers, text=tr("Tarif pajak")).grid(row=3, column=0, sticky="w", pady=3)
        self.tax = ttk.Combobox(numbers, state="readonly", width=9,
                                values=[f"{rate}%" for rate in m.TAX_RATES])
        self.tax.grid(row=3, column=1, sticky="w", padx=8)
        self.tax.bind("<<ComboboxSelected>>", lambda _: self._choose_tax())

        traits = ttk.LabelFrame(self, text=tr("Sifat ras"), padding=10)
        traits.pack(fill="both", expand=True, pady=(12, 0))
        left, right = ttk.Frame(traits), ttk.Frame(traits)
        left.pack(side="left", anchor="n")
        right.pack(side="left", anchor="n", padx=(40, 0))

        self.choices = {}
        for row, (index, label, texts) in enumerate(m.TRAIT_CHOICES):
            ttk.Label(left, text=tr(label)).grid(row=row, column=0, sticky="w", pady=3)
            box = ttk.Combobox(left, values=list(texts.values()), state="readonly", width=20)
            box.grid(row=row, column=1, padx=8)
            box.bind("<<ComboboxSelected>>", lambda _, i=index: self._choose(i))
            self.choices[index] = box

        self.flags = {}
        rows = (len(m.TRAIT_FLAGS) + 1) // 2
        for number, (index, label) in enumerate(m.TRAIT_FLAGS):
            var = tk.BooleanVar()
            ttk.Checkbutton(right, text=label, variable=var,
                            command=lambda i=index: self._toggle(i)).grid(
                row=number % rows, column=number // rows, sticky="w", padx=(0, 24), pady=3)
            self.flags[index] = var

    @property
    def errors(self):
        return [f.error for f in self.fields.values() if f.error]

    def show(self, player):
        self.player = player
        for name, field in self.fields.items():
            field.show(player, name)
        self.tax.set(f"{player.tax}%")
        self._show_traits()

    def _show_traits(self):
        for index, box in self.choices.items():
            value = self.player.trait(index)
            box.set(m.TRAIT_TEXTS[index].get(value, str(value)))
        for index, var in self.flags.items():
            var.set(bool(self.player.trait(index)))

    def _choose_tax(self):
        self.player.tax = m.TAX_RATES[self.tax.current()]
        self.tax.selection_clear()
        self.app.refresh_state()

    def _choose(self, index):
        values = list(m.TRAIT_TEXTS[index])
        self.player.set_trait(index, values[self.choices[index].current()])
        self.choices[index].selection_clear()
        self.app.refresh_state()

    def _toggle(self, index):
        self.player.set_trait(index, int(self.flags[index].get()))
        self._show_traits()
        self.app.refresh_state()


class TechTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=12)
        self.app = app
        self.player = self.original = None

        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 8))
        ttk.Label(bar, text=tr("Cari")).pack(side="left")
        self.filter = tk.StringVar()
        self.filter.trace_add("write", lambda *_: self._fill())
        ttk.Entry(bar, textvariable=self.filter, width=24).pack(side="left", padx=8)
        self.missing_only = tk.BooleanVar()
        ttk.Checkbutton(bar, text=tr("Hanya yang belum dikuasai"), variable=self.missing_only,
                        command=self._fill).pack(side="left")
        ttk.Button(bar, text=tr("Batalkan tambahan"), command=self._revert_all).pack(side="right")
        ttk.Button(bar, text=tr("Kuasai semua yang tampil"),
                   command=self._learn_visible).pack(side="right", padx=8)

        self.count = ttk.Label(self)
        self.count.pack(side="bottom", anchor="w", pady=(8, 0))
        self.list = make_list(self, (("name", N_("Teknologi"), 300), ("state", N_("Status"), 220)))
        self.list.tag_configure("added", foreground="#006400")
        self.list.bind("<Double-1>", self._clicked)
        self.list.bind("<space>", lambda _: self._toggle(self.list.focus()))

    def show(self, player):
        self.player = player
        self.original = m.Player(self.app.save.original, player.index)
        self._fill()

    def _state(self, tech):
        if self.original.knows(tech):
            return tr("Dikuasai"), ""
        if self.player.knows(tech):
            return tr("Ditambahkan"), "added"
        return tr("Belum (klik dua kali untuk menambah)"), ""

    def _fill(self):
        if not self.player:
            return
        self.list.delete(*self.list.get_children())
        text = self.filter.get().strip().lower()
        for tech in sorted(m.EDITABLE_TECHS, key=m.TECHS.__getitem__):
            if text not in m.TECHS[tech].lower():
                continue
            if self.missing_only.get() and self.original.knows(tech):
                continue
            state, tag = self._state(tech)
            self.list.insert("", "end", iid=str(tech), values=(m.TECHS[tech], state), tags=(tag,))
        self._count()

    def _count(self):
        known = sum(self.player.knows(t) for t in m.EDITABLE_TECHS)
        self.count["text"] = tr("{known} dari {total} teknologi dikuasai", known=known,
                                total=len(m.EDITABLE_TECHS))

    def _clicked(self, event):
        self._toggle(self.list.identify_row(event.y))

    def _toggle(self, row):
        if not row or self.original.knows(int(row)):
            return
        tech = int(row)
        if self.player.knows(tech):
            self.app.save.revert(self.player, m.P_TECHS + tech, 1)
        else:
            self.player.learn(tech)
        self._updated([row])

    def _learn_visible(self):
        rows = self.list.get_children()
        for row in rows:
            self.player.learn(int(row))
        self._updated(rows)

    def _revert_all(self):
        for tech in m.EDITABLE_TECHS:
            self.app.save.revert(self.player, m.P_TECHS + tech, 1)
        self._updated(self.list.get_children())

    def _updated(self, rows):
        for row in rows:
            state, tag = self._state(int(row))
            self.list.item(row, values=(m.TECHS[int(row)], state), tags=(tag,))
        self._count()
        self.app.refresh_state()


class LeaderTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=12)
        self.app = app
        self.leader = None

        detail = ttk.Frame(self, padding=(12, 0, 0, 0))
        detail.pack(side="right", fill="y")
        self.list = make_list(self, (
            ("name", N_("Nama"), 110), ("title", N_("Gelar"), 150), ("kind", N_("Tipe"), 60),
            ("level", N_("Level"), 50), ("status", N_("Status"), 110),
            ("owner", N_("Pemain"), 190)))
        self.list.bind("<<TreeviewSelect>>", self._selected)

        self.heading = ttk.Label(detail, font=("Segoe UI", 11, "bold"))
        self.heading.pack(anchor="w")
        self.info = ttk.Label(detail, wraplength=380, justify="left")
        self.info.pack(anchor="w", pady=(2, 8))
        numbers = ttk.Frame(detail)
        numbers.pack(anchor="w")
        self.exp = NumberField(numbers, tr("Experience"), 0, self._edited)
        ttk.Label(detail, foreground=HINT_COLOR,
                  text="Level 2: 60   Level 3: 150   Level 4: 300   Level 5: 500").pack(anchor="w")

        skills = ttk.Frame(detail)
        skills.pack(anchor="w", pady=(10, 0))
        self.skill_boxes = {}
        for special, title, size in ((False, tr("Skill umum"), len(m.COMMON_SKILLS)),
                                     (True, tr("Skill khusus"), len(m.ADMIN_SKILLS))):
            group = ttk.LabelFrame(skills, text=title, padding=8)
            group.pack(side="left", anchor="n", padx=(0, 10))
            for index in range(size):
                label = ttk.Label(group)
                box = ttk.Combobox(group, values=m.SKILL_LEVELS, state="readonly", width=9)
                label.grid(row=index, column=0, sticky="w", pady=1)
                box.grid(row=index, column=1, padx=(8, 0), pady=1)
                box.bind("<<ComboboxSelected>>",
                         lambda _, s=special, i=index: self._skill(s, i))
                self.skill_boxes[special, index] = (label, box)
        ttk.Label(detail, wraplength=380, foreground=HINT_COLOR,
                  text=tr("Leader bawaan punya paling banyak 5 skill. Lebih dari itu belum "
                          "diuji di dalam game.")).pack(anchor="w", pady=(8, 0))

        buttons = ttk.Frame(detail)
        buttons.pack(anchor="w", pady=(12, 0))
        self.recruit = ttk.Button(buttons, text=tr("Rekrut"), command=self._recruit)
        self.recruit.pack(side="left")
        ttk.Button(buttons, text=tr("Batalkan perubahan leader ini"),
                   command=self._revert).pack(side="left", padx=8)

    @property
    def errors(self):
        return [self.exp.error] if self.exp.error else []

    def load(self):
        self.list.delete(*self.list.get_children())
        for leader in self.app.save.leaders:
            self.list.insert("", "end", iid=str(leader.index), values=self._row(leader))
        self.list.selection_set("0")
        self._show(self.app.save.leaders[0])

    def _row(self, leader):
        return (leader.name, leader.title, tr("Koloni") if leader.is_admin else tr("Kapal"),
                leader.level, leader.status_name, self.app.save.player_label(leader.player))

    def refresh(self):
        """Tampilkan status terbaru, misalnya setelah Lost hero dipilih di tab Sistem."""
        for leader in self.app.save.leaders:
            self.list.item(str(leader.index), values=self._row(leader))
        self._show_details()

    def _selected(self, _):
        rows = self.list.selection()
        if rows:
            self._show(self.app.save.leaders[int(rows[0])])

    def _show(self, leader):
        self.leader = leader
        self.exp.show(leader, "exp")
        self._show_details()

    def _show_details(self):
        leader = self.leader
        self.heading["text"] = f"{leader.name}, {leader.title}".rstrip(", ")
        text = f"Level {leader.level}, {leader.status_name.lower()}"
        if leader.techs:
            text += "\n" + tr("Membawa teknologi: {techs}", techs=", ".join(leader.techs))
        self.info["text"] = text
        for (special, index), (label, box) in self.skill_boxes.items():
            names = leader.special_skill_names if special else m.COMMON_SKILLS
            if index < len(names):
                label["text"] = names[index]
                box.current(leader.skill(special, index))
                label.grid()
                box.grid()
            else:
                label.grid_remove()
                box.grid_remove()
        self.show_target()

    def show_target(self):
        if self.leader:
            owner = self.app.save.players[self.app.player_index].name
            self.recruit["text"] = tr("Rekrut untuk {player}", player=owner)
            allowed = self.leader.status in m.RECRUITABLE
            self.recruit.state(["!disabled" if allowed else "disabled"])

    def _edited(self):
        self.list.item(str(self.leader.index), values=self._row(self.leader))
        self._show_details()
        self.app.refresh_state()

    def _skill(self, special, index):
        box = self.skill_boxes[special, index][1]
        self.leader.set_skill(special, index, box.current())
        box.selection_clear()
        self._edited()

    def _recruit(self):
        try:
            self.app.save.recruit(self.leader, self.app.player_index)
        except ValueError as error:
            messagebox.showwarning(APP_NAME, str(error), parent=self)
        self._edited()

    def _revert(self):
        self.app.save.revert_leader(self.leader)
        self.exp.show(self.leader, "exp")
        self._edited()


class App(tk.Tk):
    def __init__(self, path=None):
        super().__init__()
        self.save = None
        self.title(APP_NAME)
        self.geometry("1340x740")
        self.minsize(1240, 700)
        self.protocol("WM_DELETE_WINDOW", self.close)
        # Tanpa ini, menggulir mouse di atas kotak pilihan ikut mengubah nilainya
        self.unbind_class("TCombobox", "<MouseWheel>")
        self.bind("<Control-o>", lambda _: self.open())
        self.bind("<Control-s>", lambda _: self.store())
        self._build()
        if path:
            self.load(path)

    def _build(self):
        """Buat isi jendela dalam bahasa yang sedang dipakai."""
        bar = ttk.Frame(self, padding=(12, 10))
        bar.pack(fill="x")
        ttk.Button(bar, text=tr("Buka..."), command=self.open).pack(side="left")
        self.save_button = ttk.Button(bar, text=tr("Simpan"), command=self.store)
        self.save_button.pack(side="left", padx=8)
        ttk.Label(bar, text=tr("Pemain")).pack(side="left", padx=(16, 6))
        self.player_box = ttk.Combobox(bar, state="readonly", width=34)
        self.player_box.pack(side="left")
        self.player_box.bind("<<ComboboxSelected>>", lambda _: self._show_player())
        self.languages = i18n.languages()
        self.language_box = ttk.Combobox(bar, state="readonly", width=17,
                                         values=list(self.languages.values()))
        self.language_box.set(tr(self.languages[i18n.SOURCE_LANGUAGE]))
        self.language_box.pack(side="right")
        self.language_box.bind("<<ComboboxSelected>>", lambda _: self._choose_language())
        ttk.Label(bar, text=tr("Bahasa / Language")).pack(side="right", padx=(16, 6))
        self.file_label = ttk.Label(bar)
        self.file_label.pack(side="left", padx=16)

        self.status = ttk.Label(self, padding=(12, 6))
        self.status.pack(side="bottom", fill="x")
        self.tabs = ttk.Notebook(self)
        self.player_tab = PlayerTab(self.tabs, self)
        self.tech_tab = TechTab(self.tabs, self)
        self.leader_tab = LeaderTab(self.tabs, self)
        self.tabs.add(self.player_tab, text=tr("Pemain"))
        self.tabs.add(self.tech_tab, text=tr("Teknologi"))
        self.tabs.add(self.leader_tab, text=tr("Leader"))
        self.world_tabs = [tab(self.tabs, self) for tab in
                           (ColonyTab, PlanetTab, SystemTab, MapTab, DesignTab, ShipTab)]
        for tab in self.world_tabs:
            self.tabs.add(tab, text=tr(tab.title))
        # Peta tampil pertama, tetapi diisi setelah tab Sistem karena menandai pilihannya
        self.tabs.insert(0, self.record_tab("Peta"))
        self.tabs.select(0)
        self.tabs.bind("<<NotebookTabChanged>>", lambda _: self._tab_opened())
        self.hint = ttk.Label(self, anchor="center",
                              text=tr("Klik Buka lalu pilih file SAVE*.GAM."))
        self.hint.pack(fill="both", expand=True)
        self.refresh_state()

    @property
    def player_index(self):
        return max(self.player_box.current(), 0)

    def open(self):
        if not self._discard_ok():
            return
        folder = self.save.path.parent if self.save else read_settings().get("folder")
        path = filedialog.askopenfilename(
            parent=self, title=tr("Buka save MOO2"), initialdir=folder,
            filetypes=[(tr("Save MOO2"), "*.GAM"), (tr("Semua file"), "*.*")])
        if path:
            self.load(path)
            remember(folder=str(Path(path).parent))

    def load(self, path):
        try:
            save = m.Save(path)
        except (OSError, m.SaveError) as error:
            messagebox.showerror(APP_NAME, tr("File tidak bisa dibuka.") + f"\n\n{error}",
                                 parent=self)
            return
        self.save = save
        self._show_save(save.human)
        self.leader_tab.load()

    def _show_save(self, player):
        save = self.save
        self.hint.pack_forget()
        self.tabs.pack(fill="both", expand=True, padx=12)
        self.player_box["values"] = [save.player_label(p.index) for p in save.players]
        self.player_box.current(player)
        self.file_label["text"] = tr(
            "{file}: {title}, stardate {stardate}, peta {map}", file=save.path.name,
            title=save.title, stardate=save.stardate, map=save.map_name)
        self._show_player()

    def _choose_language(self):
        """Ganti bahasa dan bangun ulang jendela. Perubahan yang belum disimpan tetap ada."""
        code = list(self.languages)[self.language_box.current()]
        i18n.use(code)
        remember(language=code)
        player = self.player_index
        tab = self.tabs.index("current") if self.save else 0
        for child in self.winfo_children():
            child.destroy()
        self._build()
        if self.save:
            self._show_save(player)
            self.leader_tab.load()
            self.tabs.select(tab)

    def _show_player(self):
        self.player_box.selection_clear()
        player = self.save.players[self.player_index]
        self.player_tab.show(player)
        self.tech_tab.show(player)
        self.leader_tab.show_target()
        for tab in self.world_tabs:
            tab.load()
        self.refresh_state()

    def record_tab(self, title):
        return next(tab for tab in self.world_tabs if tab.title == title)

    def open_record(self, title, record, owner=None):
        """Buka tab lain dengan baris ini terpilih. Koloni ikut mengganti pemain."""
        if owner not in (None, self.player_index):
            self.player_box.current(owner)
            self._show_player()
        tab = self.record_tab(title)
        tab.reveal(record)
        self.tabs.select(tab)

    def _tab_opened(self):
        # Perubahan di tab lain, misalnya sifat ras, bisa memengaruhi isi tab ini
        tab = self.nametowidget(self.tabs.select())
        if self.save and tab in self.world_tabs:
            tab.load()
        elif self.save and tab is self.leader_tab:
            tab.refresh()

    def refresh_state(self):
        dirty = bool(self.save and self.save.dirty)
        self.save_button.state(["!disabled" if dirty else "disabled"])
        name = f"{'*' if dirty else ''}{self.save.path.name} - " if self.save else ""
        self.title(name + APP_NAME)
        self.status["text"] = tr("Ada perubahan yang belum disimpan.") if dirty else ""

    def store(self):
        if not self.save:
            return
        tabs = (self.player_tab, self.leader_tab, *self.world_tabs)
        errors = [error for tab in tabs for error in tab.errors]
        if errors:
            messagebox.showwarning(
                APP_NAME, tr("Perbaiki dulu isian ini:") + "\n\n" + "\n".join(errors), parent=self)
            return
        if not self.save.dirty:
            return
        changes = self.save.changes()
        lines = changes[:MAX_LISTED_CHANGES]
        if len(changes) > len(lines):
            lines.append(tr("... dan {count} perubahan lain", count=len(changes) - len(lines)))
        if not messagebox.askokcancel(
                APP_NAME, tr("Simpan perubahan ini? Backup dibuat otomatis.") + "\n\n"
                + "\n".join(lines),
                parent=self):
            return
        try:
            try:
                backup = self.save.save()
            except m.ChangedOnDisk:
                if not messagebox.askyesno(
                        APP_NAME, tr("File ini sudah berubah sejak dibuka, mungkin karena game "
                                     "menyimpan lagi.\n\nTimpa dengan hasil edit? Versi terbaru "
                                     "tetap disimpan sebagai backup."),
                        icon="warning", default="no", parent=self):
                    return
                backup = self.save.save(overwrite_newer=True)
        except (OSError, m.SaveError) as error:
            messagebox.showerror(APP_NAME, tr("Gagal menyimpan.") + f"\n\n{error}", parent=self)
            return
        self._show_player()
        self.status["text"] = tr("Tersimpan. Backup: {path}", path=backup)

    def _discard_ok(self):
        return not (self.save and self.save.dirty) or messagebox.askyesno(
            APP_NAME, tr("Buang perubahan yang belum disimpan?"), default="no", parent=self)

    def close(self):
        if self._discard_ok():
            self.destroy()


def main():
    if sys.platform == "win32":
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    i18n.use(read_settings().get("language", i18n.SOURCE_LANGUAGE))
    App(sys.argv[1] if len(sys.argv) > 1 else None).mainloop()


if __name__ == "__main__":
    main()
