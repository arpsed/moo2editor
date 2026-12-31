"""Uji moo2_save.py, ship_rules.py, dan design_advisor.py memakai contoh save di folder test_data.

early.GAM: awal permainan, late.GAM: akhir permainan, designs.GAM: rancangan Special 1-3,
interdictor.GAM: Artemis System Net dan Warp Interdictor yang dibangun game,
specials.GAM: peta Small dengan semua jenis kekayaan khusus (dipasang dengan corion2),
cluster.GAM: peta Cluster yang baru dibuat game.

Jalankan: python -m unittest -v   (dari folder save-editor)
"""

import shutil
import tempfile
import unittest
from pathlib import Path

import design_advisor as advisor
import moo2_save as m
from ship_rules import (BRANCHES, NEWEST_WEAPONS, WEAPONS, combat_speed, refresh_design,
                        ship_cost, ship_space, tech_level)

SAMPLES = Path(__file__).resolve().parent / "test_data"


class SaveTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "late.GAM"
        shutil.copyfile(SAMPLES / "late.GAM", self.path)
        self.save = m.Save(self.path)

    def leader(self, name):
        return next(x for x in self.save.leaders if x.name == name)

    def test_reads_known_values(self):
        human = self.save.players[self.save.human]
        self.assertEqual((human.name, human.race), ("Juan Cook", "HumanX"))
        self.assertEqual((human.bc, human.freighters, human.research), (162315, 55, 0))
        self.assertEqual(m.GOVERNMENTS[human.trait(0)], "Imperium")
        self.assertEqual(self.save.stardate, "3533.0")

    def test_stock_races_match_the_game(self):
        psilon = next(p for p in self.save.players if p.race == "Psilon")
        self.assertEqual((psilon.trait(4), psilon.trait(22)), (2, 1))
        sakkra = next(p for p in self.save.players if p.race == "Sakkra")
        self.assertEqual((sakkra.trait(0), sakkra.trait(1), sakkra.trait(13)), (0, 100, 1))

    def test_every_value_in_samples_is_recognised(self):
        for path in SAMPLES.glob("*.GAM"):
            save = m.Save(path)
            for player in save.players:
                for index, texts in m.TRAIT_TEXTS.items():
                    self.assertIn(player.trait(index), texts)
            for leader in save.leaders:
                self.assertLessEqual(leader.exp, m.EXP_MAX)
                for special in (False, True):
                    names = leader.special_skill_names if special else m.COMMON_SKILLS
                    bits = leader.get("I", m.L_SPECIAL if special else m.L_COMMON)
                    self.assertEqual(bits >> 2 * len(names), 0)

    def test_government_techs_follow_the_pattern_in_samples(self):
        for player in self.save.players:
            before = bytes(self.save.data)
            player.set_trait(0, player.trait(0))
            self.assertEqual(bytes(self.save.data), before)

    def test_edit_save_and_reopen(self):
        human = self.save.players[0]
        human.bc = 500000
        human.freighters = 100
        human.set_trait(4, 2)
        human.learn(m.TECHS.index("Xentronium Armor"))
        kronos = self.leader("Kronos")
        kronos.exp = 500
        kronos.set_skill(True, 7, 2)
        before = self.save.original
        backup = self.save.save()

        self.assertEqual(backup.read_bytes(), before)
        self.assertEqual(sorted(p.name for p in self.path.parent.iterdir()),
                         sorted([self.path.name, backup.name]))
        again = m.Save(self.path)
        self.assertEqual(len(again.data), len(before))
        human = again.players[0]
        self.assertEqual((human.bc, human.freighters, human.trait(4)), (500000, 100, 2))
        self.assertEqual(human.get("h", m.P_FREIGHTERS_FREE), 19 + 45)
        self.assertTrue(human.knows(m.TECHS.index("Xentronium Armor")))
        self.assertEqual(again.leaders[29].level, 5)
        self.assertIn(("Weaponry", 2), again.leaders[29].skills())
        again.leaders[29].exp = 1000
        self.assertEqual(again.leaders[29].level, 6)

    def test_unchanged_save_is_identical(self):
        self.save.save()
        self.assertEqual(self.path.read_bytes(), (SAMPLES / "late.GAM").read_bytes())

    def test_conflicting_traits_are_cleared(self):
        human = self.save.players[0]
        self.assertEqual(human.trait(22), 1)
        human.set_trait(21, 1)
        self.assertEqual((human.trait(21), human.trait(22)), (1, 0))

    def test_recruit_respects_limit_and_status(self):
        with self.assertRaises(ValueError):  # sudah punya 4 leader kapal
            self.save.recruit(self.leader("Dalan"), 0)
        with self.assertRaises(ValueError):  # bertugas di pemain lain
            self.save.recruit(self.leader("Kirsus"), 0)
        mentox = self.leader("Mentox")
        self.save.recruit(mentox, 0)
        self.assertEqual((mentox.status, mentox.player), (m.ST_IDLE, 0))
        with self.assertRaises(ValueError):  # leader koloni kini juga 4
            self.save.recruit(self.leader("Necron"), 0)
        self.save.revert(mentox, 0, m.LEADER_SIZE)
        self.assertFalse(self.save.dirty)

    def test_rejects_out_of_range(self):
        human = self.save.players[0]
        for field, value in (("bc", m.BC_MAX + 1), ("research", -1), ("freighters", 10)):
            with self.assertRaises(ValueError):
                setattr(human, field, value)
        self.assertFalse(self.save.dirty)

    def test_refuses_unknown_bytes(self):
        self.save.data[0x31B60] ^= 1
        with self.assertRaises(m.SaveError):
            self.save.save()
        self.assertEqual(self.path.read_bytes(), self.save.original)

    def test_detects_newer_file(self):
        newer = (SAMPLES / "designs.GAM").read_bytes()
        self.path.write_bytes(newer)
        self.save.players[0].bc = 1
        with self.assertRaises(m.ChangedOnDisk):
            self.save.save()
        self.assertEqual(self.path.read_bytes(), newer)
        backup = self.save.save(overwrite_newer=True)
        self.assertEqual(backup.read_bytes(), newer)

    def test_rejects_other_files(self):
        for content in (b"", b"bukan save", bytes(208000)):
            self.path.write_bytes(content)
            with self.assertRaises(m.SaveError):
                m.Save(self.path)

    def test_changes_are_described(self):
        self.save.players[0].bc = 7
        self.leader("Kronos").exp = 450
        self.assertEqual(self.save.changes(), [
            "Juan Cook: BC 162315 -> 7", "Leader Kronos: experience 417 -> 450"])

    def test_tax(self):
        human = self.save.players[0]
        human.tax = 20
        self.assertEqual(self.save.changes(), ["Juan Cook: Tarif pajak 0 -> 20"])
        with self.assertRaises(ValueError):
            human.tax = 25


