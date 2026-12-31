"""Aturan ruang, biaya, dan kecepatan tempur kapal.

Angkanya berasal dari tabel bawaan patch MOO2 1.50 (moo2mod.com), dan hasilnya sudah
dicocokkan dengan layar rancangan versi 1.40b23. Komputer, armor, dan mesin tidak
memakan ruang. Armor dan mesin tidak menambah biaya.
"""

from typing import NamedTuple

import moo2_save as m

# Enam angka di tabel mengikuti urutan kelas kapal: Frigate sampai Doom Star
HULL_SPACE = (25, 60, 120, 250, 500, 1200)
HULL_COST = (20, 70, 250, 600, 1500, 4000)
BASE_SPEED = (10, 8, 6, 5, 4, 3)  # kecepatan tempur mesin Nuclear saat kapal penuh
EMPTY_BONUS = 10  # tambahan kecepatan tempur saat kapal kosong
MEGAFLUXERS = m.TECHS.index("Megafluxers")  # menambah ruang lambung 25%
BATTLE_PODS = m.SHIP_SPECIALS.index("Battle Pods")
POD_SPACE = (12, 30, 60, 125, 250, 600)
POD_COST = (20, 60, 175, 400, 800, 2500)

# Urutan bidang riset di tiap cabang. Peralatan mengecil satu tingkat untuk setiap
# bidang sesudahnya di cabang yang sama, termasuk bidang lanjutan (hyper-advanced).
BRANCHES = (
    (18, 1, 34, 35, 44, 30, 17, 70),  # Biologi
    (55, 23, 5, 41, 13, 46, 37, 38, 40),  # Tenaga
    (57, 31, 66, 54, 16, 65, 52, 59, 51, 39, 69),  # Fisika
    (29, 4, 3, 21, 20, 62, 63, 19, 8, 11, 67, 42, 58),  # Konstruksi
    (7, 36, 45, 27, 72, 64, 26, 61, 71, 68),  # Medan gaya
    (22, 9, 2, 47, 53, 50, 48),  # Kimia
    (28, 56, 15, 60, 14, 25, 24, 33, 49),  # Komputer
    (10, 73, 43, 12, 6, 32),  # Sosiologi
)

# Persentase ukuran dan biaya pada tingkat 0-5. Ukuran tergantung kelompok penyusutan.
SHRINK = {1: (100, 80, 65, 50, 35, 25), 2: (100, 80, 70, 60, 50, 40), 3: (100,) * 6}
DISCOUNT = (100, 75, 55, 40, 30, 25)

SHIELD_SPACE = (5, 10, 20, 50, 100, 200)
SHIELD_COST = (3, 5, 10, 25, 50, 100)
SHIELD_FIELDS = (7, 45, 64, 61, 68)  # bidang riset Class I sampai Class X
COMPUTER_COST = (5, 15, 50, 125, 300, 800)
COMPUTER_FIELDS = (28, 56, 60, 25, 49)

