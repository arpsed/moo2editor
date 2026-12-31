"""Tes hitungan posisi di tab peta. Jalankan dengan: python -m unittest"""

import unittest
from pathlib import Path

import moo2_save as m
from map_tab import MARGIN, REACH, STAR_FILLS, STAR_RADII, Layout, caption

SAVES = sorted((Path(__file__).resolve().parent / "test_data").glob("*.GAM"))


class LayoutTests(unittest.TestCase):
    def test_every_star_fits_and_can_be_pointed_at(self):
        for path in SAVES:
            save = m.Save(path)
            for area in ((1190, 530), (700, 900)):
                with self.subTest(path.name, area=area):
                    layout = Layout(m.map_size(save.data), area)
                    for star in save.stars:
                        point = layout.place(star.position)
                        for value, length in zip(point, area):
                            self.assertTrue(MARGIN <= value <= length - MARGIN)
                        self.assertEqual(layout.nearest(save.stars, point).index, star.index)

    def test_shape_of_the_galaxy_is_kept(self):
        layout = Layout((500, 400), (1000 + 2 * MARGIN, 400 + 2 * MARGIN))
        self.assertEqual(layout.scale, 1)
        self.assertEqual(layout.place((0, 0)), (250 + MARGIN, MARGIN))
        self.assertEqual(layout.place((500, 400)), (750 + MARGIN, 400 + MARGIN))

    def test_nothing_is_pointed_at_in_empty_space(self):
        save = m.Save(SAVES[0])
        layout = Layout(m.map_size(save.data), (1190, 530))
        star = save.stars[0]
        x, y = layout.place(star.position)
        self.assertIsNone(layout.nearest([star], (x + REACH + 1, y)))
        self.assertIsNone(layout.nearest([], (x, y)))

    def test_every_color_and_size_can_be_drawn(self):
        self.assertEqual(len(STAR_FILLS), len(m.STAR_COLORS))
        self.assertEqual(len(STAR_RADII), len(m.STAR_SIZES))

    def test_caption_names_the_monsters(self):
        star = m.Save(SAVES[0]).stars[0]
        self.assertEqual(caption(star, None), "Orion")
        self.assertEqual(caption(star, ["Guardian"]), "Orion (Guardian)")
        self.assertEqual(caption(star, ["Raider", "Marauder", "Raider"]),
                         "Orion (Raider \N{MULTIPLICATION SIGN}2, Marauder)")


if __name__ == "__main__":
    unittest.main()
