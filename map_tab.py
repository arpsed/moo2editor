"""Tab peta: semua sistem di posisinya. Klik sebuah sistem untuk mengeditnya."""

import math
import tkinter as tk
from collections import Counter
from tkinter import ttk

import moo2_save as m
from i18n import N_, tr
from widgets import HINT_COLOR

BACKGROUND, BORDER, GRID = "#000000", "#8c8c96", "#2a2a32"
LANE, ACTIVE_LANE = "#8c8c96", "#7fe3ff"
# Urutannya sama dengan m.STAR_COLORS; yang terakhir untuk black hole
STAR_FILLS = ("#5c8dff", "#ffffff", "#ffe23c", "#ff9a2e", "#ff4538", "#b07a4c", "#5c5c66")
STAR_RADII = (10, 8, 6)  # piksel, urutannya sama dengan m.STAR_SIZES
# Tanda monster dari beberapa oval: kepala, rahang, dan kedua mata
SKULL = ((-6, -6, 6, 4, "#ff5cf0"), (-3, 0, 3, 7, "#ff5cf0"),
         (-4, -2, -1, 1, BACKGROUND), (1, -2, 4, 1, BACKGROUND))
GRID_STEP = 60  # satuan posisi di file save
MARGIN = 14  # piksel di sekeliling peta
REACH = 14  # jarak terjauh kursor dari bintang, dalam piksel


class Layout:
    """Ubah posisi di galaksi menjadi piksel tanpa mengubah perbandingan sisinya."""

    def __init__(self, galaxy, area):
        self.scale = min((pixels - 2 * MARGIN) / length for pixels, length in zip(area, galaxy))
        self.start = [(pixels - length * self.scale) / 2 for pixels, length in zip(area, galaxy)]

    def place(self, position):
        return tuple(start + value * self.scale for start, value in zip(self.start, position))

    def nearest(self, stars, point):
        """Bintang yang ditunjuk, atau None kalau tidak ada yang cukup dekat."""
        def distance(star):
            return math.dist(point, self.place(star.position))
        star = min(stars, key=distance, default=None)
        return star if star and distance(star) <= REACH else None


def caption(star, monsters):
    """Nama sistem beserta monster di sana, misalnya 'Udara (Dragon)'."""
    if not monsters:
        return star.name
    names = (name if count == 1 else f"{name} \N{MULTIPLICATION SIGN}{count}"
             for name, count in Counter(monsters).items())
    return f"{star.name} ({', '.join(names)})"


