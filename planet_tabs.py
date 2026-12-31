"""Tab planet dan sistem bintang."""

import tkinter as tk
from tkinter import ttk

import moo2_save as m
from i18n import N_, tr
from planet_rules import randomize
from widgets import (HINT_COLOR, CheckGrid, ChoiceField, NumberField, TextField,
                     make_list)
from world_tabs import RecordTab, numbered


def planet_texts(app, planet):
    """Keterangan planet untuk ditampilkan di daftar."""
    texts = planet.describe()
    if planet.kind != 3:
        texts.update(dict.fromkeys(("ukuran", "gravitasi", "iklim", "mineral",
                                    "kekayaan khusus"), ""))
    texts["pemilik"] = app.save.player_label(planet.colony.owner) if planet.colony else "-"
    return texts


class PlanetFields(ttk.LabelFrame):
    """Kotak pilihan untuk data satu atau beberapa planet."""

    fields = (("kind", N_("Tipe"), m.PLANET_KINDS),
              ("size", N_("Ukuran"), numbered(m.PLANET_SIZES)),
              ("climate", N_("Iklim"), numbered(m.CLIMATES)),
              ("minerals", N_("Mineral"), numbered(m.MINERALS)),
              ("gravity", N_("Gravitasi"), numbered(m.GRAVITIES)),
              ("special", N_("Kekayaan khusus"), m.SPECIALS))

    def __init__(self, parent, on_choose):
        super().__init__(parent, text=tr("Data planet"), padding=10)
        self.choices = {
            field: ChoiceField(self, tr(label), row, choices,
                               lambda value, f=field: on_choose(f, value))
            for row, (field, label, choices) in enumerate(self.fields)}

    def show(self, planets):
        for field, choice in self.choices.items():
            if field == "kind":
                enabled = any(not p.colony for p in planets)
            else:
                enabled = any(p.kind == 3 for p in planets)
            if field == "special":
                allowed = {i for p in planets for i in p.special_choices}
                choice.set_choices({i: m.SPECIALS[i] for i in sorted(allowed)})
            choice.show([getattr(p, field) for p in planets], m.SPECIALS if field == "special"
                        else None, enabled)


class FilteredTab(RecordTab):
    """Daftar yang bisa dicari dan dibatasi ke milik pemain yang dipilih."""

    own_text = ""
    own_first = True  # apakah daftar awalnya dibatasi ke milik pemain

    def build(self):
        ttk.Label(self.top, text=tr("Cari")).pack(side="left")
        self.filter = tk.StringVar()
        self.filter.trace_add("write", lambda *_: self.load())
        ttk.Entry(self.top, textvariable=self.filter, width=20).pack(side="left", padx=8)
        self.own_only = tk.BooleanVar(value=self.own_first)
        ttk.Checkbutton(self.top, text=tr(self.own_text), variable=self.own_only,
                        command=self.load).pack(side="left")

    def reveal(self, record):
        self.filter.set("")
        self.own_only.set(self.own_only.get() and bool(self.is_own(record)))
        super().reveal(record)

    def candidates(self):
        raise NotImplementedError

    def is_own(self, record):
        raise NotImplementedError

    def find(self):
        text = self.filter.get().strip().lower()
        found = [r for r in self.candidates() if text in r.name.lower()
                 and (not self.own_only.get() or self.is_own(r))]
        return sorted(found, key=lambda record: record.name)


class PlanetTab(FilteredTab):
    title = N_("Planet")
    own_text = N_("Hanya milik pemain ini")
    columns = (("name", N_("Nama"), 130), ("kind", N_("Tipe"), 75), ("size", N_("Ukuran"), 70),
               ("climate", N_("Iklim"), 75), ("minerals", N_("Mineral"), 85),
               ("gravity", N_("Gravitasi"), 75), ("special", N_("Kekayaan khusus"), 120),
               ("owner", N_("Pemilik"), 180))

    def build(self):
        super().build()
        self.fields = PlanetFields(self.detail, self._choose)
        self.fields.pack(fill="x")
        ttk.Label(self.detail, foreground=HINT_COLOR, wraplength=300, justify="left",
                  text=tr("Tipe hanya bisa diganti kalau belum ada koloni atau outpost. Asteroid "
                          "dan gas giant harus dijadikan Planet dulu sebelum data lainnya bisa "
                          "diubah.")).pack(anchor="w", pady=(8, 0))
        ttk.Label(self.detail, foreground=HINT_COLOR, wraplength=300, justify="left",
                  text=tr("Natives, Splinter colony, dan Ancient artifacts baru menjadi event "
                          "kalau kekayaan yang sama juga dipilih di tab Sistem. Space debris, "
                          "Pirate cache, dan Lost hero hanya ada di tab Sistem.")
                  ).pack(anchor="w", pady=(8, 0))

    def candidates(self):
        return self.app.save.planets

    def is_own(self, planet):
        return planet.colony and planet.colony.owner == self.app.player_index

    def row(self, planet):
        texts = planet_texts(self.app, planet)
        return (planet.name, *(texts[key] for key in (
            "tipe", "ukuran", "iklim", "mineral", "gravitasi", "kekayaan khusus", "pemilik")))

    def show(self, planets):
        self.fields.show(planets)

    def _choose(self, field, value):
        self.apply(lambda planet: setattr(planet, field, value))


