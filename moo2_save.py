"""Membaca dan mengubah file save Master of Orion II (SAVE*.GAM).

Data diubah langsung di salinan byte file asli, sehingga bagian yang belum
diketahui fungsinya tetap utuh. Semua angka little-endian.

Tata letak file disusun dari informasi format di proyek OpenOrion2 dan
OpenMOO2, lalu dicocokkan dengan save versi 1.40b23.
"""

import math
import os
import struct
import time
from pathlib import Path

from i18n import N_, tr

SAVE_VERSION = 0xE0

COLONY_COUNT, MAX_COLONIES = 0x25B, 250
COLONIES, COLONY_SIZE = 0x25D, 361
PLANET_COUNT, MAX_PLANETS = 0x162E7, 360
PLANETS, PLANET_SIZE = 0x162E9, 17
STAR_COUNT, MAX_STARS = 0x17AD1, 72
STARS, STAR_SIZE = 0x17AD3, 113
LEADERS, LEADER_SIZE, LEADER_COUNT = 0x19A9B, 59, 67
PLAYER_COUNT, MAX_PLAYERS = 0x1AA0C, 8
PLAYERS, PLAYER_SIZE = 0x1AA0E, 3753
SHIP_COUNT, MAX_SHIPS = 0x21F56, 500
SHIPS, SHIP_SIZE = 0x21F58, 129
GALAXY, G_SIZE = 0x31BE4, 5
MIN_FILE_SIZE = GALAXY + 32

# Offset di dalam record pemain
P_NAME, P_RACE = (1, 20), (21, 15)
P_ELIMINATED, P_OBJECTIVE, P_HOME = 36, 40, 41
P_TAX, P_BC, P_FREIGHTERS, P_FREIGHTERS_FREE = 49, 50, 54, 56
P_SETTLERS, SETTLER_SIZE, MAX_SETTLERS = 66, 4, 25  # byte kedua: nomor planet tujuan
P_FIELDS, P_TECHS, P_RP, P_ADVANCED = 196, 279, 491, 540
P_DESIGNS, P_TRAITS = 806, 2207
HUMAN = 100

# Offset di dalam record leader
L_NAME, L_TITLE = (0, 15), (15, 20)
L_TYPE, L_EXP, L_COMMON, L_SPECIAL, L_TECHS = 35, 36, 38, 42, 46
L_LOCATION, L_ETA, L_STATUS, L_PLAYER = 53, 55, 57, 58

# Offset di dalam record bintang
S_NAME, S_X, S_Y, S_SIZE, S_COLOR, S_SELECTED = (0, 15), 15, 17, 19, 22, 23
S_BLOCKED, S_SPECIAL, S_WORMHOLE, S_VISITED = (31, 9), 40, 41, 51
S_NEBULA, S_GIFT_TAKEN = 111, 112
S_INTERDICTOR, S_ARTEMIS, S_PORTAL, S_PLANETS, MAX_ORBITS = 57, 63, 64, 74, 5

# Offset di dalam record planet
N_COLONY, N_STAR, N_ORBIT, N_KIND, N_SIZE, N_GRAVITY = 0, 2, 3, 4, 5, 6
N_CLIMATE, N_MINERALS, N_FOOD, N_FARMS, N_SPECIAL, N_FLAGS = 8, 10, 11, 13, 15, 16
SOIL_ENRICHED = 2
# Nomor planet tujuan penduduk hanya 1 byte, jadi planet baru dibatasi di bawah itu
NEW_PLANET_LIMIT = 255

# Offset di dalam record koloni
C_OWNER, C_PLANET, C_OUTPOST, C_POPULATION, C_COLONISTS = 0, 2, 6, 10, 12
C_CLIMATE, C_BUILDINGS = 226, 310
MAX_POPULATION = 42

# Offset di dalam record kapal
H_NAME, H_CLASS, H_TYPE, H_SHIELD, H_DRIVE, H_SPEED = (0, 16), 16, 17, 18, 19, 20
H_COMPUTER, H_ARMOR, H_SPECIALS, H_WEAPONS, H_COMBAT_SPEED = 21, 22, 23, 28, 96
H_OWNER, H_STATUS, H_STAR, H_POSITION, H_CREW, H_CREW_EXP = 99, 100, 101, 103, 113, 114
H_DAMAGE = ((110, 3), (118, 5), (123, 4))  # sistem, perangkat, armor dan struktur
WEAPON_SLOTS, WEAPON_SIZE = 8, 8
# Rancangan kapal sama dengan 99 byte pertama record kapal
DESIGN_SIZE, DESIGN_SLOTS = 99, 5
H_PICTURE, H_COST = 92, 94
PICTURES_PER_CLASS = 8
SHIP_NAME_MAX, STAR_NAME_MAX = 15, 14
COLONIZERS = (1, 4)  # jenis kapal: kapal koloni dan outpost
COST_MAX = 0xFFFF

BC_MAX = 9_999_999
TAX_RATES = (0, 10, 20, 30, 40, 50)
RP_MAX = 999_999
FREIGHTERS_MAX = 5_000
EXP_MAX = 1_000  # nilai tertinggi yang ditemukan di save asli

LEVEL_THRESHOLDS = (60, 150, 300, 500, 1000)

GOVERNMENTS = ("Feudal", "Confederation", "Dictatorship", "Imperium",
               "Democracy", "Federation", "Unification", "Galactic Unification")

# Teknologi pemerintahan lanjutan untuk tiap keluarga pemerintahan
GOVERNMENT_TECHS = (42, 92, 65, 77)
UNIFICATIONS = (6, 7)  # pemerintahan yang tidak memakai Capitol

# (indeks, nama, {nilai di file: teks})
TRAIT_CHOICES = (
    (0, N_("Pemerintahan"), dict(enumerate(GOVERNMENTS))),
    (1, "Population growth", {-50: "-50%", 0: "normal", 50: "+50%", 100: "+100%"}),
    (2, "Farming", {-1: "-0.5", 0: "normal", 2: "+1", 4: "+2"}),
    (3, "Industry", {-1: "-1", 0: "normal", 1: "+1", 2: "+2"}),
    (4, "Science", {-1: "-1", 0: "normal", 1: "+1", 2: "+2"}),
    (5, "Money", {-1: "-0.5", 0: "normal", 1: "+0.5", 2: "+1"}),
    (6, "Ship defense", {-20: "-20", 0: "normal", 25: "+25", 50: "+50"}),
    (7, "Ship attack", {-20: "-20", 0: "normal", 20: "+20", 50: "+50"}),
    (8, "Ground combat", {-10: "-10", 0: "normal", 10: "+10", 20: "+20"}),
    (9, "Spying", {-10: "-10", 0: "normal", 10: "+10", 20: "+20"}),
)

# Sifat planet asal (large/rich/artifacts homeworld, indeks 14-16) sengaja
# tidak ada di sini karena planetnya sudah dibuat saat permainan dimulai.
TRAIT_FLAGS = (
    (10, "Low-G world"), (11, "High-G world"), (12, "Aquatic"),
    (13, "Subterranean"), (17, "Cybernetic"), (18, "Lithovore"),
    (19, "Repulsive"), (20, "Charismatic"), (21, "Uncreative"),
    (22, "Creative"), (23, "Tolerant"), (24, "Fantastic traders"),
    (25, "Telepathic"), (26, "Lucky"), (27, "Omniscience"),
    (28, "Stealthy ships"), (29, "Trans-dimensional"), (30, "Warlord"),
)

TRAIT_CONFLICTS = {10: 11, 11: 10, 17: 18, 18: 17, 19: 20, 20: 19, 21: 22, 22: 21}

TRAIT_NAMES = {i: name for i, name, *_ in TRAIT_CHOICES + TRAIT_FLAGS}
TRAIT_TEXTS = {i: texts for i, _, texts in TRAIT_CHOICES}

TECH_KNOWN = 3

TECHS = (
    "None", "Achilles Targeting Unit", "Adamantium Armor", "Advanced City Planning",
    "Advanced Damage Control", "Alien Management Center", "Android Farmers",
    "Android Scientists", "Android Workers", "Anti-Grav Harness", "Anti-Matter Bomb",
    "Anti-Matter Drive", "Anti-Matter Torpedoes", "Anti-Missile Rockets",
    "Armor Barracks", "Artemis System Net", "Artificial Planet Construction",
    "Assault Shuttles", "Astro University", "Atmospheric Renewer", "Augmented Engines",
    "Autolab", "Automated Factories", "Automated Repair Unit", "Battleoids",
    "Battle Pods", "Battle Scanner", "Battlestation", "Bioterminator",
    "Biomorphic Fungi", "Black Hole Generator", "Bomber Bays", "Capitol",
    "Class I Shield", "Class III Shield", "Class V Shield", "Class VII Shield",
    "Class X Shield", "Cloaking Device", "Cloning Center", "Colony Base", "Colony Ship",
    "Confederation", "Cybersecurity Link", "Cybertronic Computer", "Damper Field",
    "Dauntless Guidance System", "Death Ray", "Death Spores", "Deep Core Mining",
    "Core Waste Dumps", "Deuterium Fuel Cells", "Dimensional Portal",
    "Displacement Device", "Disrupter Cannon", "Doom Star Construction",
    "Reinforced Hull", "ECM Jammer", "Electronic Computer", "Emissions Guidance System",
    "Energy Absorber", "Biospheres", "Evolutionary Mutation", "Extended Fuel Tanks",
    "Fast Missile Racks", "Federation", "Fighter Bays", "Fighter Garrison",
    "Food Replicators", "Freighters", "Fusion Beam", "Fusion Bomb", "Fusion Drive",
    "Fusion Rifle", "Gaia Transformation", "Galactic Currency Exchange",
    "Galactic Cybernet", "Galactic Unification", "Gauss Cannon", "Graviton Beam",
    "Gyro Destabilizer", "Hard Shields", "Heavy Armor", "Heavy Fighter Bays",
    "Heightened Intelligence", "High Energy Focus", "Holo Simulator", "Hydroponic Farm",
    "Hyper Drive", "Megafluxers", "Hyper-X Capacitors", "Hyperspace Communications",
    "Imperium", "Inertial Nullifier", "Inertial Stabilizer", "Interphased Drive",
    "Ion Drive", "Ion Pulse Cannon", "Iridium Fuel Cells", "Jump Gate", "Laser Cannon",
    "Laser Rifle", "Lightning Field", "Marine Barracks", "Mass Driver", "Mauler Device",
    "Merculite Missile", "Microbiotics", "Microlite Construction", "Outpost Ship",
    "Moleculartronic Computer", "Multi-Wave ECM Jammer", "Multi-Phased Shields",
    "Nano Disassemblers", "Neural Scanner", "Neutron Blaster", "Neutron Scanner",
    "Neutronium Armor", "Neutronium Bomb", "Nuclear Bomb", "Nuclear Drive",
    "Nuclear Missile", "Optronic Computer", "Particle Beam", "Personal Shield",
    "Phase Shifter", "Phasing Cloak", "Phasor", "Phasor Rifle",
    "Planetary Barrier Shield", "Planetary Flux Shield", "Planetary Gravity Generator",
    "Planetary Missile Base", "Ground Batteries", "Planetary Radiation Shield",
    "Planetary Stock Exchange", "Planetary Supercomputer", "Plasma Cannon",
    "Plasma Rifle", "Plasma Torpedoes", "Plasma Web", "Pleasure Dome",
    "Pollution Processor", "Positronic Computer", "Powered Armor", "Pulse Rifle",
    "Proton Torpedoes", "Psionics", "Pulsar", "Pulson Missile", "Quantum Detonator",
    "Rangemaster Unit", "Recyclotron", "Reflection Field", "Robotic Factory",
    "Research Laboratory", "Robo-Miners", "Space Scanner", "Scout Lab",
    "Security Stations", "Sensors", "Shield Capacitors", "Soil Enrichment",
    "Space Academy", "Spaceport", "Spatial Compressor", "Spy Network",
    "Standard Fuel Cells", "Star Base", "Star Fortress", "Star Gate", "Stasis Field",
    "Stealth Field", "Stealth Suit", "Stellar Converter", "Structural Analyzer",
    "Subspace Communications", "Subspace Teleporter", "Subterranean Farms",
    "Survival Pods", "Tachyon Communications", "Tachyon Scanner", "Telepathic Training",
    "Terraforming", "Thorium Fuel Cells", "Time Warp Facilitator", "Titan Construction",
    "Titanium Armor", "Tractor Beam", "Transport", "Transporters", "Tritanium Armor",
    "Troop Pods", "Universal Antidote", "Uridium Fuel Cells", "Virtual Reality Network",
    "Warp Dissipater", "Warp Interdictor", "Weather Control System", "Wide Area Jammer",
    "Xeno Psychology", "Xentronium Armor", "Zeon Missile", "Zortrium Armor",
)

