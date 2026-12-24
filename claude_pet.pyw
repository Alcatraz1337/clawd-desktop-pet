"""Claude Code's little mascot, as a desktop pet. Windows only, Python standard library only.

Double-click to start. Right-click the pet for its menu (including quit).

It uses no network and never looks at what is on the screen. The only things it
reads are the cursor position, the outlines of open windows (to stand on them),
and how long ago you last touched the mouse or keyboard (to know when to nap).

With the hooks from clawd_notify.py in place he also follows Claude Code: he works
while a session works, waves when one needs you, and cheers when one finishes.
Every subagent shows up as a mini Clawd, and the more there are, the busier he gets.

He has moods, which come from how he is treated and how his day is going, and he
remembers you between runs (see clawd_memory.py). He also has toys (clawd_toys.py),
and knows what time of day and year it is (clawd_calendar.py).
"""
import array
import ctypes as C
import json
import math
import os
import random
import struct
import sys
import time
import traceback
from ctypes import wintypes as W

import clawd_calendar as calendar
from clawd_memory import Memory
from clawd_projects import PLANS, Site
from clawd_toys import SIZE, Toy

# ---------------------------------------------------------------- Win32 setup

user32 = C.WinDLL("user32", use_last_error=True)
gdi32 = C.WinDLL("gdi32")
kernel32 = C.WinDLL("kernel32", use_last_error=True)
dwmapi = C.WinDLL("dwmapi")
gdip = C.WinDLL("gdiplus")
winmm = C.WinDLL("winmm")

LRESULT = C.c_ssize_t
WNDPROC = C.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
ENUMPROC = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)


class WNDCLASS(C.Structure):
    _fields_ = [("style", W.UINT), ("proc", WNDPROC), ("clsExtra", C.c_int),
                ("wndExtra", C.c_int), ("instance", W.HINSTANCE), ("icon", W.HICON),
                ("cursor", W.HANDLE), ("brush", W.HBRUSH), ("menu", W.LPCWSTR),
                ("name", W.LPCWSTR)]


class BLEND(C.Structure):
    _fields_ = [("op", C.c_byte), ("flags", C.c_byte), ("alpha", C.c_ubyte),
                ("format", C.c_byte)]


class BMIH(C.Structure):
    _fields_ = [("size", W.DWORD), ("w", W.LONG), ("h", W.LONG), ("planes", W.WORD),
                ("bits", W.WORD), ("comp", W.DWORD), ("imgSize", W.DWORD),
                ("xppm", W.LONG), ("yppm", W.LONG), ("used", W.DWORD),
                ("important", W.DWORD), ("pad", W.DWORD)]


class MONITORINFO(C.Structure):
    _fields_ = [("size", W.DWORD), ("monitor", W.RECT), ("work", W.RECT),
                ("flags", W.DWORD)]


class LASTINPUT(C.Structure):
    _fields_ = [("size", W.UINT), ("time", W.DWORD)]


class RECTF(C.Structure):
    _fields_ = [("x", C.c_float), ("y", C.c_float), ("w", C.c_float), ("h", C.c_float)]


class POINTF(C.Structure):
    _fields_ = [("x", C.c_float), ("y", C.c_float)]


class COPYDATA(C.Structure):
    _fields_ = [("kind", C.c_size_t), ("size", W.DWORD), ("data", C.c_void_p)]


class GDIPSTART(C.Structure):
    _fields_ = [("version", C.c_uint32), ("cb", C.c_void_p), ("noThread", W.BOOL),
                ("noCodecs", W.BOOL)]


def sig(dll, name, res, *args):
    fn = getattr(dll, name)
    fn.restype, fn.argtypes = res, args
    return fn


P, I, U, F, B = C.c_void_p, C.c_int, C.c_uint, C.c_float, W.BOOL
sig(user32, "DefWindowProcW", LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
sig(user32, "RegisterClassW", W.ATOM, P)
sig(user32, "CreateWindowExW", W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD,
    I, I, I, I, W.HWND, W.HMENU, W.HINSTANCE, P)
sig(user32, "DestroyWindow", B, W.HWND)
sig(user32, "ShowWindow", B, W.HWND, I)
sig(user32, "SetWindowPos", B, W.HWND, W.HWND, I, I, I, I, U)
sig(user32, "SetTimer", P, W.HWND, P, U, P)
sig(user32, "GetMessageW", I, P, W.HWND, U, U)
sig(user32, "DispatchMessageW", LRESULT, P)
sig(user32, "LoadCursorW", W.HANDLE, W.HINSTANCE, P)
sig(user32, "GetCursorPos", B, P)
sig(user32, "SetCapture", W.HWND, W.HWND)
sig(user32, "EnumWindows", B, ENUMPROC, W.LPARAM)
sig(user32, "IsWindowVisible", B, W.HWND)
sig(user32, "IsIconic", B, W.HWND)
sig(user32, "GetWindowTextLengthW", I, W.HWND)
sig(user32, "GetClassNameW", I, W.HWND, W.LPWSTR, I)
sig(user32, "GetWindowLongW", W.LONG, W.HWND, I)
sig(user32, "GetForegroundWindow", W.HWND)
sig(user32, "SetForegroundWindow", B, W.HWND)
sig(user32, "MonitorFromPoint", P, W.POINT, W.DWORD)
sig(user32, "GetMonitorInfoW", B, P, P)
sig(user32, "GetLastInputInfo", B, P)
sig(user32, "CreatePopupMenu", W.HMENU)
sig(user32, "AppendMenuW", B, W.HMENU, U, P, W.LPCWSTR)
sig(user32, "TrackPopupMenu", I, W.HMENU, U, I, I, I, W.HWND, P)
sig(user32, "DestroyMenu", B, W.HMENU)
sig(user32, "GetDC", W.HDC, W.HWND)
sig(user32, "UpdateLayeredWindow", B, W.HWND, W.HDC, P, P, W.HDC, P, W.DWORD, P, W.DWORD)
sig(gdi32, "CreateCompatibleDC", W.HDC, W.HDC)
sig(gdi32, "CreateDIBSection", P, W.HDC, P, U, P, P, W.DWORD)
sig(gdi32, "SelectObject", P, W.HDC, P)
sig(kernel32, "GetModuleHandleW", W.HMODULE, W.LPCWSTR)
sig(kernel32, "CreateMutexW", W.HANDLE, P, B, W.LPCWSTR)
sig(kernel32, "GetTickCount", W.DWORD)
sig(winmm, "PlaySoundW", B, P, W.HMODULE, W.DWORD)
sig(dwmapi, "DwmGetWindowAttribute", C.c_long, W.HWND, W.DWORD, P, W.DWORD)

for _name, *_args in [
    ("GdiplusStartup", P, P, P), ("GdipCreateBitmapFromScan0", I, I, I, I, P, P),
    ("GdipGetImageGraphicsContext", P, P), ("GdipSetSmoothingMode", P, I),
    ("GdipSetPixelOffsetMode", P, I), ("GdipSetCompositingMode", P, I), ("GdipSetTextRenderingHint", P, I),
    ("GdipGraphicsClear", P, U), ("GdipFlush", P, I), ("GdipResetWorldTransform", P),
    ("GdipTranslateWorldTransform", P, F, F, I), ("GdipScaleWorldTransform", P, F, F, I),
    ("GdipRotateWorldTransform", P, F, I), ("GdipCreateSolidFill", U, P),
    ("GdipDeleteBrush", P), ("GdipCreatePen1", U, F, I, P), ("GdipDeletePen", P),
    ("GdipSetPenLineCap197819", P, I, I, I), ("GdipFillRectangle", P, P, F, F, F, F),
    ("GdipDrawBezier", P, P, F, F, F, F, F, F, F, F), ("GdipCreatePath", I, P),
    ("GdipAddPathArc", P, F, F, F, F, F, F), ("GdipAddPathPolygon", P, P, I),
    ("GdipClosePathFigure", P), ("GdipFillPath", P, P, P), ("GdipDrawPath", P, P, P),
    ("GdipDeletePath", P), ("GdipCreateFontFamilyFromName", W.LPCWSTR, P, P),
    ("GdipCreateFont", P, F, I, I, P),
    ("GdipDrawString", P, W.LPCWSTR, I, P, P, P, P),
    ("GdipMeasureString", P, W.LPCWSTR, I, P, P, P, P, P, P),
]:
    sig(gdip, _name, I, *_args)


# ------------------------------------------------------------------- Drawing

CLAY, EYE, INK = 0xFFD97757, 0xFF000000, 0xFF33251F
CONFETTI = (0xE0607E, 0xDDB15C, 0x5B8DB8, 0x7E9A57)
CREAM, LINE, WHITE = 0xFFFAF9F5, 0xFFE0D9CB, 0xFFFFFFFF
LID, LID_EDGE = 0xFF8E9AA3, 0xFF6C7881
BED, BED_EDGE, CRUMB = 0xFF7F9FB8, 0xFF64839C, 0xC98F3C
HEART, SNOOZE, TUNE = 0xE0607E, 0x8A7F78, 0x7F9FB8


class Canvas:
    """An antialiased drawing surface with per-pixel transparency."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        token = P()
        gdip.GdiplusStartup(C.byref(token), C.byref(GDIPSTART(1, None, 0, 0)), None)
        self.dc = gdi32.CreateCompatibleDC(None)
        header = BMIH(40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0, 0)
        self.bits = P()
        dib = gdi32.CreateDIBSection(self.dc, C.byref(header), 0, C.byref(self.bits), None, 0)
        gdi32.SelectObject(self.dc, dib)
        self.bmp, self.g = P(), P()
        gdip.GdipCreateBitmapFromScan0(w, h, w * 4, 0xE200B, self.bits, C.byref(self.bmp))
        gdip.GdipGetImageGraphicsContext(self.bmp, C.byref(self.g))
        gdip.GdipSetSmoothingMode(self.g, 4)
        gdip.GdipSetPixelOffsetMode(self.g, 4)
        gdip.GdipSetTextRenderingHint(self.g, 4)
        self.fonts = {}

    def clear(self):
        gdip.GdipGraphicsClear(self.g, 0)

    def place(self, x, y, sx, sy=None, rot=0.0):
        gdip.GdipResetWorldTransform(self.g)
        gdip.GdipTranslateWorldTransform(self.g, x, y, 0)
        gdip.GdipRotateWorldTransform(self.g, rot, 0)
        gdip.GdipScaleWorldTransform(self.g, sx, sx if sy is None else sy, 0)

    def _brush(self, color):
        b = P()
        gdip.GdipCreateSolidFill(color, C.byref(b))
        return b

    def _pen(self, color, width):
        p = P()
        gdip.GdipCreatePen1(color, width, 0, C.byref(p))
        gdip.GdipSetPenLineCap197819(p, 2, 2, 0)
        return p

    def rect(self, x, y, w, h, color):
        b = self._brush(color)
        gdip.GdipFillRectangle(self.g, b, x, y, w, h)
        gdip.GdipDeleteBrush(b)

    def erase(self, x, y, w, h):
        gdip.GdipSetCompositingMode(self.g, 1)      # replace what is there, not blend
        self.rect(x, y, w, h, 0)
        gdip.GdipSetCompositingMode(self.g, 0)

    def curve(self, x0, y0, cx, cy, x1, y1, width, color):
        """A round-capped stroke bending towards (cx, cy)."""
        p = self._pen(color, width)
        gdip.GdipDrawBezier(self.g, p, x0, y0, x0 + (cx - x0) * 2 / 3, y0 + (cy - y0) * 2 / 3,
                            x1 + (cx - x1) * 2 / 3, y1 + (cy - y1) * 2 / 3, x1, y1)
        gdip.GdipDeletePen(p)

    def _path(self, path, fill, line, width):
        if fill:
            b = self._brush(fill)
            gdip.GdipFillPath(self.g, b, path)
            gdip.GdipDeleteBrush(b)
        if line:
            p = self._pen(line, width)
            gdip.GdipDrawPath(self.g, p, path)
            gdip.GdipDeletePen(p)
        gdip.GdipDeletePath(path)

    def poly(self, pts, fill, line=0, width=1.0):
        path = P()
        gdip.GdipCreatePath(0, C.byref(path))
        gdip.GdipAddPathPolygon(path, (POINTF * len(pts))(*pts), len(pts))
        self._path(path, fill, line, width)

    def round_rect(self, x, y, w, h, r, fill, line=0, width=1.0):
        path, d = P(), r * 2
        gdip.GdipCreatePath(0, C.byref(path))
        for ax, ay, start in ((x, y, 180), (x + w - d, y, 270),
                              (x + w - d, y + h - d, 0), (x, y + h - d, 90)):
            gdip.GdipAddPathArc(path, ax, ay, d, d, start, 90)
        gdip.GdipClosePathFigure(path)
        self._path(path, fill, line, width)

    def _font(self, size):
        if size not in self.fonts:
            fam, font = P(), P()
            gdip.GdipCreateFontFamilyFromName("Segoe UI", None, C.byref(fam))
            gdip.GdipCreateFont(fam, size, 0, 2, C.byref(font))
            self.fonts[size] = font
        return self.fonts[size]

    def measure(self, text, size, max_w):
        out = RECTF()
        gdip.GdipMeasureString(self.g, text, -1, self._font(size),
                               C.byref(RECTF(0, 0, max_w, 400)), None, C.byref(out), None, None)
        return out.w + 1, out.h

    def text(self, text, x, y, w, h, size, color):
        b = self._brush(color)
        gdip.GdipDrawString(self.g, text, -1, self._font(size),
                            C.byref(RECTF(x, y, w, h)), None, b)
        gdip.GdipDeleteBrush(b)


# -------------------------------------------------------------------- Sounds

# Each note: (starts at, pitch in Hz, how long it rings, loudness), in seconds.
SOUNDS = {
    # A quick climb up a C major chord that lands and rings: finished.
    "done": [(0.00, 523.25, 0.10, 0.7), (0.09, 659.26, 0.10, 0.75),
             (0.18, 783.99, 0.12, 0.8), (0.29, 1046.50, 0.30, 1.0), (0.29, 659.26, 0.26, 0.4)],
    # Two rising pairs, the second ending higher and unresolved: a question.
    "input": [(0.00, 659.26, 0.07, 0.8), (0.11, 880.00, 0.14, 1.0),
              (0.42, 659.26, 0.07, 0.8), (0.53, 987.77, 0.22, 1.0)],
    # Two low steps down, the last one leaning on a minor third: something broke.
    "alert": [(0.00, 392.00, 0.13, 1.0), (0.19, 311.13, 0.30, 1.0), (0.19, 261.63, 0.30, 0.6)],
}
RATE, LOUDNESS = 44100, 0.22


def compose(notes):
    """Render notes as a WAV file in memory: a soft, slightly 8-bit mallet."""
    length = max(at + ring * 5 for at, _, ring, _ in notes) + 0.2
    mix = [0.0] * int(length * RATE)
    for at, pitch, ring, loud in notes:
        first = int(at * RATE)
        for i in range(int(ring * 5 * RATE)):
            s = i / RATE
            a = math.tau * pitch * s
            fade = min(s / 0.004, 1) * math.exp(-s / ring) * min((ring * 5 - s) / 0.02, 1)
            # Odd harmonics give the chiptune edge; they die away first.
            edge = math.exp(-s / 0.05)
            tone = math.sin(a) + (0.10 + 0.22 * edge) * math.sin(3 * a) + 0.12 * edge * math.sin(5 * a)
            mix[first + i] += tone * fade * loud
    gap = int(0.11 * RATE)
    for i in range(gap, len(mix)):          # a faint echo, for a little air
        mix[i] += mix[i - gap] * 0.16
    top = max(map(abs, mix))
    pcm = array.array("h", (int(v / top * LOUDNESS * 32767) for v in mix)).tobytes()
    return b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt " + \
        struct.pack("<IHHIIHH", 16, 1, 1, RATE, RATE * 2, 2, 16) + \
        b"data" + struct.pack("<I", len(pcm)) + pcm


# -------------------------------------------------------------- The desktop

class Desktop:
    """What the pet knows about its surroundings."""

    def __init__(self):
        self.own = None
        self.sounds = {name: C.create_string_buffer(compose(notes))
                       for name, notes in SOUNDS.items()}

    def play(self, name):
        winmm.PlaySoundW(self.sounds[name], None, 0x7)   # from memory, in the background

    def cursor(self):
        p = W.POINT()
        user32.GetCursorPos(C.byref(p))
        return p.x, p.y

    def monitor(self, x, y):
        info = MONITORINFO(C.sizeof(MONITORINFO))
        user32.GetMonitorInfoW(user32.MonitorFromPoint(W.POINT(int(x), int(y)), 2), C.byref(info))
        return info

    def work_area(self, x, y):
        r = self.monitor(x, y).work
        return r.left, r.top, r.right, r.bottom

    def idle_seconds(self):
        li = LASTINPUT(C.sizeof(LASTINPUT))
        user32.GetLastInputInfo(C.byref(li))
        return ((kernel32.GetTickCount() - li.time) & 0xFFFFFFFF) / 1000

    def rect(self, hwnd):
        """Visible outline of a window, or None if it is not there to stand on."""
        if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            return None
        cloaked = W.DWORD()
        dwmapi.DwmGetWindowAttribute(hwnd, 14, C.byref(cloaked), 4)
        r = W.RECT()
        if cloaked.value or dwmapi.DwmGetWindowAttribute(hwnd, 9, C.byref(r), C.sizeof(r)):
            return None
        return r.left, r.top, r.right, r.bottom

    def windows(self):
        """[(hwnd, rect)] from front to back."""
        found = []

        def visit(hwnd, _):
            if hwnd != self.own and user32.GetWindowTextLengthW(hwnd):
                ex = user32.GetWindowLongW(hwnd, -20)
                if not ex & 0xA0:  # tool windows, click-through overlays
                    name = C.create_unicode_buffer(64)
                    user32.GetClassNameW(hwnd, name, 64)
                    r = self.rect(hwnd)
                    if r and name.value not in ("Progman", "WorkerW") and r[2] - r[0] > 160:
                        found.append((hwnd, r))
            return True

        user32.EnumWindows(ENUMPROC(visit), 0)
        return found

    def fullscreen_app(self, x, y):
        """True when a game, video or slideshow fills the pet's monitor."""
        hwnd = user32.GetForegroundWindow()
        if not hwnd or hwnd == self.own:
            return False
        name = C.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, name, 64)
        if name.value in ("Progman", "WorkerW") or \
                user32.GetWindowLongW(hwnd, -16) & 0xC00000 == 0xC00000:
            return False
        r, m = self.rect(hwnd), self.monitor(x, y).monitor
        return bool(r) and r[0] <= m.left and r[1] <= m.top and r[2] >= m.right and r[3] >= m.bottom


