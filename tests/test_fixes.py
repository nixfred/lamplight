"""Offline tests for the Dec 16, 2026 fixes: temp dirs only, no lamps."""

import importlib.machinery
import importlib.util
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

loader = importlib.machinery.SourceFileLoader(
    "govee_lamp_fixes", str(Path(__file__).resolve().parents[1] / "bin" / "govee-lamp"))
spec = importlib.util.spec_from_loader(loader.name, loader)
lamp = importlib.util.module_from_spec(spec)
loader.exec_module(lamp)

PALETTE = 'accent = "#7d82d9"\nred = "#ED5B5A"\nblue = "#7d82d9"\nyellow = "#E9BB4F"\n'


class ThemeSwapTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "theme")
        os.mkdir(self.dir)
        self.file = os.path.join(self.dir, "colors.toml")
        with open(self.file, "w") as fh:
            fh.write(PALETTE)
        p = patch.object(lamp, "THEME_DIR", self.dir)
        p.start()
        self.addCleanup(p.stop)
        lamp._LAST_PALETTE = {}

    def test_missing_colors_keeps_last_palette(self):
        before = lamp.theme_colors()
        os.remove(self.file)
        self.assertIsNone(lamp.theme_stamp())
        self.assertEqual(lamp.theme_colors(), before)
        self.assertNotEqual(lamp.theme_color(), (122, 162, 247))

    def test_watch_ignores_missing_and_debounces(self):
        w = lamp.ThemeWatch(settle=0.3)
        self.assertTrue(w.changed())          # first pass applies
        self.assertFalse(w.changed())
        os.remove(self.file)                  # swap window
        self.assertFalse(w.changed())
        with open(self.file, "w") as fh:      # new theme lands
            fh.write(PALETTE.replace("7d82d9", "112233"))
        self.assertFalse(w.changed())         # not settled yet
        time.sleep(0.35)
        self.assertTrue(w.changed())          # stable -> apply once
        self.assertFalse(w.changed())


class ScheduleTests(unittest.TestCase):
    def at(self, hour):
        return time.mktime((2026, 12, 16, hour, 30, 0, 0, 0, -1))

    def test_schedule(self):
        self.assertEqual(lamp.scheduled_brightness(self.at(7)), 5)
        self.assertEqual(lamp.scheduled_brightness(self.at(8)), 100)
        self.assertEqual(lamp.scheduled_brightness(self.at(15)), 100)
        self.assertEqual(lamp.scheduled_brightness(self.at(22)), 100)
        self.assertEqual(lamp.scheduled_brightness(self.at(23)), 5)
        self.assertEqual(lamp.scheduled_brightness(self.at(2)), 5)


class FadeStartTests(unittest.TestCase):
    def test_unknown_start_does_not_fade_from_black(self):
        cfg = {"devices": [{"name": "a", "ip": "127.0.0.1"}]}
        fleet = lamp.Lamp(cfg)
        sent = []
        fleet.colors = lambda rgbs, force=False: sent.append(list(rgbs))
        fleet.fade_multi([(200, 10, 10)], 500, starts=[None])
        self.assertTrue(sent)
        self.assertEqual(sent[0][0], (200, 10, 10))


if __name__ == "__main__":
    unittest.main()
