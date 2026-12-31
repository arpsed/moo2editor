# MOO2 Save Editor

A save game editor for **Master of Orion II: Battle at Antares** (1996), written in Python with
Tkinter. It needs nothing besides Python itself.

[Baca dalam bahasa Indonesia](README.id.md)

![Map tab](docs/map-tab.png)

![System tab](docs/system-tab.png)

![Design tab](docs/design-tab.png)

## What it can edit

| Tab | Contents |
| --- | --- |
| Map | All systems with their color and size, and worm holes; a skull marks monsters, the Guardian at Orion, or Antaran ships; point at a system to see its name and the monsters there, click it to edit it |
| Player | Money, freighters, research progress, tax rate, race traits |
| Technology | Add technologies |
| Leader | Experience, skills, recruiting |
| Colony | Population and jobs, buildings (including Capitol, Dimensional Portal and Soil Enrichment) |
| Planet | Type, size, climate, minerals, gravity, special |
| System | Name, position, star size and color, special, Lost hero, worm hole, nebula, visitors; add planets (filled at random with the odds of the game), delete and move them |
| Design | Ship designs, with space and cost calculated, and suggested designs based on your technology |
| Ship | Crew, shield, armor, computer, drive, weapons with modifications, special systems, damage |

Several colonies, planets or ships can be edited at once.

## Requirements

- Python with Tkinter. The standard installer from [python.org](https://www.python.org/downloads/)
  includes it. The editor was made and tested with Python 3.14 on Windows 10; older versions and
  other systems have not been tried. Tick **Add python.exe to PATH** in the installer, because the
  `.bat` file needs it.
- Save files from Master of Orion II **1.40b23** (the GOG version). Saves from other versions have
  not been tested.

## How to use

1. Download or clone this repository.
2. On Windows, double-click `MOO2 Save Editor.bat`. Or run:

   ```
   python moo2_editor.py
   ```

3. Click **Buka...** (Open) and choose a `SAVE*.GAM` file from the game folder.
4. The editor starts in Indonesian. Choose **English** at the top right; it remembers your choice.
5. Edit, then click **Save**. The editor lists every change before it writes anything.
6. Load the save in the game.

Do not keep the same save open in the game and in the editor at the same time.

## Safety

- Every save first makes a `.bak` copy next to the original file. To undo everything, delete the
  edited file and rename the copy back.
- Only bytes with a known meaning are changed. If anything else would change, nothing is written.
- If the game has written the file since you opened it, the editor asks before replacing it.

### Tested in the game

These edits were loaded and played in 1.40b23:

- player data (including the tax rate), technologies and leaders
- colonies and buildings, including Artemis System Net and Warp Interdictor
- planets, including their specials, and adding, deleting and moving planets
- system data, including Lost hero and Splinter colony
- ships, crews up to Ultra-Elite, weapon modifications and ship designs

Artemis System Net and Warp Interdictor can only be changed for the first player in the list. Leaders
with more than 5 skills have not been tested; the game's own leaders never have more.

The calculated cost of a design can differ slightly from the design screen in the game. One
battleship showed 1542 BC in the editor and 1556 BC in the game.

## Translations

The texts in the code are Indonesian, and translations are ordinary gettext catalogs in `locale`.
The gettext tools are not needed, because `translations.py` replaces them.

To add a language, for example German:

1. Run `python translations.py new de`.
2. Fill in `locale/de/LC_MESSAGES/editor.po` with [Poedit](https://poedit.net/) or a text editor.
   - Translate `Bahasa Indonesia` as the name of *your* language (`Deutsch`). It becomes the name in
     the language list.
   - Keep names in braces, such as `{name}`, exactly as they are.
   - `locale/en/LC_MESSAGES/editor.po` shows the meaning of each text in English.
3. Run `python translations.py` to compile it, then restart the editor.

Run `python translations.py` again whenever texts in the code change. It updates the template and
all catalogs, and keeps existing translations. Names from the game, such as buildings and
technologies, are not translated.

## Development

```
python -m unittest
```

| File | Purpose |
| --- | --- |
| `moo2_save.py` | Reads, checks and writes the save format |
| `ship_rules.py`, `design_advisor.py` | Ship space and cost, suggested designs |
| `planet_rules.py` | Random contents of new planets |
| `moo2_editor.py`, `planet_tabs.py`, `map_tab.py`, `world_tabs.py`, `widgets.py` | The window |
| `i18n.py`, `translations.py`, `locale/` | Languages |
| `test_data/` | Save files used by the tests |

## Credits

The save format was worked out by comparing saves, with the help of:

- [OpenOrion2](https://github.com/nextghost/openorion2)
- [OpenMOO2](https://github.com/mimi1vx/openmoo2)
- [moo2mod.com](https://moo2mod.com/), the documentation of the unofficial 1.50 patch

This is an unofficial fan project. It is not affiliated with the owners of Master of Orion, and it
contains no game files other than the save files used by the tests.

## License

Copyright (C) 2026 the MOO2 Save Editor authors

This program is free software. You can redistribute it and/or modify it under the terms of the GNU
General Public License as published by the Free Software Foundation, either version 2 of the License,
or (at your option) any later version (`GPL-2.0-or-later`).

It is distributed in the hope that it will be useful, but without any warranty. See
[LICENSE](LICENSE) for the full text.
