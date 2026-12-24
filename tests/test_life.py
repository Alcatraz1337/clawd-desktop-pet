"""Run with: python -m unittest discover tests"""
import os
import random
import tempfile
import unittest
from datetime import datetime, timedelta

from clawd_projects import PLANS, Site
from test_mood import Clock, FakeDesktop, Memory, claude_pet, make_pet, run, throw
from test_toys import fling

WINDOW = (7, (500, 400, 1500, 900))


def perched(rect=WINDOW[1], memory=None):
    pet = make_pet(memory)
    window = (7, rect)
    pet.desk.windows = lambda: [window]
    pet.desk.rect = lambda hwnd: rect
    pet.wins, pet.support = [window], window
    pet.x, pet.y = (rect[0] + rect[2]) / 2, rect[1]
    pet.set("idle", 60)
    return pet


def ready_to_build(memory=None):
    pet = make_pet(memory)
    pet.next_piece = 0
    pet.set("idle", 0)
    return pet


def build_up(pet, pieces, limit=600):
    """Let him work without the breaks between pieces."""
    def there():
        pet.next_piece = min(pet.next_piece, 0)
        pet.energy, pet.boredom = 1.0, 0.0
        return pet.memory.pieces >= pieces
    return run(pet, limit * pieces, there)


class Rarity(unittest.TestCase):
    def test_treats_stay_treats(self):
        pet, last, times = perched(), None, {"fish": 0, "peek": 0}
        for _ in range(2 * 3600 * 20):
            pet.tick(0.05)
            if pet.mode != last and pet.mode in times:
                times[pet.mode] += 1
            last = pet.mode
        self.assertTrue(1 <= times["fish"] <= 14, times)
        self.assertTrue(1 <= times["peek"] <= 30, times)


class GettingAround(unittest.TestCase):
    """On a tall screen with a window across nearly all of it, and a narrower one below."""
    AREA = (0, 0, 1440, 2512)
    WIDE, NARROW = (8, (8, 1000, 1435, 2290)), (7, (190, 1870, 1310, 2500))

    def pet(self, seed, on_wide):
        pet = make_pet(seed=seed)
        pet.desk.work_area = lambda x, y: self.AREA
        pet.desk.windows = lambda: [self.NARROW, self.WIDE]
        pet.desk.rect = lambda hwnd: dict([self.NARROW, self.WIDE])[hwnd]
        pet.area, pet.wins, pet.site_area = self.AREA, [self.NARROW, self.WIDE], None
        pet.x, pet.y, pet.support = 700, 1000 if on_wide else 2512, self.WIDE if on_wide else None
        pet.set("idle", 1)
        return pet

    def test_does_everything_within_the_hour_wherever_he_starts(self):
        for seed in (1, 2, 3):
            for on_wide in (True, False):
                pet, seen = self.pet(seed, on_wide), set()

                def all_done():
                    seen.add(pet.mode)
                    return {"fish", "peek", "build"} <= seen
                self.assertTrue(run(pet, 3600, all_done), (seed, on_wide, seen))

    def test_jumping_down_to_a_window_does_not_land_him_where_he_was(self):
        pet = self.pet(1, True)
        self.assertTrue(pet.leap(fishing=True))
        run(pet, 5, pet.grounded)
        self.assertEqual(pet.support[0], 7)

    def test_gets_up_to_a_window_near_the_top_of_a_tall_screen(self):
        pet = self.pet(1, False)
        high = (9, (160, 300, 1180, 1100))
        pet.wins = [high]
        pet.desk.windows, pet.desk.rect = lambda: [high], lambda hwnd: high[1]
        self.assertTrue(pet.leap(fishing=True))
        run(pet, 8, pet.grounded)
        self.assertEqual((pet.support[0], pet.y), (9, 300))

    def test_stays_put_on_the_floor_whatever_he_would_like_to_do(self):
        pet = self.pet(1, False)
        pet.stay = True
        run(pet, 1800)
        self.assertEqual((pet.x, pet.y), (700, 2512))


