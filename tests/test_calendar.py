"""Run with: python -m unittest discover tests"""
import os
import tempfile
import unittest
from datetime import date, datetime, timedelta

import clawd_calendar as cal
from test_mood import Clock, Memory, claude_pet, click, make_pet, run

EVE = datetime(2026, 12, 24, 15)
PLAIN = datetime(2026, 2, 10, 15)


def pet_at(now, **kwargs):
    return make_pet(Memory(None, Clock(now)), **kwargs)


class Calendar(unittest.TestCase):
    def test_parts_of_the_day(self):
        parts = [cal.part(hour) for hour in (4, 5, 11, 12, 14, 18, 22, 23)]
        self.assertEqual(parts, ["night", "morning", "morning", "lunch", "afternoon",
                                 "evening", "evening", "night"])

    def test_special_days(self):
        for month, day, name in ((12, 24, "christmas eve"), (12, 25, "christmas"),
                                 (12, 31, "new year's eve"), (1, 1, "new year"),
                                 (10, 31, "halloween"), (2, 10, None), (12, 20, None)):
            self.assertEqual(cal.occasion(date(2026, month, day), None), name)

    def test_the_day_you_met_is_special_from_the_next_year_on(self):
        met = date(2026, 6, 9)
        self.assertIsNone(cal.occasion(met, met))
        self.assertEqual(cal.occasion(date(2027, 6, 9), met), "anniversary")
        self.assertIsNone(cal.occasion(date(2027, 6, 10), met))

    def test_hats_and_scarves(self):
        def worn(month, day, asleep=False, hour=15):
            return cal.outfit(datetime(2026, month, day, hour), None, asleep)
        self.assertEqual(worn(12, 24), ["scarf", "santa"])
        self.assertEqual(worn(2, 10), ["scarf"])
        self.assertEqual(worn(10, 31), ["witch"])
        self.assertEqual(worn(1, 1), ["scarf", "party"])
        self.assertIn("nightcap", worn(2, 10, True, 23))
        self.assertNotIn("nightcap", worn(2, 10, True, 15))
        self.assertNotIn("santa", worn(12, 24, True, 23))      # one hat at a time

    def test_every_season_shows_up_but_not_every_day(self):
        for month, thing in ((4, "flower"), (7, "shades"), (10, "leaf")):
            days = [thing in cal.outfit(datetime(2026, month, d, 12), None, False)
                    for d in range(1, 22)]
            self.assertTrue(any(days) and not all(days), thing)

    def test_every_day_of_a_leap_year_works(self):
        now = datetime(2028, 1, 1, 0, 30)
        while now.year == 2028:
            for asleep in (True, False):
                for thing in cal.outfit(now, date(2026, 2, 28), asleep):
                    self.assertIn(thing, cal.CLOTHES)
            name = cal.occasion(now.date(), date(2026, 2, 28))
            self.assertTrue(name is None or cal.LINES[name])
            self.assertIn(cal.effect(now.date(), None), (None, "flake", "confetti", "bat"))
            now += timedelta(hours=7)


class SpecialDays(unittest.TestCase):
    def test_marks_the_day_once(self):
        with tempfile.TemporaryDirectory() as folder:
            path, clock = os.path.join(folder, "m.json"), Clock(EVE - timedelta(days=1))
            make_pet(Memory(path, clock)).remember()
            clock.now = EVE
            pet = make_pet(Memory(path, clock))
            self.assertIn(pet.words, cal.LINES["christmas eve"])
            self.assertGreater(pet.festive, 0)
            pet.remember()
            self.assertIn(make_pet(Memory(path, clock)).words, claude_pet.AGAIN)

    def test_still_marks_it_if_the_day_had_already_begun(self):
        with tempfile.TemporaryDirectory() as folder:
            path, clock = os.path.join(folder, "m.json"), Clock(EVE)
            make_pet(Memory(path, clock)).remember()        # the very first hello
            self.assertIn(make_pet(Memory(path, clock)).words, cal.LINES["christmas eve"])

    def test_says_happy_new_year_at_midnight(self):
        clock = Clock(datetime(2026, 12, 31, 23, 58))
        pet = make_pet(Memory(None, clock))
        clock.now += timedelta(minutes=3)
        self.assertTrue(run(pet, 70, lambda: pet.words in cal.LINES["new year"]))

    def test_no_snow_on_an_ordinary_summer_day(self):
        pet = pet_at(datetime(2026, 7, 14, 15))
        run(pet, 4000)
        self.assertLessEqual(pet.festive, 0)


class Routine(unittest.TestCase):
    def test_remarks_on_the_time_of_day_once(self):
        clock = Clock(datetime(2026, 3, 3, 11, 59))
        pet = make_pet(Memory(None, clock))
        clock.now += timedelta(minutes=2)
        said = lambda: pet.words in cal.ROUTINE["lunch"]
        self.assertTrue(run(pet, 70, said))
        pet.words = ""
        self.assertFalse(run(pet, 600, said))

    def test_never_talks_over_work(self):
        clock = Clock(datetime(2026, 3, 3, 11, 59))
        pet = make_pet(Memory(None, clock))
        pet.hear({"event": "Notification", "session": "a"})
        clock.now += timedelta(minutes=2)
        self.assertFalse(run(pet, 70, lambda: pet.words in cal.ROUTINE["lunch"]))


class DressingUp(unittest.TestCase):
    def test_can_be_switched_off_for_good(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "m.json")
            pet = make_pet(Memory(path, Clock(EVE)))
            self.assertIn("santa", pet.outfit)
            pet.memory.dress = False
            run(pet, 1)
            self.assertEqual(pet.outfit, [])
            pet.remember()
            self.assertFalse(Memory(path, Clock(EVE)).dress)

    def test_the_ball_goes_on_top_of_the_hat(self):
        heights = []
        for now in (EVE, datetime(2026, 9, 2, 15)):
            pet = pet_at(now)
            pet.toss_in("ball")
            pet.ball.holder = "clawd"
            pet.set("walk", 5, errand="give")
            pet.hold(0.05, (0, 0))
            heights.append(pet.y - pet.ball.y)
        self.assertGreater(heights[0], heights[1])

    def test_everything_can_be_drawn(self):
        canvas = claude_pet.Canvas(340, 290)
        pet = pet_at(EVE)
        for thing in cal.CLOTHES:
            pet.outfit = [thing]
            for mode in ("idle", "sleep", "alert", "think", "drag"):
                pet.set(mode, 5)
                pet.draw(canvas)
        for kind in ("flake", "confetti", "bat"):
            pet.bits = [[20, -100, age / 4, kind] for age in range(16)]
            pet.draw(canvas)


if __name__ == "__main__":
    unittest.main()
