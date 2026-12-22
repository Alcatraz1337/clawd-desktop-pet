"""Run with: python -m unittest discover tests"""
import json
import os
import random
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import claude_pet
from clawd_memory import Memory

NOON = datetime(2026, 3, 2, 12)


class Clock:
    def __init__(self, now=NOON):
        self.now = now

    def __call__(self):
        return self.now


class FakeDesktop:
    def __init__(self):
        self.at, self.idle, self.played = (900, 900), 0.0, []

    def play(self, name): self.played.append(name)
    def cursor(self): return self.at
    def work_area(self, x, y): return 0, 0, 1920, 1040
    def idle_seconds(self): return self.idle
    def rect(self, hwnd): return None
    def windows(self): return []
    def fullscreen_app(self, x, y): return False


def make_pet(memory=None, seed=1):
    pet = claude_pet.Pet(FakeDesktop(), 1.0, random.Random(seed), memory or Memory(None, Clock()))
    run(pet, 3)
    return pet


def run(pet, seconds, until=None):
    for _ in range(int(seconds / 0.05)):
        pet.tick(0.05)
        if until and until():
            return True
    return False


def click(pet):
    pet.press(*pet.desk.at)
    pet.release()


def throw(pet, speed=1800):
    pet.press(*pet.desk.at)
    pet.grab[4] = True
    pet.set("drag")
    pet.vx, pet.vy = 0, -speed
    pet.release()
    run(pet, 5, pet.grounded)


class Moods(unittest.TestCase):
    def test_starts_content(self):
        self.assertEqual(make_pet().mood, "content")

    def test_one_throw_is_fun_but_many_make_him_grumpy(self):
        pet = make_pet()
        throw(pet)
        self.assertNotEqual(pet.mood, "grumpy")
        throw(pet)
        throw(pet)
        self.assertEqual(pet.mood, "grumpy")

    def test_putting_him_down_gently_is_not_a_throw(self):
        pet = make_pet()
        for _ in range(5):
            throw(pet, 100)
        self.assertNotEqual(pet.mood, "grumpy")
        self.assertEqual(pet.memory.throws, 0)

    def test_pats_make_up_with_him(self):
        pet = make_pet()
        for _ in range(3):
            throw(pet)
        click(pet)
        self.assertLessEqual(pet.happy, 0)      # not that easily
        for _ in range(3):
            click(pet)
        run(pet, 0.1)
        self.assertNotEqual(pet.mood, "grumpy")
        self.assertGreater(pet.happy, 0)

    def test_grumpiness_wears_off(self):
        pet = make_pet()
        for _ in range(3):
            throw(pet)
        self.assertTrue(run(pet, 600, lambda: pet.mood != "grumpy"))

    def test_pats_make_him_playful(self):
        pet = make_pet()
        for _ in range(3):
            click(pet)
        run(pet, 0.1)
        self.assertEqual(pet.mood, "playful")

    def test_bored_when_ignored_and_comes_to_the_cursor(self):
        pet = make_pet()
        pet.x, pet.boredom = 200, 0.8
        self.assertTrue(run(pet, 120, lambda: abs(pet.x - 900) < 100))

    def test_gets_the_zoomies_now_and_then_unless_tired(self):
        pet = make_pet()
        self.assertTrue(run(pet, 3000, lambda: pet.mood == "playful"))
        pet = make_pet()

        def keep_tired():
            pet.energy = 0.3
            return pet.mood == "playful"
        self.assertFalse(run(pet, 3000, keep_tired))

    def test_stay_put_wins_over_every_mood(self):
        for need in ({"boredom": 0.9}, {"joy": 1.0}, {"sore": 1.0}):
            pet = make_pet()
            pet.stay = True
            pet.set("idle", 0.1)
            for key, value in need.items():
                setattr(pet, key, value)
            x = pet.x
            run(pet, 60)
            self.assertEqual(pet.x, x, need)

    def test_a_grumpy_pet_still_reports_for_work(self):
        pet = make_pet()
        for _ in range(3):
            throw(pet)
        pet.hear({"event": "Notification", "session": "a", "folder": "x"})
        self.assertEqual(pet.desk.played, ["input"])
        run(pet, 0.2)
        self.assertEqual(pet.mode, "alert")
        pet.hear({"event": "Stop", "session": "a", "folder": "x"})
        self.assertIn("All done", pet.words)