class TwoScreens(unittest.TestCase):
    LEFT, RIGHT = (0, 0, 1920, 1040), (1920, 0, 3840, 1040)

    def pet(self, memory, x):
        """A pet dropped onto one of two screens, whichever has the cursor when he starts."""
        memory.home = None
        desk = FakeDesktop()
        desk.at = (x, 900)
        desk.work_area = lambda x, y: self.LEFT if x < 1920 else self.RIGHT
        pet = claude_pet.Pet(desk, 1.0, random.Random(1), memory)
        run(pet, 3)
        pet.next_piece = 0
        return pet

    def test_starts_on_the_screen_he_was_last_on_not_where_the_cursor_is(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "m.json")
            pet = self.pet(Memory(path, Clock()), 2900)
            pet.remember()
            pet.desk.at = (900, 900)
            again = claude_pet.Pet(pet.desk, 1.0, random.Random(1), Memory(path, Clock()))
            run(again, 3)
            self.assertEqual(again.area, self.RIGHT)

    def test_building_is_where_he_left_it_whichever_screen_he_starts_on(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "m.json")
            pet = self.pet(Memory(path, Clock()), 2900)
            self.assertTrue(run(pet, 300, lambda: pet.memory.pieces == 1))
            run(pet, 1)
            pet.remember()
            again = self.pet(Memory(path, Clock()), 900)
            self.assertAlmostEqual(again.site.x, pet.site.x, delta=1)

    def test_takes_it_along_when_he_ends_up_on_another_screen(self):
        memory = Memory(None, Clock())
        pet = self.pet(memory, 2900)
        run(pet, 300, lambda: memory.pieces == 1)
        name = memory.project
        pet = self.pet(memory, 900)
        self.assertTrue(run(pet, 300, lambda: memory.pieces == 2))
        run(pet, 1)
        self.assertEqual(memory.project, name)
        self.assertLess(pet.site.x, 1920)

    def test_memory_from_before_this_was_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "m.json")
            with open(path, "w") as f:
                f.write('{"project": "rocket", "pieces": 2, "where": 0.1088}')
            pet = self.pet(Memory(path, Clock()), 2900)
            self.assertTrue(run(pet, 300, lambda: pet.memory.pieces == 3))
            self.assertGreater(pet.memory.screen[0], 1920)       # and now it is

    def test_nothing_of_his_is_shown_over_a_full_screen_app_on_another_screen(self):
        memory = Memory(None, Clock())
        pet = self.pet(memory, 2900)
        pet.toss_in("ball")
        run(pet, 300, lambda: memory.pieces == 1)
        pet.x, pet.ball.x, pet.ball.area = 900, 900, self.LEFT
        pet.desk.fullscreen_app = lambda x, y: x >= 1920
        run(pet, 0.5)
        self.assertEqual((pet.hidden, pet.covered(pet.ball), pet.covered(pet.site)),
                         (False, False, True))


class BuildingWhileClaudeWorks(unittest.TestCase):
    def working(self, **moods):
        pet = ready_to_build()
        for name, value in moods.items():
            setattr(pet, name, value)
        return pet

    def carry_on(self, pet, until, seconds=120):
        def note():
            pet.hear({"event": "PreToolUse", "session": "a"})
            return until()
        return run(pet, seconds, note)

    def test_builds_when_a_piece_is_due_then_goes_back_to_typing(self):
        for moods in ({}, {"energy": 0.1}):
            pet = self.working(**moods)
            self.assertTrue(self.carry_on(pet, lambda: pet.memory.pieces == 1), moods)
            self.assertTrue(self.carry_on(pet, lambda: pet.mode == "type"))

    def test_comes_down_from_a_window_to_do_it(self):
        pet = perched()
        pet.next_piece = 0
        self.assertTrue(self.carry_on(pet, lambda: pet.memory.pieces == 1))

    def test_stops_at_once_when_claude_needs_you(self):
        pet = self.working()
        self.assertTrue(self.carry_on(pet, lambda: pet.mode == "build"))
        pet.hear({"event": "Notification", "session": "a"})
        run(pet, 0.2)
        self.assertEqual((pet.mode, pet.memory.pieces), ("alert", 0))

    def test_not_when_told_to_stay_put(self):
        pet = self.working(stay=True)
        x = pet.x
        self.assertFalse(self.carry_on(pet, lambda: pet.memory.pieces or pet.x != x))