# Teknologi pemerintahan diatur lewat pilihan pemerintahan, bukan daftar ini
EDITABLE_TECHS = tuple(i for i in range(1, len(TECHS)) if i not in GOVERNMENT_TECHS)

COMMON_SKILLS = ("Assassin", "Commando", "Diplomat", "Famous", "Megawealth",
                 "Operations", "Researcher", "Spy Master", "Telepath", "Trader")
CAPTAIN_SKILLS = ("Engineer", "Fighter Pilot", "Galactic Lore", "Helmsman",
                  "Navigator", "Ordnance", "Security", "Weaponry")
ADMIN_SKILLS = ("Environmentalist", "Farming Leader", "Financial Leader", "Instructor",
                "Labor Leader", "Medicine", "Science Leader", "Spiritual Leader",
                "Tactics")
SKILL_LEVELS = ("-", "Normal", "Advanced")

STAR_COLORS = (N_("Biru"), N_("Putih"), N_("Kuning"), N_("Jingga"), N_("Merah"), N_("Cokelat"),
               "Black hole")
BLACK_HOLE = 6
STAR_SIZES = (N_("Besar"), N_("Sedang"), N_("Kecil"))
# {(faktor ukuran, kode ukuran): nama}
MAPS = {(10, 0): "Small", (15, 1): "Medium", (20, 2): "Large", (20, 3): "Cluster",
        (30, 3): "Huge"}
MAP_MARGIN = 28  # jarak terdekat bintang ke tepi peta di save contoh
MIN_STAR_DISTANCE = 30  # supaya bintang tidak bertumpuk di peta
PLANET_KINDS = {1: "Asteroid", 2: "Gas giant", 3: "Planet"}
PLANET_SIZES = ("Tiny", "Small", "Medium", "Large", "Huge")
GRAVITIES = ("Low-G", "Normal-G", "Heavy-G")
CLIMATES = ("Toxic", "Radiated", "Barren", "Desert", "Tundra", "Ocean", "Swamp",
            "Arid", "Terran", "Gaia")
MINERALS = ("Ultra Poor", "Poor", "Abundant", "Rich", "Ultra Rich")
SPECIALS = {0: "-", 2: "Space debris", 3: "Pirate cache", 4: "Gold deposits",
            5: "Gem deposits", 6: "Natives", 7: "Splinter colony", 8: "Lost hero",
            9: "Space monster", 10: "Ancient artifacts", 11: "Orion"}
NATIVES, SPLINTER, LOST_HERO, ARTIFACTS, ORION = 6, 7, 8, 10, 11
# Game mencatat kekayaan ini di planet dan di bintangnya. Space debris, pirate cache, dan
# lost hero hanya di bintang, dan hilang setelah ditemukan. Space monster tidak pernah
# muncul di save buatan game: monster dicatat sebagai kapal.
PLANET_SPECIALS = (4, 5, NATIVES, SPLINTER, ARTIFACTS)
RADIATED, BARREN = 1, 2

# Hasil pangan dasar dan persentase daya tampung tiap iklim
CLIMATE_FOOD = (0, 0, 0, 1, 1, 2, 2, 1, 2, 3)
SIZE_FARMS = (2, 4, 5, 7, 10)  # nilai N_FARMS untuk tiap ukuran planet baru
CLIMATE_CAPACITY = (25, 25, 25, 25, 25, 25, 40, 60, 80, 100)
AQUATIC_CAPACITY = (25, 25, 25, 25, 80, 100, 80, 60, 100, 100)

BUILDINGS = (
    "None", "Alien Management Center", "Armor Barracks", "Artemis System Net",
    "Astro University", "Atmospheric Renewer", "Autolab", "Automated Factory",
    "Battlestation", "Capitol", "Cloning Center", "Colony Base", "Deep Core Mine",
    "Core Waste Dump", "Dimensional Portal", "Biospheres", "Food Replicators",
    "Gaia Transformation", "Galactic Currency Exchange", "Galactic Cybernet",
    "Holo Simulator", "Hydroponic Farm", "Marine Barracks", "Planetary Barrier Shield",
    "Planetary Flux Shield", "Planetary Gravity Generator", "Planetary Missile Base",
    "Ground Batteries", "Planetary Radiation Shield", "Planetary Stock Exchange",
    "Planetary Supercomputer", "Pleasure Dome", "Pollution Processor", "Recyclotron",
    "Robotic Factory", "Research Laboratory", "Robo-Miner Plant", "Soil Enrichment",
    "Space Academy", "Spaceport", "Star Base", "Star Fortress", "Stellar Converter",
    "Subterranean Farms", "Terraforming", "Warp Interdictor", "Weather Controller",
    "Fighter Garrison", "Artificial Planet",
)
# Tidak bisa diubah: proyek yang hasilnya bukan bangunan
LOCKED_BUILDINGS = (0, 11, 17, 18, 44, 48)
EDITABLE_BUILDINGS = tuple(i for i in range(len(BUILDINGS)) if i not in LOCKED_BUILDINGS)
CAPITOL, BIOSPHERES, SOIL_ENRICHMENT = 9, 15, 37
ARTEMIS, DIMENSIONAL_PORTAL, INTERDICTOR = 3, 14, 45
# Bangunan yang juga dicatat di bintangnya, satu bit untuk tiap pemain
STAR_BUILDINGS = {ARTEMIS: S_ARTEMIS, DIMENSIONAL_PORTAL: S_PORTAL, INTERDICTOR: S_INTERDICTOR}
# Cara mencatatnya baru terbukti untuk pemain pertama, dan cukup satu per sistem
ONE_PER_STAR = (ARTEMIS, INTERDICTOR)
SHIELDS = (28, 24, 23)
# Bangunan yang saling menggantikan
BUILDING_GROUPS = ((40, 8, 41), SHIELDS, (32, 5, 13))

JOBS = ("farmers", "workers", "scientists")
ANDROID_RACE = 8  # 8 = android, 9 = natives; pekerjaannya tidak bisa diganti
ADVANCED_CITY_PLANNING = TECHS.index("Advanced City Planning")

SHIP_CLASSES = ("Frigate", "Destroyer", "Cruiser", "Battleship", "Titan", "Doom Star")
SHIP_STATUS = {0: N_("Di orbit"), 1: N_("Dalam perjalanan"), 2: N_("Meninggalkan orbit")}
CREW_LEVELS = ("Green", "Regular", "Veteran", "Elite", "Ultra-Elite")
CREW_THRESHOLDS = (0, 50, 150, 500, 1000)
SHIP_SHIELDS = ("-", "Class I", "Class III", "Class V", "Class VII", "Class X")
SHIP_DRIVES = {1: "Nuclear", 2: "Fusion", 3: "Ion", 4: "Anti-Matter", 5: "Hyper",
               6: "Interphased"}
SHIP_COMPUTERS = ("-", "Electronic", "Optronic", "Positronic", "Cybertronic",
                  "Moleculartronic")
SHIP_ARMORS = {1: "Titanium", 2: "Tritanium", 3: "Zortrium", 4: "Neutronium",
               5: "Adamantium", 6: "Xentronium"}
SHIP_SPECIALS = (
    "None", "Achilles Targeting Unit", "Augmented Engines", "Automated Repair Unit",
    "Battle Pods", "Battle Scanner", "Cloaking Device", "Damper Field",
    "Displacement Device", "ECM Jammer", "Energy Absorber", "Extended Fuel Tanks",
    "Fast Missile Racks", "Hard Shields", "Heavy Armor", "High Energy Focus",
    "Hyper-X Capacitors", "Inertial Nullifier", "Inertial Stabilizer",
    "Lightning Field", "Multi-Phased Shields", "Multi-Wave ECM Jammer",
    "Phase Shifter", "Phasing Cloak", "Quantum Detonator", "Rangemaster Unit",
    "Reflection Field", "Reinforced Hull", "Scout Lab", "Security Stations",
    "Shield Capacitors", "Stealth Field", "Structural Analyzer",
    "Subspace Teleporter", "Time Warp Facilitator", "Transporters", "Troop Pods",
    "Warp Dissipater", "Wide Area Jammer",
)
WEAPONS = (
    "-", "Mass Driver", "Gauss Cannon", "Laser Cannon", "Particle Beam", "Fusion Beam",
    "Ion Pulse Cannon", "Graviton Beam", "Neutron Blaster", "Phasor", "Disrupter",
    "Death Ray", "Plasma Cannon", "Spatial Compressor", "Nuclear Missile",
    "Merculite Missile", "Pulson Missile", "Zeon Missile", "Anti-Matter Torpedo",
    "Proton Torpedo", "Plasma Torpedo", "Nuclear Bomb", "Fusion Bomb",
    "Anti-Matter Bomb", "Neutronium Bomb", "Death Spores", "Bioterminator",
    "Mauler Device", "Assault Shuttles", "Heavy Fighters", "Bombers", "Interceptors",
    "Stasis Field", "Anti-Missile Rockets", "Gyro Destabilizer", "Plasma Web", "Pulsar",
    "Black Hole Generator", "Stellar Converter", "Tractor Beam", "Dragon Breath",
    "Phasor Eye", "Crystal Ray", "Plasma Breath", "Plasma Flux", "Caustic Slime",
)
ARCS = {1: N_("Depan"), 2: N_("Depan lebar"), 4: N_("Belakang lebar"), 8: N_("Belakang"),
        16: "360"}
