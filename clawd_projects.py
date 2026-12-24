"""The things Clawd builds on the floor of your desktop, one piece at a time."""

WHITE, GREY, DARK, RED = 0xFFF1EDE3, 0xFFB9B4A8, 0xFF4A4550, 0xFFC0392B
BLUE, GOLD, WOOD, SAND = 0xFF5B8DB8, 0xFFE8C26A, 0xFF8A5F3C, 0xFFDDB97A
SHADE, GREEN, FLAME = 0xFFC49F60, 0xFF7E9A57, 0xFFE8903A

# Each project is a list of pieces in the order he adds them. A piece is some boxes
# (x, y, width, height, color): x from the middle, y from the floor, so negative is up.
PLANS = {
    "rocket": [
        [(-6, -1, 12, 1, GREY), (-5, -4, 1, 3, GREY), (-5, -4, 3, 1, GREY)],
        [(4, -4, 1, 3, GREY), (2, -4, 3, 1, GREY)],
        [(-1, -3, 2, 1, DARK), (-2, -4, 4, 1, GREY)],
        [(-3, -7, 6, 3, WHITE), (2, -7, 1, 3, GREY)],
        [(-3, -10, 6, 3, WHITE), (2, -10, 1, 3, GREY)],
        [(-5, -8, 2, 3, RED)],
        [(3, -8, 2, 3, RED)],
        [(-3, -14, 6, 4, WHITE), (2, -14, 1, 4, GREY)],
        [(-1, -13, 2, 2, BLUE)],
        [(-2, -16, 4, 2, RED)],
        [(-1, -18, 2, 2, RED), (-1, -2, 2, 1, FLAME)],
    ],
    "house": [
        [(-7, -1, 14, 1, GREY)],
        [(-6, -5, 4, 4, WHITE)],
        [(2, -5, 4, 4, WHITE)],
        [(-2, -5, 4, 4, WOOD), (1, -3, 0.5, 0.5, GOLD)],
        [(-6, -8, 12, 3, WHITE)],
        [(-5, -4.5, 2, 2, GOLD)],
        [(3, -4.5, 2, 2, GOLD)],
        [(-7.5, -10, 15, 2, RED)],
        [(-5.5, -12, 11, 2, RED), (-3.5, -14, 7, 2, RED)],
        [(3, -15, 2, 4, GREY)],
        [(8, -2, 0.5, 2, GREEN), (7.5, -3, 1.5, 1, FLAME), (-9, -2, 0.5, 2, GREEN),
         (-9.5, -3, 1.5, 1, BLUE)],
    ],
    "castle": [
        [(-9, -2, 18, 2, SHADE)],
        [(-4, -6, 8, 4, SAND)],
        [(-8, -6, 4, 4, SAND)],
        [(4, -6, 4, 4, SAND)],
        [(-1, -4, 2, 4, DARK)],
        [(-8, -9, 4, 3, SAND), (-6.5, -8, 1, 1.5, DARK)],
        [(4, -9, 4, 3, SAND), (5.5, -8, 1, 1.5, DARK)],
        [(-8, -10, 1, 1, SHADE), (-6.5, -10, 1, 1, SHADE), (-5, -10, 1, 1, SHADE),
         (4, -10, 1, 1, SHADE), (5.5, -10, 1, 1, SHADE), (7, -10, 1, 1, SHADE)],
        [(-3, -10, 6, 4, SAND)],
        [(-3, -11, 1, 1, SHADE), (-0.5, -11, 1, 1, SHADE), (2, -11, 1, 1, SHADE)],
        [(-0.25, -16, 0.5, 5, WOOD), (0.25, -16, 3.5, 2, RED)],
    ],
}


class Site:
    """What he is building, as something to put on the screen."""

    def __init__(self, scale):
        self.cell = max(2, round(4 * scale))
        self.size = self.cell * 24
        self.r = self.size // 2
        self.x = self.y = 0.0
        self.project, self.pieces = None, 0

    @property
    def look(self):
        return self.x, self.y, self.project, self.pieces

    def draw(self, c):
        c.clear()
        c.place(c.w // 2, c.h, 1)
        u = self.cell
        for piece in PLANS[self.project][:self.pieces]:
            for x, y, w, h, color in piece:
                x0, y0 = round(x * u), round(y * u)
                c.rect(x0, y0, round((x + w) * u) - x0, round((y + h) * u) - y0, color)
