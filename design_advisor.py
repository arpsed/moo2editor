"""Menyarankan isi rancangan kapal dari teknologi yang dikuasai dan ruang yang ada.

Kerusakan senjata dan tingkat teknologi untuk tiap modifikasi berasal dari tabel bawaan
patch MOO2 1.50 (moo2mod.com). Bobot seperti "Auto fire setara 2,4 tembakan" adalah
perkiraan untuk membandingkan senjata, bukan rumus game.
"""

import moo2_save as m
from i18n import N_, tr
from ship_rules import BATTLE_PODS, DEVICES, WEAPONS, ship_space, tech_level, weapon_fit

# {jenis senjata: (teknologi, kerusakan minimum, kerusakan maksimum)}
BEAMS = {1: (104, 6, 6), 2: (78, 18, 18), 3: (100, 1, 4), 4: (123, 10, 30), 5: (70, 2, 6),
         6: (97, 2, 10), 7: (79, 3, 15), 8: (115, 3, 12), 9: (127, 5, 20), 10: (54, 40, 40),
         11: (47, 50, 100), 12: (137, 6, 30), 27: (105, 100, 100)}
MISSILES = {14: (121, 8, 8), 15: (106, 14, 14), 16: (149, 20, 20), 17: (202, 30, 30),
            18: (12, 25, 25), 19: (146, 40, 40), 20: (139, 120, 120)}
BOMBS = {21: (119, 3, 12), 22: (71, 4, 24), 23: (10, 5, 40), 24: (118, 10, 60)}
TORPEDOES = (18, 19, 20)  # menembak dua giliran sekali, tetapi tidak pernah habis
MISSILE_AMMO = 5

# Tingkat penyusutan senjata yang diperlukan sebelum modifikasinya terbuka. EMG tidak
# disarankan karena memakan ruang empat kali lipat.
MOD_LEVELS = {"HV": 0, "PD": 0, "AP": 1, "CO": 1, "NR": 1, "SP": 1, "ECCM": 1, "ARM": 1,
              "FST": 1, "OVR": 1, "AF": 2, "ENV": 2, "MV": 2}
# Tidak digabung karena belum ada contohnya di save asli
MODS_APART = {"CO", "AF"}
# Pengali nilai senjata untuk tiap modifikasi
MOD_WORTH = {"HV": 1.1, "AP": 1.3, "CO": 1.2, "NR": 1.15, "AF": 2.4, "ENV": 2.0, "MV": 4.0,
             "ECCM": 1.2, "ARM": 1.15, "FST": 1.2}
DAMAGE_SCALE = {"HV": 1.5, "PD": 0.5, "OVR": 1.5}
# Sifat bawaan: menembus shield, dan pengali untuk sifat lainnya
IGNORES_SHIELD = (4,)
NATURAL_WORTH = {1: 1.15, 2: 1.15, 5: 0.85, 6: 0.5, 7: 1.3, 10: 1.15, 11: 1.2, 12: 1.7, 27: 1.3}
SHIELD_BLOCKS = (0, 1, 3, 5, 7, 10)  # kerusakan yang ditahan tiap kelas shield

NEEDS_SHIELD = (13, 20)  # perangkat yang hanya memperkuat shield
# Perangkat yang tidak bisa dipasang bersamaan
EXCLUSIVE = ((7, 13), (7, 20), (7, 30), (9, 21), (9, 38), (21, 38), (17, 18))
_DEFENCE = (3, 20, 38, 21, 9, 17, 18, 13, 27, 8, 2)
# {gaya: (nama, bagian ruang untuk tiap kelompok senjata, urutan perangkat)}
STYLES = {
    "mixed": (N_("Serbaguna: beam, missile, dan bom"),
              (("beam", 50), ("missile", 25), ("defence", 10), ("bomb", 15)),
              (34, 15, 14, 32, *_DEFENCE)),
    "beam": (N_("Fokus beam"), (("beam", 85), ("defence", 15)),
             (34, 15, 14, 32, 1, 16, *_DEFENCE, 25, 5)),
    "missile": (N_("Fokus missile dan torpedo"), (("missile", 85), ("defence", 15)),
                (12, 34, 14, *_DEFENCE)),
}
SYSTEM_SHARE = 40  # persen ruang maksimal untuk shield dan perangkat


def _best(player, names, suffix):
    """Nomor peralatan terbaik yang dikuasai; urutan namanya dari yang terlemah."""
    known = [i for i, name in names if player.knows(m.TECHS.index(f"{name} {suffix}"))]
    return max(known, default=0)


def best_shield(player):
    return _best(player, list(enumerate(m.SHIP_SHIELDS))[1:], "Shield")


def _bits(*names):
    return sum(bit for bit, (short, _) in m.WEAPON_MODS.items() if short in names)


def _worth(kind, low, high, mods, shield):
    """Perkiraan kerusakan satu senjata per giliran setelah ditahan shield."""
    scale = 1.0
    for short, factor in DAMAGE_SCALE.items():
        scale *= factor if short in mods else 1
    blocked = 0 if kind in IGNORES_SHIELD or "SP" in mods else SHIELD_BLOCKS[shield]
    hits = [max(damage * scale - blocked, 0) for damage in range(low, high + 1)]
    worth = sum(hits) / len(hits) * NATURAL_WORTH.get(kind, 1)
    for short in mods:
        worth *= MOD_WORTH.get(short, 1)
    return worth / 2 if kind in TORPEDOES else worth