# {jenis: (ukuran, biaya, bidang riset, kelompok penyusutan)}. Bidang 0: tidak pernah
# mengecil. Untuk missile, ukuran dan biaya ditentukan oleh amunisinya.
WEAPONS = {
    1: (10, 7, 7, 1),  # Mass Driver
    2: (10, 10, 64, 1),  # Gauss Cannon
    3: (10, 5, 57, 1),  # Laser Cannon
    4: (15, 35, 0, 1),  # Particle Beam
    5: (10, 6, 31, 1),  # Fusion Beam
    6: (30, 15, 41, 1),  # Ion Pulse Cannon
    7: (15, 12, 16, 1),  # Graviton Beam
    8: (10, 8, 54, 1),  # Neutron Blaster
    9: (10, 10, 52, 1),  # Phasor
    10: (20, 25, 51, 1),  # Disrupter
    11: (30, 75, 0, 1),  # Death Ray
    12: (25, 15, 59, 1),  # Plasma Cannon
    13: (50, 40, 0, 2),  # Spatial Compressor
    14: (0, 0, 22, 1),  # Nuclear Missile
    15: (0, 0, 2, 1),  # Merculite Missile
    16: (0, 0, 47, 1),  # Pulson Missile
    17: (0, 0, 50, 1),  # Zeon Missile
    18: (20, 15, 13, 2),  # Anti-Matter Torpedo
    19: (30, 20, 38, 2),  # Proton Torpedo
    20: (40, 75, 40, 2),  # Plasma Torpedo
    21: (5, 3, 55, 1),  # Nuclear Bomb
    22: (7, 5, 5, 1),  # Fusion Bomb
    23: (7, 6, 13, 1),  # Anti-Matter Bomb
    24: (10, 9, 40, 1),  # Neutronium Bomb
    25: (5, 5, 1, 1),  # Death Spores
    26: (7, 8, 17, 1),  # Bioterminator
    27: (50, 75, 39, 1),  # Mauler Device
    28: (25, 10, 63, 3),  # Assault Shuttles
    29: (80, 50, 42, 3),  # Heavy Fighters
    30: (60, 30, 11, 3),  # Bombers
    31: (30, 10, 4, 3),  # Interceptors
    32: (75, 75, 26, 2),  # Stasis Field
    33: (20, 5, 4, 2),  # Anti-Missile Rockets
    34: (75, 50, 36, 2),  # Gyro Destabilizer
    35: (40, 40, 59, 2),  # Plasma Web
    36: (50, 30, 72, 2),  # Pulsar
    37: (150, 150, 0, 2),  # Black Hole Generator
    38: (500, 500, 69, 2),  # Stellar Converter
    39: (30, 20, 16, 2),  # Tractor Beam
}
# {bidang riset: biaya riset dalam RP}, untuk bidang yang memuat senjata
RESEARCH_COST = {
    22: 50, 55: 50, 57: 50, 4: 80, 31: 150, 5: 250, 7: 250, 1: 400, 2: 650, 36: 650,
    41: 900, 54: 900, 63: 900, 16: 1150, 47: 1150, 11: 2000, 13: 2000, 52: 2000, 72: 2000,
    64: 2750, 26: 3500, 59: 3500, 17: 4500, 38: 4500, 50: 4500, 51: 4500, 39: 6000,
    42: 6000, 40: 10000, 69: 15000,
    0: 99999,  # teknologi Antaran tidak bisa diriset, jadi dianggap paling akhir
}
# Senjata yang boleh dipasang, dari teknologi paling baru ke paling lama
NEWEST_WEAPONS = tuple(sorted(
    m.INSTALLABLE, key=lambda kind: (-RESEARCH_COST[WEAPONS[kind][2]], kind)))
MISSILE_SIZE = {2: 10, 5: 20, 10: 30, 15: 35, 20: 40}
ARC_EXTRA = {2: 25, 4: 25, 16: 50}  # persen, hanya untuk beam
MOUNT_SCALE = {m.HEAVY_MOUNT: 200, m.POINT_DEFENSE: 50}  # persen
MOD_EXTRA = {"AP": 50, "CO": 50, "NR": 25, "SP": 50, "AF": 50, "ENV": 100, "MV": 100,
             "ECCM": 25, "ARM": 25, "FST": 25, "EMG": 300, "OVR": 50}