class WorldTest(unittest.TestCase):
    """Koloni, planet, dan kapal."""

    setUp = SaveTest.setUp

    def colony(self, name):
        return next(c for c in self.save.colonies if c.name == name)

    def planet(self, name):
        return next(p for p in self.save.planets if p.name == name)

    def ships(self, name):
        return [s for s in self.save.ships if s.name == name]

    def samples(self):
        return [m.Save(path) for path in SAMPLES.glob("*.GAM")]

    def test_links_between_records(self):
        for save in self.samples():
            self.assertEqual(len({p.name for p in save.planets}), len(save.planets))
            self.assertGreaterEqual(len(save.planets), save._u16(m.PLANET_COUNT))
            for colony in save.colonies:
                self.assertEqual(colony.planet.colony_index, colony.index)
                self.assertIn(colony.planet.index, {p.index for p in save.planets})

    def test_rules_reproduce_samples(self):
        """Menulis ulang nilai yang sama tidak boleh mengubah satu byte pun."""
        for save in self.samples():
            for planet in save.planets:
                if planet.kind == 3:
                    planet.climate = planet.climate
                planet.kind = planet.kind
            for colony in save.colonies:
                self.assertLessEqual(colony.population, colony.max_population)
                for i in m.EDITABLE_BUILDINGS:
                    if colony.has_building(i):
                        colony.set_building(i, True)
            for ship in save.ships:
                exp = ship.get("H", m.H_CREW_EXP)
                self.assertEqual(ship.crew, sum(exp >= t for t in m.CREW_THRESHOLDS[1:]))
                ship.drive = ship.drive
                if not ship.damaged:
                    ship.repair()
            self.assertFalse(save.dirty)
            for colony in save.colonies:
                before = sorted(colony.colonists())
                colony.farmers = colony.farmers
                self.assertEqual(sorted(colony.colonists()), before)

    def test_installable_weapons_match_samples(self):
        for save in self.samples():
            # Avenger adalah rancangan Antaran dengan arah tembak yang berbeda
            ships = [x for x in save.ships if x.name != "Avenger"]
            for ship in (*ships, *save.designs):
                for kind, _, arc, mods, ammo in ship.weapons():
                    self.assertFalse(mods & ~m.AVAILABLE_MODS.get(kind, 0))
                    if kind in m.BEAMS:
                        self.assertIn(arc, m.ARCS)
                        self.assertEqual(ammo, 0)
                    elif kind in m.MISSILES:
                        self.assertEqual(arc, 16)
                        self.assertIn(ammo, m.MISSILE_AMMO)
                    elif kind in m.INSTALLABLE:
                        self.assertEqual((arc, ammo), m.INSTALLABLE[kind])

    def test_modification_codes_match_screenshots(self):
        """Rancangan Special 1-3 dibandingkan dengan screenshot-nya."""
        found = {d.name: d for d in m.Save(SAMPLES / "designs.GAM").designs}
        expected = {
            "Special 1": ("ENV", "OVR", "NR", "", "", "", "", ""),
            "Special 2": ("", "", "", "HV", "PD", "AP", "CO", "NR"),
            "Special 3": ("SP", "AF", "MV", "ECCM", "ARM", "EMG"),
        }
        for name, mods in expected.items():
            self.assertEqual(tuple(m.mods_text(w[3]) for w in found[name].weapons()), mods)

    def test_space_matches_game(self):
        """Ruang total dan ruang tersisa seperti yang dicatat di layar rancangan."""
        late = ((31, 28), (75, 68), (150, 137), (312, 279), (625, 560), (1500, 1370))
        early = tuple((total, total) for total in (25, 60, 120, 250, 500, 1200))
        for name, shield, expected in (("designs", 5, late), ("early", 0, early)):
            save = m.Save(SAMPLES / f"{name}.GAM")
            design = save.designs[0]
            for offset in range(m.H_SPECIALS, m.H_COMBAT_SPEED):
                design.put("B", offset, 0)
            design.shield = shield
            for size, numbers in enumerate(expected):
                design.put("B", m.H_CLASS, size)
                space = ship_space(design, save.players[0])
                self.assertEqual((space.total, space.free), numbers)

    def test_weapon_space_matches_screenshots(self):
        save = m.Save(SAMPLES / "designs.GAM")
        found = {d.name: ship_space(d, save.players[0]) for d in save.designs}
        self.assertEqual(found["Special 1"].weapons, (16, 27, 35, 1, 4, 30, 30, 12))
        self.assertEqual(found["Special 2"].weapons, (350, 50, 150, 30, 10, 4, 11, 3))
        self.assertEqual(found["Special 3"].weapons, (4, 11, 20, 35, 13, 40))
        self.assertEqual((found["Special 2"].total, found["Special 2"].pods), (875, 250))

    def test_all_designs_fit(self):
        for save in self.samples():
            for design in save.designs:
                self.assertGreaterEqual(ship_space(design, save.players[design.owner]).free, 0)

    def test_cost_and_speed_match_game(self):
        save = m.Save(SAMPLES / "designs.GAM")
        found = {d.name: (ship_cost(d, save.players[0]), combat_speed(d, save.players[0]))
                 for d in save.designs if d.owner == 0}
        self.assertEqual(found["Special 1"], (815, 19))
        self.assertEqual(found["Special 2"], (3123, 18))
        self.assertEqual(found["Special 3"], (829, 20))
        save = m.Save(SAMPLES / "early.GAM")
        designs = [d for d in save.designs if d.owner in (0, 4, 7)]
        self.assertEqual(len(designs), 15)
        for design in designs:
            self.assertEqual(ship_cost(design, save.players[design.owner]), design.cost)

    def test_ships_being_built_copy_their_design(self):
        designs = {bytes(self.save.data[d.base:d.base + d.SIZE]) for d in self.save.designs}
        building = [ship for ship in (m.Ship(self.save.data, i)
                                      for i in range(self.save._u16(m.SHIP_COUNT)))
                    if ship.get("B", m.H_STATUS) == 6 and ship.get("B", m.H_TYPE) == 0]
        self.assertEqual(len(building), 18)
        for ship in building:
            self.assertIn(bytes(self.save.data[ship.base:ship.base + m.DESIGN_SIZE]), designs)

    def test_design_edits(self):
        design = next(d for d in self.save.designs if d.name == "Knight")
        player, game = self.save.players[0], (design.cost, design.combat_speed)
        design.shield = 1
        refresh_design(design, player, self.save.original)
        self.assertNotEqual((design.cost, design.combat_speed), game)
        design.shield = 5
        refresh_design(design, player, self.save.original)
        self.assertFalse(self.save.dirty)  # kembali seperti semula

        design.name, design.hull = "Paladin II", 4
        design.set_weapon(0, kind=38, count=1)
        design.set_special(4, True)
        refresh_design(design, player, self.save.original)
        self.assertIn(design.get("B", m.H_PICTURE), range(32, 40))
        self.assertIn("Rancangan Paladin II: kelas Battleship -> Titan", self.save.changes())
        for wrong in ("", "Nama yang terlalu panjang", "Ksatria\u00e9"):
            with self.assertRaises(ValueError):
                design.name = wrong
        self.save.save()
        again = m.Save(self.path)
        saved = next(d for d in again.designs if d.name == "Paladin II")
        self.assertEqual((saved.ship_class, saved.weapon(0)), ("Titan", (38, 1, 16, 0, 0)))
        self.assertEqual((saved.cost, saved.combat_speed),
                         (ship_cost(saved, again.players[0]), combat_speed(saved, again.players[0])))
        self.assertEqual(len([s for s in again.ships if s.name == "Knight"]), 16)

    def test_weapon_modifications(self):
        ship = self.ships("Knight")[0]  # slot 3: phasor point defense
        ship.set_weapon_mod(3, m.HEAVY_MOUNT, True)
        self.assertEqual(m.mods_text(ship.weapon(3)[3]), "HV")
        ship.set_weapon_mod(3, 1 << 6, True)
        self.assertEqual(m.mods_text(ship.weapon(3)[3]), "HV SP")
        self.assertTrue(any("HV SP" in line for line in self.save.changes()))
        ship.set_weapon(3, kind=4)  # particle beam tidak punya shield piercing
        self.assertEqual(ship.weapon(3), (4, 3, 16, m.HEAVY_MOUNT, 0))
        with self.assertRaises(ValueError):
            ship.set_weapon_mod(3, 1 << 6, True)
        ship.set_weapon(3, kind=38)
        self.assertEqual(ship.weapon(3), (38, 3, 16, 0, 0))
        with self.assertRaises(ValueError):
            ship.set_weapon_mod(7, m.HEAVY_MOUNT, True)

    def test_crew_experience_is_kept_when_it_fits(self):
        ship = self.ships("Knight")[0]
        before = ship.get("H", m.H_CREW_EXP)
        ship.crew = ship.crew
        self.assertEqual(ship.get("H", m.H_CREW_EXP), before)
        # Elite dengan 300 poin, seperti tulisan editor versi lama
        ship.put("B", m.H_CREW, 3)
        ship.put("H", m.H_CREW_EXP, 300)
        self.assertEqual(ship.describe()["kru"], "Elite (pengalaman tidak sesuai)")
        ship.crew = 3
        self.assertEqual(ship.get("H", m.H_CREW_EXP), 500)

    def test_drive_speeds_match_samples(self):
        # Battleship Fusion milik Psilon dan Nuclear milik Klackon
        speeds = {}
        for save in self.samples():
            for ship in save.ships:
                if ship.ship_class == "Battleship" and not save.players[ship.owner].trait(29):
                    speeds[ship.drive] = (ship.get("B", m.H_SPEED), ship.get("B", m.H_COMBAT_SPEED))
        ship = next(s for s in self.ships("Knight"))
        self.assertEqual(speeds[6], (7, 15))
        for drive in (1, 2):
            ship.drive = drive
            self.assertEqual((ship.get("B", m.H_SPEED), ship.get("B", m.H_COMBAT_SPEED)),
                             speeds[drive])

    def test_moving_and_adding_colonists(self):
        colony = self.colony("Sol 3")
        self.assertEqual((colony.jobs(), colony.max_population), ([1, 6, 11], 22))
        colony.workers = 2
        self.assertEqual((colony.jobs(), colony.population), ([1, 2, 11], 14))
        colony.scientists = 19
        self.assertEqual((colony.jobs(), colony.population), ([1, 2, 19], 22))
        self.assertEqual({c & 0x7F for c in colony.colonists()}, {0})
        with self.assertRaises(ValueError):
            colony.farmers = 2
        self.assertEqual(colony.population, 22)

    def test_typing_does_not_lose_other_races(self):
        colony = next(c for c in self.save.colonies
                      if len({x & 15 for x in c.colonists()}) > 1 and c.farmers > 1)
        before, farmers = sorted(colony.colonists()), colony.farmers
        with_natives = any(x & 15 >= m.ANDROID_RACE for x in before)
        if with_natives:
            with self.assertRaises(ValueError):
                colony.farmers = 1
        colony.workers += 1
        colony.workers -= 1
        colony.farmers = farmers
        self.assertEqual(sorted(colony.colonists()), before)

    def star(self, name):
        return next(x for x in self.save.stars if x.name == name)

    def relations(self):
        """Isi save tanpa nomor planet, untuk dibandingkan sebelum dan sesudah."""
        facts = {(c.index, c.planet.star, *c.planet.describe().values())
                 for c in self.save.colonies}
        homes = {(p.index, m.Planet(self.save.data, p.get("H", m.P_HOME)).colony_index)
                 for p in self.save.players if p.get("H", m.P_HOME) != 0xFFFF}
        settlers = [m.Planet(self.save.data, self.save.data[at]).colony_index
                    for at in self.save._settler_bytes()]
        return facts, homes, settlers

    def test_new_planet(self):
        sol, before = self.star("Sol"), self.relations()
        planet = self.save.add_planet(sol, 0)
        self.assertEqual((planet.name, len(sol.planets)), ("Sol 1", 5))
        self.assertEqual(self.save.data[m.PLANET_COUNT], len(self.save.planets))
        self.assertEqual(self.relations(), before)
        planet.size, planet.climate = 4, 9
        self.assertEqual((planet.get("B", m.N_FARMS), planet.get("B", m.N_FOOD)), (10, 3))
        self.assertEqual(len(self.save.changes()), 1)
        self.assertIn("Sol 1: planet baru (orbit 1, tipe Planet, ukuran Huge",
                      self.save.changes()[0])
        for orbit in (0, 1):
            with self.assertRaises(ValueError):
                self.save.add_planet(sol, orbit)
        with self.assertRaises(ValueError):
            self.save.add_planet(self.star("Mensa"), 0)  # black hole
        self.save.save()
        again = m.Save(self.path)
        self.assertEqual(next(p for p in again.planets if p.name == "Sol 1").describe(),
                         planet.describe())
        self.assertEqual(self.save.changes(), [])

    def test_adding_then_removing_restores_the_file(self):
        for name in ("Sol", "Maretta"):
            star = self.star(name)
            planet = self.save.add_planet(star, 0)
            self.save.remove_planet(planet)
            self.assertFalse(self.save.dirty)

    def test_removing_a_planet_keeps_everything_else(self):
        before, count = self.relations(), len(self.save.planets)
        names = {p.name for p in self.save.planets}
        empty = [p for p in self.save.planets if not p.colony and p.special != m.ORION]
        gone = next(p for p in empty if 0 < p.index < 100)
        name, star = gone.name, m.Star(self.save.data, gone.star)
        self.save.remove_planet(gone)
        self.assertEqual(self.relations(), before)
        self.assertEqual(len(self.save.planets), count - 1)
        self.assertIn(f"{name} dihapus", self.save.changes())
        self.assertEqual(len(self.save.changes()), 1)
        self.save.save()
        again = m.Save(self.path)
        self.assertEqual(len(again.planets), count - 1)
        self.assertEqual({p.name for p in again.planets} | {f"{star.name} {len(star.planets) + 1}"},
                         names)

    def test_every_empty_planet_can_be_removed(self):
        before = self.relations()
        while empty := [p for p in self.save.planets if not p.colony]:
            self.save.remove_planet(empty[len(empty) // 2])
            self.assertEqual(self.relations(), before)
        self.save.save()
        self.assertEqual(len(m.Save(self.path).planets), len(self.save.colonies))

    def test_planets_that_must_stay(self):
        for name in ("Sol 3", "Orion 1"):
            with self.assertRaises(ValueError):
                self.save.remove_planet(self.planet(name))
        self.assertFalse(self.save.dirty)

    def test_moving_a_planet_between_orbits(self):
        hadar = self.star("Hadar")
        self.assertEqual([i >= 0 for i in hadar.orbits], [False, True, False, False, True])
        first, second = hadar.planets
        self.save.move_planet(hadar, 1, 4)
        self.assertEqual((first.orbit, second.orbit, first.name), (4, 1, "Hadar 2"))
        self.assertEqual(sorted(self.save.changes()), ["Hadar 1: orbit 5 -> 2",
                                                       "Hadar 2: orbit 2 -> 5"])
        self.save.move_planet(hadar, 4, 0)
        self.assertEqual(hadar.get("B", m.S_SELECTED), 1)  # orbit 2 masih terisi
        self.save.move_planet(hadar, 1, 2)
        self.assertEqual(hadar.get("B", m.S_SELECTED), 0)
        self.save.move_planet(hadar, 2, 4)
        self.save.move_planet(hadar, 0, 1)
        self.assertFalse(self.save.dirty)
        with self.assertRaises(ValueError):
            self.save.move_planet(hadar, 0, 1)
        with self.assertRaises(ValueError):
            self.save.move_planet(hadar, 4, 5)

    def leave_a_record_behind(self, planet):
        """Pindahkan planet ke catatan baru, seperti yang dilakukan game saat membuat peta."""
        data, index = self.save.data, m.planet_records(self.save.data)
        copy = m.Planet(data, index)
        data[copy.base:copy.base + copy.SIZE] = data[planet.base:planet.base + planet.SIZE]
        m.Star(data, planet.star).set_orbit(planet.orbit, index)
        data[m.PLANET_COUNT] = index + 1
        self.path.write_bytes(data)
        self.save = m.Save(self.path)
        return index

    def test_planet_records_left_behind_by_the_game(self):
        empty = [p for p in self.save.planets if not p.colony and p.special != m.ORION]
        old = next(p.index for p in empty if 0 < p.index < 100)
        new = self.leave_a_record_behind(m.Planet(self.save.data, old))
        self.assertNotIn(old, [p.index for p in self.save.planets])
        left = bytes(self.save.data[m.Planet(self.save.data, old).base:][:m.PLANET_SIZE])

        hadar = self.star("Hadar")
        self.save.move_planet(hadar, 1, 2)
        self.assertEqual(self.save._u16(m.PLANET_COUNT), new + 1)
        before, count = self.relations(), len(self.save.planets)
        added = self.save.add_planet(self.star("Sol"), 0)
        self.assertEqual(added.index, new + 1)
        self.save.save()
        self.save = m.Save(self.path)
        self.assertEqual((self.relations(), len(self.save.planets)), (before, count + 1))
        self.assertEqual(bytes(self.save.data[m.Planet(self.save.data, old).base:][:m.PLANET_SIZE]),
                         left)
        self.assertEqual(self.save._u16(m.PLANET_COUNT), new + 2)

    def test_a_leftover_at_the_end_never_returns_to_an_orbit(self):
        empty = [p for p in self.save.planets if not p.colony and p.special != m.ORION]
        chosen, other = [p for p in empty if 0 < p.index < 100][:2]
        name, star, orbit = chosen.name, chosen.star, chosen.orbit
        new = self.leave_a_record_behind(chosen)
        # Tukar isinya supaya catatan yang tersisa justru yang terakhir
        data = self.save.data
        m.Star(data, star).set_orbit(orbit, chosen.index)
        self.path.write_bytes(data)
        self.save = m.Save(self.path)
        before, names = self.relations(), {p.name for p in self.save.planets}
        self.assertEqual(m.planet_records(self.save.data), new + 1)
        gone = m.Planet(self.save.data, other.index)
        self.save.remove_planet(gone)
        self.save.save()
        self.save = m.Save(self.path)
        self.assertEqual(self.relations(), before)
        self.assertEqual(len(self.save.planets), len(names) - 1)
        self.assertEqual(m.Star(self.save.data, star).orbits[orbit], chosen.index)
        self.assertIn(name, [p.name for p in self.save.planets])
        self.assertEqual(self.save._u16(m.PLANET_COUNT), new)

    def test_every_planet_setting_can_be_saved_on_its_own(self):
        for field, value in (("size", 4), ("size", 0), ("climate", 9), ("minerals", 4),
                             ("gravity", 2), ("special", 0), ("soil_enriched", True)):
            with self.subTest(field, value=value):
                changed = 0
                for planet in self.save.planets:
                    if planet.kind == 3 and getattr(planet, field) != value:
                        try:
                            setattr(planet, field, value)
                            changed += 1
                        except ValueError:
                            pass
                self.assertGreater(changed, 0)
                self.save.save()

    def test_a_planet_move_that_cannot_be_saved_is_refused_at_once(self):
        colony = self.colony("Sol 3")
        m.Planet(self.save.data, colony.planet.index).put("h", m.N_COLONY, -1)
        with self.assertRaises(ValueError):
            self.save.move_planet(self.star("Hadar"), 1, 2)

    def test_maps(self):
        for name, expected in (("late", ("Huge", (1518, 1200), (1182, 77))),
                               ("specials", ("Small", (506, 400), (179, 364))),
                               ("cluster", ("Cluster", (1011, 800), (527, 653)))):
            save = m.Save(SAMPLES / f"{name}.GAM")
            sol = next(star for star in save.stars if star.name == "Sol")
            self.assertEqual((save.map_name, m.map_size(save.data), sol.position), expected)

    def test_system_specials_in_samples(self):
        """Kekayaan di bintang yang dicatat game selalu ada di salah satu planetnya."""
        for path in SAMPLES.glob("*.GAM"):
            for star in m.Save(path).stars:
                self.assertIn(star.special, m.SPECIALS)
                if star.special in m.PLANET_SPECIALS:
                    self.assertIn(star.special, [p.special for p in star.planets])

    def heroes(self, save):
        return sorted(leader.location for leader in save.leaders if leader.status == m.ST_LOST)

    def test_every_lost_hero_system_has_its_leader(self):
        for path in SAMPLES.glob("*.GAM"):
            save = m.Save(path)
            systems = [star.index for star in save.stars if star.special == m.LOST_HERO]
            self.assertEqual(self.heroes(save), systems)
            self.assertTrue(all(save.stars[i].hero is not None for i in systems))

    def test_choosing_a_lost_hero(self):
        save = m.Save(SAMPLES / "specials.GAM")
        stars = {star.name: star for star in save.stars}
        eridanus, panthera = stars["Eridanus"], stars["Panthera"]
        names = [leader.name for leader in save.leaders]
        cyr, kronos = names.index("Cyr"), names.index("Kronos")
        self.assertEqual((panthera.hero, eridanus.hero), (cyr, None))
        eridanus.special = m.LOST_HERO
        self.assertEqual(self.heroes(save), [panthera.index, eridanus.index])
        eridanus.hero = kronos
        self.assertEqual(eridanus.hero, kronos)
        self.assertEqual(self.heroes(save), [panthera.index, eridanus.index])
        self.assertEqual(save.changes(), [
            "Leader Kronos: menunggu ditemukan di Eridanus",
            "Sistem Eridanus: kekayaan khusus Space monster -> Lost hero"])
        with self.assertRaises(ValueError):  # sudah menunggu di Panthera
            eridanus.hero = cyr
        with self.assertRaises(ValueError):
            save.recruit(save.leaders[kronos], 0)
        with self.assertRaises(ValueError):
            stars["Sol"].hero = kronos
        # Bentuk data leader sama dengan yang ditulis game untuk Cyr
        self.assertEqual(save.leaders[kronos].get("6s", m.L_LOCATION)[2:],
                         save.leaders[cyr].get("6s", m.L_LOCATION)[2:])
        eridanus.special = 9
        self.assertFalse(save.dirty)
        panthera.special = 0
        self.assertEqual(save.changes()[0], "Leader Cyr: tidak lagi menunggu ditemukan")
        panthera.special = m.LOST_HERO
        panthera.hero = cyr
        self.assertFalse(save.dirty)

    def test_missing_hero_can_be_repaired(self):
        save = m.Save(SAMPLES / "specials.GAM")
        eridanus = next(star for star in save.stars if star.name == "Eridanus")
        eridanus.put("B", m.S_SPECIAL, m.LOST_HERO)
        self.assertIsNone(eridanus.hero)
        eridanus.special = m.LOST_HERO
        self.assertIsNotNone(eridanus.hero)

    def test_reverting_a_leader_keeps_lost_heroes_in_place(self):
        save = m.Save(SAMPLES / "specials.GAM")
        stars = {star.name: star for star in save.stars}
        stars["Eridanus"].special = m.LOST_HERO
        hero = save.leaders[stars["Eridanus"].hero]
        hero.exp += 60
        save.revert_leader(hero)
        self.assertEqual((hero.exp, stars["Eridanus"].hero), (0, hero.index))
        cyr = save.leaders[stars["Panthera"].hero]
        stars["Panthera"].special = 0
        save.recruit(cyr, 0)
        save.revert_leader(cyr)
        self.assertEqual((cyr.status, cyr.player), (m.ST_UNAVAILABLE, -1))

    def test_wormholes_connect_both_ends(self):
        save = m.Save(SAMPLES / "specials.GAM")
        stars = {star.name: star for star in save.stars}
        mutlat, polaris, sol, orion = (stars[n] for n in ("Mutlat", "Polaris", "Sol", "Orion"))
        self.assertEqual((mutlat.wormhole, polaris.wormhole), (polaris.index, mutlat.index))
        sol.wormhole = orion.index
        sol.wormhole = mutlat.index
        self.assertEqual([s.wormhole for s in (mutlat, polaris, sol, orion)],
                         [sol.index, -1, mutlat.index, -1])
        mutlat.wormhole = polaris.index
        self.assertFalse(save.dirty)
        mutlat.wormhole = -1
        self.assertEqual((mutlat.wormhole, polaris.wormhole), (-1, -1))
        for target in (mutlat.index, len(save.stars)):
            with self.assertRaises(ValueError):
                mutlat.wormhole = target
        with self.assertRaises(ValueError):
            self.star("Mensa").wormhole = self.star("Sol").index

    def test_monsters_are_the_ships_no_player_owns(self):
        found = {}
        for name in ("early", "cluster", "specials", "late"):
            save = m.Save(SAMPLES / f"{name}.GAM")
            found[name] = {save.stars[star].name: names
                           for star, names in save.monsters().items()}
        self.assertEqual(found, {
            "early": {"Orion": ["Guardian"], "Hadar": ["Hydra"], "Zib": ["Crystal"],
                      "Menita": ["Dragon"]},
            "cluster": {"Orion": ["Guardian"], "Lyae": ["Crystal"], "Goi": ["Dragon"],
                        "Phobeus": ["Dragon"]},
            "specials": {"Orion": ["Guardian"]},
            "late": {}})  # semuanya sudah dikalahkan

    def test_moving_a_star_takes_its_ships_along(self):
        ships = [m.Ship(self.save.data, i) for i in range(self.save._u16(m.SHIP_COUNT))]
        ships = [ship for ship in ships if ship.get("B", m.H_STATUS) != 5]  # kapal hancur
        hadar = self.star("Hadar")
        there = [ship for ship in ships if ship.position == hadar.position]
        elsewhere = [(ship, ship.position) for ship in ships if ship.position != hadar.position]
        self.assertTrue(there)
        hadar.x, hadar.y = 973, 297
        self.assertEqual({ship.position for ship in there}, {(973, 297)})
        self.assertTrue(all(ship.position == before for ship, before in elsewhere))
        self.assertEqual(self.save.changes(), ["Sistem Hadar: posisi 1013, 282 -> 973, 297"])
        for field, value in (("x", 27), ("x", 1491), ("y", 5000)):
            with self.assertRaises(ValueError):
                setattr(hadar, field, value)
        self.save.save()
        self.assertEqual(m.Save(self.path).stars[hadar.index].position, (973, 297))
        sol = self.star("Sol")
        sol.y = hadar.y
        with self.assertRaises(ValueError):  # bertumpuk
            sol.x = hadar.x + 5

    def wrong_lanes(self, save):
        """Pasangan bintang yang hitungan jalurnya berbeda dengan catatan game."""
        blocked, count = m.blocked_lanes(save.data), len(save.stars)
        return [(i, j) for i in range(count) for j in range(i + 1, count)
                if save.stars[i].is_blocked(j) != ((i, j) in blocked)]

    def test_black_hole_lanes(self):
        cluster = m.Save(SAMPLES / "cluster.GAM")
        self.assertEqual(len(self.wrong_lanes(cluster)), 1)
        # Black hole kedua, Ghamus, tidak menghalangi jalur di save ini. Sebabnya belum
        # diketahui, jadi catatan game dibiarkan selama bintangnya tidak diubah
        ghamus = self.star("Ghamus")
        ghamus.put("B", m.S_COLOR, 4)
        self.assertEqual([pair for pair in self.wrong_lanes(self.save)
                          if ghamus.index not in pair], [])

    def test_lanes_follow_the_black_hole(self):
        before = [self.save.data[star.base + 31:star.base + 40] for star in self.save.stars]
        self.star("Sol").size = 1  # perubahan yang tidak memengaruhi jalur
        self.save.save()
        self.assertEqual([self.save.data[star.base + 31:star.base + 40]
                          for star in self.save.stars], before)
        for name in ("Mensa", "Ghamus"):
            self.star(name).color = 4
        self.save.save()
        self.assertFalse(any(star.is_blocked(i) for star in self.save.stars
                             for i in range(len(self.save.stars))))
        self.star("Mensa").color = m.BLACK_HOLE
        self.save.save()
        self.assertEqual(self.wrong_lanes(self.save), [])
        for name in ("Sol", "Orion", "Desmos"):
            with self.assertRaises(ValueError):
                self.star(name).color = m.BLACK_HOLE

    def test_system_data(self):
        sol = self.star("Sol")
        sol.name, sol.size, sol.color, sol.special = "Matahari", 2, 0, 5
        sol.gift_taken, sol.in_nebula = False, True
        sol.set_visited(0, False)
        sol.set_visited(3, True)
        self.assertEqual(self.save.changes(), [
            "Sistem Matahari: nama Sol -> Matahari",
            "Sistem Matahari: ukuran Besar -> Kecil",
            "Sistem Matahari: warna Putih -> Biru",
            "Sistem Matahari: kekayaan khusus - -> Gem deposits",
            "Sistem Matahari: hadiah artifact sudah diambil -> belum diambil",
            "Sistem Matahari: nebula di luar -> di dalam",
            "Sistem Matahari: dikunjungi Juan Cook -> Everial"])
        self.save.save()
        self.assertEqual(m.Save(self.path).stars[sol.index].describe(), sol.describe())
        self.assertEqual(self.planet("Matahari 1").star, sol.index)
        for name in ("", "Orion", "Terlalu panjang", "Bintang é"):
            with self.assertRaises(ValueError):
                sol.name = name

    def test_system_special_follows_its_planet(self):
        zib = self.star("Zib")
        planet = next(p for p in zib.planets if p.special == zib.special)
        planet.special = 4
        self.assertEqual(zib.special, 4)
        planet.special = 0
        self.assertEqual(zib.special, 0)
        for special in (*m.PLANET_SPECIALS, m.ORION):
            with self.assertRaises(ValueError):
                zib.special = special
        for special in (2, 3, 8, 9):  # tidak terikat planet
            zib.special = special
            planet.special = 5
            planet.special = 0
            self.assertEqual(zib.special, special)

    def test_natives_need_an_empty_planet(self):
        empty = next(p for p in self.save.planets if p.kind == 3 and not p.colony)
        star = m.Star(self.save.data, empty.star)
        for special in (m.NATIVES, m.SPLINTER):
            empty.special = star.special = special
            with self.assertRaises(ValueError):
                empty.kind = 1
            with self.assertRaises(ValueError):
                self.planet("Sol 1").special = special
        self.save.remove_planet(empty)
        self.assertEqual(star.special, 0)

    def test_specials_from_the_old_editor_can_be_replaced(self):
        save = m.Save(SAMPLES / "specials.GAM")
        for name, special in (("Sol 1", 2), ("Sol 2", 3), ("Eridanus 1", 8), ("Eridanus 2", 9)):
            planet = next(p for p in save.planets if p.name == name)
            self.assertEqual(planet.special, special)
            self.assertNotIn(special, planet.special_choices)
            planet.special = 0

    def test_last_colonist_stays(self):
        colony = next(c for c in self.save.colonies if c.population == 1 and c.workers == 1)
        with self.assertRaises(ValueError):
            colony.workers = 0

    def test_buildings_replace_each_other(self):
        colony = self.colony("Sol 3")
        self.assertTrue(colony.has_building(40))
        colony.set_building(41, True)
        self.assertEqual([colony.has_building(i) for i in (40, 8, 41)], [False, False, True])
        for locked in m.LOCKED_BUILDINGS:
            with self.assertRaises(ValueError):
                colony.set_building(locked, True)

    def test_capitols_stand_on_the_home_planet(self):
        for save in self.samples():
            for colony in save.colonies:
                if colony.has_building(m.CAPITOL):
                    owner = save.players[colony.owner]
                    self.assertEqual(owner.get("H", m.P_HOME), colony.planet.index)
                    self.assertNotIn(owner.trait(0), m.UNIFICATIONS)

    def test_capitol_moves_with_the_home_planet(self):
        old, new = self.colony("Sol 3"), self.colony("Orion 1")
        others = [c for c in self.save.colonies
                  if c.owner != old.owner and c.has_building(m.CAPITOL)]
        new.set_building(m.CAPITOL, True)
        self.assertFalse(old.has_building(m.CAPITOL))
        self.assertEqual(self.save.players[0].get("H", m.P_HOME), new.planet.index)
        self.assertTrue(all(c.has_building(m.CAPITOL) for c in others))
        self.assertEqual(sorted(self.save.changes()), ["Orion 1: Capitol tidak ada -> ada",
                                                       "Sol 3: Capitol ada -> tidak ada"])
        old.set_building(m.CAPITOL, True)
        self.assertFalse(self.save.dirty)
        klackon = next(c for c in self.save.colonies if not c.is_outpost
                       and self.save.players[c.owner].trait(0) in m.UNIFICATIONS)
        with self.assertRaises(ValueError):
            klackon.set_building(m.CAPITOL, True)
        self.assertFalse(self.save.dirty)

    def test_portal_matches_the_save_where_the_game_built_it(self):
        save = m.Save(SAMPLES / "designs.GAM")
        orion = next(c for c in save.colonies if c.name == "Orion 1")
        star = m.Record(save.data, m.STARS + m.STAR_SIZE * orion.planet.star)
        self.assertEqual(star.get("B", m.S_PORTAL), 1)
        orion.set_building(m.DIMENSIONAL_PORTAL, False)
        self.assertEqual(star.get("B", m.S_PORTAL), 0)
        neighbour = next(c for c in save.colonies if c.name == "Orion 2")
        neighbour.set_building(m.DIMENSIONAL_PORTAL, True)
        orion.set_building(m.DIMENSIONAL_PORTAL, True)
        neighbour.set_building(m.DIMENSIONAL_PORTAL, False)
        self.assertEqual(star.get("B", m.S_PORTAL), 1)
        self.assertFalse(save.dirty)

    def test_star_buildings_match_the_save_where_the_game_built_them(self):
        """Artemis di Sol 3, Warp Interdictor di Talas 1, Hadar 1, dan Orion 1."""
        save = m.Save(SAMPLES / "interdictor.GAM")
        colony = {c.name: c for c in save.colonies}
        built = {(m.ARTEMIS, "Sol 3"), (m.INTERDICTOR, "Talas 1"), (m.INTERDICTOR, "Hadar 1"),
                 (m.INTERDICTOR, "Orion 1")}
        for building in m.ONE_PER_STAR:
            offset = m.STAR_BUILDINGS[building]
            stars = {star.name for star in save.stars if star.get("B", offset)}
            self.assertEqual(stars, {name[:-2] for kind, name in built if kind == building})
        with self.assertRaises(ValueError):  # satu per sistem
            colony["Talas 2"].set_building(m.INTERDICTOR, True)
        with self.assertRaises(ValueError):  # hanya terbukti untuk pemain pertama
            colony["Trilar 3"].set_building(m.ARTEMIS, True)
        for kind, name in built:
            colony[name].set_building(kind, False)
        self.assertFalse(any(star.get("B", m.STAR_BUILDINGS[kind]) for star in save.stars
                             for kind in m.ONE_PER_STAR))
        for kind, name in built:
            colony[name].set_building(kind, True)
        self.assertFalse(save.dirty)

    def test_soil_enrichment_belongs_to_the_planet(self):
        colony = self.colony("Sol 3")
        planet = colony.planet
        self.assertEqual((colony.has_building(m.SOIL_ENRICHMENT), planet.get("B", m.N_FOOD)),
                         (True, 4))
        colony.set_building(m.SOIL_ENRICHMENT, False)
        self.assertEqual(planet.get("B", m.N_FOOD), 3)
        self.assertEqual(self.save.changes(), ["Sol 3: Soil Enrichment ada -> tidak ada"])
        planet.climate = m.BARREN
        with self.assertRaises(ValueError):
            colony.set_building(m.SOIL_ENRICHMENT, True)
        planet.climate = 9
        colony.set_building(m.SOIL_ENRICHMENT, True)
        self.assertFalse(self.save.dirty)

    def test_saving_new_buildings(self):
        for building in (m.CAPITOL, m.DIMENSIONAL_PORTAL, m.SOIL_ENRICHMENT):
            self.colony("Orion 1").set_building(building, True)
        self.save.save()
        orion = next(c for c in m.Save(self.path).colonies if c.name == "Orion 1")
        self.assertTrue(all(orion.has_building(i) for i in (
            m.CAPITOL, m.DIMENSIONAL_PORTAL, m.SOIL_ENRICHMENT)))

    def test_climate_updates_food_and_colony(self):
        colony = next(c for c in self.save.colonies if c.planet.climate == m.RADIATED
                      and any(c.has_building(i) for i in m.SHIELDS))
        self.assertEqual(colony.climate, m.BARREN)
        planet = colony.planet
        planet.climate = 8
        self.assertEqual((colony.climate, planet.get("B", m.N_FOOD)), (8, 2))
        planet.climate = m.RADIATED
        self.assertEqual((colony.climate, planet.get("B", m.N_FOOD)), (m.BARREN, 0))
        self.assertFalse(self.save.dirty)

    def test_planet_restrictions(self):
        orion = self.planet("Orion 1")
        with self.assertRaises(ValueError):  # sudah ada koloni
            orion.kind = 1
        asteroid = next(p for p in self.save.planets if p.kind == 1)
        with self.assertRaises(ValueError):
            asteroid.climate = 9
        asteroid.kind = 3
        asteroid.climate = 9
        asteroid.size = 4
        self.assertEqual(asteroid.describe()["iklim"], "Gaia")

    def test_orion_special_can_be_replaced_and_restored(self):
        orion, neighbour = self.planet("Orion 1"), self.planet("Orion 2")
        with self.assertRaises(ValueError):  # hanya boleh ada satu
            neighbour.special = m.ORION
        orion.special = 10
        self.save.save()
        orion = next(p for p in m.Save(self.path).planets if p.name == "Orion 1")
        self.assertEqual(orion.special, 10)
        orion.special = m.ORION
        with self.assertRaises(ValueError):
            self.planet("Sol 1").special = m.ORION
        with self.assertRaises(ValueError):  # butuh data di luar planet
            orion.special = 6

    def test_ship_edits_survive_saving(self):
        knights = self.ships("Knight")
        self.assertEqual(len(knights), 16)
        for ship in knights:
            ship.armor, ship.crew = 6, 4
            ship.set_special(27, True)
            ship.set_weapon(0, kind=11, count=8)
            ship.set_weapon(1, ammo=10)
        changes = self.save.changes()
        self.assertIn("16 kapal: armor Adamantium -> Xentronium", changes)
        self.save.save()
        again = next(s for s in m.Save(self.path).ships if s.name == "Knight")
        self.assertEqual((again.armor, again.crew, again.has_special(27)), (6, 4, True))
        self.assertEqual(again.weapon(0), (11, 8, 2, m.HEAVY_MOUNT, 0))
        self.assertEqual(again.get("H", m.H_CREW_EXP), 1000)
        self.assertEqual(again.weapon(1)[4], 10)

    def test_weapon_slots_stay_contiguous(self):
        ship = self.ships("Knight")[0]
        before = ship.weapons()
        ship.set_weapon(1, kind=0)
        self.assertEqual(ship.weapons(), [before[0], *before[2:]])
        with self.assertRaises(ValueError):
            ship.set_weapon(7, kind=9)
        ship.set_weapon(3, kind=21)
        self.assertEqual(ship.weapon(3), (21, 1, 16, 0, 10))
        with self.assertRaises(ValueError):
            ship.set_weapon(3, arc=1)
        with self.assertRaises(ValueError):  # senjata monster
            ship.set_weapon(3, kind=40)

    def test_repair(self):
        ship = self.ships("Knight")[0]
        ship.put("H", 125, 40)
        ship.put("B", m.H_WEAPONS + 3, 1)
        self.assertTrue(ship.damaged)
        ship.repair()
        self.assertFalse(ship.damaged)
        self.assertFalse(self.save.dirty)



class WeaponOrderTest(unittest.TestCase):
    def test_newest_technology_comes_first(self):
        self.assertEqual(sorted(NEWEST_WEAPONS), sorted(m.INSTALLABLE))
        for branch in BRANCHES:
            fields = [WEAPONS[kind][2] for kind in NEWEST_WEAPONS if WEAPONS[kind][2] in branch]
            self.assertEqual(fields, sorted(fields, key=branch.index, reverse=True))
        missiles = [m.WEAPONS[kind] for kind in NEWEST_WEAPONS if kind in m.MISSILES]
        self.assertEqual(missiles, ["Zeon Missile", "Pulson Missile", "Merculite Missile",
                                    "Nuclear Missile"])


class AdvisorTest(unittest.TestCase):
    def suggestions(self):
        """(pemain, rancangan) untuk semua gaya di semua contoh save."""
        for path in SAMPLES.glob("*.GAM"):
            save = m.Save(path)
            for design in save.designs:
                player = save.players[design.owner]
                for style in advisor.STYLES:
                    before = bytes(save.data)
                    try:
                        advisor.suggest(design, player, style, 5)
                    except ValueError:
                        self.assertEqual(bytes(save.data), before)
                        self.assertNotEqual(style, "mixed")
                    else:
                        yield player, design

    def test_tables_match_the_technology_names(self):
        for group in (advisor.BEAMS, advisor.MISSILES, advisor.BOMBS):
            for kind, (tech, *_) in group.items():
                self.assertEqual(m.TECHS[tech].split()[0], m.WEAPONS[kind].split()[0])
        self.assertLessEqual(set(m.SHIP_SPECIALS), set(m.TECHS))

    def test_mod_levels_hold_for_designs_made_by_the_game(self):
        for path in SAMPLES.glob("*.GAM"):
            save = m.Save(path)
            for design in save.designs:
                for kind, _, _, mods, _ in design.weapons():
                    level = tech_level(save.players[design.owner], WEAPONS[kind][2])
                    for short in m.mods_text(mods).split():
                        if short != "EMG":
                            self.assertLessEqual(advisor.MOD_LEVELS[short], level)

    def test_suggestions_fit_and_use_known_technology_only(self):
        techs = {kind: tech for group in (advisor.BEAMS, advisor.MISSILES, advisor.BOMBS)
                 for kind, (tech, *_) in group.items()}
        for player, design in self.suggestions():
            space = ship_space(design, player)
            self.assertGreaterEqual(space.free, 0)
            self.assertLess(space.free, max(0.21 * space.total, 1))
            self.assertTrue(design.weapons())
            for kind, _, _, mods, _ in design.weapons():
                self.assertTrue(player.knows(techs[kind]))
                level = tech_level(player, WEAPONS[kind][2])
                self.assertTrue(all(advisor.MOD_LEVELS[short] <= level
                                    for short in m.mods_text(mods).split()))
            fitted = {i for i in range(1, len(m.SHIP_SPECIALS)) if design.has_special(i)}
            self.assertTrue(all(player.knows(m.TECHS.index(m.SHIP_SPECIALS[i])) for i in fitted))
            self.assertFalse(any(set(pair) <= fitted for pair in advisor.EXCLUSIVE))
            self.assertTrue(design.shield or not fitted & set(advisor.NEEDS_SHIELD))

    def test_suggestion_keeps_name_and_class(self):
        save = m.Save(SAMPLES / "late.GAM")
        knight = next(d for d in save.designs if d.name == "Knight")
        advisor.suggest(knight, save.players[0], "beam", 5)
        self.assertEqual((knight.name, knight.ship_class), ("Knight", "Battleship"))
        self.assertEqual((m.SHIP_SHIELDS[knight.shield], m.SHIP_ARMORS[knight.armor],
                          m.SHIP_DRIVES[knight.drive]), ("Class X", "Adamantium", "Interphased"))
        self.assertTrue(all(weapon[0] in advisor.BEAMS for weapon in knight.weapons()))


if __name__ == "__main__":
    unittest.main()