BEAMS, MISSILES = (*range(1, 13), 27), tuple(range(14, 18))
MISSILE_AMMO = (2, 5, 10, 15, 20)
# Senjata yang boleh dipasang: {jenis: (arah bawaan, amunisi bawaan)}. Nilainya sama
# dengan rancangan buatan game di save asli.
INSTALLABLE = {**{i: (1, 0) for i in BEAMS}, **{i: (16, 5) for i in MISSILES},
               **{i: (16, 10) for i in range(21, 25)}, **{i: (16, 1) for i in range(28, 32)},
               33: (16, 1), 35: (16, 1), 36: (16, 1),
               **{i: (16, 0) for i in (13, 18, 19, 20, 25, 26, 32, 34, 37, 38, 39)}}
WEAPON_COUNT_MAX = 99

# Modifikasi senjata: {bit di save: (singkatan di game, nama)}
WEAPON_MODS = {1 << bit: texts for bit, texts in enumerate((
    ("HV", "Heavy mount"), ("PD", "Point defense"), ("AP", "Armor piercing"),
    ("CO", "Continuous"), ("NR", "No range dissipation"), ("SP", "Shield piercing"),
    ("AF", "Auto fire"), ("ENV", "Enveloping"), ("MV", "MIRV"), ("ECCM", "ECCM"),
    ("ARM", "Heavily armored"), ("FST", "Fast"), ("EMG", "Emissions guidance"),
    ("OVR", "Overloaded")), 1)}
HEAVY_MOUNT, POINT_DEFENSE = 1 << 1, 1 << 2
# Modifikasi yang ditawarkan game untuk tiap senjata, dari tabel bawaan patch 1.50
_MODS = {1: "HV PD AP AF", 2: "HV AP AF", 3: "HV PD AP CO NR AF", 4: "HV PD CO",
         5: "HV PD CO ENV", 6: "CO AF", 7: "HV CO", 8: "HV CO", 9: "HV PD CO SP AF",
         10: "HV AF", 11: "HV", 12: "HV CO", 27: "HV",
         **{i: "MV ECCM ARM FST EMG" for i in MISSILES},
         18: "ENV ECCM OVR", 19: "ENV ECCM OVR", 20: "NR ENV ECCM OVR"}
AVAILABLE_MODS = {kind: sum(bit for bit, (short, _) in WEAPON_MODS.items()
                            if short in names.split()) for kind, names in _MODS.items()}


def mods_text(mods):
    return " ".join(short for bit, (short, _) in WEAPON_MODS.items() if mods & bit)


ST_DEAD, ST_UNAVAILABLE, ST_IDLE, ST_WORKING, ST_UNASSIGNED, ST_FOR_HIRE = -2, -1, 0, 1, 2, 4
ST_LOST = 5  # menunggu ditemukan di sistem yang tercatat sebagai lokasinya
STATUS_NAMES = {
    ST_DEAD: N_("Mati"), ST_UNAVAILABLE: N_("Belum muncul"), ST_IDLE: N_("Menganggur"),
    ST_WORKING: N_("Bertugas"), ST_UNASSIGNED: N_("Baru dilepas"),
    ST_FOR_HIRE: N_("Menawarkan diri"),
    ST_LOST: "Lost hero",
}
EMPLOYED = (ST_IDLE, ST_WORKING, ST_UNASSIGNED)
RECRUITABLE = (ST_DEAD, ST_UNAVAILABLE, ST_FOR_HIRE)
MAX_LEADERS_PER_TYPE = 4


class SaveError(Exception):
    """File tidak bisa dibaca atau disimpan dengan aman."""


class ChangedOnDisk(SaveError):
    """File di disk sudah berubah sejak dibuka."""


class Record:
    """Satu blok data di dalam save."""

    LABEL = "{name}"  # sebutan di daftar perubahan

    def __init__(self, data, base):
        self.data = data
        self.base = base

    def get(self, fmt, offset):
        return struct.unpack_from("<" + fmt, self.data, self.base + offset)[0]

    def put(self, fmt, offset, value):
        struct.pack_into("<" + fmt, self.data, self.base + offset, value)

    def text(self, span):
        start = self.base + span[0]
        raw = bytes(self.data[start:start + span[1]])
        return raw.split(b"\0")[0].decode("cp437")


def _check(label, value, low, high):
    if not low <= value <= high:
        raise ValueError(tr("{label} harus antara {low} dan {high}",
                            label=label, low=low, high=high))


def _checked_name(value, limit):
    value = value.strip()
    if not value:
        raise ValueError(tr("Nama tidak boleh kosong"))
    if len(value) > limit:
        raise ValueError(tr("Nama maksimal {limit} huruf", limit=limit))
    if not (value.isascii() and value.isprintable()):
        raise ValueError(tr("Pakai huruf, angka, dan tanda baca biasa"))
    return value


def _presence(present):
    return tr("ada") if present else tr("tidak ada")


def map_size(data):
    """Lebar dan tinggi peta."""
    return struct.unpack_from("<HH", data, GALAXY + G_SIZE)


def planet_records(data):
    """Banyaknya catatan planet di file, termasuk yang tidak ada di orbit mana pun.

    Saat membuat peta, game kadang mengganti planet sebuah sistem dengan catatan baru dan
    membiarkan catatan lamanya. Sebaliknya, planet tambahan dari editor lain bisa berada
    di luar jumlah yang tertulis di file.
    """
    stars = (Star(data, i) for i in range(struct.unpack_from("<H", data, STAR_COUNT)[0]))
    used = [planet for star in stars for planet in star.orbits]
    return max(struct.unpack_from("<H", data, PLANET_COUNT)[0], max(used, default=-1) + 1)


def blocked_lanes(data):
    """Pasangan bintang yang jalurnya melewati kotak di sekitar black hole.

    Ukuran kotaknya dicocokkan dengan save buatan game di peta Huge (tepat semua) dan
    Cluster (meleset satu pasang). Untuk peta lain ukurannya perkiraan.
    """
    reach = 26 + data[GALAXY] * 3 // 5
    stars = [Star(data, i) for i in range(struct.unpack_from("<H", data, STAR_COUNT)[0])]
    holes = [star.position for star in stars if star.color == BLACK_HOLE]
    others = [(star.index, star.position) for star in stars if star.color != BLACK_HOLE]
    found = set()
    for hole_x, hole_y in holes:
        for number, (first, (ax, ay)) in enumerate(others):
            for second, (bx, by) in others[number + 1:]:
                if (min(ax, bx) - reach <= hole_x <= max(ax, bx) + reach
                        and min(ay, by) - reach <= hole_y <= max(ay, by) + reach
                        and abs((hole_x - ax) * (by - ay) - (hole_y - ay) * (bx - ax))
                        <= reach * (abs(bx - ax) + abs(by - ay))):
                    found.add((first, second))
    return found


class Player(Record):
    def __init__(self, data, index):
        super().__init__(data, PLAYERS + PLAYER_SIZE * index)
        self.index = index

    name = property(lambda self: self.text(P_NAME))
    race = property(lambda self: self.text(P_RACE))
    eliminated = property(lambda self: bool(self.get("B", P_ELIMINATED)))
    is_human = property(lambda self: self.get("B", P_OBJECTIVE) == HUMAN)

    @property
    def bc(self):
        return self.get("i", P_BC)

    @bc.setter
    def bc(self, value):
        _check(tr("BC"), value, -BC_MAX, BC_MAX)
        self.put("i", P_BC, value)

    @property
    def tax(self):
        return self.get("B", P_TAX)

    @tax.setter
    def tax(self, value):
        if value not in TAX_RATES:
            raise ValueError(tr("Tarif pajak tidak dikenal"))
        self.put("B", P_TAX, value)

    @property
    def research(self):
        return self.get("I", P_RP)

    @research.setter
    def research(self, value):
        _check(tr("Progres riset"), value, 0, RP_MAX)
        self.put("I", P_RP, value)

    @property
    def freighters(self):
        return self.get("H", P_FREIGHTERS)

    @freighters.setter
    def freighters(self, value):
        # Freighter yang sedang dipakai tetap, sisanya ikut berubah
        used = self.freighters - self.get("h", P_FREIGHTERS_FREE)
        _check(tr("Freighter"), value, max(used, 0), FREIGHTERS_MAX)
        self.put("H", P_FREIGHTERS, value)
        self.put("h", P_FREIGHTERS_FREE, value - used)

    def trait(self, index):
        return self.get("b", P_TRAITS + index)

    def set_trait(self, index, value):
        if index not in TRAIT_NAMES:
            raise ValueError(tr("Sifat ini tidak bisa diubah"))
        if value not in TRAIT_TEXTS.get(index, (0, 1)):
            raise ValueError(tr("Nilai {name} tidak dikenal", name=tr(TRAIT_NAMES[index])))
        self.put("b", P_TRAITS + index, value)
        if index == 0:
            # Hanya teknologi dari keluarga pemerintahan yang dipilih yang aktif
            for family, tech in enumerate(GOVERNMENT_TECHS):
                state = 0
                if family == value // 2:
                    state = TECH_KNOWN if value % 2 else 1
                self.put("B", P_TECHS + tech, state)
        elif value and index in TRAIT_CONFLICTS:
            self.put("b", P_TRAITS + TRAIT_CONFLICTS[index], 0)

    def knows(self, tech):
        return self.get("B", P_TECHS + tech) == TECH_KNOWN

    def finished_field(self, field):
        return self.get("B", P_FIELDS + field) == TECH_KNOWN

    def advanced_level(self, branch):
        """Berapa kali bidang lanjutan (hyper-advanced) di cabang ini selesai diriset."""
        return self.get("B", P_ADVANCED + branch)

    def learn(self, tech):
        if tech not in EDITABLE_TECHS:
            raise ValueError(tr("Teknologi ini tidak bisa diubah"))
        self.put("B", P_TECHS + tech, TECH_KNOWN)


