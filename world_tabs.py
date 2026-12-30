"""Tab koloni, rancangan, dan kapal."""

import tkinter as tk
from tkinter import messagebox, ttk

import moo2_save as m
from design_advisor import STYLES, best_shield, suggest
from i18n import N_, tr
from ship_rules import refresh_design, ship_space
from widgets import (ERROR_COLOR, HINT_COLOR, CheckGrid, ChoiceField, NumberField, TextField,
                     make_list)


def numbered(texts):
    return dict(enumerate(texts))


class RecordTab(ttk.Frame):
    """Daftar di kiri dan rincian di kanan. Edit berlaku untuk semua yang dipilih."""

    title = ""
    columns = ()
    multiple = True

    def __init__(self, parent, app):
        super().__init__(parent, padding=12)
        self.app = app
        self.records = {}
        self.top = ttk.Frame(self)
        self.top.pack(fill="x", pady=(0, 8))
        if self.multiple:
            ttk.Label(self.top, foreground=HINT_COLOR,
                      text=tr("Ctrl+klik atau Shift+klik untuk memilih beberapa sekaligus, "
                              "Ctrl+A untuk semua.")).pack(side="right")
        self.detail = ttk.Frame(self, padding=(12, 0, 0, 0))
        self.detail.pack(side="right", fill="y")
        self.list = make_list(self, self.columns, "extended" if self.multiple else "browse")
        self.list.bind("<<TreeviewSelect>>", lambda _: self._show_selected())
        if self.multiple:
            self.list.bind("<Control-a>",
                           lambda _: self.list.selection_set(self.list.get_children()))
        self.heading = ttk.Label(self.detail, font=("Segoe UI", 11, "bold"))
        self.heading.pack(anchor="w", pady=(0, 8))
        self.build()

    errors = ()

    def build(self):
        raise NotImplementedError

    def find(self):
        raise NotImplementedError

    def row(self, record):
        raise NotImplementedError

    def show(self, records):
        raise NotImplementedError

    @property
    def selected(self):
        return [self.records[row] for row in self.list.selection() if row in self.records]

    def load(self):
        """Isi ulang daftar dan pertahankan pilihan yang masih ada."""
        chosen = self.list.selection()
        self.list.delete(*self.list.get_children())
        self.records = {str(record.index): record for record in self.find()}
        for key, record in self.records.items():
            self.list.insert("", "end", iid=key, values=self.row(record))
        kept = [key for key in chosen if key in self.records] or list(self.records)[:1]
        self.list.selection_set(kept)
        self._show_selected()

    def reveal(self, record):
        """Pilih satu baris, misalnya saat dibuka dari tab lain."""
        self.load()
        self.list.selection_set(str(record.index))
        self.list.see(str(record.index))
        self._show_selected()

    def _show_selected(self):
        records = self.selected
        if len(records) == 1:
            self.heading["text"] = records[0].name
        else:
            self.heading["text"] = tr("{count} {kind} dipilih", count=len(records),
                                      kind=tr(self.title).lower())
        self.show(records)

    def refresh(self):
        for record in self.selected:
            self.list.item(str(record.index), values=self.row(record))
        self._show_selected()
        self.app.refresh_state()

    def apply(self, change):
        """Jalankan perubahan pada semua yang dipilih dan laporkan yang ditolak."""
        problems = {}
        for record in self.selected:
            try:
                change(record)
            except ValueError as error:
                problems.setdefault(str(error), []).append(record.name)
        self.refresh()
        if problems:
            text = tr("Tidak diubah.")
            for error, names in problems.items():
                text += f"\n\n{error}:\n{', '.join(names[:8])}"
                if len(names) > 8:
                    text += tr(" dan {count} lagi", count=len(names) - 8)
            messagebox.showwarning(tr(self.title), text, parent=self)