# {perangkat: (ukuran, biaya, bidang riset, kelompok penyusutan)}
DEVICES = {
    1: ((10, 15, 25, 50, 100, 250), (15, 22, 37, 75, 150, 375), 49, 2),  # Achilles Targeting Unit
    2: ((10, 15, 25, 50, 100, 250), (5, 7, 12, 25, 50, 125), 5, 3),  # Augmented Engines
    3: ((10, 15, 25, 50, 100, 250), (10, 15, 25, 50, 100, 250), 8, 2),  # Automated Repair Unit
    5: ((12, 18, 30, 60, 125, 325), (5, 7, 12, 25, 50, 125), 66, 2),  # Battle Scanner
    6: ((12, 18, 30, 60, 125, 325), (12, 18, 30, 60, 125, 325), 26, 2),  # Cloaking Device
    7: ((5, 7, 12, 25, 50, 125), (7, 10, 18, 40, 75, 190), 0, 2),  # Damper Field
    8: ((10, 15, 25, 50, 100, 250), (15, 22, 40, 75, 150, 375), 71, 2),  # Displacement Device
    9: ((10, 15, 25, 50, 100, 250), (5, 7, 12, 25, 50, 125), 7, 2),  # ECM Jammer
    10: ((12, 18, 30, 60, 125, 325), (12, 18, 30, 60, 125, 325), 37, 2),  # Energy Absorber
    11: ((12, 18, 30, 60, 125, 325), (5, 10, 15, 30, 60, 100), 22, 3),  # Extended Fuel Tanks
    12: ((10, 15, 25, 50, 100, 250), (10, 15, 25, 50, 100, 250), 63, 2),  # Fast Missile Racks
    13: ((10, 15, 25, 50, 100, 250), (10, 15, 25, 50, 100, 250), 26, 2),  # Hard Shields
    14: ((10, 15, 25, 50, 100, 250), (5, 7, 12, 25, 50, 125), 3, 3),  # Heavy Armor
    15: ((10, 15, 25, 50, 100, 250), (10, 15, 25, 50, 100, 250), 37, 2),  # High Energy Focus
    16: ((10, 15, 25, 50, 100, 250), (10, 15, 25, 50, 100, 250), 38, 2),  # Hyper-X Capacitors
    17: ((15, 25, 40, 75, 150, 375), (22, 40, 60, 100, 225, 500), 71, 2),  # Inertial Nullifier
    18: ((15, 25, 40, 75, 150, 375), (5, 7, 12, 25, 50, 125), 36, 2),  # Inertial Stabilizer
    19: ((10, 15, 25, 50, 100, 250), (10, 15, 25, 50, 100, 250), 72, 2),  # Lightning Field
    20: ((10, 15, 25, 50, 100, 250), (10, 15, 25, 50, 100, 250), 52, 2),  # Multi-Phased Shields
    21: ((10, 15, 25, 50, 100, 250), (10, 15, 25, 50, 100, 250), 64, 2),  # Multi-Wave ECM Jammer
    22: ((10, 15, 25, 50, 100, 250), (15, 22, 37, 75, 150, 375), 0, 2),  # Phase Shifter
    23: ((15, 25, 40, 75, 150, 375), (22, 40, 60, 100, 225, 500), 68, 2),  # Phasing Cloak
    24: ((2, 3, 7, 15, 30, 75), (3, 5, 10, 22, 45, 100), 0, 2),  # Quantum Detonator
    25: ((10, 15, 25, 50, 100, 250), (10, 15, 25, 50, 100, 250), 14, 2),  # Rangemaster Unit
    26: ((10, 15, 25, 50, 100, 250), (15, 22, 37, 75, 150, 375), 0, 2),  # Reflection Field
    27: ((10, 15, 25, 50, 100, 250), (5, 7, 12, 25, 50, 125), 4, 3),  # Reinforced Hull
    28: ((12, 20, 40, 75, 150, 375), (7, 12, 20, 37, 75, 180), 15, 2),  # Scout Lab
    29: ((5, 7, 12, 25, 50, 125), (2, 3, 6, 12, 25, 70), 15, 2),  # Security Stations
    30: ((10, 15, 25, 50, 100, 250), (10, 15, 25, 50, 100, 250), 41, 2),  # Shield Capacitors
    31: ((10, 15, 25, 50, 100, 250), (10, 15, 25, 50, 100, 250), 27, 2),  # Stealth Field
    32: ((7, 10, 18, 40, 75, 190), (10, 15, 25, 50, 100, 250), 25, 2),  # Structural Analyzer
    33: ((10, 15, 25, 50, 100, 250), (15, 22, 37, 75, 150, 375), 71, 2),  # Subspace Teleporter
    34: ((15, 25, 40, 75, 150, 375), (22, 40, 60, 100, 225, 500), 69, 2),  # Time Warp Facilitator
    35: ((10, 15, 25, 50, 100, 250), (5, 7, 12, 25, 50, 125), 46, 2),  # Transporters
    36: ((12, 18, 30, 60, 125, 325), (5, 7, 12, 25, 50, 125), 21, 3),  # Troop Pods
    37: ((15, 25, 40, 75, 150, 375), (15, 25, 40, 75, 150, 375), 45, 2),  # Warp Dissipater
    38: ((20, 30, 50, 100, 200, 500), (20, 30, 50, 100, 200, 500), 61, 2),  # Wide Area Jammer
}


