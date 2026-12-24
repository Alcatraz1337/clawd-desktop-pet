"""What Clawd remembers between runs: only dates, counts, feelings, favourite spots,
what he is building, how long Claude's longest turn took, and whether he may build and
dress up.

No folder names, session names or anything else about your work ever goes in here.
"""
import json
import math
import os
from datetime import date, datetime

PATH = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Clawd", "memory.json")
SPOTS = 20                       # the floor is divided into this many places to like


def number(value, default, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return default
    return min(max(value, low), high)


def day(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def point(value):
    if not isinstance(value, list) or len(value) != 2:
        return None
    value = [number(v, None, -10**5, 10**5) for v in value]
    return None if None in value else value


class Memory:
    def __init__(self, path=PATH, clock=datetime.now):
        """With no path he lives in the moment: nothing is read or saved."""
        self.path, self.clock = path, clock
        raw = self._read()

        def get(name, default, high=1.0):
            return type(default)(number(raw.get(name), default, 0, high))

        self.met = day(raw.get("met"))
        self.last_day = day(raw.get("last_day"))
        self.days = get("days", 0, 10**6)
        self.pats = get("pats", 0, 10**9)
        self.throws = get("throws", 0, 10**9)
        self.finished = get("finished", 0, 10**9)          # on last_day
        self.finished_before = get("finished_before", 0, 10**9)   # the day before that
        self.bond = get("bond", 0.3)
        self.dress = raw.get("dress") is not False         # may he wear things?
        self.celebrated = day(raw.get("celebrated"))       # the last special day he marked
        self.build = raw.get("build") is not False         # may he build things?
        self.project = raw["project"] if isinstance(raw.get("project"), str) else None
        self.pieces = get("pieces", 0, 100)                # of the project, so far
        self.where = get("where", 0.5)                     # along the floor...
        self.screen = point(raw.get("screen"))             # ...of the screen this point is on
        self.home = point(raw.get("home"))                 # where he last was
        self.built_on = day(raw.get("built_on"))           # the day it was finished
        self.caught = get("caught", 0, 10**9)              # fish
        self.longest = get("longest", 0.0, 10**6)          # minutes Claude took, at most
        self.energy, self.sore = get("energy", 1.0), get("sore", 0.0)
        spots = raw.get("spots")
        if not isinstance(spots, list) or len(spots) != SPOTS:
            spots = [0.0] * SPOTS
        self.spots = [number(s, 0.0, 0, 1000) for s in spots]
        self.away = 0                                      # days missed before today
        seen = number(raw.get("seen"), None, 0, 1e11)
        gone = max(0.0, clock().timestamp() - seen) if seen is not None else 0.0
        self.energy = min(1.0, self.energy + gone / 14400)     # four hours is a full night
        self.sore *= math.exp(-gone / 600)

    def _read(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                raw = json.load(f)
        except (OSError, TypeError, ValueError):
            return {}
        return raw if isinstance(raw, dict) else {}

    def save(self):
        if not self.path:
            return
        raw = {name: getattr(self, name) for name in (
            "days", "pats", "throws", "finished", "finished_before", "bond", "energy",
            "sore", "spots", "dress", "build", "project",
            "pieces", "where", "screen", "home", "caught", "longest")}
        raw["met"] = self.met and self.met.isoformat()
        raw["last_day"] = self.last_day and self.last_day.isoformat()
        raw["celebrated"] = self.celebrated and self.celebrated.isoformat()
        raw["built_on"] = self.built_on and self.built_on.isoformat()
        raw["seen"] = self.clock().timestamp()
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(raw, f)
            os.replace(self.path + ".tmp", self.path)
        except OSError:
            pass                 # forgetting is better than crashing

    def new_day(self):
        return self.last_day != self.clock().date()

    def arrive(self):
        """Note that you are here: "first", "again" today, "new day", or "missed" you."""
        today, last = self.clock().date(), self.last_day
        if last == today:
            return "again"
        gap = (today - last).days if last else 0
        self.finished_before = self.finished if gap == 1 else 0
        self.finished, self.last_day, self.away = 0, today, max(gap, 0)
        self.days += 1
        self.warm(0.03)
        if not self.met:
            self.met = today
            return "first"
        return "missed" if gap >= 3 else "new day"

    def celebrate(self):
        """True the first time it is asked on any day."""
        today = self.clock().date()
        fresh, self.celebrated = self.celebrated != today, today
        return fresh

    def yesterday(self):
        return self.finished_before

    def finish(self):
        self.finished += 1

    def warm(self, amount):
        self.bond = min(max(self.bond + amount, 0.0), 1.0)

    def like_spot(self, where):
        """where: 0 is the left end of the floor, 1 the right end."""
        i = min(max(int(where * SPOTS), 0), SPOTS - 1)
        self.spots = [s * 0.98 for s in self.spots]    # tastes change slowly
        self.spots[i] += 1

    def favourite(self):
        """His favourite place on the floor, from 0 to 1, once he has one."""
        best = max(self.spots)
        return (self.spots.index(best) + 0.5) / SPOTS if best >= 2 else None
