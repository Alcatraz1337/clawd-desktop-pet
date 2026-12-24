"""Things for Clawd to play with. They fall, bounce and roll, and can be picked up."""
import math

COLORS = {"b": 0xFF5B8DB8, "y": 0xFFDDB15C, "d": 0xFFC98F3C, "o": 0xFF5A3A22}
ART = {
    "ball": ("..bbyy..", ".bbbyyy.", "bbbbyyyy", "bbbbyyyy",
             "yyyybbbb", "yyyybbbb", ".yyybbb.", "..yybb.."),
    "snack": ("..dddd..", ".doddod.", "dddddddd", "ddoddddo",
              "dddddodd", "dodddddd", ".dddodd.", "..dddd.."),
}
BOUNCE = {"ball": 0.62, "snack": 0.2}
SIZE = 60                        # size of a toy's window, before scaling


class Toy:
    def __init__(self, kind, x, y, scale, area):
        """x is its middle, y its bottom edge, area the screen it is on."""
        self.kind, self.s, self.area = kind, scale, area
        self.cell = max(1, round(3 * scale))
        self.r = self.cell * 4
        self.x, self.y = float(x), float(y)
        self.vx = self.vy = self.angle = 0.0
        self.holder = None       # None, "you" or "clawd"
        self.grab = (0, 0)
        self.thrown = False      # thrown by you, and not brought back yet
        self.bites = 0.0         # how much of it has been eaten, from 0 to 1

    @property
    def resting(self):
        return self.holder is None and self.y >= self.area[3] and not self.vx and not self.vy

    def press(self, x, y):
        self.holder, self.grab, self.thrown = "you", (self.x - x, self.y - y), False
        self.vx = self.vy = 0.0

    def release(self, area):
        if self.holder != "you":
            return
        self.holder, self.area = None, area
        cap = 2400 * self.s
        self.vx, self.vy = (min(max(v, -cap), cap) for v in (self.vx, self.vy))
        self.thrown = self.kind == "ball" and math.hypot(self.vx, self.vy) > 250 * self.s

    def tick(self, dt, cursor):
        if self.holder == "you":
            x, y = cursor[0] + self.grab[0], cursor[1] + self.grab[1]
            keep = math.exp(-18 * dt)
            self.vx = self.vx * keep + (x - self.x) / dt * (1 - keep)
            self.vy = self.vy * keep + (y - self.y) / dt * (1 - keep)
            self.x, self.y = x, y
        elif self.holder is None:
            self.fly(dt)

    def fly(self, dt):
        left, top, right, floor = self.area
        if self.y < floor or self.vy:
            self.vy += 1900 * self.s * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.angle = (self.angle + math.degrees(self.vx * dt / self.r)) % 360
        if not left + self.r <= self.x <= right - self.r:
            self.x = min(max(self.x, left + self.r), right - self.r)
            self.vx *= -0.7
        if self.y >= floor:
            self.y = floor
            self.vy *= -BOUNCE[self.kind]
            if abs(self.vy) < 90 * self.s:
                self.vy = 0.0
            self.vx *= math.exp(-(1.1 if self.kind == "ball" else 6) * dt)
            if abs(self.vx) < 12 * self.s:
                self.vx = 0.0

    def draw(self, c):
        c.clear()
        c.place(c.w // 2, c.h // 2, 1, rot=self.angle if self.kind == "ball" else 0)
        for row, line in enumerate(ART[self.kind]):
            for col, dot in enumerate(line):
                # Eaten from the right, with a ragged edge.
                if dot != "." and col < 8.5 - self.bites * 9 - row % 2 * (self.bites > 0):
                    c.rect((col - 4) * self.cell, (row - 4) * self.cell,
                           self.cell, self.cell, COLORS[dot])