class Tripping(unittest.TestCase):
    def test_trips_over_now_and_then_and_gets_up_again(self):
        pet = make_pet()
        self.assertTrue(run(pet, 4 * 3600, lambda: pet.mode == "trip"))
        self.assertTrue(run(pet, 3, lambda: pet.mode != "trip"))

    def test_a_trip_does_not_stop_him_fetching(self):
        pet = make_pet()
        pet.toss_in("ball")
        run(pet, 4)
        fling(pet)
        run(pet, 1)
        pet.set("trip", 1.9)
        run(pet, 1)
        self.assertEqual(pet.mode, "trip")
        self.assertTrue(run(pet, 30, lambda: pet.ball.holder == "clawd"))

    def test_gets_up_at_once_when_needed(self):
        pet = make_pet()
        pet.set("trip", 1.9)
        pet.hear({"event": "Notification", "session": "a"})
        run(pet, 0.1)
        self.assertEqual(pet.mode, "alert")


class Peeking(unittest.TestCase):
    def test_only_peeks_from_a_window(self):
        pet = make_pet()
        self.assertFalse(run(pet, 3600, lambda: pet.mode == "peek"))
        pet = perched()
        seen = lambda: pet.mode == "peek"
        for _ in range(200):
            pet.choose()
            if seen():
                break
            pet.x, pet.y, pet.support = 1000, 400, WINDOW
        self.assertTrue(seen())

    def test_hides_behind_the_edge_and_ducks_when_the_cursor_is_near(self):
        pet = perched()
        pet.desk.at = (100, 1000)
        pet.set("peek", 6)
        run(pet, 2)
        peeking = pet.duck
        self.assertTrue(4 < peeking < 6)
        pet.desk.at = (1000, 380)
        run(pet, 1)
        self.assertGreater(pet.duck, 8)
        pet.set("idle", 60)
        run(pet, 2)
        self.assertLess(pet.duck, 0.05)

    def test_is_whole_again_the_moment_he_leaves_the_window(self):
        pet = perched()
        pet.set("peek", 6)
        run(pet, 2)
        pet.desk.windows, pet.desk.rect = lambda: [], lambda hwnd: None
        pet.wins = []
        pet.fall()
        run(pet, 0.05)
        self.assertEqual(pet.duck, 0)


class Fishing(unittest.TestCase):
    def test_needs_a_high_enough_window_with_room_beside_it(self):
        self.assertIsNone(make_pet().pier())
        self.assertIsNone(perched((500, 980, 1500, 1040)).pier())
        self.assertIsNone(perched((0, 400, 1920, 900)).pier())
        self.assertIsNotNone(perched((0, 400, 1200, 900)).pier())

    def test_walks_to_the_edge_and_fishes_off_it(self):
        pet = perched()
        pet.x = 1200
        pet.set("walk", 60, errand="fish")
        self.assertTrue(run(pet, 30, lambda: pet.mode == "fish"))
        self.assertAlmostEqual(pet.x, 1470, delta=10)
        self.assertEqual(pet.facing, 1)
        self.assertTrue(run(pet, 60, lambda: pet.mode == "catch"))

    def test_remembers_how_many_fish_he_has_caught(self):
        with tempfile.TemporaryDirectory() as folder:
            memory = Memory(os.path.join(folder, "m.json"), Clock())
            pet = perched(memory=memory)
            pet.reel_in("fish")
            pet.reel_in("boot")
            pet.remember()
            self.assertEqual(Memory(memory.path, Clock()).caught, 1)

    def test_a_cookie_on_the_hook_gets_eaten(self):
        pet = perched()
        pet.reel_in("cookie")
        self.assertIsNotNone(pet.snack)
        self.assertTrue(run(pet, 60, lambda: pet.snack is None))

    def test_window_vanishing_while_he_fishes(self):
        for errand, mode in (("fish", "walk"), (None, "fish"), (None, "catch"), (None, "peek")):
            pet = perched()
            pet.set(mode, 20, errand=errand)
            run(pet, 0.5)
            pet.desk.rect = lambda hwnd: None
            pet.desk.windows = lambda: []
            self.assertTrue(run(pet, 5, lambda: pet.y == 1040))


