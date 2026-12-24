"""Run with: python -m unittest discover tests"""
import os
import tempfile
import unittest

from test_mood import Clock, Memory, claude_pet, make_pet, run, throw


def note(pet, event, tool=None, session="a", **more):
    pet.hear(dict({"event": event, "session": session, "tool": tool, "folder": "proj"}, **more))


def job(pet, minutes=0.0, tools=0, fails=0, session="a"):
    """A turn of Claude's that took this long and this many steps."""
    note(pet, "UserPromptSubmit", session=session)
    for i in range(max(tools, 1)):
        note(pet, "PreToolUse", "Bash", session)
        run(pet, minutes * 60 / max(tools, 1))
        note(pet, "PostToolUseFailure" if i < fails else "PostToolUse", "Bash", session)


class Poses(unittest.TestCase):
    def pose(self, tool):
        pet = make_pet()
        pet.set("idle", 0)
        note(pet, "PreToolUse", tool)
        run(pet, 0.2)
        return pet.mode

    def test_what_he_does_matches_what_claude_does(self):
        for tool, mode in (("Read", "read"), ("Grep", "read"), ("Glob", "read"),
                           ("WebSearch", "spy"), ("WebFetch", "spy"),
                           ("mcp__tavily__tavily_search", "spy"),
                           ("mcp__claude-in-chrome__navigate", "spy"),
                           ("Edit", "type"), ("Bash", "type"), ("Whatever", "type"), (None, "type")):
            self.assertEqual(self.pose(tool), mode, tool)

    def test_a_step_that_is_over_in_a_blink_still_shows(self):
        pet = make_pet()
        note(pet, "UserPromptSubmit")
        run(pet, 3)
        self.assertEqual(pet.mode, "think")
        note(pet, "PreToolUse", "Read")
        note(pet, "PostToolUse", "Read")
        self.assertTrue(run(pet, 2, lambda: pet.mode == "read"))
        run(pet, 2)
        self.assertEqual(pet.mode, "read")
        run(pet, 5)
        self.assertEqual(pet.mode, "think")

    def test_drops_his_own_pastimes_when_work_begins(self):
        for pastime in ("think", "type"):
            pet = make_pet()
            pet.set(pastime, 20)
            note(pet, "PreToolUse", "Read")
            self.assertTrue(run(pet, 2, lambda: pet.mode == "read"), pastime)

    def test_changes_over_when_claude_does(self):
        pet = make_pet()
        note(pet, "PreToolUse", "Read")
        run(pet, 3)
        note(pet, "PreToolUse", "Edit")
        run(pet, 3)
        self.assertEqual(pet.mode, "type")


class Trouble(unittest.TestCase):
    def fail(self, pet, times):
        for _ in range(times):
            note(pet, "PreToolUse", "Bash")
            run(pet, 0.5)
            note(pet, "PostToolUseFailure", "Bash")
            run(pet, 0.5)

    def test_puts_on_a_headband_after_three_failures_in_a_row(self):
        pet = make_pet()
        self.fail(pet, 2)
        self.assertNotIn("headband", pet.outfit)
        self.fail(pet, 1)
        self.assertIn("headband", pet.outfit)
        joy = pet.joy
        note(pet, "PostToolUse", "Bash")
        run(pet, 0.5)
        self.assertNotIn("headband", pet.outfit)
        self.assertGreater(pet.joy, joy)

    def test_no_headband_if_he_may_not_dress_up(self):
        pet = make_pet()
        pet.memory.dress = False
        self.fail(pet, 4)
        self.assertEqual(pet.outfit, [])

    def test_a_success_in_between_starts_the_count_again(self):
        pet = make_pet()
        self.fail(pet, 2)
        note(pet, "PostToolUse", "Bash")
        self.fail(pet, 2)
        self.assertNotIn("headband", pet.outfit)

    def test_is_glum_when_a_turn_breaks(self):
        pet = make_pet()
        note(pet, "StopFailure")
        self.assertEqual(pet.mode, "sulk")
        self.assertNotEqual(pet.mood, "grumpy")