# ------------------------------------------------------------------- The pet

HELLO = ["Oh, hello. I have legs now.", "Hi! Nice desktop."]
MUSINGS = [
    "Octopuses have three hearts. I keep coming back to that.",
    "Is a window still a window if I'm standing on it?",
    "I like it down here.",
    "Someone had to invent the semicolon; I'm glad they did.",
    "Moss is underrated.",
    "I had a thought. It was a good one, too.",
    "No rush. I'm just pottering about.",
    "How's it going over there?",
    "Every map leaves something out. That's what makes it a map.",
    "If you're stuck, try explaining it to me out loud.",
]
TYPING = ["Nearly there.", "Just one more test.", "It was a missing comma."]
PERCHED = ["Good view from up here.", "This one's comfy.", "Mind if I sit here?"]
PETTED = ["That's nice.", "Hehe.", "Oh! Hello."]
THUMP = ["I'm fine. I'm fine.", "Again?", "Nailed it."]
CREW = {1: ["Oh, a helper! Hello, you."], 2: ["Two of you. I can manage two."],
        3: ["And a-one, a-two, a-three..."], 4: ["Four! Good thing I can juggle."],
        5: ["Nobody. Move."], 6: ["How many of you ARE there?!"]}
MINI_COLORS = [0xFFE9A583, 0xFF7F9FB8, 0xFFDDB15C, 0xFF93A96E, 0xFFB98AAE, 0xFFC4633F]
PROUD = ["We did it{where}! {n} minutes, {k} steps.", "{k} steps and {n} minutes{where}. Worth it.",
         "Look at that{where}! That was a hard one."]
RECORD = ["Our longest yet{where}: {n} minutes! And we did it."]
MARATHON = {10: ["This is a big one.", "Settling in. I've put the kettle on."],
            30: ["Half an hour on this one. More tea?", "Still going. So am I."],
            60: ["A whole hour. I'm on my third cup.", "One hour. Stretch your legs, I've got four."],
            120: ["Two hours. This one's going in my memoirs."]}
STUCK = {3: ["Right. Headband on.", "Third time lucky."], 6: ["It's not us. It's the computer.", "Deep breath."]}
UNSTUCK = ["There it is!", "Ha! Got it.", "Never doubted it."]
# One for each of MINI_COLORS, so you can get to know them.
TRAITS = ["eager", "sleepy", "show-off", "bookish", "shy", "clumsy"]
MEET = {"eager": ["This one's keen."], "sleepy": ["Don't wake the blue one."],
        "show-off": ["Oh no, it's the show-off."], "bookish": ["The green one's read the manual."],
        "shy": ["Be gentle, this one's shy."], "clumsy": ["Mind the cables, Red."]}
STARTED = ["On it.", "Let's have a look.", "Right, where were we?"]
BACK = ["Oh, you're back!", "Welcome back. I dozed off."]
RESTED = ["Mm. Much better.", "Five more min... no, I'm up."]
WEARY = ["Just resting my eyes.", "Long day, this one."]
CROSS = ["Right. That's enough flying.", "Put. Me. Down.", "I am not a ball."]
SULKING = ["I'm not sulking.", "Hmph.", "I'm looking at this pixel now."]
UNMOVED = ["Hmph.", "Not yet.", "I'm still cross."]
FORGIVEN = ["Fine. Apology accepted.", "Oh, all right. Friends."]
TICKLED = ["Hehe, stop, that tickles!", "Again! Again!"]
FOND = ["You're my favourite.", "I was hoping you'd do that.", "Best part of my day."]
BORED = ["Are you busy?", "What are we doing?", "I counted the pixels. Twice."]
PLAYFUL = ["Catch me!", "Race you!", "Wheee!"]
FETCH = ["Got it!", "Mine! I mean, yours.", "Again?"]
NO_BALL = {"grumpy": ["Fetch it yourself.", "Hmph. No."], "sleepy": ["Too tired to run...", "Later?"]}
TOO_FAR = ["That's a different screen. I don't do screens.", "It went... over there."]
YUM = ["Crunchy.", "Oh, chocolate chip!", "For me? Too late, eaten."]
FULL = ["I couldn't possibly. Later.", "Saving that one."]
OOPS = ["I meant to do that.", "Oof.", "Who put a floor there?", "Four legs. Four!"]
BOO = ["Boo!", "You didn't see me.", "Peekaboo."]
FISHING = ["Shh. You'll scare them.", "I can see right down to the taskbar."]
BUILDING = ["Measure twice, click once.", "This bit goes... here.", "Don't look yet."]
CRASH = ["My {}!", "That took me ages!", "It's fine. I'll fix it. Again."]
CATCHES = {                            # how likely, its color, and what he says
    "fish": (45, 0x5B8DB8, ["That's fish number {}. I let it go.", "Fish number {}! We had a nice chat."]),
    "boot": (15, 0x8A5F3C, ["A boot. I'd need three more."]),
    "semicolon": (12, 0x9A8FB0, ["So that's where it went."]),
    "star": (8, 0xDDB15C, ["I caught a star! Don't tell the sky."]),
    "cookie": (10, 0xC98F3C, ["A cookie! Down there?"]),
    None: (10, 0, ["Nothing. It isn't about the fish.", "It got away. It was enormous."]),
}
AGAIN = ["Back already!", "Me again."]
LATE = ["It's late. Whatever it is will keep until morning.", "Still up? Me too, evidently."]

# What he does with his free time, by mood. Not a number of times: relative odds.
WEIGHTS = {
    "content": {"walk": 42, "leap": 13, "think": 15, "type": 14, "idle": 16, "kick": 12,
                "peek": 14, "fish": 16, "build": 60},
    "playful": {"walk": 15, "leap": 25, "hop": 25, "come": 25, "idle": 10, "kick": 45,
                "peek": 20},
    "bored": {"walk": 20, "come": 40, "think": 20, "idle": 20, "kick": 40,
              "peek": 10, "fish": 25, "build": 60},
    "sleepy": {"stretch": 30, "doze": 45, "idle": 25},
    "grumpy": {"walk": 15, "sulk": 65, "idle": 20},
}
WORKING = ("type", "think", "read", "spy", "sip")      # what he does while Claude works
RESTS = {"fish": (480, 900), "peek": (200, 420)}      # seconds before he does it again
ROAMING = ("walk", "leap", "come", "kick", "fish", "build")
TOY_ERRANDS = ("ball", "snack", "give", "kick")

# The mascot, in its own chunky pixels: x from the middle, y up from the feet.
PIXEL = 7                             # size of one of those pixels, before scaling
LEGS, EYES = (-4, -2, 1, 3), (-3, 2)
GLYPHS = {
    "heart": (".#.#.", "#####", "#####", ".###.", "..#.."),
    "drop": (".#.", "###", "###"),
    "fish": (".###..#", "#####.#", "#######", "#####.#", ".###..#"),
    "boot": (".###.", ".###.", ".###.", ".####", "#####"),
    "semicolon": ("##", "##", "..", "##", "##", ".#"),
    "star": ("..#..", "#####", ".###.", ".#.#."),
    "cookie": (".###.", "##.##", "#####", "#.###", ".###."),
    "flake": (".#.", "###", ".#."),
    "confetti": ("##", "##"),
    "bat": ("#...#", "##.##", ".###.", "..#.."),
    "steam": (".#", "#.", ".#"),
    "crumb": ("##", "##"),
    "puff": (".##..", "####.", "#####"),
    "note": (".##", ".#.", ".#.", "##.", "##."),
    "z": ("####", "..#.", ".#..", "####"),
}
# Size of the pet's window, and how much of it is below his feet, before scaling. That
# part is for his fishing line.
VIEW_W, VIEW_H, FOOT = 340, 380, 112