class Building(unittest.TestCase):
    def test_adds_a_piece_at_a_time_until_it_is_done(self):
        pet = ready_to_build()
        self.assertTrue(run(pet, 300, lambda: pet.memory.pieces == 1))
        self.assertGreater(pet.next_piece, 300)
        size = len(PLANS[pet.memory.project])
        self.assertTrue(build_up(pet, size))
        self.assertGreater(pet.joy, 0.5)
        pet.next_piece = 0
        run(pet, 600)
        self.assertEqual(pet.memory.pieces, size)

    def test_starts_something_else_the_next_day(self):
        clock = Clock()
        pet = ready_to_build(Memory(None, clock))
        first = PLANS and run(pet, 300, lambda: pet.memory.pieces == 1) and pet.memory.project
        build_up(pet, len(PLANS[first]))
        clock.now += timedelta(days=1)
        pet.next_piece = 0
        self.assertTrue(run(pet, 600, lambda: pet.memory.project != first))

    def test_carries_on_after_a_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            memory = Memory(os.path.join(folder, "m.json"), Clock())
            pet = ready_to_build(memory)
            build_up(pet, 3)
            pet.remember()
            again = make_pet(Memory(memory.path, Clock()))
            self.assertEqual((again.memory.pieces, again.memory.project),
                             (memory.pieces, memory.project))
            self.assertIsNotNone(again.site)
            self.assertAlmostEqual(again.site.x, pet.site.x, delta=1)

    def test_a_thrown_ball_or_a_thrown_clawd_knocks_bits_off(self):
        for how in ("ball", "clawd"):
            pet = ready_to_build()
            build_up(pet, 5)
            run(pet, 1)
            pet.set("idle", 60)
            if how == "ball":
                pet.toss_in("ball")
                pet.ball.x, pet.ball.y = pet.site.x - 200, 1000
                fling(pet, 1500, -50)
                run(pet, 1)
            else:
                pet.x = pet.site.x
                throw(pet)
            self.assertEqual(pet.memory.pieces, 3, how)

    def test_can_be_told_not_to_build(self):
        pet = ready_to_build()
        pet.memory.build = False
        self.assertFalse(run(pet, 1800, lambda: pet.memory.pieces))
        self.assertIsNone(pet.site)

    def test_damaged_memory_is_survived(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "m.json")
            for text in ('{"project": "death star", "pieces": 4}', '{"project": [], "pieces": 1e9}',
                         '{"project": "castle", "pieces": 999, "where": "left", "built_on": 3}'):
                with open(path, "w") as f:
                    f.write(text)
                pet = ready_to_build(Memory(path, Clock()))
                run(pet, 300)
                pet.remember()


class Drawing(unittest.TestCase):
    def test_everything_can_be_drawn(self):
        canvas = claude_pet.Canvas(340, 380)
        pet = perched()
        for facing in (-1, 1):
            pet.facing = facing
            for mode in ("trip", "peek", "fish", "build", "catch"):
                for pet.hooked in claude_pet.CATCHES if mode == "catch" else [None]:
                    pet.set(mode, 2)
                    for _ in range(38):
                        pet.timer -= 0.05
                        pet.animate(0.05, (0, 0))
                        pet.draw(canvas)
        site = Site(1.0)
        canvas = claude_pet.Canvas(site.size, site.size)
        for site.project, plan in PLANS.items():
            for site.pieces in range(len(plan) + 1):
                site.draw(canvas)
            for piece in plan:
                for x, y, w, h, color in piece:         # it must fit its window
                    self.assertTrue(-12 <= x and x + w <= 12 and -24 <= y and y + h <= 0)


class Colors(unittest.TestCase):
    def test_every_first_piece_shows_up_on_dark_and_light(self):
        for name, plan in PLANS.items():
            for *_, color in plan[0]:
                light = sum((color >> shift & 255) * part for shift, part in
                            ((16, 0.299), (8, 0.587), (0, 0.114)))
                self.assertTrue(100 < light < 200, (name, light))


if __name__ == "__main__":
    unittest.main()