def _mod_sets(player, kind, required, banned):
    """Semua gabungan modifikasi yang sudah terbuka untuk senjata ini."""
    level = tech_level(player, WEAPONS[kind][2])
    allowed = m.AVAILABLE_MODS.get(kind, 0)
    sets = [required] if allowed & required == required else []
    for bit, (short, _) in m.WEAPON_MODS.items():
        if allowed & bit and not bit & (required | banned) and MOD_LEVELS.get(short, 9) <= level:
            sets += [mods | bit for mods in sets]
    return sets


def _options(player, group, shield):
    """Daftar (nilai, ruang, senjata) yang bisa dipilih untuk satu kelompok."""
    weapons = {"beam": BEAMS, "defence": BEAMS, "missile": MISSILES, "bomb": BOMBS}[group]
    required = m.POINT_DEFENSE if group == "defence" else 0
    banned = _bits("AP", "SP") if group == "defence" else m.POINT_DEFENSE
    if group in ("defence", "bomb"):  # sasarannya missile dan planet, bukan shield kapal
        shield = 0
    found = []
    for kind, (tech, low, high) in weapons.items():
        if not player.knows(tech):
            continue
        arc, ammo = m.INSTALLABLE[kind]
        ammo = MISSILE_AMMO if kind in m.MISSILES else ammo
        for mods in _mod_sets(player, kind, required, banned):
            names = m.mods_text(mods).split()
            if MODS_APART <= set(names):
                continue
            worth = _worth(kind, low, high, names, shield)
            size = weapon_fit(player, kind, 1, arc, mods, ammo)[0]
            if worth > 0 and size > 0:
                found.append((worth, size, (kind, arc, mods, ammo)))
    return found


def _pick_devices(design, player, devices):
    """Pasang perangkat menurut urutan selama masih dalam jatah ruangnya."""
    design.set_special(BATTLE_PODS, player.knows(m.TECHS.index("Battle Pods")))
    chosen = set()
    for device in devices:
        clash = any(device in pair and chosen & set(pair) for pair in EXCLUSIVE)
        clash = clash or device in NEEDS_SHIELD and not design.shield
        if clash or not player.knows(m.TECHS.index(m.SHIP_SPECIALS[device])):
            continue
        design.set_special(device, True)
        space = ship_space(design, player)
        if (space.shield + space.devices) * 100 > SYSTEM_SHARE * space.total:
            design.set_special(device, False)
        else:
            chosen.add(device)


def _pick_weapons(shares, options, room):
    """[(senjata, jumlah)] yang mengisi ruang menurut jatah tiap kelompok."""
    shares = [(group, share) for group, share in shares if options[group]]
    total, left, picked = sum(share for _, share in shares), room, []
    for number, (group, share) in enumerate(shares):
        budget = min(room * share // total, left)
        if number == 0 and all(size > budget for _, size, _ in options[group]):
            budget = left  # kapal kecil: utamakan satu senjata pokok
        fits = [option for option in options[group] if option[1] <= budget]
        if fits:
            worth, size, weapon = max(fits, key=lambda o: (budget // o[1] * o[0], -o[1]))
            picked.append([weapon, size, budget // size])
            left -= budget // size * size
    for entry in picked:  # sisa ruang untuk senjata yang masih muat, pokok lebih dulu
        entry[2] += left // entry[1]
        left %= entry[1]
    return [(weapon, count) for weapon, _, count in picked]


def suggest(design, player, style, enemy_shield):
    """Isi rancangan dengan peralatan terbaik yang dikuasai. Nama dan kelasnya tetap.

    enemy_shield adalah kelas shield yang diperkirakan dipakai lawan.
    """
    name, shares, devices = STYLES[style]
    options = {group: _options(player, group, enemy_shield) for group, _ in shares}
    if not any(options.values()) or style != "mixed" and not options[shares[0][0]]:
        raise ValueError(tr("Pemain ini belum menguasai senjata untuk '{style}'",
                            style=tr(name)))
    design.shield = best_shield(player)
    design.computer = _best(player, list(enumerate(m.SHIP_COMPUTERS))[1:], "Computer")
    design.armor = _best(player, m.SHIP_ARMORS.items(), "Armor") or 1
    design.drive = _best(player, m.SHIP_DRIVES.items(), "Drive") or 1
    for device in (BATTLE_PODS, *DEVICES):
        design.set_special(device, False)
    design.replace_weapons([])
    _pick_devices(design, player, devices)

    weapons = []
    room = ship_space(design, player).free
    for (kind, arc, mods, ammo), count in _pick_weapons(shares, options, room):
        while count > 0 and len(weapons) < m.WEAPON_SLOTS:
            weapons.append((kind, min(count, m.WEAPON_COUNT_MAX), arc, mods, ammo))
            count -= m.WEAPON_COUNT_MAX
    design.replace_weapons(weapons)