class SystemTab(FilteredTab):
    """Data sebuah sistem bintang dan susunan planet di kelima orbitnya."""

    title = N_("Sistem")
    own_text = N_("Hanya yang ada koloni pemain ini")
    own_first = False
    multiple = False
    columns = (("name", N_("Bintang"), 100), ("color", N_("Warna"), 75),
               ("planets", N_("Planet"), 50), ("special", N_("Kekayaan khusus"), 115),
               ("owner", N_("Pemilik koloni"), 130))
    orbit_columns = (("orbit", N_("Orbit"), 45), ("name", N_("Nama"), 105),
                     ("kind", N_("Tipe"), 70), ("size", N_("Ukuran"), 60),
                     ("climate", N_("Iklim"), 65), ("minerals", N_("Mineral"), 80),
                     ("special", N_("Kekayaan khusus"), 115), ("owner", N_("Pemilik"), 150))

    def build(self):
        super().build()
        self._build_data()
        self._build_orbits()
        visitors = ttk.LabelFrame(self.detail, text=tr("Sudah dikunjungi oleh"), padding=(10, 4))
        visitors.pack(fill="x", pady=(10, 0))
        self.visitors = CheckGrid(visitors, {i: "" for i in range(m.MAX_PLAYERS)}, 4, self._visit)
        self.visitors.pack(anchor="w")
        ttk.Label(self.detail, foreground=HINT_COLOR, wraplength=690, justify="left",
                  text=tr("Event berjalan saat sistem dikunjungi pertama kali, jadi hilangkan "
                          "centang pemain yang ingin mengalaminya. Natives, Splinter colony, "
                          "Artifacts, Gold, dan Gem juga harus ada di salah satu planetnya.")
                  ).pack(anchor="w", pady=(8, 0))

    def _build_data(self):
        group = ttk.LabelFrame(self.detail, text=tr("Data sistem"), padding=10)
        group.pack(fill="x")
        left, right = ttk.Frame(group), ttk.Frame(group)
        left.pack(side="left", anchor="n")
        right.pack(side="left", anchor="n", padx=(24, 0))
        self.numbers = {
            "name": TextField(left, tr("Nama"), 0, self._typed, width=20, restore=True),
            "x": NumberField(right, "PosX", 0, self._typed, restore=True),
            "y": NumberField(right, "PosY", 1, self._typed, restore=True)}
        self.numbers["name"].note.grid(row=5, column=0, columnspan=2)
        self.choices = {
            field: ChoiceField(parent, label, row, choices,
                               lambda value, f=field: self._set(f, value))
            for field, label, parent, row, choices in (
                ("size", tr("Ukuran"), left, 1, numbered(map(tr, m.STAR_SIZES))),
                ("color", tr("Warna"), left, 2, numbered(map(tr, m.STAR_COLORS))),
                ("special", tr("Kekayaan khusus"), left, 3, m.SPECIALS),
                ("wormhole", tr("Worm hole ke"), right, 2, {}))}
        self.hero = ChoiceField(left, tr("Hero"), 4, {}, lambda value: self._set("hero", value),
                                width=28)
        self.flags = {}
        for row, (field, text) in enumerate((
                ("gift_taken", tr("Hadiah Ancient artifacts sudah diambil")),
                ("in_nebula", tr("Di dalam nebula (shield kapal mati)"))), 3):
            self.flags[field] = tk.BooleanVar()
            ttk.Checkbutton(right, text=text, variable=self.flags[field],
                            command=lambda f=field: self._set(f, self.flags[f].get())
                            ).grid(row=row, column=0, columnspan=3, sticky="w")

    def _build_orbits(self):
        group = ttk.LabelFrame(self.detail, text=tr("Orbit, dari yang terdekat ke bintang"),
                               padding=10)
        group.pack(fill="x", pady=(10, 0))
        self.orbits = make_list(group, self.orbit_columns, height=m.MAX_ORBITS)
        self.orbits.bind("<<TreeviewSelect>>", lambda _: self._show_orbit())
        self.orbits.bind("<Double-1>", lambda _: self._open_planet())
        bar = ttk.Frame(group)
        bar.pack(anchor="w", pady=(8, 0))
        self.buttons = {}
        for name, text, command in (("add", tr("Tambah planet"), self._add),
                                    ("remove", tr("Hapus planet"), self._remove),
                                    ("inward", tr("Pindah ke dalam"), lambda: self._move(-1)),
                                    ("outward", tr("Pindah ke luar"), lambda: self._move(1)),
                                    ("planet", tr("Edit planet"), self._open_planet),
                                    ("colony", tr("Edit koloni"), self._open_colony)):
            self.buttons[name] = ttk.Button(bar, text=text, command=command)
            self.buttons[name].pack(side="left", padx=(0, 8))

    @property
    def errors(self):
        return [tr("Sistem: {error}", error=field.error)
                for field in self.numbers.values() if field.error]

    def candidates(self):
        return self.app.save.stars

    def _owners(self, star):
        return sorted({planet.colony.owner for planet in star.planets if planet.colony})

    def is_own(self, star):
        return self.app.player_index in self._owners(star)

    def row(self, star):
        owners = ", ".join(self.app.save.players[i].name for i in self._owners(star))
        special = m.SPECIALS.get(star.special, star.special)
        if star.special == m.LOST_HERO and star.hero is None:
            special = tr("Hero (kosong!)")
        return (star.name, tr(m.STAR_COLORS[star.color]), f"{len(star.planets)} / {m.MAX_ORBITS}",
                special, owners or "-")

    @property
    def orbit(self):
        chosen = self.orbits.selection()
        return int(chosen[0]) if chosen else 0

    @property
    def planet(self):
        """Planet di orbit yang dipilih, atau None kalau kosong."""
        if not self.selected:
            return None
        index = self.selected[0].orbits[self.orbit]
        return m.Planet(self.app.save.data, index) if index >= 0 else None

    def show(self, stars):
        for name, field in self.numbers.items():
            if stars:
                field.show(stars[0], name)
            else:
                field.clear()
        others = [star for star in self.app.save.stars
                  if star.color != m.BLACK_HOLE and star.index not in {s.index for s in stars}]
        self.choices["wormhole"].set_choices(
            {-1: "-", **{star.index: star.name for star in sorted(others, key=lambda s: s.name)}})
        for name, choice in self.choices.items():
            choice.show([getattr(star, name) for star in stars], enabled=bool(stars))
        lost = bool(stars) and stars[0].special == m.LOST_HERO
        heroes = stars[0].available_heroes() if lost else []
        self.hero.set_choices({x.index: f"{x.name} ({tr('koloni') if x.is_admin else tr('kapal')}, "
                                        f"level {x.level})"
                               for x in sorted(heroes, key=lambda leader: leader.name)})
        self.hero.show([stars[0].hero] if lost else [],
                       {None: tr("(belum ada, pilih satu)")} if lost else None, lost)
        for name, flag in self.flags.items():
            flag.set(bool(stars) and getattr(stars[0], name))
        players = self.app.save.players
        for index, box in self.visitors.boxes.items():
            if index < len(players):
                box["text"] = players[index].name
                box.grid()
            else:
                box.grid_remove()
        self.visitors.show(lambda i: [star.visited_by(i) for star in stars], bool(stars))
        self._fill_orbits(stars)

    def _fill_orbits(self, stars):
        chosen = self.orbit
        self.orbits.delete(*self.orbits.get_children())
        for star in stars:
            for orbit, index in enumerate(star.orbits):
                values = (orbit + 1, tr("(kosong)"))
                if index >= 0:
                    planet = m.Planet(self.app.save.data, index)
                    texts = planet_texts(self.app, planet)
                    values = (orbit + 1, planet.name, *(texts[key] for key in (
                        "tipe", "ukuran", "iklim", "mineral", "kekayaan khusus", "pemilik")))
                self.orbits.insert("", "end", iid=str(orbit), values=values)
            self.orbits.selection_set(str(chosen))
        self._show_orbit()

    def _show_orbit(self):
        planet = self.planet
        black_hole = bool(self.selected) and self.selected[0].color == m.BLACK_HOLE
        enabled = {"add": bool(self.selected) and not planet and not black_hole,
                   "remove": planet and not planet.colony,
                   "inward": planet and self.orbit > 0,
                   "outward": planet and self.orbit < m.MAX_ORBITS - 1,
                   "planet": planet, "colony": planet and planet.colony}
        for name, button in self.buttons.items():
            button.state(["!disabled" if enabled[name] else "disabled"])

    def _typed(self):
        for star in self.selected:
            self.list.item(str(star.index), values=self.row(star))
            self.heading["text"] = star.name
        self._fill_orbits(self.selected)
        self.app.refresh_state()

    def _set(self, field, value):
        self.apply(lambda star: setattr(star, field, value))

    def _visit(self, player, visited):
        self.apply(lambda star: star.set_visited(player, visited))

    def _add(self):
        self.apply(lambda star: randomize(self.app.save.add_planet(star, self.orbit)))

    def _remove(self):
        self.apply(lambda star: self.app.save.remove_planet(self.planet))

    def _move(self, step):
        orbit = self.orbit
        self.apply(lambda star: self.app.save.move_planet(star, orbit, orbit + step))
        self.orbits.selection_set(str(orbit + step))

    def _open_planet(self):
        if self.planet:
            self.app.open_record("Planet", self.planet)

    def _open_colony(self):
        colony = self.planet.colony
        self.app.open_record("Koloni", colony, colony.owner)