class MapTab(ttk.Frame):
    title = N_("Peta")
    errors = ()

    def __init__(self, parent, app):
        super().__init__(parent, padding=12)
        self.app = app
        self.layout = None
        self.hovered = None
        self.monsters = {}
        ttk.Label(self, foreground=HINT_COLOR,
                  text=tr("Klik sebuah sistem untuk mengeditnya. Garis putus-putus adalah worm "
                          "hole. Lingkaran menandai sistem yang terpilih di tab Sistem. Tengkorak "
                          "menandai monster, Guardian di Orion, atau kapal Antaran.")
                  ).pack(anchor="w", pady=(0, 8))
        self.canvas = tk.Canvas(self, background=BACKGROUND, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _: self.load())
        self.canvas.bind("<Motion>", lambda event: self._hover(self._star_at(event)))
        self.canvas.bind("<Leave>", lambda _: self._hover(None))
        self.canvas.bind("<Button-1>", self._clicked)

    def load(self):
        """Gambar ulang seluruh peta."""
        self.canvas.delete("all")
        self.layout = None
        self.hovered = None
        area = self.canvas.winfo_width(), self.canvas.winfo_height()
        if not self.app.save or min(area) <= 4 * MARGIN:  # tab ini belum pernah dibuka
            return
        galaxy = m.map_size(self.app.save.data)
        self.layout = Layout(galaxy, area)
        self._draw_grid(*galaxy)
        stars = self.app.save.stars
        self.monsters = self.app.save.monsters()
        for star in stars:
            if star.wormhole > star.index:  # tercatat di kedua ujung, cukup digambar sekali
                self._draw_lane(star, stars[star.wormhole], LANE)
        for star in stars:
            self._draw_star(star)
            if star.index in self.monsters:
                self._draw_monster(star)
        for star in self.app.record_tab("Sistem").selected:
            self._draw_ring(star)

    def _draw_grid(self, width, height):
        place = self.layout.place
        for x in range(GRID_STEP, width, GRID_STEP):
            self.canvas.create_line(place((x, 0)), place((x, height)), fill=GRID)
        for y in range(GRID_STEP, height, GRID_STEP):
            self.canvas.create_line(place((0, y)), place((width, y)), fill=GRID)
        self.canvas.create_rectangle(place((0, 0)), place((width, height)), outline=BORDER)

    def _draw_lane(self, star, other, color, tags=""):
        self.canvas.create_line(self.layout.place(star.position),
                                self.layout.place(other.position),
                                fill=color, dash=(5, 4), tags=tags)

    def _draw_star(self, star):
        x, y = self.layout.place(star.position)
        radius, fill = STAR_RADII[star.size], STAR_FILLS[star.color]
        if star.color == m.BLACK_HOLE:
            self.canvas.create_oval(x - radius, y - radius, x + radius, y + radius, fill=fill,
                                    outline=BORDER)
            return
        points = []
        for corner in range(8):  # empat ujung runcing dan empat lekukan di antaranya
            length = radius if corner % 2 == 0 else radius * 0.3
            angle = corner * math.pi / 4
            points += [x + length * math.cos(angle), y + length * math.sin(angle)]
        self.canvas.create_polygon(points, fill=fill, outline=fill)

    def _draw_monster(self, star):
        """Tengkorak di kiri atas bintang, supaya tidak tertutup nama sistem."""
        x, y = self.layout.place(star.position)
        gap = STAR_RADII[star.size] * 0.5 + 7
        x, y = round(x - gap), round(y - gap)
        for left, top, right, bottom, fill in SKULL:
            self.canvas.create_oval(x + left, y + top, x + right, y + bottom, fill=fill,
                                    outline=fill)

    def _draw_ring(self, star):
        x, y = self.layout.place(star.position)
        radius = STAR_RADII[star.size] + 5
        self.canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
                                outline=ACTIVE_LANE)

    def _draw_name(self, star):
        """Nama di sebelah kanan bintang, atau di kiri kalau tidak muat."""
        x, y = self.layout.place(star.position)
        gap = STAR_RADII[star.size] + 9
        text = caption(star, self.monsters.get(star.index))
        label = self.canvas.create_text(x + gap, y, text=text, anchor="w", fill="#ffffff",
                                        font=("Segoe UI", 10, "bold"), tags="hover")
        if self.canvas.bbox(label)[2] > self.canvas.winfo_width() - 4:
            self.canvas.itemconfigure(label, anchor="e")
            self.canvas.coords(label, x - gap, y)
        left, top, right, bottom = self.canvas.bbox(label)
        self.canvas.create_rectangle(left - 4, top - 1, right + 4, bottom + 1, fill="#1c1c24",
                                     outline=BORDER, tags="hover")
        self.canvas.tag_raise(label)

    def _star_at(self, event):
        if not self.layout:
            return None
        return self.layout.nearest(self.app.save.stars, (event.x, event.y))

    def _hover(self, star):
        """Tampilkan nama sistem yang ditunjuk, juga ujung lain dari worm hole-nya."""
        index = star.index if star else None
        if index == self.hovered:
            return
        self.hovered = index
        self.canvas.delete("hover")
        self.canvas["cursor"] = "hand2" if star else ""
        if not star:
            return
        if star.wormhole >= 0:
            other = self.app.save.stars[star.wormhole]
            self._draw_lane(star, other, ACTIVE_LANE, "hover")
            self._draw_name(other)
        self._draw_name(star)

    def _clicked(self, event):
        star = self._star_at(event)
        if star:
            self.app.open_record("Sistem", star)