class ColonyTab(RecordTab):
    title = N_("Koloni")
    columns = (("name", N_("Nama"), 130), ("pop", N_("Penduduk"), 75),
               ("jobs", N_("Petani/Pekerja/Ilmuwan"), 150), ("climate", N_("Iklim"), 80),
               ("size", N_("Ukuran"), 70), ("minerals", N_("Mineral"), 85))

    def build(self):
        people = ttk.LabelFrame(self.detail, text=tr("Penduduk"), padding=10)
        people.pack(fill="x")
        self.jobs = {field: NumberField(people, label, row, self._typed)
                     for row, (field, label) in enumerate(zip(
                         m.JOBS, (tr("Petani"), tr("Pekerja"), tr("Ilmuwan"))))}
        self.total = ttk.Label(people, foreground=HINT_COLOR)
        self.total.grid(row=0, column=3, sticky="w", padx=(12, 0))

        group = ttk.LabelFrame(self.detail, text=tr("Bangunan"), padding=(10, 4))
        group.pack(fill="x", pady=(8, 0))
        names = {i: m.BUILDINGS[i] for i in m.EDITABLE_BUILDINGS}
        self.buildings = CheckGrid(group, names, 3, self._toggle)
        self.buildings.pack(anchor="w")
        ttk.Label(self.detail, foreground=HINT_COLOR, wraplength=560,
                  text=tr("Star Base, Battlestation, dan Star Fortress saling menggantikan. "
                          "Begitu juga ketiga perisai planet dan ketiga pengolah polusi. "
                          "Mencentang Capitol memindahkan ibu kota ke koloni itu.")
                  ).pack(anchor="w", pady=(4, 0))

    @property
    def errors(self):
        return [field.error for field in self.jobs.values() if field.error]

    def find(self):
        found = [c for c in self.app.save.colonies if c.owner == self.app.player_index]
        return sorted(found, key=lambda colony: colony.name)

    def row(self, colony):
        planet = colony.planet
        population = tr("outpost") if colony.is_outpost else (
            f"{colony.population} / {colony.max_population}")
        return (colony.name, population, " / ".join(map(str, colony.jobs())),
                m.CLIMATES[planet.climate], m.PLANET_SIZES[planet.size],
                m.MINERALS[planet.minerals])

    def show(self, colonies):
        single = len(colonies) == 1 and not colonies[0].is_outpost
        for name, field in self.jobs.items():
            if single:
                field.show(colonies[0], name)
            else:
                field.clear()
        self._show_total(colonies)
        self.buildings.show(lambda i: [c.has_building(i) for c in colonies],
                            enabled=any(not c.is_outpost for c in colonies))

    def _show_total(self, colonies):
        self.total["text"] = tr("Pilih satu koloni untuk mengubah penduduk.")
        if len(colonies) == 1:
            self.total["text"] = tr("Total {count}, maksimal {limit}", count=colonies[0].population,
                                    limit=colonies[0].max_population)

    def _typed(self):
        for colony in self.selected:
            self.list.item(str(colony.index), values=self.row(colony))
        self._show_total(self.selected)
        self.app.refresh_state()

    def _toggle(self, building, present):
        if building == m.CAPITOL and present and len(self.selected) > 1:
            messagebox.showwarning(tr(self.title), tr("Capitol hanya bisa ada di satu koloni. "
                                                      "Pilih satu koloni saja."), parent=self)
            self.refresh()
            return
        self.apply(lambda colony: colony.set_building(building, present))