class Space(NamedTuple):
    total: int
    pods: int  # bagian dari total yang berasal dari Battle Pods
    shield: int
    devices: int
    weapons: tuple  # ruang tiap slot yang terisi

    @property
    def used(self):
        return self.shield + self.devices + sum(self.weapons)

    @property
    def free(self):
        return self.total - self.used


def tech_level(player, field):
    """Tingkat penyusutan peralatan dari sebuah bidang riset."""
    for number, branch in enumerate(BRANCHES):
        if field in branch:
            later = branch[branch.index(field) + 1:]
            level = sum(map(player.finished_field, later)) + player.advanced_level(number)
            return min(level, 5)
    return 0


def _size(player, size, field, group):
    return (size * SHRINK[group][tech_level(player, field)] + 50) // 100


def _cost(player, cost, field):
    return cost * DISCOUNT[tech_level(player, field)] // 100


def _with_mods(value, kind, arc, mods):
    for mount, scale in MOUNT_SCALE.items():
        if mods & mount:
            value = value * scale // 100
    extra = ARC_EXTRA.get(arc, 0) if kind in m.BEAMS else 0
    extra += sum(MOD_EXTRA.get(short, 0) for short in m.mods_text(mods).split())
    return value * (100 + extra) // 100


def weapon_fit(player, kind, count, arc, mods, ammo):
    """(ruang, biaya) satu slot senjata."""
    size, cost, field, group = WEAPONS.get(kind, (0, 0, 0, 3))
    if kind in m.MISSILES:
        size = cost = MISSILE_SIZE.get(ammo, 0)
    size, cost = (_with_mods(value, kind, arc, mods) for value in (size, cost))
    return count * _size(player, size, field, group), count * _cost(player, cost, field)


def ship_space(ship, player):
    """Ruang kapal menurut teknologi pemain saat ini."""
    hull = ship.hull
    total = HULL_SPACE[hull] * (125 if player.knows(MEGAFLUXERS) else 100) // 100
    pods = POD_SPACE[hull] if ship.has_special(BATTLE_PODS) else 0
    shield = _size(player, SHIELD_SPACE[hull], SHIELD_FIELDS[ship.shield - 1], 1) \
        if ship.shield else 0
    devices = sum(_size(player, sizes[hull], field, group)
                  for device, (sizes, _, field, group) in DEVICES.items()
                  if ship.has_special(device))
    weapons = tuple(weapon_fit(player, *weapon)[0] for weapon in ship.weapons())
    return Space(total + pods, pods, shield, devices, weapons)


def ship_cost(ship, player):
    """Biaya produksi menurut teknologi pemain saat ini."""
    hull = ship.hull
    cost = HULL_COST[hull]
    if ship.shield:
        cost += _cost(player, SHIELD_COST[hull], SHIELD_FIELDS[ship.shield - 1])
    if ship.computer:
        cost += _cost(player, COMPUTER_COST[hull], COMPUTER_FIELDS[ship.computer - 1])
    if ship.has_special(BATTLE_PODS):
        cost += POD_COST[hull]
    cost += sum(_cost(player, prices[hull], field)
                for device, (_, prices, field, _) in DEVICES.items()
                if ship.has_special(device))
    return cost + sum(weapon_fit(player, *weapon)[1] for weapon in ship.weapons())


def combat_speed(ship, player):
    """Kecepatan tempur dasar. Makin kosong kapalnya, makin cepat."""
    space = ship_space(ship, player)
    loaded = EMPTY_BONUS * (space.used - space.pods) // (space.total - space.pods)
    return BASE_SPEED[ship.hull] + 2 * (ship.drive - 1) + max(EMPTY_BONUS - loaded, 0)


def refresh_design(design, player, original):
    """Hitung ulang biaya dan kecepatan rancangan setelah diubah.

    Kalau isinya kembali seperti semula, angka dari game ikut dikembalikan.
    """
    before = m.Design(original, design.index)
    if design.parts == before.parts:
        design.cost, design.combat_speed = before.cost, before.combat_speed
    else:
        design.cost = min(ship_cost(design, player), m.COST_MAX)
        design.combat_speed = combat_speed(design, player)