def craft(tool):
    """What he does while Claude uses a tool: "read", "spy" (look far away) or "type"."""
    tool = str(tool or "").lower()
    if tool in ("read", "grep", "glob", "notebookread", "ls", "lsp"):
        return "read"
    if tool.startswith("web") or tool.startswith("mcp__") and \
            any(word in tool for word in ("search", "fetch", "browser", "chrome", "crawl")):
        return "spy"
    return "type"


def trait(mini):
    return TRAITS[MINI_COLORS.index(mini["color"])]


def approach(value, target, rate, dt):
    return target + (value - target) * math.exp(-rate * dt)


class Pet:
    def __init__(self, desktop, scale=1.0, rng=random, memory=None):
        self.desk, self.s, self.rng = desktop, scale, rng
        self.memory = memory or Memory(None)
        self.energy, self.sore = self.memory.energy, self.memory.sore
        self.joy = self.boredom = 0.0
        self.mood = "content"
        # When walking somewhere on purpose: "cursor", "bed", "fish", "build", or one
        # of TOY_ERRANDS.
        self.errand = None
        self.ball = self.snack = None
        self.full = 0.0               # how many snacks he has had lately, more or less
        self.outfit, self.part = [], calendar.part(self.memory.clock().hour)
        self.duck = 0.0               # how far he has sunk behind the edge of a window
        self.hooked = None            # what is on the end of his fishing line
        self.site = self.site_area = None      # what he is building, and on which screen
        self.next_piece = rng.uniform(120, 400)
        self.bash_wait = 0.0
        self.rests = dict.fromkeys(RESTS, 0.0)
        self.festive = 0.0            # seconds of snow, confetti or bats still to come
        self.flurry = rng.uniform(1200, 2400)
        self.effect_timer = 0.0
        self.aim = -math.inf          # when jumping: do not land on anything above this
        self.wish = None              # what he jumped there to do
        self.doze = self.tossed = self.placed = False
        self.tickles = 0.0            # recent pats
        self.zoomies = rng.uniform(900, 2400)
        self.save_in = 60.0
        self.px = max(2, round(PIXEL * scale))
        self.area = desktop.work_area(*self.memory.home or desktop.cursor())
        self.x = (self.area[0] + self.area[2]) / 2
        self.y = self.area[1] + 60 * scale
        self.vx = self.vy = 0.0
        self.mode, self.timer = "air", 0.0
        self.support = None           # (hwnd, rect) being stood on; None is the floor
        self.wins, self.scan = [], 0.0
        self.t = self.step = 0.0
        self.facing = 1
        self.look = [0.0, 0.0]
        self.squash = self.squash_v = self.rot = self.droop = 0.0
        self.arms = [0.0, 0.0]        # how far each arm is raised
        self.blink = 2.0
        self.happy = self.rubbed = 0.0
        self.words, self.words_left, self.chat = "", 0.0, 90.0
        self.bits = []                # floating hearts and z's
        self.bit_timer = 0.0
        self.grab = None
        self.stay = self.quiet = self.nap = False
        self.hidden = False
        self.greeted = False
        self.follow = self.sound = True
        self.agents = {}              # running subagents: id -> [session, when last heard]
        self.retired = set()          # finished ones, in case a late note arrives
        self.minis = []               # what is drawn for them
        self.level = self.greeted_level = 0
        self.jobs = {}                # turns under way: session -> what it has taken so far
        self.craft = "type"           # how he joins in with the tool in use
        self.craft_until = 0.0        # most steps are over too fast to see, so he lingers
        self.next_sip = 0.0
        self.level_since = 0.0
        self.sessions = {}            # Claude Code sessions: id -> [state, folder, when]

    # -- behaviour

    def say(self, options, chance=1.0, force=False):
        if (not self.quiet or force) and self.rng.random() < chance:
            self.words = self.rng.choice(options)
            self.words_left = 2.2 + len(self.words) * 0.055

    def set(self, mode, seconds=0.0, errand=None, doze=False):
        self.mode, self.timer, self.errand, self.doze = mode, seconds, errand, doze

    def choose(self):
        likes = dict(WEIGHTS[self.mood])
        if self.mood == "content":
            likes.update(calendar.HABITS.get(self.part, {}))
        # Some things need the right place. If he can jump there, that will do too.
        ready = {"kick": self.kickable, "peek": lambda: self.support,
                 "fish": lambda: self.pier() is not None,
                 "build": lambda: self.can_build() and not self.support}
        travel = {} if self.stay else {
            "peek": self.landings, "fish": lambda: self.landings(fishing=True),
            "build": self.can_build}
        odds = {k: v for k, v in likes.items() if not (self.stay and k in ROAMING)
                and self.rests.get(k, 0) <= 0
                and (k not in ready or ready[k]() or k in travel and travel[k]())}
        wish, self.wish = self.wish, None
        pick = wish if wish in odds and ready[wish]() else \
            self.rng.choices(list(odds), list(odds.values()))[0]
        if pick in travel and not ready[pick]():
            if pick == "build":
                return self.go_and_build()
            if not self.leap(fishing=pick == "fish"):
                return self.set("idle", 1)
            self.wish = pick
            return
        if pick in RESTS:
            self.rests[pick] = self.rng.uniform(*RESTS[pick])
        if pick == "come" and not self.approachable():
            pick = "walk"
        if pick == "leap" and not self.leap():
            pick = "walk"
        if pick == "walk":
            self.facing = self.rng.choice((-1, 1))
            self.set("walk", self.rng.uniform(2, 7))
        elif pick == "come":
            self.set("walk", 20, errand="cursor")
            if self.mood == "playful":
                self.say(PLAYFUL, 0.4)
        elif pick == "kick":
            self.set("walk", 40, errand="kick")
        elif pick == "peek":
            self.set("peek", self.rng.uniform(5, 9))
        elif pick == "fish":
            self.set("walk", 60, errand="fish")
        elif pick == "build":
            self.go_and_build()
        elif pick == "doze":
            self.go_to_bed()
        elif pick == "think":
            self.set("think", self.rng.uniform(4, 8))
        elif pick == "type":
            self.set("type", self.rng.uniform(10, 22))
            self.say(TYPING, 0.3)
        elif pick == "hop":
            self.set("hop", self.rng.uniform(1.5, 3))
        elif pick == "stretch":
            self.set("stretch", 1.8)
            self.say(WEARY, 0.3)
        elif pick == "sulk":
            self.set("sulk", self.rng.uniform(8, 16))
            self.say(SULKING, 0.25)
        elif pick == "idle":
            self.set("idle", self.rng.uniform(2, 6))

    # -- moods

    def feel(self, dt):
        """Let feelings build up and wear off, and work out the mood they add up to."""
        self.joy *= math.exp(-dt / 120)
        self.sore *= math.exp(-dt * (1 + self.memory.bond) / 300)    # friends forgive faster
        self.tickles = max(0.0, self.tickles - dt / 2)
        self.full = max(0.0, self.full - dt / 3600)
        self.next_piece -= dt
        self.bash_wait -= dt
        for treat in self.rests:
            self.rests[treat] -= dt
        if self.mode == "sleep":
            self.energy = min(1.0, self.energy + dt / 600)
        else:
            hour = self.memory.clock().hour
            tiring = 2.5 if hour >= 23 or hour < 5 else 1.5 if self.sessions else 1
            self.energy = max(0.0, self.energy - tiring * dt / 14400)
            self.boredom = 0.0 if self.sessions and self.work() else \
                min(1.0, self.boredom + dt / 1500)
        self.judge()

    def judge(self):
        # Each mood is easier to stay in than to get into, so he does not flicker.
        def past(mood, value, enter, leave):
            return value > (leave if self.mood == mood else enter)

        self.mood = "grumpy" if past("grumpy", self.sore, 0.65, 0.35) else \
            "sleepy" if past("sleepy", 1 - self.energy, 0.75, 0.4) else \
            "playful" if past("playful", self.joy, 0.5, 0.2) else \
            "bored" if past("bored", self.boredom, 0.7, 0.35) else "content"

    def pat(self):
        """A click or a good rub. It takes a few to win him round when he is cross."""
        m, cross = self.memory, self.mood == "grumpy"
        m.pats += 1
        m.warm(0.01)
        self.boredom = 0.0
        self.sore = max(0.0, self.sore - 0.3)
        self.joy = min(1.0, self.joy + (0.1 if cross else 0.3))
        self.tickles += 1
        self.judge()
        if self.mood == "grumpy":
            self.squash_v = -2
            if self.grounded() and self.mode != "watch":
                self.set("sulk", 4)
            self.say(UNMOVED, 0.7)
        elif cross:
            self.cheer(FORGIVEN, 1)
        elif self.tickles > 4:
            self.cheer(TICKLED)
        else:
            self.cheer(PETTED + FOND if m.bond > 0.6 else PETTED)

    def approachable(self):
        """Is the cursor on his screen, so that he can walk over to it?"""
        (x, y), a = self.desk.cursor(), self.area
        return a[0] <= x <= a[2] and a[1] <= y <= a[3]

    def spot(self):
        """Where he is along the floor, from 0 to 1."""
        return (self.x - self.area[0]) / max(1, self.area[2] - self.area[0])

    def go_to_bed(self):
        """Doze off, at his favourite spot if he can walk there."""
        if self.memory.favourite() is None or self.support or self.stay:
            self.set("sleep", doze=True)
        else:
            self.set("walk", 90, errand="bed")

    @property
    def in_bed(self):
        return self.mode == "sleep" and self.doze == "bed"

    def destination(self):
        if self.errand in ("ball", "kick"):
            return self.ball.x
        if self.errand == "snack":
            return self.snack.x
        if self.errand == "fish":
            pier = self.pier()
            return self.x if pier is None else pier
        if self.errand == "build":
            x = self.site_x()
            return x + (78 if self.x > x else -78) * self.s
        if self.errand in ("cursor", "give"):
            x = self.desk.cursor()[0]
            return x + (60 if self.x > x else -60) * self.s      # beside it, not under it
        return self.area[0] + self.memory.favourite() * (self.area[2] - self.area[0])

    def arrived(self):
        if self.errand == "bed":
            return self.set("sleep", doze="bed")
        if self.errand == "give":
            return self.give()
        if self.errand == "kick":
            return self.kick()
        if self.errand == "fish":
            if self.pier() is None:        # the window has changed under him
                return self.set("idle", 1)
            r = self.support[1]
            self.facing = 1 if self.x > (r[0] + r[2]) / 2 else -1
            self.say(FISHING, 0.35)
            return self.set("fish", self.rng.uniform(14, 30))
        if self.errand == "build":
            self.facing = 1 if self.site_x() > self.x else -1
            self.say(BUILDING, 0.25)
            return self.set("build", self.rng.uniform(5, 8))
        if self.errand in ("ball", "snack"):
            return                     # right under it: wait for it to come down
        if self.mood == "bored":
            self.say(BORED, 0.8)
        self.boredom = min(self.boredom, 0.3)      # he tried; leave you be for a while
        self.set("hop", 1.8)

    # -- pottering about

    def trip(self):
        self.set("trip", 1.9)
        self.say(OOPS, 0.6)

    def tumble(self, dt):
        """Head over heels, then a moment to think about it."""
        if self.timer > 1.25:
            r = self.support[1] if self.support else self.area
            self.x = min(max(self.x + self.facing * 70 * self.s * dt, r[0] + 46 * self.s),
                         r[2] - 46 * self.s)

    def pier(self, r=None):
        """The nearest end he could fish from of a window, normally the one he is on, if any."""
        r = r or self.support and self.support[1]
        if not r or self.area[3] - r[1] < 130 * self.s:
            return None
        m, reach = 30 * self.s, 70 * self.s
        ends = [x for x, tip in ((r[0] + m, r[0] + m - reach), (r[2] - m, r[2] - m + reach))
                if self.area[0] < tip < self.area[2]]
        return min(ends, key=lambda x: abs(x - self.x), default=None)

    def reel_in(self, catch):
        """Pull up the line, with this on the end of it."""
        self.hooked = catch
        self.boredom = max(0.0, self.boredom - 0.4)
        self.joy = min(1.0, self.joy + (0.15 if catch else 0))
        if catch == "fish":
            self.memory.caught += 1
        if catch == "cookie" and not self.snack:
            self.snack = Toy("snack", self.x + 66 * self.facing * self.s, self.y - 40 * self.s,
                             self.s, self.area)
        self.set("catch", 2.6)
        self.say([w.format(self.memory.caught) for w in CATCHES[catch][2]])

    def plan(self):
        return PLANS.get(self.memory.project, ())

    def finished(self):
        """Is there nothing left to add? Also true before he has started anything."""
        return self.memory.pieces >= len(self.plan())

    def can_build(self):
        m = self.memory
        return m.build and self.next_piece <= 0 \
            and not (self.plan() and self.finished() and m.built_on == m.clock().date())

    def begin_project(self):
        m = self.memory
        m.project = self.rng.choice([name for name in PLANS if name != m.project])
        m.pieces, m.built_on = 0, None
        self.choose_site()

    def choose_site(self):
        """Build here, on the screen he is on."""
        m, bed = self.memory, self.memory.favourite()
        self.site_area = self.area
        m.screen = [self.x, self.area[3] - 10]
        m.where = min(max(self.spot(), 0.1), 0.9)
        if bed is not None and abs(m.where - bed) < 0.08:     # leave room for his bed
            m.where = bed + (0.08 if bed < 0.5 else -0.08)

    def go_and_build(self):
        if self.support:
            self.dive(self.side)
            self.wish = "build"
            return
        if self.finished():
            self.begin_project()
        elif self.site_area != self.area:      # he cannot walk there, so he takes it along
            self.choose_site()
        self.survey()
        self.set("walk", 90, errand="build")

    def keep_building(self, dt):
        """While Claude works, he may add a piece too. True while he is at it."""
        if self.mode == "build":
            if self.timer <= 0:
                self.add_piece()
        elif self.errand == "build":
            self.walk(dt)
        elif self.can_build() and not self.stay:
            self.go_and_build()
        else:
            return False
        return True

    def covered(self, thing):
        """Is there a full-screen app on the screen this toy or building is on?"""
        return self.desk.fullscreen_app(thing.x, thing.y - 10)

    def site_x(self):
        a = self.site_area or self.area
        return a[0] + self.memory.where * (a[2] - a[0])

    def survey(self):
        """Keep what he is building where it belongs, or out of sight."""
        m = self.memory
        if not self.site_area and not m.screen:
            self.site_area = self.area
        else:                              # looked up again, as screens and taskbars change
            x, y = m.screen or (self.site_x(), self.site_area[3] - 10)
            self.site_area = self.desk.work_area(x, y)
        if not m.build or not m.pieces or not self.plan():
            self.site = None
            return
        self.site = self.site or Site(self.s)
        self.site.x, self.site.y = self.site_x(), self.site_area[3]
        self.site.project, self.site.pieces = m.project, min(m.pieces, len(self.plan()))

    def add_piece(self):
        m = self.memory
        if not self.plan():
            return self.set("idle", 1)
        m.pieces = min(m.pieces + 1, len(self.plan()))
        m.screen = m.screen or [self.site_x(), self.area[3] - 10]
        self.next_piece = self.rng.uniform(420, 900)
        self.boredom = max(0.0, self.boredom - 0.4)
        self.survey()
        if self.finished():
            m.built_on = m.clock().date()
            self.joy = 1.0
            self.cheer([f"Finished! It's a {m.project}.", f"Ta-da! One {m.project}."], 1)
        else:
            self.set("idle", 1.5)

    def bash(self, x, y):
        """Something was thrown through here. Was his building in the way?"""
        site = self.site
        if not site or self.bash_wait > 0 or abs(x - site.x) > 40 * self.s \
                or not -10 * self.s <= site.y - y <= 70 * self.s:
            return False
        self.bash_wait = 3.0
        self.memory.pieces, self.memory.built_on = max(0, site.pieces - 2), None
        self.next_piece = min(self.next_piece, 120)      # he wants to put that right
        self.say([w.format(self.memory.project) for w in CRASH])
        self.survey()
        return True

    def notice_time(self):
        """Remark on the morning, lunch, evening or night, once, when there is a quiet moment."""
        part = calendar.part(self.memory.clock().hour)
        if part == self.part or self.words_left > 0 or not self.grounded() or \
                self.mode == "sleep" or self.work() in ("waiting", "agents"):
            return
        self.part = part
        if part in calendar.ROUTINE:
            self.say(calendar.ROUTINE[part])

    @property
    def tall(self):
        """How far his hat sticks up, before scaling, so that nothing is drawn through it."""
        return 3 * self.px / self.s if any(w in calendar.TALL for w in self.outfit) else 0

    @property
    def headroom(self):
        """How far above his head his words must be, before scaling."""
        return self.tall + (5.5 * self.px / self.s if self.mode == "proud" else 0)

    # -- playing

    REACH = 40                         # how close a toy must be, before scaling

    def toss_in(self, kind):
        """Drop a new ball or snack next to him."""
        away = (34 if self.stay else 90) * self.side * self.s
        toy = Toy(kind, self.x + away, max(self.y - 120 * self.s, self.area[1] + 40 * self.s),
                  self.s, self.area)
        setattr(self, kind, toy)

    def kickable(self):
        return bool(self.ball) and self.ball.resting and self.ball.area == self.area \
            and not self.support

    def kick(self):
        self.ball.vx = self.facing * self.rng.uniform(250, 600) * self.s
        self.ball.vy = -self.rng.uniform(150, 450) * self.s
        self.boredom = max(0.0, self.boredom - 0.3)
        self.squash_v = -4
        self.set("idle", self.rng.uniform(1, 2.5))

    def wanted(self):
        """The toy he would go after right now, if any."""
        snack, ball = self.snack, self.ball
        if snack and snack.holder is None and snack.area == self.area:
            if snack.bites or self.full < 0.7:
                return snack
        if not ball or not ball.thrown:
            return None
        no = TOO_FAR if ball.area != self.area else NO_BALL.get(self.mood)
        if no:
            ball.thrown = False
            self.say(no)
            return None
        return ball

    def play(self, dt):
        """Deal with toys. True while that is what he is doing."""
        if self.mode == "eat":
            return self.eat(dt)
        if self.errand == "give" and self.ball:
            if self.timer <= 0:            # you keep moving; this will have to do
                self.give()
            else:
                self.walk(dt)
            return True
        toy = self.wanted()
        near = toy and abs(toy.x - self.x) <= self.REACH * self.s
        if toy and self.stay and (self.support or not near):
            toy.thrown = False
            toy = None
        if not toy:
            if self.errand in ("ball", "snack", "give") or \
                    self.errand == "kick" and not self.kickable():
                self.set("idle", 0.5)
            return False
        way = 1 if toy.x > self.x else -1
        if self.support:                   # it is down on the floor, so down he goes
            self.dive(way)
        elif near and self.y - toy.y < 34 * self.s:
            self.facing = way
            if toy is self.snack:
                self.set("eat", 2.6)
            else:
                self.squash_v = -4
                self.say(FETCH, 0.35)
                toy.holder = "clawd"
                self.set("walk", 15, errand="give")
                if self.stay or not self.approachable():
                    self.give()
        elif not self.stay:                # or else wait for it to come down
            if self.errand != toy.kind:
                self.set("walk", 0, errand=toy.kind)
            self.walk(dt)
        return True

    def give(self):
        """Toss the ball back towards you."""
        x = self.desk.cursor()[0]
        self.ball.holder, self.ball.thrown = None, False
        self.ball.vx = (120 if x > self.x else -120) * self.s
        self.ball.vy = -260 * self.s
        self.joy = min(1.0, self.joy + 0.35)
        self.energy = max(0.0, self.energy - 0.01)
        self.boredom = 0.0
        self.memory.warm(0.005)
        self.set("hop", 1.2)

    def eat(self, dt):
        if not self.snack or self.snack.holder == "you":
            self.set("idle", 1)            # hey!
            return False
        self.snack.holder = "clawd"
        self.snack.bites += dt / 2.6
        if self.snack.bites >= 1:
            self.snack = None
            self.full += 0.35
            self.joy = min(1.0, self.joy + 0.25)
            self.sore = max(0.0, self.sore - 0.4)
            self.energy = min(1.0, self.energy + 0.15)
            self.boredom = 0.0
            self.set("idle", 2)
            self.say(FULL if self.full >= 0.7 else YUM, 0.7)
        return True

    def hold(self, dt, cursor):
        """Move the toys along, and keep whatever he is holding in his hands."""
        for toy, held in ((self.ball, self.errand == "give"), (self.snack, self.mode == "eat")):
            if not toy:
                continue
            if toy.holder == "clawd" and not held:
                toy.holder = None          # something more important came up
                toy.vx = toy.vy = 0.0
            toy.tick(dt, cursor)
            if toy.thrown and math.hypot(toy.vx, toy.vy) > 400 * self.s:
                self.bash(toy.x, toy.y)
            if toy.holder == "clawd":
                toy.area = self.area
                over_head = toy is self.ball
                toy.x = self.x + (0 if over_head else 4.5 * self.facing * self.px)
                toy.y = self.y - (8.4 * self.px + self.tall * self.s if over_head else 1.5 * self.px)

    def remember(self):
        if self.grounded():
            self.memory.home = [self.x, self.y - 10]
        self.memory.energy, self.memory.sore = self.energy, self.sore
        self.memory.save()

    def greet(self):
        m, kind = self.memory, self.memory.arrive()
        name = calendar.occasion(m.last_day, m.met)
        weeks = {7: "a whole week", 30: "a month", 100: "a hundred days", 365: "a year"}
        if kind == "first":
            self.say(HELLO)
        elif name and m.celebrate():
            self.say(calendar.LINES[name])
            self.festive = 25.0
        elif kind == "again":
            self.say(AGAIN)
        elif kind == "missed":
            self.say([f"You were gone {m.away} days. I counted.", "There you are! I missed you."])
        elif (m.last_day - m.met).days in weeks:
            self.say([f"We've known each other {weeks[(m.last_day - m.met).days]}!"])
        elif m.yesterday() >= 5:
            self.say([f"Claude finished {m.yesterday()} things yesterday. I helped.",
                      f"Day {m.days} of us. Morning!" if m.clock().hour < 12
                      else f"Day {m.days} of us."])
        else:
            self.say([f"Day {m.days} of us.", "Oh good, it's you."])
        self.remember()

    def clear_at(self, index, x, top):
        """Is the top edge of window `index` uncovered at x?"""
        return not any(r[0] <= x <= r[2] and r[1] <= top + 2 <= r[3]
                       for _, r in self.wins[:index])

    def ledges(self):
        for i, (hwnd, r) in enumerate(self.wins):
            if self.area[1] + 105 * self.s < r[1] < self.area[3] - 20 * self.s:
                yield i, hwnd, r

    def landings(self, fishing=False):
        """[(x, y)]: places on top of nearby windows he could jump to."""
        spots, m = [], 30 * self.s
        for i, hwnd, r in self.ledges():
            lo, hi = max(r[0], self.area[0]) + m, min(r[2], self.area[2]) - m
            if hi <= lo or (self.support and self.support[0] == hwnd) \
                    or fishing and self.pier(r) is None:
                continue
            x = min(max(self.x + self.rng.uniform(-150, 150) * self.s, lo), hi)
            if abs(x - self.x) < 650 * self.s and self.clear_at(i, x, r[1]):
                spots.append((x, r[1]))
        return spots

    def leap(self, fishing=False):
        """Jump onto the top of a nearby window, if there is one."""
        spots = self.landings(fishing)
        if not spots:
            return False
        x, top = self.rng.choice(spots)
        g = self.gravity
        peak = min(self.y, top) - 45 * self.s
        up, down = math.sqrt(2 * (self.y - peak) / g), math.sqrt(2 * (top - peak) / g)
        self.vx, self.vy = (x - self.x) / (up + down), -g * up
        self.facing = 1 if x > self.x else -1
        self.support, self.aim = None, top
        self.set("air")
        return True

    def dive(self, way):
        """Jump down to the floor, past any windows."""
        self.facing, self.support, self.aim = way, None, math.inf
        self.vx, self.vy = way * 150 * self.s, -330 * self.s
        self.set("air")

    @property
    def gravity(self):
        return 1900 * self.s

    def grounded(self):
        return self.mode not in ("air", "drag")

    def fall(self):
        self.support, self.vx, self.vy = None, 0.0, 0.0
        self.set("air")

    # -- being touched

    def press(self, x, y):
        self.grab = [x, y, self.x - x, self.y - y, False]

    def release(self):
        if not self.grab:
            return
        dragged, self.grab = self.grab[4], None
        if dragged:
            self.aim, self.wish = -math.inf, None
            self.tossed = math.hypot(self.vx, self.vy) > 700 * self.s
            self.placed = not self.tossed      # put down with care: a place worth liking
            self.boredom = 0.0
            self.area = self.desk.work_area(self.x, self.y - 30 * self.s)
            cap = 1900 * self.s
            self.vx = min(max(self.vx, -cap), cap)
            self.vy = min(max(self.vy, -cap), cap)
            self.support = None
            self.set("air")
        else:
            self.nap = False
            for s in self.sessions.values():
                if s[0] == "waiting":     # a click means "yes, I saw"
                    s[0] = "seen"
            self.pat()

    def cheer(self, words=PETTED, chance=0.5):
        self.happy = 2.2
        self.squash_v = -5
        if self.grounded() and self.mode != "watch":
            self.set("idle", 2.5)
        self.say(words, chance)

    def rub(self, distance):
        self.rubbed += distance / self.s
        if self.rubbed > 260 and self.happy <= 0 and self.mode != "drag":
            self.rubbed = 0
            if self.mode == "sleep":
                self.happy = 1.5      # smiles, but keeps sleeping
            else:
                self.pat()

    # -- following Claude Code

    def hear(self, note):
        """React to a note from a Claude Code hook."""
        event, sid = note.get("event"), str(note.get("session"))
        folder = str(note.get("folder") or "")[:28]
        if folder.startswith("scratch-"):
            folder = ""
        old = self.sessions.get(sid)
        state = old[0] if old else None
        agent = note.get("agent")
        if event in ("SessionEnd", "Interrupt") or \
                event in ("Stop", "StopFailure") and not note.get("more"):
            self.agents = {k: a for k, a in self.agents.items() if a[0] != sid}
        if event in ("SessionEnd", "Interrupt"):
            self.sessions.pop(sid, None)
            self.jobs.pop(sid, None)
            return
        if event == "SubagentStop":
            self.agents.pop(agent, None)
            self.retired.add(agent)
            return
        if event == "SubagentStart":
            self.retired.discard(agent)
        if event == "UserPromptSubmit" or sid not in self.jobs and event == "PreToolUse":
            self.jobs[sid] = {"since": self.t, "steps": 0, "fails": 0, "streak": 0, "told": 0}
        if agent and agent not in self.retired:
            self.agents[agent] = [sid, self.t]
        if event in ("PreToolUse", "PostToolUse", "PostToolUseFailure"):
            if note.get("sub") and state != "waiting":
                return                    # a helper's steps; the session speaks for itself
            if state == "done" and self.t - old[2] < 1:
                return                    # a straggler that arrived after the finish
        new = {"UserPromptSubmit": "busy", "PreToolUse": "tool", "PostToolUse": "busy",
               "PostToolUseFailure": "busy", "Notification": "waiting",
               "Stop": "done", "StopFailure": "done"}.get(event)
        if not new:
            return
        if event == "PreToolUse" and note.get("tool") in ("AskUserQuestion", "ExitPlanMode"):
            new = "waiting"
        self.sessions[sid] = [new, folder, self.t]
        remark = self.keep_score(event, sid, note.get("tool"))
        over = event == "StopFailure" or event == "Stop" and not note.get("more")
        job = self.jobs.pop(sid, None) if over else None
        if event == "Stop" and not note.get("more"):
            self.memory.finish()
            self.joy = min(1.0, self.joy + 0.2)
        if not self.follow or self.nap:
            return
        asks = new == "waiting" and state != "waiting"
        tune = "input" if asks else "alert" if event == "StopFailure" else \
            "done" if event == "Stop" and not note.get("more") else None
        if tune and self.sound and not self.hidden:    # never over a full-screen app
            self.desk.play(tune)
        if self.mode in ("air", "drag"):
            return
        where = " in " + folder if folder else ""
        if asks:
            self.say([f"Psst! Claude needs you{where}."])
            self.words_left += 4
        elif event == "UserPromptSubmit":
            self.say(STARTED, 0.5)
        elif event == "StopFailure":
            self.set("sulk", 5)
            self.say([f"Hm, something went wrong{where}."])
        elif event == "Stop" and not note.get("more"):
            self.finish(job, where)
        elif remark:
            self.say(remark)

    def keep_score(self, event, sid, tool):
        """Note how a turn is going. Returns something to say about it, or None."""
        job = self.jobs.get(sid)
        if not job:
            return None
        if event == "PreToolUse":
            job["steps"] += 1
            self.craft, self.craft_until = craft(tool), self.t + 5
        elif event == "PostToolUseFailure":
            job["fails"] += 1
            job["streak"] += 1
            if self.mode in WORKING:
                self.squash_v = 3                     # winces
                self.bits += [[-24, -52, 0.0, "drop"], [24, -52, 0.0, "drop"]]
            return STUCK.get(job["streak"])
        elif event == "PostToolUse":
            stuck, job["streak"] = job["streak"] >= 3, 0
            if stuck:
                self.joy = min(1.0, self.joy + 0.3)
                return UNSTUCK
        return None

    def finish(self, job, where):
        """Claude is done. How big a fuss he makes depends on what it took."""
        n = (self.t - job["since"]) / 60 if job else 0
        m, record = self.memory, False
        if n >= 10:
            record, m.longest = 0 < m.longest < n, max(m.longest, n)
        if not job or n < 10 and job["steps"] < 40 and job["fails"] < 5:
            return self.cheer([f"All done{where}!"], 1)
        words = RECORD if record else PROUD if n >= 2 else PROUD[2:]
        self.cheer([w.format(where=where, n=round(n), k=job["steps"]) for w in words], 1)
        self.joy, self.festive = 1.0, 6.0
        if self.grounded():
            self.set("proud", 7)

    def long_haul(self):
        """During a long turn: remark on it now and then, and have some tea."""
        self.jobs = {k: j for k, j in self.jobs.items() if k in self.sessions}
        busy = [j for k, j in self.jobs.items() if self.sessions[k][0] in ("tool", "busy")]
        if not busy or self.mode not in WORKING or self.mode == "sip":
            return
        job = min(busy, key=lambda j: j["since"])
        minutes = (self.t - job["since"]) / 60
        mark = max((k for k in MARATHON if k <= minutes), default=0)
        if mark > job["told"]:
            job["told"] = mark
            self.next_sip = 0
            self.say(MARATHON[mark])
        if mark and self.t >= self.next_sip:
            self.next_sip = self.t + self.rng.uniform(240, 420)
            self.set("sip", 5)

    def work(self):
        """What the sessions add up to: "waiting", "tool", "busy" or None."""
        if not self.follow or self.nap:
            return None
        # A session that has been silent this long was probably closed.
        self.sessions = {k: s for k, s in self.sessions.items() if self.t - s[2] < 1200}
        self.agents = {k: a for k, a in self.agents.items() if self.t - a[1] < 1200}
        states = [s[0] for s in self.sessions.values()]
        if self.agents:
            states.append("agents")
        return next((w for w in ("waiting", "agents", "tool", "busy") if w in states), None)

    def crew(self, dt):
        """Keep one mini Clawd per subagent, each heading for its place."""
        known = {m["id"] for m in self.minis if not m["left"]}
        for i in self.agents:
            if i not in known:
                used = [m["color"] for m in self.minis]
                fewest = min(map(used.count, MINI_COLORS))
                color = self.rng.choice([k for k in MINI_COLORS if used.count(k) == fewest])
                self.minis.append({"id": i, "color": color, "x": 0.0, "y": -20.0, "rot": 0.0,
                                   "size": 0.0, "back": False, "left": False, "bye": 0.9})
        for m in self.minis:
            m["left"] = m["id"] not in self.agents
            if m["left"]:                  # a wave and a hop before it goes
                m["bye"] -= dt
                m["back"], m["rot"] = False, 0.0
            on = m["bye"] > 0 and self.grounded() if m["left"] else self.mode == "watch"
            m["size"] = approach(m["size"], 1 if on else 0, 11, dt)
        self.minis = [m for m in self.minis if not (m["left"] and m["size"] < 0.05)]

        here = [m for m in self.minis if not m["left"]]
        n = len(here)
        level = min(n, 6)
        if level != self.level:
            self.level, self.level_since = level, self.t
        if not n:
            self.greeted_level = 0
        elif self.mode == "watch" and level > self.greeted_level and self.t - self.level_since > 0.8:
            self.greeted_level = level     # wait for the count to settle before remarking
            self.say(MEET[trait(here[0])] + CREW[1] if level == 1 else CREW[level])
        for i, m in enumerate(here):
            rot, back = 0.0, False
            if level == 1:
                x, y = 66 * self.side, 0
            elif level == 2:
                x, y = (-66, 66)[i], 0
            elif level == 3:                # a choir, bouncing in turn
                x, y = (62 + 40 * i) * self.side, -8 * max(0, math.sin(self.t * 7 - i * 1.1))
            elif level == 4:                # juggled
                a = self.t * 3.2 + i * math.tau / 4
                x, y, rot = 48 * math.cos(a), -106 - self.tall + 36 * math.sin(a), math.degrees(a) % 360
            elif level == 5:                # a tower that sways more the higher it gets
                x, y = math.sin(self.t * 1.9) * (i + 1) ** 2 * 0.9, -56 - self.tall - 22 * i
            else:                           # rings around him
                a = self.t * 2.3 + i * math.tau / n
                x, y, back = 116 * math.cos(a), -6 + 6 * math.sin(a), math.sin(a) < 0
            m["x"] = approach(m["x"], x, 16, dt)
            m["y"] = approach(m["y"], y, 16, dt)
            m["rot"], m["back"] = rot, back

    @property
    def sipping(self):
        """How far the cup is raised, from 0 to 1: up for a good second in the middle."""
        return min(1, max(0, 1.6 - abs(self.timer - 2.5)))

    @property
    def side(self):
        """Which side of him has more room on the screen."""
        return 1 if self.x < (self.area[0] + self.area[2]) / 2 else -1

    # -- time passing

    def tick(self, dt):
        self.t += dt
        self.timer -= dt
        self.words_left -= dt
        self.happy -= dt
        self.rubbed = max(0.0, self.rubbed - 90 * dt)
        self.feel(dt)
        self.scan -= dt
        if self.scan <= 0:
            self.scan = 0.2
            self.wins = self.desk.windows()
            self.outfit = calendar.outfit(self.memory.clock(), self.memory.met,
                                          self.mode == "sleep") if self.memory.dress else []
            if self.memory.dress and any(j["streak"] >= 3 for j in self.jobs.values()):
                self.outfit.append("headband")
            self.long_haul()
            self.hidden = self.mode != "drag" and self.desk.fullscreen_app(self.x, self.y - 10)
            if self.grounded():
                self.area = self.desk.work_area(self.x, self.y - 10)
            for toy in (self.ball, self.snack):
                if toy and toy.resting:    # the taskbar or the screen may have changed
                    toy.area = self.desk.work_area(toy.x, toy.y - 10)
            self.survey()
        cursor = self.desk.cursor()
        idle = self.desk.idle_seconds()
        self.save_in -= dt
        if self.save_in <= 0:
            self.save_in = 60.0
            if self.greeted and idle < 60 and self.memory.new_day():
                self.greet()          # he was up all night, or you left him running
                self.part = calendar.part(self.memory.clock().hour)
            elif self.greeted and idle < 60:
                self.notice_time()
            self.remember()

        if self.grab:
            self.drag(cursor, dt)
        elif self.mode == "air":
            self.fly(dt)
        else:
            self.stand()
            if self.grounded():
                self.live(dt, idle)
        self.hold(dt, cursor)
        ball = self.ball
        if ball and ball.holder != "clawd" and not ball.resting:
            cursor = ball.x, ball.y - ball.r       # hard to look away from
        self.animate(dt, cursor)

    def drag(self, cursor, dt):
        g = self.grab
        if not g[4] and math.hypot(cursor[0] - g[0], cursor[1] - g[1]) > 5 * self.s:
            g[4] = True
            self.nap = False
            self.support = None
            self.set("drag")
        if g[4]:
            nx, ny = cursor[0] + g[2], cursor[1] + g[3]
            self.vx = approach(self.vx, (nx - self.x) / dt, 18, dt)
            self.vy = approach(self.vy, (ny - self.y) / dt, 18, dt)
            self.x, self.y = nx, ny

    def fly(self, dt):
        old = self.y
        self.x += self.vx * dt
        self.y += (self.vy + self.gravity * dt / 2) * dt       # exact at any frame rate
        self.vy += self.gravity * dt
        left, right = self.area[0] + 44 * self.s, self.area[2] - 44 * self.s
        if not left <= self.x <= right:
            self.x = min(max(self.x, left), right)
            self.vx *= -0.45
        if self.vy <= 0:
            return
        for i, hwnd, r in self.ledges():
            if r[1] >= self.aim - 2 and old <= r[1] + 1 and self.y >= r[1] and r[0] < self.x < r[2] \
                    and self.clear_at(i, self.x, r[1]):
                return self.land(r[1], (hwnd, r))
        if self.y >= self.area[3]:
            self.land(self.area[3], None)

    def land(self, y, support):
        hard = self.vy > 1500 * self.s
        self.squash_v = min(self.vy / self.s / 110, 13)
        self.y, self.support, self.aim = y, support, -math.inf
        self.vx = self.vy = 0.0
        self.set("idle", self.rng.uniform(1, 2.5))
        tossed, self.tossed = self.tossed, False
        if tossed:                    # the first one is fun
            self.memory.throws += 1
            self.joy = min(1.0, self.joy + 0.3)
            self.sore = min(1.0, self.sore + 0.32)
            before = self.mood
            self.judge()
            if self.bash(self.x, self.y):
                self.placed = False
                return
            if self.mood == "grumpy":
                self.joy = 0.0
                self.memory.warm(-0.02)
                return self.say(CROSS, 1 if before != "grumpy" else 0.6)
        elif self.greeted and not support and self.placed:
            self.memory.like_spot(self.spot())
        self.placed = False
        if not self.greeted:
            self.greeted = True
            self.greet()
        elif hard:
            self.say(THUMP, 0.5)
        elif support:
            self.say(PERCHED, 0.25)

    def stand(self):
        """Ride along with the window underfoot, or notice that it has gone."""
        if not self.support:
            if abs(self.y - self.area[3]) > 1:
                self.fall()
            return
        hwnd, old = self.support
        r = self.desk.rect(hwnd)
        if not r:
            return self.fall()
        self.x += r[0] - old[0]
        self.y = r[1]
        self.support = (hwnd, r)
        index = next((i for i, w in enumerate(self.wins) if w[0] == hwnd), None)
        if index is None or not r[0] <= self.x <= r[2] or \
                r[1] <= self.area[1] + 100 * self.s or not self.clear_at(index, self.x, r[1]):
            self.fall()

    def live(self, dt, idle):
        work = self.work()
        if self.mode == "sleep":
            dozing = self.doze
            if work or (not self.nap and idle < 1.5 and not (dozing and self.mood == "sleepy")):
                self.set("idle", 0 if work else 3)
                self.squash_v = -4
                self.say(RESTED if dozing else BACK, 0 if work else 0.7)
            return
        if self.mode == "trip" and self.timer > 0 and work not in ("waiting", "agents"):
            return self.tumble(dt)
        if work:                          # work first: toys and snacks wait until it is done
            if self.errand in TOY_ERRANDS or self.mode == "eat":
                self.set("idle", 0.5)
        elif not (self.mode == "proud" and self.timer > 0) and self.play(dt):
            return
        if work in ("tool", "busy") and self.keep_building(dt):
            return
        if work and (self.happy <= 0 or work in ("waiting", "agents")):
            room = 135 * self.s
            if work == "agents" and not (self.support or self.stay) and \
                    not self.area[0] + room <= self.x <= self.area[2] - room:
                self.facing = self.side       # step away from the edge to fit everyone in
                self.mode, self.errand = "walk", None
                return self.walk(dt)
            pose = {"waiting": "alert", "agents": "watch", "tool": self.craft,
                    "busy": self.craft if self.t < self.craft_until else "think"}[work]
            if self.mode != "sip":        # his own pastimes can wait
                self.timer = min(self.timer, 1.5)
            settled = self.mode in WORKING and self.timer > 0
            if self.mode != pose and (work in ("waiting", "agents") or not settled):
                self.set(pose, 1.5)       # long enough that quick steps don't flicker
            return
        if self.mode in ("alert", "watch"):
            self.set("idle", 1)
        if self.nap or (idle > 180 and not work):
            self.words_left = 0
            return self.set("sleep")

        self.flurry -= dt
        if self.flurry <= 0:
            self.flurry = self.rng.uniform(1200, 2400)
            self.festive = 15.0
        self.zoomies -= dt
        if self.zoomies <= 0:             # a burst of energy, for no reason at all
            self.zoomies = self.rng.uniform(900, 2400)
            if self.energy > 0.5:
                self.joy = 1.0
        self.chat -= dt
        if self.chat <= 0:
            self.chat = self.rng.uniform(150, 420)
            now = self.memory.clock()
            late = calendar.part(now.hour) == "night"
            self.say(LATE if late and self.rng.random() < 0.5 else
                     MUSINGS + calendar.SEASONS[calendar.season(now)])

        if self.mode == "walk":
            self.walk(dt)
            if self.mode == "sleep":            # reached his bed
                return
        if self.timer <= 0 and self.grounded():
            if self.mode == "fish":
                odds = [c[0] for c in CATCHES.values()]
                self.reel_in(self.rng.choices(list(CATCHES), odds)[0])
            elif self.mode == "build":
                self.add_piece()
            elif self.mode == "peek":
                self.set("idle", 2)
                self.say(BOO, 0.4)
            elif self.mode in ("idle", "walk") and self.rng.random() < 0.3:
                self.set("idle", self.rng.uniform(1, 3))
            else:
                self.choose()

    def walk(self, dt):
        r = self.support[1] if self.support else self.area
        m = (30 if self.support else 46) * self.s
        pace = {"ball": 3.2, "snack": 2.0, "give": 1.8}.get(self.errand) or \
            {"playful": 2.0, "sleepy": 0.7}.get(self.mood, 1)
        if self.errand:
            goal = max(min(self.destination(), r[2] - m), r[0] + m)
            if abs(goal - self.x) <= 6 * self.s:
                return self.arrived()
            self.facing = 1 if goal > self.x else -1
        self.x += self.facing * 46 * pace * self.s * dt
        self.step += dt * 9 * pace
        clumsy = 0.03 if self.errand == "ball" else \
            0.004 if not self.errand and self.mood in ("content", "playful") else 0
        if clumsy and self.rng.random() < clumsy * dt:
            return self.trip()
        if self.errand:
            return
        past = self.x < r[0] + m if self.facing < 0 else self.x > r[2] - m
        if past:
            if self.support and self.rng.random() < 0.35:
                self.vx, self.vy = self.facing * 150 * self.s, -330 * self.s
                self.support = None
                self.set("air")
            else:
                self.facing *= -1

    def animate(self, dt, cursor):
        self.crew(dt)
        level = self.level if self.mode == "watch" else 0
        if level >= 5:
            self.step += dt * (6 if level == 5 else 19)
        self.squash_v += (-190 * self.squash - 13 * self.squash_v) * dt
        self.squash = min(max(self.squash + self.squash_v * dt, -0.3), 0.38)
        lean = {"drag": min(max(self.vx / self.s / 35, -30), 30),
                "air": min(max(self.vx / self.s / 40, -20), 20),
                "walk": 3 * self.facing}.get(self.mode, 0)
        self.rot = approach(self.rot, lean, 10, dt)
        low = {"sleep": 2, "type": 1, "read": 0.8, "proud": -0.5, "fish": 1, "trip": 1.6, "sulk": 1, "stretch": -0.6}.get(
            self.mode, 0.5 if self.mood == "sleepy" and self.mode == "idle" else 0)
        self.droop = approach(self.droop, low, 6, dt)
        for i in (0, 1):
            up = 0.0
            if self.mode in ("air", "drag"):
                up = 2 + 0.5 * math.sin(self.t * 14 + i * math.pi)
            elif self.happy > 0 and self.mode not in ("sleep", "proud"):
                up = 1.5 + math.sin(self.t * 13)
            elif self.errand == "give":     # the ball is up there
                up = 2.4
            elif self.mode == "eat":
                up = 0.8 * (math.sin(self.t * 12 + i * math.pi) > 0)
            elif self.mode in ("fish", "catch"):
                up = (0.6 if self.mode == "fish" else 1.8) * ((i == 1) == (self.facing > 0))
            elif self.mode == "build":
                up = 2 * abs(math.sin(self.t * 8)) * ((i == 1) == (self.facing > 0))
            elif self.mode == "stretch":
                up = 2.6
            elif self.mode == "hop":
                up = 1.4 + math.sin(self.t * 12 + i * math.pi)
            elif self.mode == "alert":
                up = (2 + math.sin(self.t * 11)) if i == 1 else 0
            elif level == 2:                # a hand up for whichever one he is watching
                up = 1.2 * ((math.sin(self.t * 1.6) > 0) == (i == 1))
            elif level == 3:                # conducting
                up = 1.2 + 1.2 * math.sin(self.t * 7 + i * math.pi)
            elif level == 4:
                up = 1.5 + 0.8 * math.sin(self.t * 12.8 + i * math.pi)
            elif level == 5:                # arms out for balance
                up = 0.6 + 0.9 * math.sin(self.t * 1.9 + i * math.pi)
            elif level == 6:
                up = 1.4 + 1.4 * math.sin(self.t * 21 + i * 2)
            elif self.mode == "proud":      # holding up the cup
                up = 2.8
            elif self.mode == "read":
                up = -0.6
            elif self.mode == "spy":
                up = 1.2 * ((i == 1) == (self.facing > 0))
            elif self.mode == "sip":
                up = self.sipping * ((i == 1) == (self.facing > 0))
            elif self.mode == "type":
                up = 0.6 * (math.sin(self.t * 19 + i * math.pi) > 0)
            elif self.mode == "think" and i == 1:
                up = 1.5
            elif self.mode == "walk":
                up = 0.35 * math.sin(self.step + i * math.pi)
            self.arms[i] = approach(self.arms[i], up, 22, dt)

        ex, ey = cursor[0] - self.x, cursor[1] - (self.y - 35 * self.s)
        dist = math.hypot(ex, ey) or 1
        pull = min(dist / (120 * self.s), 1)
        lx, ly = ex / dist * pull, ey / dist * pull
        if self.mode == "walk":
            lx, ly = self.facing, 0.1
        elif self.mode == "sleep":
            lx = ly = 0
        elif self.mode == "read":           # along the line, then back to the next
            lx, ly = self.t * 0.8 % 1 * 2.4 - 1.2, 1
        elif self.mode in ("spy", "sip"):
            lx, ly = self.facing, 0
        elif self.mode == "type":
            lx, ly = math.sin(self.t * 1.6) * 0.6, 0.5
        elif self.mode == "eat":
            lx, ly = self.facing, 0.6
        elif self.mode == "think":
            lx, ly = 0.55 * self.facing, -0.9
        elif self.mood == "grumpy" and self.mode in ("idle", "sulk"):
            lx, ly = -math.copysign(1, ex), 0.6       # anywhere but at you
        if level:
            lx, ly = {1: (self.side, 0.6), 2: (math.copysign(1, math.sin(self.t * 1.6)), 0.3),
                      3: (self.side, 0), 4: (math.cos(self.t * 6.4), -1),
                      5: (math.sin(self.t * 1.9), -1),
                      6: (math.copysign(1, math.sin(self.t * 8)), math.sin(self.t * 5))}[level]
        if self.mode == "fish":
            lx, ly = self.facing, 0.8
        elif self.mode in ("catch", "build"):
            lx, ly = self.facing, -0.2 if self.mode == "catch" else 0.5
        self.look[0] = approach(self.look[0], lx, 9, dt)
        self.look[1] = approach(self.look[1], ly, 9, dt)

        hide = 0.0
        if self.mode == "peek" and self.timer > 0.5:      # out of sight if you come close
            hide = 9 + self.tall * self.s / self.px if dist < 170 * self.s else 4.8
        self.duck = approach(self.duck, hide, 7, dt) if self.support else 0.0

        self.blink -= dt
        if self.blink < -0.13:
            self.blink = self.rng.uniform(1.8, 5.5)

        self.bit_timer -= dt
        if self.bit_timer <= 0:
            if self.mode == "sleep":
                self.bits.append([18, -50, 0.0, "z"])
                self.bit_timer = 1.5
            elif self.mode == "build":
                self.bits.append([40 * self.facing + self.rng.uniform(-8, 8), -16, 0.0, "crumb"])
                self.bit_timer = 0.39
            elif self.mode == "eat":
                self.bits.append([30 * self.facing + self.rng.uniform(-8, 8), -22, 0.0, "crumb"])
                self.bit_timer = 0.25
            elif self.mode == "sip":
                self.bits.append([44 * self.facing, -38, 0.0, "steam"])
                self.bit_timer = 0.5
            elif self.mode == "sulk":
                self.bits.append([self.rng.choice((-26, 26)), -60, 0.0, "puff"])
                self.bit_timer = 2.4
            elif self.mode == "hop":
                self.bits.append([self.rng.uniform(-30, 30), -62, 0.0, "note"])
                self.bit_timer = 0.6
            elif self.happy > 0.5:
                self.bits.append([self.rng.uniform(-28, 28), -62, 0.0, "heart"])
                self.bit_timer = 0.3
            elif level >= 5:
                way = self.rng.choice((-1, 1))
                self.bits.append([way * 24, -52, 0.0, "drop"])
                self.bit_timer = 0.9 if level == 5 else 0.28
        self.festive -= dt
        self.effect_timer -= dt
        if self.festive > 0 and self.effect_timer <= 0:
            kind = calendar.effect(self.memory.clock(), self.memory.met)
            if kind:
                x, y = self.rng.uniform(-130, 130), -200
                if kind == "confetti":
                    x, y = self.rng.uniform(-30, 30), -70
                elif kind == "bat":
                    x, y = self.rng.uniform(-90, 90), -50
                self.bits.append([x, y, 0.0, kind])
            self.effect_timer = {"flake": 0.22, "confetti": 0.09}.get(kind, 0.6)
        for b in self.bits:
            b[2] += dt
        self.bits = [b for b in self.bits if b[2] < (4 if b[3] == "flake" else 2.2)]

    # -- looks

    def box(self, c, x, y, w, h, color):
        """A rectangle in mascot pixels, snapped to the screen's so it stays crisp."""
        x0, y0 = round(x * self.px), round(y * self.px)
        c.rect(x0, y0, round((x + w) * self.px) - x0, round((y + h) * self.px) - y0, color)

    def glyph(self, c, name, x, y, size, color):
        for row, line in enumerate(GLYPHS[name]):
            for col, dot in enumerate(line):
                if dot == "#":
                    c.rect(round(x) + col * size, round(y) + row * size, size, size, color)

    def draw(self, c):
        ox, oy = c.w // 2, c.h - round(FOOT * self.s)
        if self.mode == "alert" and self.t % 2 < 1:       # two little hops, then a rest
            oy -= round(abs(math.sin(self.t % 2 * math.tau)) * self.px)
        elif self.mode == "hop":
            oy -= round(abs(math.sin(self.t * 6)) * 2 * self.px)
        loose = self.mode in ("air", "drag")
        turn = self.rot
        rolling = self.mode == "trip" and self.timer > 1.25
        if rolling:                                       # one somersault
            part = min(1, (1.9 - self.timer) / 0.65)
            loose, turn = True, 360 * part * self.facing
            oy -= round(math.sin(part * math.pi) * 3 * self.px)
        c.clear()
        for m in self.minis:
            if m["back"]:
                self.draw_mini(c, ox, oy, m)

        # Held or falling, it swings about its middle rather than its feet.
        lift = 4 if loose else 0
        if self.in_bed:                    # a cushion, with him sunk into the middle
            c.place(ox, oy, 1)
            self.box(c, -7.5, -1.5, 15, 1.5, BED)
            for x in (-8, 6):
                self.box(c, x, -2.5, 2, 2.5, BED)
            self.box(c, -7.5, -0.4, 15, 0.4, BED_EDGE)
        hidden = round(self.duck * self.px)
        c.place(ox, oy - lift * self.px + hidden, 1, rot=turn if loose else 0)
        breath = 0.14 * (math.sin(self.t * (1.6 if self.mode == "sleep" else 2.8)) > 0.2)
        sink = min(max(self.droop + self.squash * 6 + breath, -0.7), 2)
        level = self.level if self.mode == "watch" else 0
        if level == 1:
            sink += 0.3 * (math.sin(self.t * 3) > 0.6)      # an approving nod
        if self.mode == "walk" or level == 6:
            sink = 0.3 * (math.sin(self.step * 2) > 0)
        floor, top = lift, lift - 8 + sink

        self.draw_legs(c, top + 5, floor)
        self.box(c, -4, top, 8, 6, CLAY)
        for i, x in enumerate((-6, 3)):
            self.box(c, x, top + 2 - self.arms[i], 3, 2, CLAY)
        self.draw_eyes(c, top)
        for name in self.outfit:
            for x, y, w, h, color in calendar.CLOTHES[name]:
                self.box(c, x, top + y, w, h, color)
        if level == 3:                                      # the baton
            i = 1 if self.side > 0 else 0
            self.box(c, 5.6 * self.side - 0.2, top - 1.2 - self.arms[i], 0.4, 3.4, 0xFFC98F3C)
        self.draw_props(c, top, floor)
        if self.mode == "type":
            self.box(c, -2.75, floor - 3.5, 5.5, 3.5, LID)
            self.box(c, -3.25, floor - 0.5, 6.5, 0.5, LID_EDGE)
            self.box(c, -0.5, floor - 2.4, 1, 1, CREAM)

        c.place(ox, oy, 1)
        if hidden:
            c.erase(-c.w, 0, 2 * c.w, c.h)                # the part behind the window
            if 1 < self.duck < 7:
                for x in (-4.6, 3):                       # holding on to the edge
                    self.box(c, x, -0.5, 1.6, 1, CLAY)
        if self.mode in ("fish", "catch"):
            self.draw_rod(c, top)
        elif self.mode == "build":
            hand = top + 1.2 - self.arms[1 if self.facing > 0 else 0]
            self.box(c, 5.6 * self.facing - 0.25, hand - 1.2, 0.5, 2.6, 0xFF8A5F3C)
            self.box(c, 5.6 * self.facing - 0.9, hand - 2, 1.8, 1, LID_EDGE)
        elif self.mode == "trip" and not rolling:         # seeing stars
            for i in range(3):
                a = self.t * 5 + i * math.tau / 3
                self.glyph(c, "star", math.cos(a) * 30 * self.s - 5 * self.s,
                           (top - 1.6) * self.px - (self.tall + 6 - 5 * math.sin(a)) * self.s,
                           max(1, round(1.6 * self.s)), 0xFFDDB15C)
        c.place(ox, oy - round(self.tall * self.s), 1)
        if self.mode == "think":
            for i in range(int(self.t * 2.5) % 4):
                self.box(c, -1.75 + i * 1.5, -10, 0.6, 0.6, CLAY)
        if self.mode == "alert" and self.words_left <= 0:
            self.box(c, -0.5, -12.5, 1, 2, CLAY)
            self.box(c, -0.5, -10, 1, 1, CLAY)
        for m in self.minis:
            if not m["back"]:
                self.draw_mini(c, ox, oy, m)
        c.place(ox, oy, 1)
        self.draw_bits(c)
        if level == 6 and self.words_left <= 0:
            label = f"x{len(self.agents)}"
            c.place(ox, oy, self.s)
            w, h = c.measure(label, 14, 100)
            h += self.tall
            c.round_rect(-w / 2 - 6, -76 - h, w + 12, h + 4 - self.tall, 8, CREAM, LINE, 1.2)
            c.text(label, -w / 2, -74 - h, w + 4, h + 4, 14, INK)
        if self.words_left > 0:
            c.place(ox, oy, self.s)
            self.draw_bubble(c)

    def draw_props(self, c, top, floor):
        """What he holds while Claude works, and the cup he gets for it."""
        f = self.facing

        def box(x, y, w, h, color):        # x counts from the middle to the side he faces
            self.box(c, x if f > 0 else -x - w, y, w, h, color)

        if self.mode == "read":
            box(-3.4, floor - 3.6, 6.8, 2.9, 0xFF7A4F6D)
            for x in (-3.1, 0.15):
                box(x, floor - 3.8, 2.95, 2.7, CREAM)
                for line in (0.5, 1.2, 1.9):
                    box(x + 0.4, floor - 3.8 + line, 2.1, 0.25, 0xFFC9BFAE)
            turn = self.t % 2.5 / 0.5      # and now and then a page goes over
            if turn < 1:
                box(2.4 - 4.8 * turn, floor - 4.3, 0.7, 3, WHITE)
        elif self.mode == "spy":
            box(3.2, top + 0.9, 2.6, 1.2, 0xFF8A5F3C)
            box(5.8, top + 0.7, 2.4, 1.6, 0xFFC98F3C)
            box(8.2, top + 0.5, 0.7, 2, 0xFF8A5F3C)
        elif self.mode == "sip":
            hand = top + 2 - self.arms[1 if f > 0 else 0]
            x = 5.6 - 1.8 * self.sipping
            box(x, hand - 0.8, 2, 2, WHITE)
            box(x + 2, hand - 0.4, 0.6, 1.1, WHITE)
            box(x + 0.2, hand - 0.8, 1.6, 0.4, 0xFF9C6B3F)
        elif self.mode == "proud":
            up = top - 4.2 - self.tall * self.s / self.px
            gold, dark = 0xFFE8C26A, 0xFFC49A3C
            box(-1.7, up, 3.4, 1.9, gold)
            box(-2.6, up + 0.3, 0.9, 1.1, dark)
            box(1.7, up + 0.3, 0.9, 1.1, dark)
            box(-1, up + 1.9, 2, 0.5, gold)
            box(-0.4, up + 2.4, 0.8, 0.8, dark)
            box(-1.3, up + 3.2, 2.6, 0.7, dark)

    def draw_rod(self, c, top):
        """The fishing rod, its line, and whatever is on it."""
        f, u = self.facing, self.px
        hand = top + 3 - self.arms[1 if f > 0 else 0]
        tip_x, tip_y = 9.5 * f * u, (hand - 7) * u
        depth = 9 * u + math.sin(self.t * 1.7) * 0.5 * u
        if self.mode == "catch":           # up it comes
            depth = approach(depth, tip_y + 4 * u, 5, 2.6 - self.timer)
        elif self.timer < 0.8:             # a bite!
            depth += abs(math.sin(self.t * 16)) * u
        c.curve(5 * f * u, hand * u, 7 * f * u, tip_y - 0.5 * u, tip_x, tip_y,
                max(1.5, 0.35 * u), 0xFF8A5F3C)
        c.curve(tip_x, tip_y, tip_x, (tip_y + depth) / 2, tip_x, depth, max(1, self.s), 0xFF9AA5AD)
        if self.mode == "fish":
            c.rect(round(tip_x - 0.4 * u), round(depth), round(0.8 * u), round(0.4 * u), 0xFFC0392B)
            c.rect(round(tip_x - 0.4 * u), round(depth + 0.4 * u), round(0.8 * u), round(0.4 * u), CREAM)
        elif self.hooked and not (self.hooked == "cookie" and self.snack):
            size = max(1, round(2.5 * self.s))
            wide = len(GLYPHS[self.hooked][0]) * size
            self.glyph(c, self.hooked, tip_x - wide / 2, depth, size,
                       0xFF000000 | CATCHES[self.hooked][1])

    def draw_mini(self, c, ox, oy, m):
        """A helper: the same creature in small, with feet at (x, y)."""
        if m["size"] < 0.05:
            return
        px, mine = max(1, round(3 * self.s)), MINI_COLORS.index(m["color"])
        beat, kind = self.t * 9 + mine * 1.3, trait(m)
        calm = self.level <= 3 and not m["left"]          # room for some character
        x, y, rot, down = m["x"], m["y"], m["rot"], 0
        if m["left"]:
            y -= 14 * abs(math.sin((0.9 - m["bye"]) * math.pi * 2.2))
        elif calm and kind == "eager":
            y -= 7 * abs(math.sin(self.t * 8))
        elif calm and kind == "show-off" and self.t % 5 < 0.6:
            rot, y = self.t % 5 / 0.6 * 360, y - 16 * math.sin(self.t % 5 / 0.6 * math.pi)
        elif calm and kind == "clumsy":
            over = min(1, max(0, 1.2 - abs(self.t % 6 - 3)) * 4)
            rot = 80 * over if over else 5 * math.sin(self.t * 5)
            y -= 5 * over                                 # its arms are longer than its legs
        elif calm and kind == "shy":                      # hides behind its laptop
            down = 2.2 if math.hypot(self.desk.cursor()[0] - self.x - x * self.s,
                                     self.desk.cursor()[1] - self.y) < 130 * self.s else 0.8
        asleep = calm and kind == "sleepy" and self.t % 9 < 6.5
        if asleep:
            beat, down = 0, 1
        c.place(ox + round(x * self.s), oy + round(y * self.s) - 4 * px, m["size"], rot=rot)

        def box(x, y, w, h, color=m["color"]):
            c.rect(round(x * px), round((y + 4) * px), round(w * px), round(h * px), color)

        running = self.level in (4, 6)
        for i, x in enumerate(LEGS):
            if down < 2:
                box(x, -2 + down, 1, 2 - down - (running and not down and math.sin(beat * 2 + i * math.pi) > 0))
        box(-4, -8 + down, 8, 6)
        up = 3 if m["left"] else {3: 2, 4: 2, 5: 0.5}.get(self.level, 0) * (not asleep) - down
        box(-6, -6 - up - (math.sin(beat * 2) > 0), 2, 2)
        box(4, -6 - up - (math.sin(beat * 2) < 0), 2, 2)
        for x in EYES:
            if asleep or (self.t + mine * 0.7) % 3.1 < 0.12:
                box(x, -6.4 + down, 1, 0.4, EYE)
            else:
                box(x, -7 + down, 1, 1, EYE)
        if kind == "bookish":               # glasses
            for x in (-3.7, 1.3):
                for bx, by, bw, bh in ((0, 0, 2.4, 0.4), (0, 2, 2.4, 0.4), (0, 0, 0.4, 2.4), (2, 0, 0.4, 2.4)):
                    box(x + bx, -7.7 + by, bw, bh, INK)
            box(-1.3, -6.8, 2.6, 0.4, INK)
        if asleep:
            for i in range(3):
                age = (self.t * 0.6 + i / 3) % 1
                box(4 + age * 4, -9 - age * 6, 1, 1, int(255 * (1 - age)) << 24 | SNOOZE)
        if self.level <= 2 and not m["left"]:       # hard at work
            box(-3, -3, 6, 3, LID)
            box(-0.5, -2, 1, 1, CREAM)

    def draw_legs(self, c, hip, floor):
        for i, x in enumerate(LEGS):
            foot = floor
            if self.mode == "walk" or self.mode == "watch" and self.level >= 5:   # diagonal pairs take turns
                foot -= 0.9 * max(0, math.sin(self.step + (i % 2) * math.pi))
            elif self.mode == "drag":
                foot += 0.5 * math.sin(self.t * 12 + i * 1.7)
            if foot > hip:
                self.box(c, x, hip, 1, foot - hip, CLAY)

    def draw_eyes(self, c, top):
        # Glances are half a pixel at most, so the face always stays Clawd's.
        dx, dy = round(self.look[0]) / 2, round(self.look[1]) / 2
        for side, x in enumerate(EYES):
            x, y = x + dx, top + 1 + dy
            if self.mode in ("sleep", "stretch", "trip") or (self.blink < 0 and self.happy <= 0):
                self.box(c, x, y + 0.6, 1, 0.3, EYE)
            elif self.happy > 0:              # > <
                way, u = (1 if side == 0 else -1), self.px
                mid = (EYES[side] + 0.5) * u
                pts = [(-.65, -.75), (.65, -.2), (.65, .2), (-.65, .75), (-.65, .3), (.05, 0),
                       (-.65, -.3)]
                c.poly([(mid + px * way * u, (top + 1.9 + py) * u) for px, py in pts], EYE)
            elif self.mood == "grumpy":       # brows down towards the middle
                u, high, low = self.px, y + 0.05, y + 0.6
                left, right = (high, low) if side == 0 else (low, high)
                c.poly([(x * u, left * u), ((x + 1) * u, right * u),
                        ((x + 1) * u, (y + 1) * u), (x * u, (y + 1) * u)], EYE)
            elif self.mood == "sleepy":
                self.box(c, x, y + 0.45, 1, 0.55, EYE)
            else:
                self.box(c, x, y, 1, 1, EYE)

    def draw_bits(self, c):
        for x, y, age, kind in self.bits:
            if kind == "drop":                # flung off sideways, then falls
                fade = int(255 * min(1, max(0, (0.8 - age) * 4)))
                self.glyph(c, kind, (x + math.copysign(45, x) * age) * self.s,
                           (y - 45 * age + 110 * age * age) * self.s, max(1, round(2 * self.s)),
                           fade << 24 | 0x6FA8CF)
                continue
            if kind == "flake":
                fade = int(235 * min(1, age * 3, 4 - age))
                self.glyph(c, kind, (x + math.sin(age * 2 + x) * 9) * self.s,
                           min(y + 48 * age, -4) * self.s, max(1, round(1.5 * self.s)),
                           fade << 24 | 0xA9CBE6)
                continue
            if kind == "confetti":
                fade = int(255 * min(1, (2.2 - age) * 2))
                self.glyph(c, kind, x * (1 + age * 1.8) * self.s,
                           min(y - 130 * age + 150 * age * age, -4) * self.s,
                           max(1, round(2 * self.s)),
                           fade << 24 | CONFETTI[int(abs(x) * 7) % len(CONFETTI)])
                continue
            if kind == "bat":
                fade = int(255 * min(1, age * 5, (2.2 - age) * 1.4))
                self.glyph(c, kind, (x + math.sin(age * 5 + x) * 14) * self.s, (y - 70 * age) * self.s,
                           max(1, round(2 * self.s)), fade << 24 | INK & 0xFFFFFF)
                continue
            if kind == "crumb":
                fade = int(255 * min(1, max(0, (0.6 - age) * 5)))
                self.glyph(c, kind, (x + math.copysign(25, x) * age) * self.s,
                           min(y + 160 * age * age, -3) * self.s, max(1, round(self.s)),
                           fade << 24 | CRUMB)
                continue
            fade = int(255 * min(1, age * 5, (2.2 - age) * 1.4))
            x, y = x + math.sin(age * 3) * 4, y - age * 20
            if kind == "z":
                x += age * 9
            size = max(1, round((2.5 if kind == "z" else 2) * self.s))
            self.glyph(c, kind, x * self.s, y * self.s, size,
                       fade << 24 | {"heart": HEART, "note": TUNE}.get(kind, SNOOZE))

    def draw_bubble(self, c):
        w, h = c.measure(self.words, 13, 215)
        bw, bh, bottom = w + 18, h + 12, -76 - self.headroom
        # Slide sideways to stay on the screen.
        reach = VIEW_W / 2 - 4
        lo = max(-reach, (self.area[0] - self.x) / self.s + 4)
        hi = min(reach, (self.area[2] - self.x) / self.s - 4) - bw
        x = min(max(-bw / 2, lo), max(lo, hi))
        c.round_rect(x, bottom - bh, bw, bh, 10, CREAM, LINE, 1.2)
        c.poly([(-5, bottom - 1.2), (5, bottom - 1.2), (0, bottom + 6)], CREAM)
        c.curve(-5, bottom, -2.5, bottom + 3, 0, bottom + 6, 1.2, LINE)
        c.curve(5, bottom, 2.5, bottom + 3, 0, bottom + 6, 1.2, LINE)
        c.text(self.words, x + 9, bottom - bh + 6, w, h + 4, 13, INK)


