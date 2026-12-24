"""Draws the pictures in the README, with Clawd's own code. Windows only.

    python docs/make_pictures.py

Nothing here looks at your real desktop: he is put in a pretend one. The moving pictures
are animated PNGs.
"""
import ctypes as C
import math
import os
import random
import struct
import sys
import zlib
from datetime import datetime

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import claude_pet as cp
from clawd_memory import Memory
from clawd_projects import PLANS, Site

cp.sig(cp.gdip, "GdipDrawImageI", C.c_int, cp.P, cp.P, C.c_int, C.c_int)
S = 2                                          # everything is drawn at twice the size
FPS = 15
WALL, BAR, FRAME, TITLE, PAGE = 0xFFDCE6EA, 0xFFC3D0D6, 0xFFB4C2C9, 0xFFEEF2F4, 0xFFFFFFFF
FAINT = 0xFFE3E8EA
SPRING, WINTER = datetime(2026, 5, 6, 15), datetime(2026, 1, 20, 15)


class Desk:
    """A pretend desktop."""

    def __init__(self, w, floor, windows=()):
        self.area, self.wins, self.at = (0, 0, w * S, floor * S), list(windows), (0, 0)

    def play(self, name): pass
    def cursor(self): return self.at
    def work_area(self, x, y): return self.area
    def idle_seconds(self): return 0
    def rect(self, hwnd): return dict(self.wins)[hwnd]
    def windows(self): return self.wins
    def fullscreen_app(self, x, y): return False


