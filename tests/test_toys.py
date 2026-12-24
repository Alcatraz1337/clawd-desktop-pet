"""Run with: python -m unittest discover tests"""
import unittest

from test_mood import claude_pet, click, make_pet, run, throw
from clawd_toys import Toy

AREA = (0, 0, 1920, 1040)


def fling(pet, vx=900, vy=-600):
    """What dragging the ball and letting go of it at speed does."""
    ball = pet.ball
    ball.press(ball.x, ball.y)
    ball.vx, ball.vy = vx, vy
    ball.release(AREA)


def with_ball(**moods):
    pet = make_pet()
    pet.toss_in("ball")
    run(pet, 4)
    pet.set("idle", 60)
    for name, value in moods.items():
        setattr(pet, name, value)
    pet.judge()
    return pet


class Physics(unittest.TestCase):
    def test_comes_to_rest_on_the_floor(self):
        toy = Toy("ball", 500, 100, 1.0, AREA)
        toy.vx = 700
        for _ in range(400):
            toy.tick(0.05, (0, 0))
        self.assertTrue(toy.resting)
        self.assertEqual(toy.y, 1040)

    def test_never_leaves_the_sides_of_the_screen(self):
        toy = Toy("ball", 500, 100, 1.0, AREA)
        toy.vx = -5000
        for _ in range(400):
            toy.tick(0.05, (0, 0))
            self.assertTrue(0 <= toy.x <= 1920)

    def test_follows_the_hand_that_holds_it(self):
        toy = Toy("ball", 500, 1040, 1.0, AREA)
        toy.press(505, 1030)
        toy.tick(0.05, (705, 830))
        self.assertEqual((toy.x, toy.y), (700, 840))

    def test_putting_it_down_is_not_a_throw(self):
        toy = Toy("ball", 500, 1040, 1.0, AREA)
        toy.press(500, 1040)
        toy.release(AREA)
        self.assertFalse(toy.thrown)


