"""Mengacak isi planet baru seperti yang dilakukan game saat membuat peta.

Peluangnya berasal dari tabel bawaan patch MOO2 1.50 (moo2mod.com) untuk galaksi berumur
rata-rata. Umur galaksi di save belum diketahui letaknya.
"""

import random

import moo2_save as m

# Bobot asteroid, gas giant, dan planet di tiap orbit, dari yang terdekat ke bintang
KIND_CHANCE = ((2, 0, 8), (2, 1, 7), (3, 2, 5), (2, 3, 5), (1, 5, 4))
SIZE_CHANCE = (10, 20, 40, 20, 10)
# Sepuluh kemungkinan mineral untuk tiap warna bintang, urutannya sama dengan m.STAR_COLORS
MINERAL_ROLLS = (
    (2, 2, 2, 2, 3, 3, 3, 3, 4, 4),
    (1, 1, 2, 2, 2, 2, 3, 3, 3, 4),
    (1, 1, 1, 2, 2, 2, 2, 3, 3, 4),
    (0, 1, 1, 1, 1, 2, 2, 2, 2, 3),
    (0, 0, 1, 1, 1, 1, 2, 2, 2, 2),
    (1, 2, 2, 2, 2, 2, 3, 3, 3, 4),
)
# GRAVITY[mineral][ukuran]
GRAVITY = ((0, 0, 0, 1, 1), (0, 0, 1, 1, 1), (0, 1, 1, 1, 2), (1, 1, 1, 2, 2), (1, 1, 2, 2, 2))
# Kelompok iklim untuk tiap warna bintang dan orbit
CLIMATE_GROUPS = ((0, 0, 0, 0, 1), (0, 0, 1, 2, 3), (0, 1, 2, 2, 3), (1, 2, 2, 2, 3),
                  (1, 2, 3, 3, 3), (0, 0, 1, 2, 3))
# Bobot tiap iklim di keempat kelompok, urutannya sama dengan m.CLIMATES
CLIMATE_CHANCE = (
    (15, 55, 25, 5, 0, 0, 0, 0, 0, 0),
    (15, 50, 25, 10, 5, 0, 0, 0, 0, 0),
    (10, 15, 10, 10, 10, 10, 11, 11, 11, 2),
    (20, 0, 70, 0, 8, 2, 0, 0, 0, 0),
)


def roll_planet(color, orbit, rng=random):
    """{data planet: nilai} untuk satu orbit bintang berwarna itu."""
    def pick(weights):
        return rng.choices(range(len(weights)), weights)[0]

    size, minerals = pick(SIZE_CHANCE), rng.choice(MINERAL_ROLLS[color])
    return {"size": size, "minerals": minerals, "gravity": GRAVITY[minerals][size],
            "climate": pick(CLIMATE_CHANCE[CLIMATE_GROUPS[color][orbit]]),
            "kind": pick(KIND_CHANCE[orbit]) + 1}


def randomize(planet, rng=random):
    """Isi planet baru dengan hasil acakan.

    Asteroid dan gas giant juga mendapat ukuran dan iklim, sama seperti di save buatan
    game. Tipe diisi terakhir karena data lain hanya bisa diisi selagi berupa planet.
    """
    star = m.Star(planet.data, planet.star)
    for field, value in roll_planet(star.color, planet.orbit, rng).items():
        setattr(planet, field, value)