class Leader(Record):
    def __init__(self, data, index):
        super().__init__(data, LEADERS + LEADER_SIZE * index)
        self.index = index

    name = property(lambda self: self.text(L_NAME))
    title = property(lambda self: self.text(L_TITLE))
    is_admin = property(lambda self: self.get("B", L_TYPE) == 1)
    status = property(lambda self: self.get("b", L_STATUS))
    player = property(lambda self: self.get("b", L_PLAYER))
    location = property(lambda self: self.get("h", L_LOCATION))

    def assign(self, status, player=-1, location=-1):
        for fmt, offset, value in (("b", L_STATUS, status), ("b", L_PLAYER, player),
                                   ("h", L_LOCATION, location), ("B", L_ETA, 0)):
            self.put(fmt, offset, value)

    @property
    def exp(self):
        return self.get("H", L_EXP)

    @exp.setter
    def exp(self, value):
        _check(tr("Experience"), value, 0, EXP_MAX)
        self.put("H", L_EXP, value)

    @property
    def level(self):
        return 1 + sum(self.exp >= limit for limit in LEVEL_THRESHOLDS)

    @property
    def status_name(self):
        if self.status in STATUS_NAMES:
            return tr(STATUS_NAMES[self.status])
        return tr("Khusus ({code})", code=self.status)

    @property
    def techs(self):
        ids = (self.get("B", L_TECHS + i) for i in range(3))
        return [TECHS[i] for i in ids if 0 < i < len(TECHS)]

    @property
    def special_skill_names(self):
        return ADMIN_SKILLS if self.is_admin else CAPTAIN_SKILLS

    def skill(self, special, index):
        return self.get("I", L_SPECIAL if special else L_COMMON) >> 2 * index & 3

    def set_skill(self, special, index, value):
        names = self.special_skill_names if special else COMMON_SKILLS
        if not 0 <= index < len(names) or value not in (0, 1, 2):
            raise ValueError(tr("Skill tidak dikenal"))
        offset = L_SPECIAL if special else L_COMMON
        bits = self.get("I", offset) & ~(3 << 2 * index)
        self.put("I", offset, bits | value << 2 * index)

    def skills(self):
        """Daftar (nama, tingkat) skill yang dimiliki."""
        groups = ((False, COMMON_SKILLS), (True, self.special_skill_names))
        return [(name, self.skill(special, i)) for special, names in groups
                for i, name in enumerate(names) if self.skill(special, i)]