class FittingTab(RecordTab):
    """Sistem, senjata, dan perangkat khusus, untuk kapal maupun rancangannya."""

    systems = (("shield", "Shield", numbered(m.SHIP_SHIELDS)), ("armor", "Armor", m.SHIP_ARMORS),
               ("computer", "Computer", numbered(m.SHIP_COMPUTERS)),
               ("drive", N_("Mesin"), m.SHIP_DRIVES))

    def build(self):
        upper = ttk.Frame(self.detail)
        upper.pack(fill="x")
        self.system_group = ttk.LabelFrame(upper, text=tr("Sistem"), padding=(10, 4))
        self.system_group.pack(side="left", anchor="n")
        self.choices = {
            field: ChoiceField(self.system_group, tr(label), row, choices,
                               lambda value, f=field: self._choose(f, value), width=15)
            for row, (field, label, choices) in enumerate(self.systems, 1)}

        self.weapon_group = ttk.LabelFrame(upper, text=tr("Senjata"), padding=(10, 4))
        self.weapon_group.pack(side="left", anchor="n", padx=(10, 0))
        for column, text in enumerate((tr("Jenis"), tr("Jumlah"), tr("Arah"), tr("Amunisi"),
                                      tr("Modifikasi"), tr("Ruang"))):
            ttk.Label(self.weapon_group, text=text).grid(row=0, column=column, sticky="w", padx=3)
        self.slot_space = []
        self.slots = [self._make_slot(slot) for slot in range(m.WEAPON_SLOTS)]
        self.weapon_note = ttk.Label(self.weapon_group, foreground=HINT_COLOR)
        self.weapon_note.grid(row=m.WEAPON_SLOTS + 1, column=0, columnspan=6, sticky="w")
        self.space_note = ttk.Label(self.detail)
        self.space_note.pack(anchor="w", pady=(4, 0))

        group = ttk.LabelFrame(self.detail, text=tr("Perangkat khusus"), padding=(10, 4))
        group.pack(fill="x", pady=(8, 0))
        names = {i: m.SHIP_SPECIALS[i] for i in range(1, len(m.SHIP_SPECIALS))}
        self.specials = CheckGrid(group, names, 5, self._toggle)
        self.specials.pack(anchor="w")

    def _make_slot(self, slot):
        kinds = [0, *sorted(m.INSTALLABLE, key=m.WEAPONS.__getitem__)]
        choices = (("kind", {i: m.WEAPONS[i] for i in kinds}, 20),
                   ("count", {i: str(i) for i in range(1, m.WEAPON_COUNT_MAX + 1)}, 5),
                   ("arc", {i: tr(text) for i, text in m.ARCS.items()}, 13),
                   ("ammo", {i: str(i) for i in m.MISSILE_AMMO}, 5))
        boxes = {}
        for column, (part, texts, width) in enumerate(choices):
            box = ttk.Combobox(self.weapon_group, values=list(texts.values()), width=width,
                               state="readonly")
            box.grid(row=slot + 1, column=column, padx=3, pady=1)
            box.bind("<<ComboboxSelected>>",
                     lambda _, s=slot, p=part, t=texts: self._weapon(s, p, list(t)))
            boxes[part] = box
        button = ttk.Menubutton(self.weapon_group, width=25)
        button["menu"] = tk.Menu(button, tearoff=False)
        button.grid(row=slot + 1, column=len(choices), padx=3, pady=1)
        boxes["mods"] = button
        self.slot_space.append(ttk.Label(self.weapon_group, width=5, anchor="e"))
        self.slot_space[slot].grid(row=slot + 1, column=len(choices) + 1, padx=3)
        return boxes

    def show(self, ships):
        for field, choice in self.choices.items():
            choice.show([getattr(ship, field) for ship in ships], enabled=bool(ships))
        self.specials.show(lambda i: [ship.has_special(i) for ship in ships], bool(ships))
        self._show_weapons(ships)
        self._show_space(ships)

    def _show_space(self, ships):
        players = self.app.save.players
        found = {ship_space(ship, players[ship.owner]) for ship in ships}
        space = found.pop() if len(found) == 1 else None
        for slot, label in enumerate(self.slot_space):
            label["text"] = space.weapons[slot] if space and slot < len(space.weapons) else ""
        if not space:
            self.space_note["text"] = ""
            return
        pods = tr(" (termasuk Battle Pods {space})", space=space.pods) if space.pods else ""
        left = (tr("sisa {space}", space=space.free) if space.free >= 0
                else tr("kelebihan {space}", space=-space.free))
        self.space_note["foreground"] = HINT_COLOR if space.free >= 0 else ERROR_COLOR
        self.space_note["text"] = tr(
            "Ruang {total}{pods}: terpakai {used} (shield {shield}, perangkat {devices}, "
            "senjata {weapons}), {left}", total=space.total, pods=pods, used=space.used,
            shield=space.shield, devices=space.devices, weapons=sum(space.weapons), left=left)

    def _show_weapons(self, ships):
        same = len({tuple(ship.weapons()) for ship in ships}) == 1
        weapons = ships[0].weapons() if same else []
        self.weapon_note["text"] = "" if same or not ships else tr(
            "Senjata hanya bisa diubah untuk pilihan yang senjatanya sama.")
        for slot, boxes in enumerate(self.slots):
            kind, count, arc, mods, ammo = weapons[slot] if slot < len(weapons) else (0,) * 5
            filled = kind > 0
            boxes["kind"].set(m.WEAPONS[kind] if same else "")
            boxes["count"].set(count if filled else "")
            boxes["arc"].set(tr(m.ARCS.get(arc, N_("Khusus"))) if filled else "")
            boxes["ammo"].set(ammo if kind in m.MISSILES else "")
            boxes["mods"]["text"] = m.mods_text(mods) or ("-" if filled else "")
            self._fill_mods(slot, kind, mods)
            enabled = {"kind": same and slot <= len(weapons), "count": filled,
                       "arc": kind in m.BEAMS, "ammo": kind in m.MISSILES,
                       "mods": kind in m.AVAILABLE_MODS}
            for part, box in boxes.items():
                box.state(["!disabled" if enabled[part] else "disabled"])

    def _fill_mods(self, slot, kind, mods):
        """Isi menu centang dengan modifikasi yang berlaku untuk jenis senjatanya."""
        button = self.slots[slot]["mods"]
        menu = button.nametowidget(button["menu"])
        menu.delete(0, "end")
        button.states = []
        for bit, (short, name) in m.WEAPON_MODS.items():
            if bit & m.AVAILABLE_MODS.get(kind, 0):
                state = tk.BooleanVar(value=bool(mods & bit))
                button.states.append(state)  # disimpan supaya tidak dihapus Python
                menu.add_checkbutton(
                    label=name if name == short else f"{name} ({short})", variable=state,
                    command=lambda b=bit, v=state: self.apply(
                        lambda ship, on=v.get(): ship.set_weapon_mod(slot, b, on)))

    def _choose(self, field, value):
        self.apply(lambda ship: setattr(ship, field, value))

    def _toggle(self, special, present):
        self.apply(lambda ship: ship.set_special(special, present))

    def _weapon(self, slot, part, values):
        box = self.slots[slot][part]
        value = values[box.current()]
        box.selection_clear()
        self.apply(lambda ship: ship.set_weapon(slot, **{part: value}))