class Sleep(unittest.TestCase):
    def test_dozes_when_tired_even_if_you_are_there_then_wakes_rested(self):
        pet = make_pet()
        pet.energy = 0.1
        self.assertTrue(run(pet, 180, lambda: pet.mode == "sleep"))
        run(pet, 5)
        self.assertEqual(pet.mode, "sleep")
        self.assertTrue(run(pet, 900, lambda: pet.mode != "sleep"))
        self.assertGreater(pet.energy, 0.5)

    def test_work_and_clicks_wake_him(self):
        for wake in (click, lambda p: p.hear({"event": "PreToolUse", "session": "a"})):
            pet = make_pet()
            pet.energy = 0.1
            run(pet, 180, lambda: pet.mode == "sleep")
            wake(pet)
            run(pet, 0.2)
            self.assertNotEqual(pet.mode, "sleep")

    def test_naps_at_his_favourite_spot(self):
        pet = make_pet()
        for _ in range(5):
            pet.memory.like_spot(0.8)
        pet.x, pet.energy = 1000, 0.1
        self.assertTrue(run(pet, 300, lambda: pet.mode == "sleep"))
        self.assertAlmostEqual(pet.x, 0.8 * 1920, delta=80)


class Remembering(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "deeper", "memory.json")
        self.clock = Clock()

    def memory(self):
        return Memory(self.path, self.clock)

    def test_survives_a_restart(self):
        pet = make_pet(self.memory())
        click(pet)
        pet.energy = 0.4
        pet.remember()
        again = make_pet(self.memory())
        self.assertEqual(again.memory.pats, 1)
        self.assertAlmostEqual(again.energy, 0.4, delta=0.05)

    def test_a_night_away_leaves_him_rested(self):
        pet = make_pet(self.memory())
        pet.energy, pet.sore = 0.1, 1.0
        pet.remember()
        self.clock.now += timedelta(hours=9)
        again = make_pet(self.memory())
        self.assertGreater(again.energy, 0.9)
        self.assertLess(again.sore, 0.05)

    def test_damaged_files_are_survived(self):
        os.makedirs(os.path.dirname(self.path))
        for text in ("", "[]", "{nope", '{"bond": "x", "spots": [1], "pats": -4, "energy": NaN}',
                     '{"met": 7, "last_day": "soon", "seen": 1e999, "finished": [1, 2]}', "\0\0"):
            with open(self.path, "w") as f:
                f.write(text)
            pet = make_pet(self.memory())
            run(pet, 1)
            pet.remember()
            with open(self.path) as f:
                json.load(f)

    def test_unwritable_place_is_survived(self):
        with open(os.path.dirname(self.path), "w"):
            pass
        make_pet(self.memory()).remember()

    def test_counts_days_and_greets_accordingly(self):
        m = self.memory()
        self.assertEqual(m.arrive(), "first")
        self.assertEqual(m.arrive(), "again")
        m.finish()
        m.finish()
        self.clock.now += timedelta(days=1)
        self.assertEqual(m.arrive(), "new day")
        self.assertEqual((m.days, m.yesterday()), (2, 2))
        self.clock.now += timedelta(days=5)
        self.assertEqual(m.arrive(), "missed")
        self.assertEqual((m.days, m.away, m.yesterday()), (3, 5, 0))

    def test_notices_a_new_day_while_running_once_you_are_back(self):
        pet = make_pet(self.memory())
        self.clock.now += timedelta(days=1)
        pet.desk.idle = 9000
        run(pet, 70)
        self.assertEqual(pet.memory.days, 1)
        pet.desk.idle = 0
        run(pet, 70)
        self.assertEqual(pet.memory.days, 2)

    def test_stores_no_folder_or_session_names(self):
        pet = make_pet(self.memory())
        pet.hear({"event": "Stop", "session": "sess-1", "folder": "topsecret"})
        pet.remember()
        with open(self.path) as f:
            text = f.read()
        self.assertNotIn("topsecret", text)
        self.assertNotIn("sess-1", text)
        self.assertEqual(pet.memory.finished, 1)


class Drawing(unittest.TestCase):
    def test_every_mood_and_pose_can_be_drawn(self):
        pet = make_pet()
        canvas = claude_pet.Canvas(340, 290)
        for mood in claude_pet.WEIGHTS:
            for mode in ("idle", "walk", "think", "type", "sleep", "sulk", "hop", "stretch"):
                pet.mood = mood
                pet.set(mode, 5)
                pet.animate(0.05, (0, 0))
                pet.draw(canvas)


if __name__ == "__main__":
    unittest.main()