class Finishing(unittest.TestCase):
    def test_an_ordinary_turn_is_an_ordinary_cheer(self):
        pet = make_pet()
        job(pet, minutes=1, tools=5)
        note(pet, "Stop")
        self.assertIn("All done in proj", pet.words)
        self.assertNotEqual(pet.mode, "proud")

    def test_is_proud_after_a_long_or_a_hard_one(self):
        for what in ({"minutes": 12, "tools": 4}, {"minutes": 1, "tools": 45},
                     {"minutes": 1, "tools": 8, "fails": 6}):
            pet = make_pet()
            job(pet, **what)
            note(pet, "Stop")
            self.assertEqual(pet.mode, "proud", what)
            self.assertIn("proj", pet.words)
            self.assertGreater(pet.festive, 0)
            self.assertEqual(pet.desk.played, ["done"])
            self.assertTrue(run(pet, 20, lambda: pet.mode != "proud"))

    def test_words_do_not_cover_the_cup(self):
        pet = make_pet()
        usual = pet.headroom
        pet.set("proud", 7)
        self.assertGreater(pet.headroom, usual + 25)

    def test_each_turn_is_measured_on_its_own(self):
        pet = make_pet()
        job(pet, minutes=1, tools=45)
        note(pet, "Stop")
        run(pet, 10)
        job(pet, minutes=0.2, tools=2)
        note(pet, "Stop")
        self.assertIn("All done", pet.words)

    def test_two_sessions_do_not_add_up(self):
        pet = make_pet()
        job(pet, tools=25, session="a")
        job(pet, tools=25, session="b")
        note(pet, "Stop", session="a")
        self.assertIn("All done", pet.words)

    def test_waits_for_background_work(self):
        pet = make_pet()
        job(pet, tools=45)
        note(pet, "Stop", more=True)
        self.assertNotEqual(pet.mode, "proud")
        note(pet, "Stop")
        self.assertEqual(pet.mode, "proud")

    def test_remembers_the_longest_one(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "m.json")
            pet = make_pet(Memory(path, Clock()))
            job(pet, minutes=11, tools=3)
            note(pet, "Stop")
            self.assertNotIn("longest", pet.words)      # there was nothing to beat
            pet.remember()
            pet = make_pet(Memory(path, Clock()))
            job(pet, minutes=14, tools=3)
            note(pet, "Stop")
            self.assertIn("longest", pet.words)
            self.assertAlmostEqual(pet.memory.longest, 14, delta=0.5)


class Marathon(unittest.TestCase):
    def test_has_a_cup_of_tea_now_and_then_on_a_long_one(self):
        pet = make_pet()
        note(pet, "UserPromptSubmit")
        sips, last = 0, None

        def working():
            nonlocal sips, last
            if int(pet.t * 20) % 40 == 0:
                note(pet, "PreToolUse", "Bash")
            sips += pet.mode == "sip" and last != "sip"
            last = pet.mode
        run(pet, 9 * 60, working)
        self.assertEqual(sips, 0)
        run(pet, 30 * 60, working)
        self.assertTrue(3 <= sips <= 12, sips)

    def test_says_so_at_half_an_hour_once(self):
        pet = make_pet()
        note(pet, "UserPromptSubmit")
        said, last = [], None

        def working():
            nonlocal last
            if int(pet.t * 20) % 40 == 0:
                note(pet, "PreToolUse", "Bash")
            if pet.words != last:
                said.append(pet.words)
                last = pet.words
        run(pet, 45 * 60, working)
        self.assertEqual(len([s for s in said if s in claude_pet.MARATHON[30]]), 1)

    def test_puts_the_cup_down_when_claude_needs_you(self):
        pet = make_pet()
        note(pet, "PreToolUse", "Bash")
        pet.set("sip", 5)
        note(pet, "Notification")
        run(pet, 0.2)
        self.assertEqual(pet.mode, "alert")


class Helpers(unittest.TestCase):
    def helpers(self, n):
        pet = make_pet()
        note(pet, "UserPromptSubmit")
        for i in range(n):
            note(pet, "SubagentStart", agent=f"h{i}")
        run(pet, 2)
        return pet

    def test_each_color_has_its_own_character(self):
        self.assertEqual(len(claude_pet.TRAITS), len(claude_pet.MINI_COLORS))
        pet = self.helpers(6)
        self.assertEqual({claude_pet.trait(m) for m in pet.minis}, set(claude_pet.TRAITS))

    def test_a_different_one_comes_first_each_time(self):
        first = set()
        for seed in range(12):
            pet = make_pet(seed=seed)
            note(pet, "SubagentStart", agent="x")
            run(pet, 1)
            first.add(pet.minis[0]["color"])
        self.assertGreater(len(first), 2)

    def test_says_goodbye_before_it_goes(self):
        pet = self.helpers(2)
        note(pet, "SubagentStop", agent="h0")
        run(pet, 0.5)
        self.assertEqual(len(pet.minis), 2)
        self.assertGreater(pet.minis[0]["size"], 0.8)
        run(pet, 2)
        self.assertEqual(len(pet.minis), 1)

    def test_all_leave_even_if_he_is_carried_off(self):
        pet = self.helpers(3)
        note(pet, "Stop")
        throw(pet)
        run(pet, 3)
        self.assertEqual(pet.minis, [])


class Drawing(unittest.TestCase):
    def test_everything_can_be_drawn(self):
        canvas = claude_pet.Canvas(340, 380)
        pet = make_pet()
        pet.outfit = ["headband", "santa"]
        for pet.facing in (-1, 1):
            for mode in ("read", "spy", "sip", "proud"):
                pet.set(mode, 4)
                for _ in range(80):
                    pet.timer -= 0.05
                    pet.animate(0.05, (0, 0))
                    pet.draw(canvas)
        for n in range(1, 8):
            pet = make_pet()
            for i in range(n):
                note(pet, "SubagentStart", agent=f"h{i}")
            for i in range(160):
                pet.tick(0.05)
                pet.draw(canvas)
            note(pet, "SubagentStop", agent="h0")
            for i in range(30):
                pet.tick(0.05)
                pet.draw(canvas)


if __name__ == "__main__":
    unittest.main()