class Scene:
    def __init__(self, w, h, floor=None, windows=(), now=SPRING, seed=1, pointer=False):
        self.w, self.h, self.floor, self.pointer = w * S, h * S, (floor or h - 26), pointer
        rects = [(i + 1, tuple(v * S for v in r)) for i, r in enumerate(windows)]
        self.desk = Desk(w, self.floor, rects)
        self.pet = p = cp.Pet(self.desk, S, random.Random(seed), Memory(None, lambda: now))
        p.greeted, p.words_left = True, 0
        p.x, p.y = self.w / 2, self.floor * S
        p.next_piece = p.chat = p.zoomies = p.flurry = 1e9
        p.memory.arrive()
        p.set("idle", 1e9)
        self.canvas = cp.Canvas(self.w, self.h)
        self.body = cp.Canvas(cp.VIEW_W * S, cp.VIEW_H * S)
        self.small = cp.Canvas(cp.SIZE * S, cp.SIZE * S)
        self.plot = cp.Canvas(Site(S).size, Site(S).size)

    def run(self, seconds):
        for _ in range(round(seconds * 30)):
            self.pet.tick(1 / 30)

    def stamp(self, c, x, y):
        cp.gdip.GdipFlush(c.g, 1)
        self.canvas.place(0, 0, 1)
        cp.gdip.GdipDrawImageI(self.canvas.g, c.bmp, round(x), round(y))

    def draw(self):
        c, p = self.canvas, self.pet
        c.clear()
        c.place(0, 0, S)
        w, h = self.w / S, self.h / S
        c.round_rect(0, 0, w, h, 10, WALL)
        for _, r in reversed(self.desk.wins):
            x0, y0, x1, y1 = (v / S for v in r)
            c.round_rect(x0, y0, x1 - x0, y1 - y0, 6, PAGE, FRAME, 1)
            c.round_rect(x0, y0, x1 - x0, 20, 6, TITLE, FRAME, 1)
            for i, color in enumerate((0xFFE08A7A, 0xFFE8C26A, 0xFF9DBB7E)):
                c.round_rect(x1 - 16 - i * 13, y0 + 6, 8, 8, 4, color)
            for i in range(int((min(y1, self.floor) - y0 - 34) // 14)):
                c.round_rect(x0 + 14, y0 + 32 + i * 14, (x1 - x0 - 28) * (.9, .6, .75, .4)[i % 4], 5, 2.5, FAINT)
        if self.floor < h:
            c.rect(0, self.floor, w, h - self.floor - 10, BAR)
            c.round_rect(0, h - 20, w, 20, 10, BAR)
        if p.site:
            p.site.draw(self.plot)
            self.stamp(self.plot, p.site.x - self.plot.w / 2, p.site.y - self.plot.h)
        p.draw(self.body)
        self.stamp(self.body, p.x - self.body.w / 2, p.y + cp.FOOT * S - self.body.h)
        for toy in (p.ball, p.snack):
            if toy:
                toy.draw(self.small)
                self.stamp(self.small, toy.x - self.small.w / 2, toy.y - toy.r - self.small.h / 2)
        if self.pointer:
            x, y = self.desk.at
            c.place(x, y, S)
            c.poly([(0, 0), (0, 16), (4, 12.5), (6.5, 18), (9, 17), (6.5, 11.5), (11.5, 11)],
                   0xFFFFFFFF, 0xFF33251F, 1.2)
        cp.gdip.GdipFlush(c.g, 1)
        return C.string_at(c.bits, self.w * self.h * 4)


def rows_of(bits, w, h):
    """Straight RGBA rows from premultiplied BGRA. Only the rounded corners are see-through."""
    out = bytearray(len(bits))
    out[0::4], out[1::4], out[2::4], out[3::4] = bits[2::4], bits[1::4], bits[0::4], bits[3::4]
    for y in list(range(24)) + list(range(h - 44, h)):
        for x in list(range(24)) + list(range(w - 24, w)):
            i = (y * w + x) * 4
            a = out[i + 3]
            if 0 < a < 255:
                out[i:i + 3] = bytes(min(255, v * 255 // a) for v in out[i:i + 3])
    return [bytes(out[y * w * 4:(y + 1) * w * 4]) for y in range(h)]


def save(name, w, h, frames):
    """Write a PNG, animated if there is more than one frame."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    def pack(rows):
        return zlib.compress(b"".join(b"\0" + r for r in rows), 9)

    kept = []                                  # [rows, left, top, width, frames it lasts]
    last = None
    for bits in frames:
        rows = rows_of(bits, w, h)
        if last is None:
            kept.append([rows, 0, 0, w, 1])
        else:
            changed = [y for y in range(h) if rows[y] != last[y]]
            if not changed:
                kept[-1][4] += 1
                continue
            step, lo, hi = 32, w * 4, 0
            for y in changed:
                a, b = rows[y], last[y]
                diff = [i for i in range(0, w * 4, step) if a[i:i + step] != b[i:i + step]]
                lo, hi = min(lo, diff[0]), max(hi, min(w * 4, diff[-1] + step))
            kept.append([[r[lo:hi] for r in rows[changed[0]:changed[-1] + 1]], lo // 4, changed[0],
                         (hi - lo) // 4, 1])
        last = rows
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    if len(kept) == 1:
        out += chunk(b"IDAT", pack(kept[0][0]))
    else:
        out += chunk(b"acTL", struct.pack(">II", len(kept), 0))
        n = 0
        for i, (rows, x, y, wide, lasts) in enumerate(kept):
            out += chunk(b"fcTL", struct.pack(">IIIIIHHBB", n, wide, len(rows), x, y, lasts, FPS, 0, 0))
            n += 1
            if i == 0:
                out += chunk(b"IDAT", pack(rows))
            else:
                out += chunk(b"fdAT", struct.pack(">I", n) + pack(rows))
                n += 1
    path = os.path.join(HERE, "images", name + ".png")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(out + chunk(b"IEND", b""))
    print(f"{name:12} {w}x{h} {len(kept):4} frames {len(out) // 1024:5} KB")


def film(name, scene, seconds, script):
    """script(time) is called before every frame, to direct."""
    frames = []
    for i in range(round(seconds * FPS)):
        script(i / FPS)
        scene.run(1 / FPS)
        frames.append(scene.draw())
    save(name, scene.w, scene.h, frames)


def once(*cues):
    """A script from (time, action) pairs."""
    left = sorted(cues, key=lambda cue: cue[0])

    def script(t):
        while left and t >= left[0][0]:
            left.pop(0)[1]()
    return script


def glide(points, t):
    """Where the cursor is at time t, along (time, x, y) points."""
    before = [p for p in points if p[0] <= t] or points[:1]
    after = [p for p in points if p[0] > t] or points[-1:]
    a, b = before[-1], after[0]
    part = (t - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0
    part = part * part * (3 - 2 * part)
    return (a[1] + (b[1] - a[1]) * part) * S, (a[2] + (b[2] - a[2]) * part) * S


# ------------------------------------------------------------------ The pictures

def fetch():
    s = Scene(760, 270, windows=[(430, 118, 720, 300)], pointer=True, seed=3)
    p = s.pet
    p.x = 170 * S
    path = [(0, 330, 150), (2.4, 330, 150), (3.2, 262, 236), (3.5, 262, 236), (3.9, 230, 190),
            (4.15, 330, 130), (5, 330, 175), (30, 330, 175)]

    def grab():
        p.ball.press(*s.desk.at)

    def let_go():
        p.ball.vx, p.ball.vy = 620 * S, -330 * S
        p.ball.release(s.desk.area)
    s.pet.toss_in("ball")
    p.ball.x, p.ball.y = 262 * S, s.floor * S
    cues = once((0.3, lambda: p.say(["Oh, hello. I have legs now."])), (3.4, grab), (4.15, let_go))

    def script(t):
        s.desk.at = glide(path, t)
        cues(t)
        p.boredom = 0
        if p.mode == "idle" or p.mode == "hop" and p.timer < 0.1:
            p.set("idle", 99)
    film("fetch", s, 9.5, script)


def window_life():
    s = Scene(760, 330, windows=[(150, 150, 560, 340)], pointer=True, seed=2)
    p = s.pet
    p.x, p.y, p.support, p.wins = 330 * S, 150 * S, s.desk.wins[0], s.desk.wins
    path = [(0, 700, 60), (2.2, 700, 60), (3, 400, 120), (4, 400, 120), (5, 690, 70), (30, 690, 70)]
    cues = once((0.2, lambda: p.set("peek", 6.2)), (6.8, lambda: p.set("walk", 60, errand="fish")),
                (13.5, lambda: p.reel_in("fish")), (16, lambda: p.set("idle", 99)))

    def script(t):
        s.desk.at = glide(path, t)
        cues(t)
        if p.mode == "fish":
            p.timer = max(p.timer, 0.7 if t > 12.8 else 2)
    film("window", s, 17.5, script)


def rocket():
    s = Scene(420, 200)
    p, m = s.pet, s.pet.memory
    m.project, m.where = "rocket", 0.6
    p.x, p.facing = (0.6 * 420 - 78) * S, 1
    size = len(PLANS["rocket"])

    def script(t):
        m.pieces = min(size, int(t / 0.75))
        if m.pieces < size:
            p.mode, p.timer = "build", 9
        elif p.mode == "build":
            p.joy = 1
            p.cheer(["Finished! It's a rocket."], 1)
            p.timer = 99
    film("rocket", s, 12, script)


def helpers():
    s = Scene(420, 190, seed=5)
    p = s.pet
    p.x = 150 * S
    p.hear({"event": "UserPromptSubmit", "session": "a"})

    def join(i, color):
        def act():
            p.hear({"event": "SubagentStart", "session": "a", "agent": i})
            p.crew(0)
            p.minis[-1]["color"] = cp.MINI_COLORS[color]
        return act
    film("helpers", s, 9, once((0.5, join(1, 1)), (2.5, join(2, 3)), (4, join(3, 5))))


def card(name, now=SPRING, w=170, h=150, **kw):
    """One still: how he looks in a mood, a pose or an outfit."""
    s = Scene(w, h, floor=h - 20, now=now)
    p = s.pet
    s.desk.at = (p.x + 300 * S, p.y - 60 * S)
    p.outfit = []
    p.scan = 1e9                               # wear exactly what is asked
    for key in ("facing", "mood", "outfit"):
        if key in kw:
            setattr(p, key, kw[key])
    if "mode" in kw:
        p.set(kw["mode"], kw.get("total", 9), doze=kw.get("doze", False))
    for _ in range(round(kw.get("after", 1) * 30)):
        p.timer -= 1 / 30
        p.t += 1 / 30
        p.happy = kw.get("happy", 0)
        p.festive = 1 if kw.get("festive") else 0
        p.blink = 9
        p.bits = [b for b in p.bits if b[3] != "heart"]      # they would hide the cup
        p.animate(1 / 30, s.desk.at)
    save(name, s.w, s.h, [s.draw()])


def cards():
    card("read", mode="read", after=1.6)
    card("search", mode="spy")
    card("type", mode="type")
    card("waiting", mode="alert", after=1.3)
    card("headband", mode="type", outfit=["headband"])
    card("tea", mode="sip", total=5, after=2.4)
    card("proud", mode="proud", happy=1, after=1.2)
    card("playful", mode="hop", mood="playful", after=2.3)
    card("grumpy", mode="sulk", mood="grumpy", after=1.4)
    card("sleepy", mode="stretch", mood="sleepy")
    card("asleep", mode="sleep", doze="bed", outfit=["nightcap"], after=2.6)
    card("scarf", WINTER, outfit=["scarf"], festive=True, after=4)
    card("santa", datetime(2026, 12, 25, 15), outfit=["scarf", "santa"], festive=True, after=4)
    card("witch", datetime(2026, 10, 31, 20), outfit=["witch"], festive=True, after=2)
    card("party", datetime(2026, 1, 1, 1), outfit=["scarf", "party"], festive=True, after=1.6)
    for i, name in enumerate(cp.TRAITS):
        mini(name, i)


def mini(name, color):
    """One of the helpers, larger than life."""
    s = Scene(110, 100, floor=84)
    p, c = s.pet, s.canvas
    p.level, p.desk.at = 3, (p.x + (0 if name == "shy" else 900), p.y)
    p.t = {"clumsy": 21, "show-off": 20.2, "sleepy": 20}.get(name, 20.1)
    p.x = -9999                                # he is not in this one
    s.draw()
    p.s = 1.6 * S
    p.x = p.desk.at[0]
    p.draw_mini(c, s.w // 2, 84 * S, {"id": 1, "color": cp.MINI_COLORS[color], "x": 0.0, "y": 0.0,
                                      "rot": 0.0, "size": 1.0, "back": False, "left": False, "bye": 1})
    cp.gdip.GdipFlush(c.g, 1)
    save("mini-" + name, s.w, s.h, [C.string_at(c.bits, s.w * s.h * 4)])


if __name__ == "__main__":
    jobs = {f.__name__: f for f in (fetch, window_life, rocket, helpers, cards)}
    for job in sys.argv[1:] or jobs:
        jobs[job]()