class ShipTab(FittingTab):
    title = N_("Kapal")
    columns = (("name", N_("Nama"), 75), ("class", N_("Kelas"), 65), ("place", N_("Lokasi"), 70),
               ("crew", N_("Kru"), 60))
    systems = (("crew", N_("Kru"), numbered(m.CREW_LEVELS)), *FittingTab.systems)

    def build(self):
        ttk.Button(self.top, text=tr("Pilih kapal dengan desain sama"),
                   command=self._select_similar).pack(side="left")
        self.repair = ttk.Button(self.top, text=tr("Perbaiki kerusakan"),
                                 command=lambda: self.apply(m.Ship.repair))
        self.repair.pack(side="left", padx=8)
        super().build()

    def find(self):
        found = [s for s in self.app.save.ships if s.owner == self.app.player_index]
        return sorted(found, key=lambda ship: (ship.name, ship.index))

    def row(self, ship):
        return ship.name, ship.ship_class, ship.location, m.CREW_LEVELS[ship.crew]

    def show(self, ships):
        super().show(ships)
        self.repair.state(["!disabled" if any(s.damaged for s in ships) else "disabled"])

    def _select_similar(self):
        designs = {(s.name, tuple(s.weapons())) for s in self.selected}
        self.list.selection_set([key for key, ship in self.records.items()
                                 if (ship.name, tuple(ship.weapons())) in designs])


class DesignTab(FittingTab):
    title = N_("Rancangan")
    columns = (("name", N_("Nama"), 100), ("class", N_("Kelas"), 75), ("cost", N_("Biaya"), 60))
    systems = (("hull", N_("Kelas"), numbered(m.SHIP_CLASSES)), *FittingTab.systems)

    def build(self):
        self.advise = ttk.Menubutton(self.top, text=tr("Sarankan isi rancangan"))
        self.advise["menu"] = menu = tk.Menu(self.advise, tearoff=False)
        for style, (name, *_) in STYLES.items():
            menu.add_command(label=tr(name), command=lambda s=style: self._suggest(s))
        self.advise.pack(side="left")
        self.undo = ttk.Button(self.top, text=tr("Kembalikan seperti semula"), command=self._revert)
        self.undo.pack(side="left", padx=8)
        ttk.Label(self.top, foreground=HINT_COLOR,
                  text=tr("Berlaku untuk kapal yang dipesan sesudahnya. Biaya dihitung otomatis.")
                  ).pack(side="left")
        super().build()
        self.name = TextField(self.system_group, tr("Nama"), 0, self._renamed, width=17)
        self.name.note.grid(row=len(self.systems) + 1, column=0, columnspan=2)

    @property
    def errors(self):
        return [tr("Nama rancangan: {error}", error=self.name.error)] if self.name.error else []

    def find(self):
        return [d for d in self.app.save.designs if d.owner == self.app.player_index]

    def row(self, design):
        return design.name, design.ship_class, design.cost

    def show(self, designs):
        super().show(designs)
        if len(designs) == 1:
            self.name.show(designs[0], "name")
        else:
            self.name.clear()
        original = self.app.save.original
        changed = any(bytes(design.data[design.base:design.base + design.SIZE])
                      != original[design.base:design.base + design.SIZE] for design in designs)
        self.advise.state(["!disabled" if designs else "disabled"])
        self.undo.state(["!disabled" if changed else "disabled"])

    def _suggest(self, style):
        # Senjata dipilih untuk melawan shield terbaik yang ada di permainan ini
        players = self.app.save.players
        shield = max(best_shield(player) for player in players if not player.eliminated)
        self.apply(lambda design: suggest(design, players[design.owner], style, shield))

    def _revert(self):
        for design in self.selected:
            self.app.save.revert(design, 0, design.SIZE)
        self.refresh()

    def apply(self, change):
        save = self.app.save

        def change_and_refresh(design):
            change(design)
            refresh_design(design, save.players[design.owner], save.original)

        super().apply(change_and_refresh)

    def _renamed(self):
        for design in self.selected:
            self.list.item(str(design.index), values=self.row(design))
            self.heading["text"] = design.name
        self.app.refresh_state()