# --------------------------------------------------------------- The window

class ToyWindow:
    """The little window a toy is drawn in. It is kept, hidden, between toys."""

    def __init__(self, size, style=0x08080088):
        self.canvas, self.shown, self.look = Canvas(size, size), False, None
        self.hwnd = user32.CreateWindowExW(style, "ClawdToy", "Toy", 0x80000000, 0, 0,
                                           size, size, None, None,
                                           kernel32.GetModuleHandleW(None), None)
        if not self.hwnd:
            raise C.WinError(C.get_last_error())

    def update(self, toy, visible):
        look = getattr(toy, "look", None)      # things that keep still say what they look like
        if toy and visible and (look is None or look != self.look):
            self.look = look
            toy.draw(self.canvas)
            present(self.hwnd, self.canvas, toy.x, toy.y - toy.r + self.canvas.h // 2)
        if self.shown != bool(toy and visible):
            self.shown = not self.shown
            user32.ShowWindow(self.hwnd, 4 if self.shown else 0)


def present(hwnd, c, x, y):
    """Show a canvas on screen, with the middle of its bottom edge at (x, y)."""
    gdip.GdipFlush(c.g, 1)
    pos = W.POINT(round(x) - c.w // 2, round(y) - c.h)
    user32.UpdateLayeredWindow(hwnd, None, C.byref(pos), C.byref(W.SIZE(c.w, c.h)),
                               c.dc, C.byref(W.POINT(0, 0)), 0, C.byref(BLEND(0, 0, 255, 1)), 2)


class App:
    def __init__(self):
        self.desk = Desktop()
        scale = user32.GetDpiForSystem() / 96
        self.pet = Pet(self.desk, scale, memory=Memory())
        self.canvas = Canvas(round(VIEW_W * scale / 2) * 2, round(VIEW_H * scale))
        self.proc = WNDPROC(self.handle)
        inst = kernel32.GetModuleHandleW(None)
        cls = WNDCLASS(proc=self.proc, instance=inst, name="ClaudeDesktopPet",
                       cursor=user32.LoadCursorW(None, P(32649)))
        user32.RegisterClassW(C.byref(cls))
        # Layered, always on top, not in the taskbar, never takes focus.
        self.hwnd = user32.CreateWindowExW(0x08080088, cls.name, "Claude", 0x80000000,
                                           0, 0, self.canvas.w, self.canvas.h,
                                           None, None, inst, None)
        if not self.hwnd:
            raise C.WinError(C.get_last_error())
        self.desk.own = self.hwnd
        self.toy_proc = WNDPROC(self.handle_toy)
        user32.RegisterClassW(C.byref(WNDCLASS(proc=self.toy_proc, instance=inst, name="ClawdToy",
                                               cursor=user32.LoadCursorW(None, P(32649)))))
        size = round(SIZE * scale / 2) * 2
        self.toys = {kind: ToyWindow(size) for kind in ("ball", "snack")}
        # Clicks go straight through his building, to whatever is behind it.
        self.site = ToyWindow(Site(scale).size, 0x080800A8)
        self.mouse = None
        self.shown = False
        self.frame = 0
        self.then = time.perf_counter()
        self.tick()
        user32.SetTimer(self.hwnd, P(1), 16, None)

    def tick(self):
        now = time.perf_counter()
        dt, self.then = min(max(now - self.then, 0.001), 0.05), now
        self.pet.tick(dt)
        self.frame += 1
        if self.pet.hidden == self.shown:
            self.shown = not self.pet.hidden
            user32.ShowWindow(self.hwnd, 4 if self.shown else 0)
        if self.shown and self.frame % 120 == 0:   # stay above other topmost windows
            windows = [self.site] + [self] + list(self.toys.values())       # back to front
            for hwnd in [w.hwnd for w in windows if w.shown]:
                user32.SetWindowPos(hwnd, W.HWND(-1), 0, 0, 0, 0, 0x13)
        # Asleep, a third of the frames is plenty.
        if self.shown and (self.pet.mode != "sleep" or self.frame % 3 == 0):
            self.paint()
        for kind, window in self.toys.items():
            self.show(window, getattr(self.pet, kind))
        self.show(self.site, self.pet.site)

    def show(self, window, thing):
        if thing and self.frame % 12 == 0 or not hasattr(window, "covered"):
            window.covered = bool(thing) and self.pet.covered(thing)
        window.update(thing, self.shown and not window.covered)

    def paint(self):
        c, p = self.canvas, self.pet
        p.draw(c)
        present(self.hwnd, c, p.x, p.y + round(FOOT * p.s))

    def menu(self):
        p, m = self.pet, user32.CreatePopupMenu()
        user32.AppendMenuW(m, 1, None, f"Feeling {p.mood}, day {p.memory.days} together")
        user32.AppendMenuW(m, 0x800, None, None)
        user32.AppendMenuW(m, 0, P(1), "Wake up" if p.mode == "sleep" else "Take a nap")
        user32.AppendMenuW(m, 8 if p.stay else 0, P(2), "Stay put")
        user32.AppendMenuW(m, 8 if p.quiet else 0, P(3), "No talking")
        user32.AppendMenuW(m, 8 if p.sound else 0, P(6), "Sounds")
        user32.AppendMenuW(m, 8 if p.memory.dress else 0, P(9), "Dress up")
        user32.AppendMenuW(m, 8 if p.memory.build else 0, P(10), "Build things")
        user32.AppendMenuW(m, 8 if p.follow else 0, P(5), "Follow Claude Code")
        user32.AppendMenuW(m, 0x800, None, None)
        user32.AppendMenuW(m, 8 if p.ball else 0, P(7), "Play ball")
        user32.AppendMenuW(m, 1 if p.snack else 0, P(8), "Give him a snack")
        user32.AppendMenuW(m, 0x800, None, None)
        user32.AppendMenuW(m, 0, P(4), "Bye for now")
        x, y = self.desk.cursor()
        user32.SetForegroundWindow(self.hwnd)   # so clicking elsewhere closes the menu
        pick = user32.TrackPopupMenu(m, 0x100, x, y, 0, self.hwnd, None)
        user32.DestroyMenu(m)
        if pick == 1:
            p.nap = p.mode != "sleep"
        elif pick == 2:
            p.stay = not p.stay
            if p.stay and p.mode == "walk":
                p.set("idle", 2)
        elif pick == 3:
            p.quiet = not p.quiet
            p.words_left = 0
        elif pick == 6:
            p.sound = not p.sound
        elif pick == 5:
            p.follow = not p.follow
        elif pick == 7:
            if p.ball:
                p.ball = None
            else:
                p.toss_in("ball")
        elif pick == 10:
            p.memory.build = not p.memory.build
            if p.mode == "build" or p.errand == "build":
                p.set("idle", 1)
        elif pick == 9:
            p.memory.dress = not p.memory.dress
        elif pick == 8:
            p.toss_in("snack")
        elif pick == 4:
            user32.DestroyWindow(self.hwnd)

    def receive(self, lp):
        d = C.cast(lp, C.POINTER(COPYDATA)).contents
        if d.kind == 0xC1A3D and d.data and d.size < 4096:
            try:
                note = json.loads(C.string_at(d.data, d.size))
            except ValueError:
                return
            if isinstance(note, dict):
                self.pet.hear(note)

    def handle_toy(self, hwnd, msg, wp, lp):
        try:
            # Messages also arrive while the windows are being made.
            toy = next((getattr(self.pet, kind) for kind, window in
                        getattr(self, "toys", {}).items() if window.hwnd == hwnd), None)
            if msg == 0x201 and toy:               # left button down
                user32.SetCapture(hwnd)
                toy.press(*self.desk.cursor())
                return 0
            if msg in (0x202, 0x215):              # left button up, or capture lost
                if toy:
                    toy.release(self.desk.work_area(*self.desk.cursor()))
                if msg == 0x202:
                    user32.ReleaseCapture()
                return 0
            if msg == 0x205:                       # right button up
                self.menu()
                return 0
            if msg == 0x21:                        # never activate on click
                return 3
        except Exception:
            crash()
        return user32.DefWindowProcW(hwnd, msg, wp, lp)

    def handle(self, hwnd, msg, wp, lp):
        try:
            if msg == 0x113:                       # timer
                self.tick()
                return 0
            if msg == 0x201:                       # left button down
                user32.SetCapture(hwnd)
                self.pet.press(*self.desk.cursor())
                return 0
            if msg == 0x202:                       # left button up
                self.pet.release()
                user32.ReleaseCapture()
                return 0
            if msg == 0x215:                       # capture lost
                self.pet.release()
                return 0
            if msg == 0x200:                       # mouse move
                x, y = self.desk.cursor()
                if self.mouse and not self.pet.grab:
                    d = math.hypot(x - self.mouse[0], y - self.mouse[1])
                    if d < 80 * self.pet.s:
                        self.pet.rub(d)
                self.mouse = (x, y)
                return 0
            if msg == 0x205:                       # right button up
                self.menu()
                return 0
            if msg == 0x4A:                        # a note from a Claude Code hook
                self.receive(lp)
                return 1
            if msg == 0x21:                        # never activate on click
                return 3
            if msg == 0x16 and wp:                 # Windows is shutting down
                self.pet.remember()
                return 0
            if msg == 2:                           # destroyed
                self.pet.remember()
                user32.PostQuitMessage(0)
                return 0
        except Exception:
            crash()
        return user32.DefWindowProcW(hwnd, msg, wp, lp)


def crash():
    home = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
    path = os.path.join(os.path.dirname(home), "claude_pet_error.log")
    with open(path, "w", encoding="utf-8") as f:
        traceback.print_exc(file=f)
    os._exit(1)


def main():
    user32.SetProcessDpiAwarenessContext(P(-4))
    mutex = kernel32.CreateMutexW(None, False, "ClaudeDesktopPet")
    if C.get_last_error() == 183:
        return      # one of me is enough
    app = App()
    msg = W.MSG()
    while user32.GetMessageW(C.byref(msg), None, 0, 0) > 0:
        user32.DispatchMessageW(C.byref(msg))
    del app, mutex


if __name__ == "__main__":
    try:
        main()
    except Exception:
        crash()