class Star(Record):
    SIZE = STAR_SIZE
    LABEL = N_("Sistem {name}")

    def __init__(self, data, index):
        super().__init__(data, STARS + STAR_SIZE * index)
        self.index = index

    name = property(lambda self: self.text(S_NAME))
    size = property(lambda self: self.get("B", S_SIZE))
    color = property(lambda self: self.get("B", S_COLOR))
    x = property(lambda self: self.get("h", S_X))
    y = property(lambda self: self.get("h", S_Y))
    position = property(lambda self: (self.x, self.y))
    special = property(lambda self: self.get("B", S_SPECIAL))
    wormhole = property(lambda self: self.get("b", S_WORMHOLE))  # nomor bintang atau -1
    planets = property(lambda self: [Planet(self.data, i) for i in self.orbits if i >= 0])
    in_nebula = property(lambda self: bool(self.get("B", S_NEBULA)),
                         lambda self, value: self.put("B", S_NEBULA, bool(value)))
    # Apakah hadiah teknologi dari Ancient artifacts sudah diberikan
    gift_taken = property(lambda self: bool(self.get("B", S_GIFT_TAKEN)),
                          lambda self, value: self.put("B", S_GIFT_TAKEN, bool(value)))

    def _others(self):
        count = struct.unpack_from("<H", self.data, STAR_COUNT)[0]
        return [Star(self.data, i) for i in range(count) if i != self.index]

    def _ships(self):
        """Semua kapal yang berada di sistem ini, termasuk monster."""
        count = struct.unpack_from("<H", self.data, SHIP_COUNT)[0]
        return [ship for ship in (Ship(self.data, i) for i in range(count))
                if ship.get("H", H_STAR) == self.index and ship.position == self.position]

    @name.setter
    def name(self, value):
        value = _checked_name(value, STAR_NAME_MAX)
        if any(star.name.lower() == value.lower() for star in self._others()):
            raise ValueError(tr("Nama ini sudah dipakai sistem lain"))
        if value != self.name:
            self.put(f"{S_NAME[1]}s", S_NAME[0], value.encode("ascii"))

    @size.setter
    def size(self, value):
        _check(tr("Ukuran"), value, 0, len(STAR_SIZES) - 1)
        self.put("B", S_SIZE, value)

    @color.setter
    def color(self, value):
        _check(tr("Warna"), value, 0, len(STAR_COLORS) - 1)
        if value == BLACK_HOLE and (self.planets or self.wormhole >= 0 or self._ships()):
            raise ValueError(tr("Black hole tidak bisa punya planet, worm hole, atau kapal"))
        self.put("B", S_COLOR, value)

    @x.setter
    def x(self, value):
        self._move(value, self.y)

    @y.setter
    def y(self, value):
        self._move(self.x, value)

    def _move(self, x, y):
        """Pindahkan bintang beserta kapal yang berada di sana."""
        for label, value, length in zip(("PosX", "PosY"), (x, y), map_size(self.data)):
            _check(label, value, MAP_MARGIN, length - MAP_MARGIN)
        for star in self._others():
            if math.dist((x, y), star.position) < MIN_STAR_DISTANCE:
                raise ValueError(tr("Terlalu dekat dengan {name}", name=star.name))
        for ship in self._ships():
            ship.position = x, y
        self.put("h", S_X, x)
        self.put("h", S_Y, y)

    @special.setter
    def special(self, value):
        if value not in SPECIALS:
            raise ValueError(tr("Kekayaan khusus tidak dikenal"))
        if value in PLANET_SPECIALS and all(p.special != value for p in self.planets):
            raise ValueError(tr("Belum ada planet dengan '{special}' di sistem ini. Pasang dulu di "
                                "salah satu planetnya lewat tab Planet", special=SPECIALS[value]))
        if value == ORION and any(star.special == ORION for star in self._others()):
            raise ValueError(tr("Hanya boleh ada satu sistem 'Orion'"))
        if value == LOST_HERO and self.hero is None:
            heroes = self.available_heroes()
            if not heroes:
                raise ValueError(tr("Semua leader sudah muncul, jadi tidak ada yang bisa "
                                 "dijadikan Lost hero"))
            heroes[0].assign(ST_LOST, location=self.index)
        elif value != LOST_HERO and self.hero is not None:
            Leader(self.data, self.hero).assign(ST_UNAVAILABLE)
        self.put("B", S_SPECIAL, value)

    def available_heroes(self):
        """Leader yang belum muncul, ditambah yang sudah menunggu di sistem ini."""
        leaders = (Leader(self.data, i) for i in range(LEADER_COUNT))
        return [leader for leader in leaders if leader.status == ST_UNAVAILABLE
                or (leader.status, leader.location) == (ST_LOST, self.index)]

    @property
    def hero(self):
        """Nomor leader yang menunggu ditemukan di sini, atau None.

        Tanpa leader ini, game menampilkan data acak saat Lost hero ditemukan.
        """
        return next((leader.index for leader in self.available_heroes()
                     if leader.status == ST_LOST), None)

    @hero.setter
    def hero(self, value):
        if self.special != LOST_HERO:
            raise ValueError(tr("Pilih dulu kekayaan khusus 'Lost hero'"))
        if value not in [leader.index for leader in self.available_heroes()]:
            raise ValueError(tr("Leader ini sudah muncul di permainan"))
        if self.hero is not None:
            Leader(self.data, self.hero).assign(ST_UNAVAILABLE)
        Leader(self.data, value).assign(ST_LOST, location=self.index)

    def planet_special_changed(self, before, after=0):
        """Ikuti planetnya, supaya kekayaan di bintang selalu ada di salah satu planet."""
        if (self.special == before and before in PLANET_SPECIALS
                and all(planet.special != before for planet in self.planets)):
            self.put("B", S_SPECIAL, after if after in PLANET_SPECIALS else 0)

    @wormhole.setter
    def wormhole(self, value):
        """Hubungkan dua bintang. Worm hole lama di kedua ujungnya diputus."""
        if value == self.wormhole:
            return
        ends = [self]
        if value >= 0:
            target = next((star for star in self._others() if star.index == value), None)
            if not target:
                raise ValueError(tr("Tujuan worm hole tidak dikenal"))
            ends.append(target)
        if value >= 0 and any(star.color == BLACK_HOLE for star in ends):
            raise ValueError(tr("Black hole tidak bisa punya worm hole"))
        for star in ends:
            if star.wormhole >= 0:
                Star(self.data, star.wormhole).put("b", S_WORMHOLE, -1)
            star.put("b", S_WORMHOLE, -1)
        if value >= 0:
            self.put("b", S_WORMHOLE, value)
            target.put("b", S_WORMHOLE, self.index)

    def visited_by(self, player):
        return bool(self.get("B", S_VISITED) >> player & 1)

    def set_visited(self, player, visited):
        bits = self.get("B", S_VISITED) & ~(1 << player)
        self.put("B", S_VISITED, bits | visited << player)

    def set_blocked(self, other, blocked):
        """Tandai apakah black hole menghalangi jalur ke bintang lain."""
        at, bit = S_BLOCKED[0] + other // 8, 1 << other % 8
        self.put("B", at, self.get("B", at) & ~bit | (bit if blocked else 0))

    def is_blocked(self, other):
        return bool(self.get("B", S_BLOCKED[0] + other // 8) >> other % 8 & 1)

    def describe(self):
        count = struct.unpack_from("<H", self.data, PLAYER_COUNT)[0]
        visitors = [Player(self.data, i).name for i in range(count) if self.visited_by(i)]
        target = Star(self.data, self.wormhole).name if self.wormhole >= 0 else "-"
        return {N_("nama"): self.name, N_("posisi"): f"{self.x}, {self.y}",
                N_("ukuran"): tr(STAR_SIZES[self.size]), N_("warna"): tr(STAR_COLORS[self.color]),
                N_("kekayaan khusus"): SPECIALS.get(self.special, str(self.special)),
                N_("worm hole"): target,
                N_("hadiah artifact"): tr("sudah diambil") if self.gift_taken
                else tr("belum diambil"),
                N_("nebula"): tr("di dalam") if self.in_nebula else tr("di luar"),
                N_("dikunjungi"): ", ".join(visitors) or "-"}

    @property
    def orbits(self):
        """Indeks planet di kelima orbit, -1 kalau kosong."""
        return struct.unpack_from(f"<{MAX_ORBITS}h", self.data, self.base + S_PLANETS)

    def set_orbit(self, orbit, planet):
        self.put("h", S_PLANETS + 2 * orbit, planet)
        if planet >= 0:
            Planet(self.data, planet).put("B", N_ORBIT, orbit)


class Planet(Record):
    SIZE = PLANET_SIZE

    def __init__(self, data, index):
        super().__init__(data, PLANETS + PLANET_SIZE * index)
        self.index = index

    colony_index = property(lambda self: self.get("h", N_COLONY))
    star = property(lambda self: self.get("B", N_STAR))
    orbit = property(lambda self: self.get("B", N_ORBIT))
    kind = property(lambda self: self.get("B", N_KIND))
    size = property(lambda self: self.get("B", N_SIZE))
    gravity = property(lambda self: self.get("B", N_GRAVITY))
    climate = property(lambda self: self.get("B", N_CLIMATE))
    minerals = property(lambda self: self.get("B", N_MINERALS))
    special = property(lambda self: self.get("B", N_SPECIAL))

    @property
    def name(self):
        """Nama bintang dan urutan planet, sama seperti di game."""
        star = Star(self.data, self.star)
        orbits = [i for i in star.orbits if i >= 0]
        return f"{star.name} {orbits.index(self.index) + 1}"

    @property
    def colony(self):
        return Colony(self.data, self.colony_index) if self.colony_index >= 0 else None

    @kind.setter
    def kind(self, value):
        if value not in PLANET_KINDS:
            raise ValueError(tr("Tipe tidak dikenal"))
        if self.colony and value != self.kind:
            raise ValueError(tr("Tipe hanya bisa diganti kalau belum ada koloni atau outpost"))
        if value != 3 and self.special in (NATIVES, SPLINTER):
            raise ValueError(tr("Ganti dulu kekayaan khusus '{special}'",
                                special=SPECIALS[self.special]))
        self.put("B", N_KIND, value)

    def _require_planet(self):
        if self.kind != 3:
            raise ValueError(tr("Hanya untuk planet, bukan asteroid atau gas giant"))

    @size.setter
    def size(self, value):
        self._require_planet()
        _check(tr("Ukuran"), value, 0, len(PLANET_SIZES) - 1)
        if self.get("B", N_FARMS) == SIZE_FARMS[self.size]:  # belum pernah diubah game
            self.put("B", N_FARMS, SIZE_FARMS[value])
        self.put("B", N_SIZE, value)

    @gravity.setter
    def gravity(self, value):
        self._require_planet()
        _check(tr("Gravitasi"), value, 0, len(GRAVITIES) - 1)
        self.put("B", N_GRAVITY, value)

    @minerals.setter
    def minerals(self, value):
        self._require_planet()
        _check(tr("Mineral"), value, 0, len(MINERALS) - 1)
        self.put("B", N_MINERALS, value)

    @climate.setter
    def climate(self, value):
        self._require_planet()
        _check(tr("Iklim"), value, 0, len(CLIMATES) - 1)
        self.put("B", N_CLIMATE, value)
        self._sync_food()
        if self.colony:
            self.colony.sync_climate()

    def _sync_food(self):
        food = CLIMATE_FOOD[self.climate]
        self.put("B", N_FOOD, food + 1 if food and self.soil_enriched else food)

    @property
    def soil_enriched(self):
        return bool(self.get("B", N_FLAGS) & SOIL_ENRICHED)

    @soil_enriched.setter
    def soil_enriched(self, value):
        self._require_planet()
        if value and not CLIMATE_FOOD[self.climate]:
            raise ValueError(tr("Soil Enrichment tidak berguna di planet Toxic, Radiated, "
                             "atau Barren"))
        flags = self.get("B", N_FLAGS) & ~SOIL_ENRICHED
        self.put("B", N_FLAGS, flags | (SOIL_ENRICHED if value else 0))
        self._sync_food()

    @special.setter
    def special(self, value):
        self._require_planet()
        before = self.special
        if value == before:
            return
        if value not in self.special_choices:
            raise ValueError(tr("Kekayaan khusus '{special}' tidak bisa dipasang di planet ini",
                                special=SPECIALS.get(value, value)))
        self.put("B", N_SPECIAL, value)
        Star(self.data, self.star).planet_special_changed(before, value)

    @property
    def special_choices(self):
        """Natives dan Splinter colony hanya untuk planet yang masih kosong.

        'Orion' hanya untuk satu planet di sistem Orion, supaya bisa dikembalikan.
        """
        choices = [0, *(value for value in PLANET_SPECIALS
                        if not (self.colony and value in (NATIVES, SPLINTER)))]
        star = Star(self.data, self.star)
        others = (planet for planet in star.planets if planet.index != self.index)
        if star.special == ORION and all(p.special != ORION for p in others):
            choices.append(ORION)
        return choices

    def describe(self):
        return {N_("orbit"): str(self.orbit + 1),
                N_("tipe"): PLANET_KINDS.get(self.kind), N_("ukuran"): PLANET_SIZES[self.size],
                N_("gravitasi"): GRAVITIES[self.gravity], N_("iklim"): CLIMATES[self.climate],
                N_("mineral"): MINERALS[self.minerals],
                N_("kekayaan khusus"): SPECIALS.get(self.special, str(self.special)),
                "Soil Enrichment": _presence(self.soil_enriched)}


class Colony(Record):
    SIZE = COLONY_SIZE

    def __init__(self, data, index):
        super().__init__(data, COLONIES + COLONY_SIZE * index)
        self.index = index
        # Pembagian kerja selalu dihitung dari penduduk awal, sehingga mengetik
        # angka sementara tidak menghilangkan ras atau tawanan yang ada
        self._initial = self.colonists()

    owner = property(lambda self: self.get("B", C_OWNER))
    planet = property(lambda self: Planet(self.data, self.get("h", C_PLANET)))
    name = property(lambda self: self.planet.name)
    is_outpost = property(lambda self: bool(self.get("B", C_OUTPOST)))
    population = property(lambda self: self.get("B", C_POPULATION))
    climate = property(lambda self: self.get("B", C_CLIMATE))

    farmers = property(lambda self: self.jobs()[0], lambda self, n: self._set_job(0, n))
    workers = property(lambda self: self.jobs()[1], lambda self, n: self._set_job(1, n))
    scientists = property(lambda self: self.jobs()[2], lambda self, n: self._set_job(2, n))

    def colonists(self):
        return [self.get("I", C_COLONISTS + 4 * i) for i in range(self.population)]

    def jobs(self):
        found = [colonist >> 7 & 3 for colonist in self.colonists()]
        return [found.count(job) for job in range(len(JOBS))]

    @property
    def max_population(self):
        """Daya tampung untuk ras penghuni yang paling cocok dengan planet ini."""
        size = self.planet.size + 1
        extra = 2 if self.has_building(BIOSPHERES) else 0
        if Player(self.data, self.owner).knows(ADVANCED_CITY_PLANNING):
            extra += 5
        races = {c & 15 for c in self._initial if c & 15 < MAX_PLAYERS} or {self.owner}
        best = 0
        for race in (Player(self.data, i) for i in races):
            table = AQUATIC_CAPACITY if race.trait(12) else CLIMATE_CAPACITY
            percent = min(table[self.climate] + (25 if race.trait(23) else 0), 100)
            capacity = (size * 5 * percent + 50) // 100
            best = max(best, capacity + (2 * size if race.trait(13) else 0))
        return min(best + extra, MAX_POPULATION)

    def _set_job(self, job, count):
        if self.is_outpost:
            raise ValueError(tr("Outpost tidak punya penduduk"))
        target = self.jobs()
        target[job] = count
        limit = max(self.max_population, len(self._initial))
        _check(tr("Jumlah"), count, 0, limit)
        if not 1 <= sum(target) <= limit:
            raise ValueError(tr("Total penduduk harus antara 1 dan {limit}", limit=limit))

        kept, movable = [], []
        for colonist in self._initial:
            now = colonist >> 7 & 3
            if colonist & 15 >= ANDROID_RACE:
                if not target[now]:
                    raise ValueError(tr("Android dan natives tidak bisa diganti pekerjaannya"))
                target[now] -= 1
                kept.append(colonist)
            else:
                movable.append(colonist)
        # Yang pekerjaannya tetap didahulukan, baru sisanya dipindahkan
        waiting = []
        for colonist in movable:
            if target[colonist >> 7 & 3]:
                target[colonist >> 7 & 3] -= 1
                kept.append(colonist)
            else:
                waiting.append(colonist)
        free = [c for c in movable if not c >> 9 & 2]
        newcomer = free[-1] if free else self.owner | self.owner << 4 | 1 << 9
        for number, needed in enumerate(target):
            for _ in range(needed):
                colonist = waiting.pop(0) if waiting else newcomer
                kept.append(colonist & ~(3 << 7) | number << 7)

        for i in range(MAX_POPULATION):
            self.put("I", C_COLONISTS + 4 * i, kept[i] if i < len(kept) else 0)
        self.put("B", C_POPULATION, len(kept))

    def has_building(self, index):
        if index == SOIL_ENRICHMENT:  # dicatat di planet, bukan di koloni
            return self.planet.soil_enriched
        return bool(self.get("B", C_BUILDINGS + index))

    def set_building(self, index, present):
        if index not in EDITABLE_BUILDINGS:
            raise ValueError(tr("Bangunan ini tidak bisa diubah"))
        if self.is_outpost:
            raise ValueError(tr("Outpost tidak bisa punya bangunan"))
        if index == SOIL_ENRICHMENT:
            self.planet.soil_enriched = present
            return
        if index == CAPITOL and present:
            self._become_capital()
        if index in ONE_PER_STAR:
            self._check_star_building(index, present)
        if present:
            for group in BUILDING_GROUPS:
                if index in group:
                    for other in group:
                        self.put("B", C_BUILDINGS + other, 0)
        self.put("B", C_BUILDINGS + index, int(present))
        if index in STAR_BUILDINGS:
            self._sync_star(index)
        self.sync_climate()

    def _siblings(self):
        """Semua koloni milik pemain yang sama, termasuk koloni ini."""
        count = struct.unpack_from("<H", self.data, COLONY_COUNT)[0]
        colonies = (Colony(self.data, i) for i in range(count))
        return [colony for colony in colonies if colony.owner == self.owner]

    def _become_capital(self):
        """Capitol hanya satu per pemain dan selalu di planet ibu kotanya."""
        player = Player(self.data, self.owner)
        if player.trait(0) in UNIFICATIONS:
            raise ValueError(tr("Pemerintahan Unification tidak memakai Capitol"))
        for colony in self._siblings():
            colony.put("B", C_BUILDINGS + CAPITOL, 0)
        player.put("H", P_HOME, self.planet.index)

    def _neighbours(self):
        """Koloni pemain yang sama di sistem ini, termasuk koloni ini."""
        return [colony for colony in self._siblings() if colony.planet.star == self.planet.star]

    def _check_star_building(self, index, present):
        name = BUILDINGS[index]
        if self.owner != 0:
            raise ValueError(tr("{name} baru bisa diubah untuk pemain pertama di daftar",
                                name=name))
        if not present or self.has_building(index):
            return
        if any(colony.has_building(index) for colony in self._neighbours()):
            raise ValueError(tr("Sistem ini sudah punya {name}", name=name))
        if Star(self.data, self.planet.star).get("B", STAR_BUILDINGS[index]):
            raise ValueError(tr("Sistem ini sudah punya {name} milik pemain lain", name=name))

    def _sync_star(self, index):
        """Bintang mencatat pemain mana saja yang punya bangunan ini di sana."""
        star, offset = Star(self.data, self.planet.star), STAR_BUILDINGS[index]
        present = any(colony.has_building(index) for colony in self._neighbours())
        others = star.get("B", offset) & ~(1 << self.owner)
        star.put("B", offset, others | present << self.owner)

    def sync_climate(self):
        """Planet Radiated yang punya perisai diperlakukan sebagai Barren."""
        climate = self.planet.climate
        if climate == RADIATED and any(self.has_building(i) for i in SHIELDS):
            climate = BARREN
        self.put("B", C_CLIMATE, climate)

    def describe(self):
        result = dict(zip((N_("petani"), N_("pekerja"), N_("ilmuwan")), map(str, self.jobs())))
        for i in EDITABLE_BUILDINGS:
            if i != SOIL_ENRICHMENT:  # sudah dilaporkan sebagai perubahan planet
                result[BUILDINGS[i]] = _presence(self.has_building(i))
        return result


class Ship(Record):
    SIZE = SHIP_SIZE

    def __init__(self, data, index):
        super().__init__(data, SHIPS + SHIP_SIZE * index)
        self.index = index

    name = property(lambda self: self.text(H_NAME))
    owner = property(lambda self: self.get("B", H_OWNER))
    hull = property(lambda self: self.get("B", H_CLASS))
    ship_class = property(lambda self: SHIP_CLASSES[self.hull])
    shield = property(lambda self: self.get("B", H_SHIELD))
    drive = property(lambda self: self.get("B", H_DRIVE))
    computer = property(lambda self: self.get("B", H_COMPUTER))
    armor = property(lambda self: self.get("B", H_ARMOR))
    crew = property(lambda self: self.get("B", H_CREW))
    position = property(lambda self: (self.get("h", H_POSITION), self.get("h", H_POSITION + 2)))

    @position.setter
    def position(self, value):
        for number, place in enumerate(value):
            self.put("h", H_POSITION + 2 * number, place)

    @property
    def is_editable(self):
        """Kapal tempur milik pemain yang masih ada dan sudah selesai dibangun."""
        return (self.get("B", H_TYPE) == 0 and self.owner < MAX_PLAYERS
                and self.get("B", H_STATUS) in SHIP_STATUS)

    @property
    def location(self):
        status, star = self.get("B", H_STATUS), self.get("h", H_STAR)
        if status == 0 and 0 <= star < MAX_STARS:
            return Star(self.data, star).name
        return tr(SHIP_STATUS[status])

    @shield.setter
    def shield(self, value):
        _check(tr("Shield"), value, 0, len(SHIP_SHIELDS) - 1)
        self.put("B", H_SHIELD, value)

    @computer.setter
    def computer(self, value):
        _check(tr("Computer"), value, 0, len(SHIP_COMPUTERS) - 1)
        self.put("B", H_COMPUTER, value)

    @armor.setter
    def armor(self, value):
        _check(tr("Armor"), value, 1, len(SHIP_ARMORS))
        self.put("B", H_ARMOR, value)

    @drive.setter
    def drive(self, value):
        _check(tr("Mesin"), value, 1, len(SHIP_DRIVES))
        # Tiap tingkat mesin menambah 1 kecepatan jelajah dan 2 kecepatan tempur
        step = value - self.drive
        self.put("B", H_SPEED, self.get("B", H_SPEED) + step)
        self.put("B", H_COMBAT_SPEED, self.get("B", H_COMBAT_SPEED) + 2 * step)
        self.put("B", H_DRIVE, value)

    @property
    def _earned_crew(self):
        """Tingkat kru menurut pengalamannya."""
        return sum(self.get("H", H_CREW_EXP) >= t for t in CREW_THRESHOLDS[1:])

    @crew.setter
    def crew(self, value):
        _check(tr("Kru"), value, 0, len(CREW_LEVELS) - 1)
        # Pengalaman yang sudah sesuai tingkatnya dipertahankan
        if value != self._earned_crew:
            self.put("H", H_CREW_EXP, CREW_THRESHOLDS[value])
        self.put("B", H_CREW, value)

    def has_special(self, index):
        return bool(self.get("B", H_SPECIALS + index // 8) >> index % 8 & 1)

    def set_special(self, index, present):
        if not 0 < index < len(SHIP_SPECIALS):
            raise ValueError(tr("Perangkat tidak dikenal"))
        offset, bit = H_SPECIALS + index // 8, 1 << index % 8
        bits = self.get("B", offset) & ~bit
        self.put("B", offset, bits | bit if present else bits)

    def weapon(self, slot):
        """(jenis, jumlah, arah, modifikasi, amunisi) di slot senjata."""
        kind, count, _, arc, mods, ammo = struct.unpack_from(
            "<hBBBHB", self.data, self.base + H_WEAPONS + WEAPON_SIZE * slot)
        return kind, count, arc, mods, ammo

    def weapons(self):
        slots = [self.weapon(i) for i in range(WEAPON_SLOTS)]
        return [weapon for weapon in slots if weapon[0] > 0]

    def _put_weapons(self, weapons):
        for slot in range(WEAPON_SLOTS):
            kind, count, arc, mods, ammo = (
                weapons[slot] if slot < len(weapons) else (0,) * 5)
            struct.pack_into("<hBBBHB", self.data, self.base + H_WEAPONS + WEAPON_SIZE * slot,
                             kind, count, count, arc, mods, ammo)

    def set_weapon(self, slot, kind=None, count=None, arc=None, ammo=None):
        """Ubah satu slot. Jenis 0 mengosongkan slot dan merapatkan sisanya."""
        weapons = self.weapons()
        if slot > len(weapons):
            raise ValueError(tr("Isi slot senjata sebelumnya dulu"))
        if kind == 0:
            del weapons[slot:slot + 1]
            self._put_weapons(weapons)
            return
        if slot == len(weapons):
            weapons.append((0, 1, 0, 0, 0))
        old_kind, old_count, old_arc, mods, old_ammo = weapons[slot]
        if kind is not None and kind != old_kind:
            if kind not in INSTALLABLE:
                raise ValueError(tr("Senjata ini belum bisa dipasang lewat editor"))
            # Antar-beam dan antar-missile, pengaturan yang masih berlaku dipertahankan
            if not any(kind in group and old_kind in group for group in (BEAMS, MISSILES)):
                old_arc, old_ammo = INSTALLABLE[kind]
            old_kind, mods = kind, mods & AVAILABLE_MODS.get(kind, 0)
        if not old_kind:
            raise ValueError(tr("Pilih jenis senjata dulu"))
        if count is not None:
            _check(tr("Jumlah senjata"), count, 1, WEAPON_COUNT_MAX)
            old_count = count
        if arc is not None:
            if old_kind not in BEAMS or arc not in ARCS:
                raise ValueError(tr("Arah hanya bisa diganti untuk senjata beam"))
            old_arc = arc
        if ammo is not None:
            if old_kind not in MISSILES or ammo not in MISSILE_AMMO:
                raise ValueError(tr("Amunisi hanya bisa diganti untuk missile"))
            old_ammo = ammo
        weapons[slot] = old_kind, old_count, old_arc, mods, old_ammo
        self._put_weapons(weapons)

    def set_weapon_mod(self, slot, mod, present):
        """Pasang atau lepas satu modifikasi. Heavy mount dan point defense saling mengganti."""
        weapons = self.weapons()
        if slot >= len(weapons):
            raise ValueError(tr("Pilih jenis senjata dulu"))
        kind, count, arc, mods, ammo = weapons[slot]
        if not mod & AVAILABLE_MODS.get(kind, 0):
            raise ValueError(tr("Modifikasi ini tidak tersedia untuk {weapon}",
                                weapon=WEAPONS[kind]))
        if present and mod in (HEAVY_MOUNT, POINT_DEFENSE):
            mods &= ~(HEAVY_MOUNT | POINT_DEFENSE)
        weapons[slot] = kind, count, arc, mods | mod if present else mods & ~mod, ammo
        self._put_weapons(weapons)

    def replace_weapons(self, weapons):
        """Ganti semua senjata dengan daftar (jenis, jumlah, arah, modifikasi, amunisi)."""
        if len(weapons) > WEAPON_SLOTS:
            raise ValueError(tr("Senjata maksimal {limit} jenis", limit=WEAPON_SLOTS))
        for kind, count, _, mods, _ in weapons:
            _check(tr("Jumlah senjata"), count, 1, WEAPON_COUNT_MAX)
            if kind not in INSTALLABLE or mods & ~AVAILABLE_MODS.get(kind, 0):
                raise ValueError(tr("Senjata atau modifikasinya tidak dikenal"))
        self._put_weapons(weapons)

    @property
    def damaged(self):
        weapons = (self.base + H_WEAPONS + WEAPON_SIZE * i for i in range(WEAPON_SLOTS))
        return (any(self.get("B", start + i) for start, size in H_DAMAGE for i in range(size))
                or any(self.data[at + 2] != self.data[at + 3] for at in weapons))

    def repair(self):
        for start, size in H_DAMAGE:
            for i in range(size):
                self.put("B", start + i, 0)
        self._put_weapons(self.weapons())

    def describe(self):
        return {
            N_("kru"): CREW_LEVELS[self.crew] if self.crew == self._earned_crew
            else tr("{level} (pengalaman tidak sesuai)", level=CREW_LEVELS[self.crew]),
            N_("kerusakan"): _presence(self.damaged),
            **self._describe_design(),
        }

    def _describe_design(self):
        result = {
            "shield": SHIP_SHIELDS[self.shield],
            "armor": SHIP_ARMORS.get(self.armor, "-"),
            "computer": SHIP_COMPUTERS[self.computer],
            N_("mesin"): SHIP_DRIVES.get(self.drive, "-"),
        }
        for i in range(1, len(SHIP_SPECIALS)):
            result[SHIP_SPECIALS[i]] = _presence(self.has_special(i))
        weapons = self.weapons()
        for slot in range(WEAPON_SLOTS):
            text = "-"
            if slot < len(weapons):
                kind, count, arc, mods, ammo = weapons[slot]
                text = f"{count}x {WEAPONS[kind]}, {tr(ARCS.get(arc, str(arc)))}"
                text += f", {mods_text(mods)}" if mods else ""
                text += tr(", amunisi {ammo}", ammo=ammo) if kind in MISSILES else ""
            result[tr("senjata {number}", number=slot + 1)] = text
        return result


class Design(Ship):
    """Rancangan kapal seorang pemain. Kapal yang dipesan menyalin isinya."""

    SIZE = DESIGN_SIZE
    LABEL = N_("Rancangan {name}")

    def __init__(self, data, index):
        self.data = data
        self.index = index
        self.owner, slot = divmod(index, DESIGN_SLOTS)
        self.base = PLAYERS + PLAYER_SIZE * self.owner + P_DESIGNS + DESIGN_SIZE * slot

    owner = None
    name = property(lambda self: self.text(H_NAME))
    hull = property(lambda self: self.get("B", H_CLASS))
    cost = property(lambda self: self.get("H", H_COST),
                    lambda self, value: self.put("H", H_COST, value))
    combat_speed = property(lambda self: self.get("B", H_COMBAT_SPEED),
                            lambda self, value: self.put("B", H_COMBAT_SPEED, value))

    @property
    def is_editable(self):
        """Rancangan kapal tempur yang sudah pernah diisi game."""
        return self.get("B", H_TYPE) == 0 and self.drive in SHIP_DRIVES and bool(self.name)

    @property
    def parts(self):
        """Isi rancangan yang menentukan biaya dan kecepatannya."""
        return bytes(self.data[self.base + H_CLASS:self.base + H_PICTURE])

    @name.setter
    def name(self, value):
        value = _checked_name(value, SHIP_NAME_MAX)
        if value != self.name:
            self.put("16s", H_NAME[0], value.encode("ascii"))

    @hull.setter
    def hull(self, value):
        _check(tr("Kelas"), value, 0, len(SHIP_CLASSES) - 1)
        # Tiap kelas punya 8 gambar; pertahankan variasinya
        variant = self.get("B", H_PICTURE) % PICTURES_PER_CLASS
        if value != self.hull:
            self.put("B", H_PICTURE, value * PICTURES_PER_CLASS + variant)
        self.put("B", H_CLASS, value)

    def describe(self):
        return {N_("nama"): self.name, N_("kelas"): self.ship_class, **self._describe_design(),
                N_("biaya"): self.cost, N_("kecepatan tempur"): self.combat_speed}


class Save:
    def __init__(self, path):
        self.path = Path(path)
        self.original = self.path.read_bytes()
        self._validate(self.original)
        self.data = bytearray(self.original)
        self.players = [Player(self.data, i) for i in range(self._u16(PLAYER_COUNT))]
        self.leaders = [Leader(self.data, i) for i in range(LEADER_COUNT)]
        self.stars = [Star(self.data, i) for i in range(self._u16(STAR_COUNT))]
        self._list_planets()
        # {nomor planet: nomornya di file asli, atau None untuk planet baru}
        self._origins = {planet.index: planet.index for planet in self.planets}
        self.colonies = [Colony(self.data, i) for i in range(self._u16(COLONY_COUNT))
                         if self.data[COLONIES + COLONY_SIZE * i] < MAX_PLAYERS]
        ships = (Ship(self.data, i) for i in range(self._u16(SHIP_COUNT)))
        self.ships = [ship for ship in ships if ship.is_editable]
        designs = (Design(self.data, i) for i in range(DESIGN_SLOTS * len(self.players)))
        self.designs = [design for design in designs if design.is_editable]

    def monsters(self):
        """{nomor bintang: nama kapal bukan milik pemain yang ada di sana}.

        Isinya monster, Guardian di Orion, dan kapal Antaran.
        """
        result = {}
        for ship in (Ship(self.data, i) for i in range(self._u16(SHIP_COUNT))):
            star = ship.get("h", H_STAR)  # -1 kalau hancur, 500 ke atas kalau sedang terbang
            if ship.owner >= MAX_PLAYERS and 0 <= star < len(self.stars):
                result.setdefault(star, []).append(ship.name)
        return result

    @staticmethod
    def _validate(raw):
        if len(raw) < MIN_FILE_SIZE:
            raise SaveError(tr("Ukuran file terlalu kecil untuk save MOO2."))
        if struct.unpack_from("<I", raw, 0)[0] != SAVE_VERSION:
            raise SaveError(tr("Ini bukan save MOO2 atau versinya tidak didukung."))
        limits = ((COLONY_COUNT, MAX_COLONIES), (PLANET_COUNT, MAX_PLANETS),
                  (STAR_COUNT, MAX_STARS), (PLAYER_COUNT, MAX_PLAYERS),
                  (SHIP_COUNT, MAX_SHIPS))
        if any(struct.unpack_from("<H", raw, at)[0] > most for at, most in limits):
            raise SaveError(tr("Isi file tidak sesuai dengan format save MOO2."))

    def _u16(self, offset):
        return struct.unpack_from("<H", self.data, offset)[0]

    @property
    def title(self):
        return bytes(self.data[4:41]).split(b"\0")[0].decode("cp437")

    @property
    def stardate(self):
        value = struct.unpack_from("<I", self.data, 41)[0]
        return f"{value // 10}.{value % 10}"

    @property
    def map_name(self):
        return MAPS.get((self.data[GALAXY], self.data[GALAXY + 2]), tr("tidak dikenal"))

    @property
    def dirty(self):
        return self.data != self.original

    @property
    def human(self):
        return next((p.index for p in self.players if p.is_human), 0)

    def player_label(self, index):
        if not 0 <= index < len(self.players):
            return "-"
        player = self.players[index]
        label = f"{player.name} - {player.race}"
        return tr("{player} (kalah)", player=label) if player.eliminated else label

    def _list_planets(self):
        # Planet tambahan dari editor lain bisa berada di luar jumlah yang tertulis
        # di file, jadi daftarnya diambil dari orbit tiap bintang
        self.planets = [planet for star in self.stars for planet in star.planets
                        if planet.index < MAX_PLANETS]

    def add_planet(self, star, orbit):
        """Buat planet Barren ukuran sedang di orbit yang kosong."""
        self._require_sound_planets()
        if star.color == BLACK_HOLE:
            raise ValueError(tr("Black hole tidak bisa punya planet"))
        if star.orbits[orbit] >= 0:
            raise ValueError(tr("Orbit ini sudah terisi"))
        index = planet_records(self.data)
        if index >= NEW_PLANET_LIMIT:
            raise ValueError(tr("Jumlah planet sudah mencapai batas {limit}",
                                limit=NEW_PLANET_LIMIT))
        planet = Planet(self.data, index)
        self.data[planet.base:planet.base + PLANET_SIZE] = bytes(PLANET_SIZE)
        for offset, value in ((N_STAR, star.index), (N_KIND, 3), (N_SIZE, 2), (N_GRAVITY, 1),
                              (N_CLIMATE, BARREN), (N_MINERALS, 2), (N_FARMS, SIZE_FARMS[2])):
            planet.put("B", offset, value)
        planet.put("h", N_COLONY, -1)
        star.set_orbit(orbit, index)
        self._origins[index] = None
        self._planets_moved(star, index + 1)
        return planet

    def remove_planet(self, planet):
        """Hapus planet kosong. Catatan planet yang terakhir mengisi tempatnya."""
        self._require_sound_planets()
        if planet.colony:
            raise ValueError(tr("{planet} masih punya koloni atau outpost", planet=planet.name))
        if planet.special == ORION:
            raise ValueError(tr("Planet Orion tidak bisa dihapus"))
        # Kapal koloni tanpa tujuan juga berisi 0, jadi planet nomor 0 tidak diperiksa
        if planet.index and any(self._u16(at) == planet.index for at in self._planet_words()):
            raise ValueError(tr("{planet} masih menjadi ibu kota atau tujuan kapal koloni",
                                planet=planet.name))
        star, hole, last = Star(self.data, planet.star), planet.index, planet_records(self.data) - 1
        star.set_orbit(planet.orbit, -1)
        star.planet_special_changed(planet.special)
        moved = Planet(self.data, last)
        if hole != last:
            for at in self._planet_words():
                if self._u16(at) == last:
                    struct.pack_into("<H", self.data, at, hole)
            for at in self._settler_bytes():
                if self.data[at] == last:
                    self.data[at] = hole
            if moved.colony:
                moved.colony.put("h", C_PLANET, hole)
            planet.data[planet.base:planet.base + PLANET_SIZE] = \
                moved.data[moved.base:moved.base + PLANET_SIZE]
            if last in self._origins:  # catatan sisa tidak punya tempat di orbit
                Star(self.data, planet.star).set_orbit(planet.orbit, hole)
        self.data[moved.base:moved.base + PLANET_SIZE] = bytes(PLANET_SIZE)
        if last in self._origins:
            self._origins[hole] = self._origins[last]
            del self._origins[last]
        else:
            del self._origins[hole]
        self._planets_moved(star, last)

    def move_planet(self, star, orbit, target):
        """Pindahkan planet ke orbit lain. Kalau orbit itu terisi, keduanya bertukar."""
        self._require_sound_planets()
        _check(tr("Orbit"), target + 1, 1, MAX_ORBITS)
        first, second = star.orbits[orbit], star.orbits[target]
        if first < 0:
            raise ValueError(tr("Orbit ini kosong"))
        star.set_orbit(orbit, second)
        star.set_orbit(target, first)
        self._planets_moved(star, planet_records(self.data))

    def _planet_words(self):
        """Letak nomor planet 2 byte di luar bintang dan koloni."""
        for player in self.players:
            yield player.base + P_HOME
        # Kapal koloni dan outpost memakai slot senjata pertama untuk planet tujuan
        for i in range(self._u16(SHIP_COUNT)):
            ship = Ship(self.data, i)
            if ship.get("B", H_TYPE) in COLONIZERS:
                yield ship.base + H_WEAPONS

    def _settler_bytes(self):
        for player in self.players:
            for i in range(MAX_SETTLERS):
                at = player.base + P_SETTLERS + SETTLER_SIZE * i
                if any(self.data[at:at + SETTLER_SIZE]):
                    yield at + 1

    @property
    def _rearranged(self):
        return any(star.orbits != Star(self.original, star.index).orbits for star in self.stars)

    def _planets_moved(self, star, count):
        self._list_planets()
        if not self._rearranged:
            count = struct.unpack_from("<H", self.original, PLANET_COUNT)[0]
        struct.pack_into("<H", self.data, PLANET_COUNT, count)
        # Orbit yang terakhir dibuka tiap pemain tidak boleh menunjuk orbit kosong
        for i in range(MAX_PLAYERS):
            orbit = self.original[star.base + S_SELECTED + i]
            valid = orbit < MAX_ORBITS and star.orbits[orbit] >= 0
            star.put("B", S_SELECTED + i, orbit if valid else 0)

    @property
    def _planets_sound(self):
        """Apakah bintang, planet, dan koloni saling menunjuk dengan benar."""
        found = [(planet, star, orbit) for star in self.stars
                 for orbit, planet in enumerate(star.orbits) if planet >= 0]
        planets = [Planet(self.data, index) for index, *_ in found]
        used = {index for index, *_ in found}
        leftovers = set(range(planet_records(self.data))) - used
        return (len(used) == len(found) and max(used, default=0) < MAX_PLANETS
                and all(Planet(self.data, index).colony_index < 0 for index in leftovers)
                and all((planet.star, planet.orbit) == (star.index, orbit)
                        for planet, (_, star, orbit) in zip(planets, found))
                and all(colony.planet.colony_index == colony.index for colony in self.colonies))

    def _require_sound_planets(self):
        if not self._planets_sound:
            raise ValueError(tr("Susunan planet di save ini tidak dikenal, jadi planet tidak "
                                "bisa ditambah, dihapus, atau dipindah"))

    def recruit(self, leader, player):
        """Jadikan leader sebagai pegawai pemain dengan status menganggur."""
        if leader.status not in RECRUITABLE:
            raise ValueError(tr("{name} berstatus '{status}' sehingga tidak bisa direkrut.",
                                name=leader.name, status=leader.status_name))
        same = [x for x in self.leaders if x.player == player
                and x.status in EMPLOYED and x.is_admin == leader.is_admin]
        if len(same) >= MAX_LEADERS_PER_TYPE:
            text = (tr("Pemain ini sudah punya {count} leader koloni (maksimal {limit}).",
                       count=len(same), limit=MAX_LEADERS_PER_TYPE) if leader.is_admin else
                    tr("Pemain ini sudah punya {count} leader kapal (maksimal {limit}).",
                       count=len(same), limit=MAX_LEADERS_PER_TYPE))
            raise ValueError(text)
        leader.assign(ST_IDLE, player)

    def revert_leader(self, leader):
        """Batalkan perubahan leader. Tempat Lost hero hanya diatur lewat sistemnya."""
        status = leader.status
        if status == ST_LOST:
            self.revert(leader, 0, L_LOCATION)
            return
        self.revert(leader, 0, LEADER_SIZE)
        if leader.status == ST_LOST:
            leader.assign(ST_UNAVAILABLE)

    def revert(self, record, offset, size):
        """Kembalikan sebagian record ke isi file saat dibuka."""
        start = record.base + offset
        self.data[start:start + size] = self.original[start:start + size]

    def changes(self):
        """Daftar perubahan yang belum disimpan, dalam bentuk kalimat."""
        result = []
        for new in self.players:
            old = Player(self.original, new.index)
            for label, field in (
                    ("BC", "bc"), (tr("Tarif pajak"), "tax"), (tr("Freighter"), "freighters"),
                    (tr("Progres riset"), "research")):
                before, after = getattr(old, field), getattr(new, field)
                if before != after:
                    result.append(f"{new.name}: {label} {before} -> {after}")
            for index, label in TRAIT_NAMES.items():
                before, after = old.trait(index), new.trait(index)
                if before != after:
                    texts = TRAIT_TEXTS.get(index, {0: tr("tidak"), 1: tr("ya")})
                    result.append(f"{new.name}: {tr(label)} {texts.get(before, before)}"
                                  f" -> {texts.get(after, after)}")
            for tech in EDITABLE_TECHS:
                if new.knows(tech) and not old.knows(tech):
                    result.append(tr("{name}: teknologi {tech}", name=new.name, tech=TECHS[tech]))
        for new in self.leaders:
            old = Leader(self.original, new.index)
            if old.exp != new.exp:
                result.append(f"Leader {new.name}: experience {old.exp} -> {new.exp}")
            before, after = dict(old.skills()), dict(new.skills())
            for name in dict.fromkeys([*before, *after]):
                x, y = before.get(name, 0), after.get(name, 0)
                if x != y:
                    result.append(f"Leader {new.name}: {name} "
                                  f"{SKILL_LEVELS[x]} -> {SKILL_LEVELS[y]}")
            if (old.status, old.player, old.location) != (new.status, new.player, new.location):
                if new.status == ST_LOST:
                    text = tr("menunggu ditemukan di {system}",
                              system=self.stars[new.location].name)
                elif new.status == ST_UNAVAILABLE:
                    text = tr("tidak lagi menunggu ditemukan")
                else:
                    text = tr("direkrut oleh {player}", player=self.player_label(new.player))
                result.append(f"Leader {new.name}: {text}")
        kept = set(self._origins.values())
        result += [tr("{planet} dihapus", planet=planet.name) for star in self.stars
                   for planet in Star(self.original, star.index).planets
                   if planet.index not in kept]
        for planet in self.planets:
            if self._origins[planet.index] is None:
                details = ", ".join(f"{tr(label)} {value}"
                                    for label, value in planet.describe().items()
                                    if value != _presence(False))
                result.append(tr("{planet}: planet baru ({details})", planet=planet.name,
                                 details=details))
        for records, plural in ((self.stars, N_("{count} sistem")),
                                (self.colonies, N_("{count} koloni")),
                                (self.planets, N_("{count} planet")),
                                (self.designs, N_("{count} rancangan")),
                                (self.ships, N_("{count} kapal"))):
            result += self._grouped_changes(records, plural)
        return result

    def _grouped_changes(self, records, plural):
        """Perubahan yang sama pada beberapa record dijadikan satu kalimat."""
        groups = {}
        for new in records:
            index = self._origins[new.index] if records is self.planets else new.index
            if index is None:
                continue
            old = type(new)(self.original, index)
            if (self.data[new.base:new.base + new.SIZE]
                    == self.original[old.base:old.base + new.SIZE]):
                continue
            before = old.describe()
            for label, after in new.describe().items():
                if before[label] != after:
                    text = f"{tr(label)} {before[label]} -> {after}"
                    groups.setdefault(text, []).append(tr(new.LABEL, name=new.name))
        return [f"{names[0] if len(names) == 1 else tr(plural, count=len(names))}: {text}"
                for text, names in groups.items()]

    def _editable_offsets(self):
        allowed = set()
        for player in self.players:
            for offset, size in ((P_HOME, 2), (P_TAX, 1), (P_BC, 4), (P_FREIGHTERS, 4),
                                 (P_RP, 4), (P_TECHS + 1, len(TECHS) - 1)):
                allowed.update(range(player.base + offset, player.base + offset + size))
            allowed.update(player.base + P_TRAITS + i for i in TRAIT_NAMES)
        for leader in self.leaders:
            for offset, size in ((L_EXP, 2), (L_COMMON, 4), (L_SPECIAL, 4),
                                 (L_LOCATION, 3), (L_STATUS, 2)):
                allowed.update(range(leader.base + offset, leader.base + offset + size))
        for planet in self.planets:
            allowed.update(planet.base + i for i in (
                N_KIND, N_SIZE, N_GRAVITY, N_CLIMATE, N_MINERALS, N_FOOD, N_FARMS, N_SPECIAL,
                N_FLAGS))
        for star in self.stars:
            allowed.update(star.base + offset for offset in STAR_BUILDINGS.values())
            for offset, size in (S_NAME, (S_X, 5), (S_COLOR, 1), S_BLOCKED, (S_SPECIAL, 2),
                                 (S_VISITED, 1), (S_NEBULA, 2)):
                allowed.update(range(star.base + offset, star.base + offset + size))
        for i in range(self._u16(SHIP_COUNT)):
            start = Ship(self.data, i).base + H_POSITION
            allowed.update(range(start, start + 4))
        if self._rearranged:
            allowed.update(self._planet_offsets())
        for colony in self.colonies:
            allowed.update((colony.base + C_POPULATION, colony.base + C_CLIMATE))
            start = colony.base + C_COLONISTS
            allowed.update(range(start, start + 4 * MAX_POPULATION))
            allowed.update(colony.base + C_BUILDINGS + i for i in EDITABLE_BUILDINGS)
        for design in self.designs:
            for offset, size in ((H_NAME[0], H_NAME[1] + 1), (H_SHIELD, H_PICTURE - H_SHIELD),
                                 (H_PICTURE, 1), (H_COST, 3)):
                allowed.update(range(design.base + offset, design.base + offset + size))
        for ship in self.ships:
            for offset, size in ((H_SHIELD, H_WEAPONS + WEAPON_SLOTS * WEAPON_SIZE - H_SHIELD),
                                 (H_COMBAT_SPEED, 1), (H_CREW, 3), *H_DAMAGE):
                allowed.update(range(ship.base + offset, ship.base + offset + size))
        return allowed

    def _planet_offsets(self):
        """Semua tempat yang ikut berubah saat planet ditambah, dihapus, atau dipindah."""
        yield from (PLANET_COUNT, PLANET_COUNT + 1)
        most = max(planet_records(self.data), planet_records(self.original))
        yield from range(PLANETS, PLANETS + PLANET_SIZE * most)
        for star in self.stars:
            yield from range(star.base + S_PLANETS, star.base + S_PLANETS + 2 * MAX_ORBITS)
            yield from range(star.base + S_SELECTED, star.base + S_SELECTED + MAX_PLAYERS)
        for colony in self.colonies:
            yield from (colony.base + C_PLANET, colony.base + C_PLANET + 1)
        for at in self._planet_words():
            yield from (at, at + 1)
        yield from self._settler_bytes()

    def _update_lanes(self):
        """Sesuaikan jalur yang terhalang setelah bintang dipindah atau ganti warna.

        Jalur yang hitungannya tidak berubah dibiarkan seperti yang ditulis game.
        """
        for star in self.stars:
            self.revert(star, *S_BLOCKED)
        if all(star.color != BLACK_HOLE for star in self.stars):
            for star in self.stars:
                star.put(f"{S_BLOCKED[1]}s", S_BLOCKED[0], b"")
            return
        blocked = blocked_lanes(self.data)
        for first, second in blocked ^ blocked_lanes(self.original):
            present = (first, second) in blocked
            self.stars[first].set_blocked(second, present)
            self.stars[second].set_blocked(first, present)

    def save(self, overwrite_newer=False):
        """Buat backup lalu simpan. Mengembalikan lokasi backup."""
        self._update_lanes()
        changed = {i for i, (x, y) in enumerate(zip(self.original, self.data)) if x != y}
        if len(self.data) != len(self.original) or changed - self._editable_offsets():
            raise SaveError(tr("Ada perubahan di luar data yang dikenal. File tidak disimpan."))
        if self._rearranged and not self._planets_sound:
            raise SaveError(tr("Susunan planet tidak konsisten. File tidak disimpan."))

        on_disk = self.path.read_bytes()
        if on_disk != self.original and not overwrite_newer:
            raise ChangedOnDisk(tr("File ini sudah berubah sejak dibuka."))

        backup = self._backup_path()
        backup.write_bytes(on_disk)
        if backup.read_bytes() != on_disk:
            raise SaveError(tr("Backup gagal diverifikasi. File save tidak diubah."))

        temp = self.path.with_name(self.path.name + ".tmp")
        try:
            with open(temp, "wb") as handle:
                handle.write(self.data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp, self.path)
        finally:
            temp.unlink(missing_ok=True)
        self.original = bytes(self.data)
        self._origins = {planet.index: planet.index for planet in self.planets}
        return backup

    def _backup_path(self):
        stamp = time.strftime("%Y%m%d-%H%M%S")
        number = 0
        while True:
            suffix = f"-{number}" if number else ""
            path = self.path.with_name(f"{self.path.name}.{stamp}{suffix}.bak")
            if not path.exists():
                return path
            number += 1