class Ball(unittest.TestCase):
    def test_fetches_a_thrown_ball_and_brings_it_to_the_cursor(self):
        pet = with_ball()
        pet.desk.at = (300, 900)
        fling(pet)
        self.assertTrue(run(pet, 30, lambda: pet.ball.holder == "clawd"))
        self.assertTrue(run(pet, 60, lambda: pet.ball.holder is None))
        self.assertFalse(pet.ball.thrown)
        self.assertLess(abs(pet.x - 300), 120)
        self.assertGreater(pet.joy, 0.2)

    def test_fetches_from_against_both_walls(self):
        for vx in (-2400, 2400):
            pet = with_ball()
            fling(pet, vx, -100)
            self.assertTrue(run(pet, 40, lambda: pet.ball.holder == "clawd"), vx)

    def test_brings_it_back_even_if_the_cursor_never_stops(self):
        pet = with_ball()
        fling(pet)
        run(pet, 30, lambda: pet.ball.holder == "clawd")
        side = [0]

        def dodge():
            side[0] += 1
            pet.desk.at = (100 if side[0] // 40 % 2 else 1800, 900)
            return pet.ball.holder is None
        self.assertTrue(run(pet, 30, dodge))

    def test_jumps_down_through_windows_to_get_it(self):
        pet = with_ball()
        window = (7, (300, 500, 1700, 900))
        pet.desk.windows = lambda: [window]
        pet.desk.rect = lambda hwnd: window[1]
        pet.x, pet.y, pet.support = 960, 500, window
        pet.set("idle", 60)
        fling(pet, 300, -100)
        self.assertTrue(run(pet, 40, lambda: pet.ball.holder == "clawd"))

    def test_will_not_play_when_grumpy_or_tired(self):
        for mood in ({"sore": 1.0}, {"energy": 0.1}):
            pet = with_ball(**mood)
            fling(pet)
            self.assertFalse(run(pet, 15, lambda: pet.ball.holder == "clawd"), mood)

    def test_stays_put_when_told_to(self):
        pet = with_ball()
        pet.stay = True
        x = pet.x
        fling(pet)
        run(pet, 20)
        self.assertEqual(pet.x, x)

    def test_picking_him_up_makes_him_drop_it(self):
        pet = with_ball()
        fling(pet)
        run(pet, 30, lambda: pet.ball.holder == "clawd")
        throw(pet)
        self.assertNotEqual((pet.ball.holder, pet.mode), ("clawd", "air"))

    def test_taking_the_ball_away_at_any_moment_is_fine(self):
        for wait in range(0, 60, 3):
            pet = with_ball()
            fling(pet)
            run(pet, wait / 4)
            pet.ball = None
            run(pet, 5)
            self.assertNotIn(pet.errand, ("ball", "give", "kick"))

    def test_a_ball_on_another_screen_is_left_alone(self):
        pet = with_ball()
        fling(pet)
        pet.ball.area = (1920, 0, 3840, 1040)
        pet.ball.x = 2500
        run(pet, 1)
        self.assertFalse(pet.ball.thrown)

    def test_kicks_a_ball_that_is_lying_around(self):
        pet = with_ball(joy=1.0)
        pet.timer = 0
        x = pet.ball.x
        self.assertTrue(run(pet, 60, lambda: abs(pet.ball.x - x) > 60))


class Snack(unittest.TestCase):
    def test_eats_it_and_it_is_gone(self):
        pet = make_pet()
        pet.toss_in("snack")
        self.assertTrue(run(pet, 20, lambda: pet.mode == "eat"))
        self.assertTrue(run(pet, 20, lambda: pet.snack is None))
        self.assertGreater(pet.joy, 0)

    def test_helps_a_grumpy_or_tired_pet(self):
        pet = make_pet()
        pet.sore = 0.7
        pet.toss_in("snack")
        run(pet, 20, lambda: pet.snack is None)
        self.assertLess(pet.sore, 0.35)
        pet = make_pet()
        pet.energy = 0.3
        pet.toss_in("snack")
        run(pet, 20, lambda: pet.snack is None)
        self.assertGreater(pet.energy, 0.4)

    def test_gets_full_and_keeps_the_rest_for_later(self):
        pet = make_pet()
        for _ in range(3):
            pet.toss_in("snack")
            run(pet, 20, lambda: pet.snack is None)
        pet.toss_in("snack")
        self.assertFalse(run(pet, 30, lambda: pet.snack is None))
        self.assertTrue(run(pet, 5400, lambda: pet.snack is None))

    def test_eats_it_when_told_to_stay_put(self):
        pet = make_pet()
        pet.stay = True
        pet.set("idle", 2)               # as the menu does
        x = pet.x
        pet.toss_in("snack")
        self.assertTrue(run(pet, 20, lambda: pet.snack is None))
        self.assertEqual(pet.x, x)

    def test_an_interrupted_meal_is_finished_later(self):
        pet = make_pet()
        pet.toss_in("snack")
        run(pet, 20, lambda: pet.mode == "eat")
        throw(pet)
        self.assertIsNotNone(pet.snack)
        self.assertTrue(run(pet, 30, lambda: pet.snack is None))


class WorkFirst(unittest.TestCase):
    def hear(self, pet, event, **more):
        pet.hear(dict({"event": event, "session": "a"}, **more))

    def test_leaves_a_thrown_ball_until_claude_is_done(self):
        pet = with_ball()
        self.hear(pet, "UserPromptSubmit")
        self.hear(pet, "PreToolUse", tool="Edit")
        run(pet, 2)
        x = pet.x
        fling(pet)
        self.assertFalse(run(pet, 30, lambda: pet.errand or pet.ball.holder))
        self.assertEqual((pet.x, pet.mode in claude_pet.WORKING), (x, True))
        self.hear(pet, "Stop")
        self.assertTrue(run(pet, 30, lambda: pet.ball.holder == "clawd"))

    def test_leaves_a_snack_until_claude_is_done(self):
        pet = make_pet()
        self.hear(pet, "UserPromptSubmit")
        run(pet, 2)
        pet.toss_in("snack")
        self.assertFalse(run(pet, 30, lambda: pet.mode == "eat" or pet.errand))
        self.assertEqual(pet.snack.bites, 0)
        self.hear(pet, "Stop")
        self.assertTrue(run(pet, 30, lambda: pet.snack is None))

    def test_breaks_off_a_game_when_work_begins_and_picks_it_up_after(self):
        for happy in (0, 5):
            pet = with_ball()
            fling(pet)
            self.assertTrue(run(pet, 30, lambda: pet.ball.holder == "clawd"))
            pet.happy = happy
            self.hear(pet, "PreToolUse", tool="Edit")
            run(pet, 0.2)
            self.assertIsNone(pet.ball.holder)
            self.assertIsNone(pet.errand)
            self.hear(pet, "Stop")
            self.assertTrue(run(pet, 30, lambda: pet.ball.holder == "clawd"))

    def test_breaks_off_a_meal_when_work_begins(self):
        pet = make_pet()
        pet.toss_in("snack")
        self.assertTrue(run(pet, 20, lambda: pet.mode == "eat"))
        self.hear(pet, "PreToolUse", tool="Edit")
        run(pet, 5)
        self.assertIsNotNone(pet.snack)
        self.assertIn(pet.mode, claude_pet.WORKING)

    def test_taking_the_ball_away_as_work_begins_is_fine(self):
        pet = with_ball()
        fling(pet)
        run(pet, 0.5)
        pet.happy, pet.ball = 5, None
        self.hear(pet, "PreToolUse", tool="Edit")
        run(pet, 8)
        self.assertIn(pet.mode, claude_pet.WORKING)

    def test_enjoys_his_cup_before_he_plays(self):
        pet = with_ball()
        self.hear(pet, "UserPromptSubmit")
        for _ in range(40):
            self.hear(pet, "PreToolUse", tool="Edit")
        run(pet, 2)
        fling(pet)
        run(pet, 5)
        self.hear(pet, "Stop")
        run(pet, 5)
        self.assertEqual(pet.mode, "proud")
        self.assertTrue(run(pet, 30, lambda: pet.ball.holder == "clawd"))

    def test_can_still_be_picked_up_at_work(self):
        pet = with_ball()
        self.hear(pet, "PreToolUse", tool="Edit")
        run(pet, 2)
        pet.press(pet.x, pet.y - 20)
        pet.desk.at = (pet.x + 200, pet.y - 300)
        run(pet, 0.5)
        self.assertEqual(pet.mode, "drag")
        pet.release()
        self.assertTrue(run(pet, 10, lambda: pet.mode in claude_pet.WORKING))


class Bed(unittest.TestCase):
    def test_only_has_his_bed_at_his_own_spot(self):
        pet = make_pet()
        pet.go_to_bed()
        self.assertFalse(pet.in_bed)
        for _ in range(5):
            pet.memory.like_spot(0.5)
        pet.energy = 0.1
        pet.judge()
        pet.go_to_bed()
        self.assertTrue(run(pet, 60, lambda: pet.mode == "sleep"))
        self.assertTrue(pet.in_bed)
        click(pet)
        self.assertFalse(pet.in_bed)


class Drawing(unittest.TestCase):
    def test_everything_can_be_drawn(self):
        canvas = claude_pet.Canvas(60, 60)
        for kind in ("ball", "snack"):
            toy = Toy(kind, 0, 0, 1.0, AREA)
            for toy.bites in (0, 0.5, 1):
                toy.draw(canvas)
        pet = make_pet()
        canvas = claude_pet.Canvas(340, 290)
        pet.set("eat", 2)
        pet.animate(0.05, (0, 0))
        pet.draw(canvas)
        pet.set("sleep", doze="bed")
        pet.draw(canvas)


if __name__ == "__main__":
    unittest.main()
