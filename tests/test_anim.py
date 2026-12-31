import unittest

from steamos_deck_flasher.gui import anim


class EasingTests(unittest.TestCase):
    def test_endpoints_and_clamping(self):
        for f in anim.EASINGS.values():
            self.assertAlmostEqual(f(0), 0.0, places=6)
            self.assertAlmostEqual(f(1), 1.0, places=6)
            self.assertAlmostEqual(f(-5), f(0), places=6)
            self.assertAlmostEqual(f(9), f(1), places=6)

    def test_monotonic_curves(self):
        for name in ("linear", "in_out", "out"):
            f = anim.EASINGS[name]
            vals = [f(i / 50) for i in range(51)]
            self.assertEqual(vals, sorted(vals), name)

    def test_shapes(self):
        self.assertAlmostEqual(anim.ease_in_out_cubic(.5), .5)
        self.assertLess(anim.ease_in_out_cubic(.25), .25)
        self.assertGreater(anim.ease_out_cubic(.25), .25)
        self.assertGreater(max(anim.ease_out_back(i / 20) for i in range(21)), 1.0)   # overshoots

    def test_lerp(self):
        self.assertEqual(anim.lerp(10, 20, .5), 15)


class ColourTests(unittest.TestCase):
    def test_roundtrip(self):
        self.assertEqual(anim.hex_to_rgb("#1a9fff"), (26, 159, 255))
        self.assertEqual(anim.rgb_to_hex((26, 159, 255)), "#1a9fff")
        self.assertEqual(anim.hex_to_rgb("#fff"), (255, 255, 255))

    def test_bad_colour(self):
        with self.assertRaises(ValueError):
            anim.hex_to_rgb("#12345")

    def test_blend(self):
        self.assertEqual(anim.blend("#000000", "#ffffff", 0), "#000000")
        self.assertEqual(anim.blend("#000000", "#ffffff", 1), "#ffffff")
        self.assertEqual(anim.blend("#000000", "#ffffff", .5), "#808080")
        self.assertEqual(anim.blend("#102030", "#ffffff", -3), "#102030")
        self.assertEqual(anim.blend("#102030", "#ffffff", 7), "#ffffff")
        self.assertEqual(anim.blend("#1a9fff", "#19d3c5", 0), "#1a9fff")


class TweenTests(unittest.TestCase):
    def test_tween(self):
        tw = anim.Tween(0, 100, 2.0, anim.linear)
        self.assertEqual(tw.value_at(0), 0)
        self.assertEqual(tw.value_at(1.0), 50)
        self.assertEqual(tw.value_at(5), 100)
        self.assertFalse(tw.done(1.9))
        self.assertTrue(tw.done(2.0))
        self.assertEqual(anim.Tween(3, 9, 0).value_at(0), 9)

    def test_approach(self):
        v = 0.0
        for _ in range(200):
            nv = anim.approach(v, 1.0, 1 / 60)
            self.assertGreaterEqual(nv, v)
            v = nv
        self.assertEqual(v, 1.0)
        self.assertEqual(anim.approach(.3, 1.0, 0), .3)


if __name__ == "__main__":
    unittest.main()
