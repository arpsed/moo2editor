"""Tes isi acak planet baru. Jalankan dengan: python -m unittest"""

import random
import shutil
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import moo2_save as m
import planet_rules as rules

SAMPLES = Path(__file__).resolve().parent / "test_data"
COLORS = range(m.BLACK_HOLE)


class RollTests(unittest.TestCase):
    def test_tables_cover_every_star_and_orbit(self):
        for table in (rules.MINERAL_ROLLS, rules.CLIMATE_GROUPS):
            self.assertEqual(len(table), len(COLORS))
        self.assertEqual({len(row) for row in rules.CLIMATE_GROUPS}, {m.MAX_ORBITS})
        self.assertEqual(len(rules.KIND_CHANCE), m.MAX_ORBITS)
        self.assertEqual({len(row) for row in rules.CLIMATE_CHANCE}, {len(m.CLIMATES)})
        self.assertEqual({len(row) for row in rules.GRAVITY}, {len(m.PLANET_SIZES)})
        self.assertEqual(len(rules.GRAVITY), len(m.MINERALS))

    def test_tables_match_planets_made_by_the_game(self):
        """Planet asal pemain, Orion, dan planet istimewa dibuat game dengan cara lain."""
        for name in ("cluster.GAM", "specials.GAM"):
            save, wrong = m.Save(SAMPLES / name), []
            planets = [p for p in save.planets if not p.colony and p.special != m.ORION]
            for planet in planets:
                color = save.stars[planet.star].color
                group = rules.CLIMATE_GROUPS[color][planet.orbit]
                if (rules.GRAVITY[planet.minerals][planet.size] != planet.gravity
                        or planet.minerals not in rules.MINERAL_ROLLS[color]
                        or not rules.CLIMATE_CHANCE[group][planet.climate]
                        or not rules.KIND_CHANCE[planet.orbit][planet.kind - 1]):
                    wrong.append(planet.name)
            self.assertLessEqual(len(wrong), len(planets) * 0.04, wrong)

    def test_everything_varies(self):
        rng = random.Random(1)
        found = {field: Counter() for field in ("kind", "size", "minerals", "gravity", "climate")}
        for _ in range(200):
            for color in COLORS:
                for orbit in range(m.MAX_ORBITS):
                    for field, value in rules.roll_planet(color, orbit, rng).items():
                        found[field][value] += 1
        self.assertEqual({field: set(values) for field, values in found.items()}, {
            "kind": set(m.PLANET_KINDS), "size": set(range(len(m.PLANET_SIZES))),
            "minerals": set(range(len(m.MINERALS))), "gravity": set(range(len(m.GRAVITIES))),
            "climate": set(range(len(m.CLIMATES)))})
        self.assertGreater(found["size"][2], found["size"][0] * 3)


class NewPlanetTests(unittest.TestCase):
    def test_random_planets_can_be_saved_and_read_back(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(shutil.copy(SAMPLES / "specials.GAM", folder))
            save, rng = m.Save(path), random.Random(2)
            added = [save.add_planet(star, orbit) for star in save.stars
                     if star.color != m.BLACK_HOLE
                     for orbit in range(m.MAX_ORBITS) if star.orbits[orbit] < 0]
            for planet in added:
                rules.randomize(planet, rng)
                self.assertEqual(planet.get("B", m.N_FARMS), m.SIZE_FARMS[planet.size])
                self.assertEqual(planet.get("B", m.N_FOOD), m.CLIMATE_FOOD[planet.climate])
            self.assertEqual({planet.kind for planet in added}, set(m.PLANET_KINDS))
            save.save()
            again = {planet.name: planet.describe() for planet in m.Save(path).planets}
            for planet in added:
                self.assertEqual(again[planet.name], planet.describe())


if __name__ == "__main__":
    unittest.main()
