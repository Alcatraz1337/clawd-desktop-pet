"""What time of day and year it is for Clawd: what he wears, says and celebrates.

Seasons are the northern ones.
"""

RED, WHITE, GOLD, BLUE = 0xFFC0392B, 0xFFFAF9F5, 0xFFDDB15C, 0xFF5B8DB8
DARK, GREEN, PINK, ORANGE = 0xFF3B3340, 0xFF7E9A57, 0xFFE08AA0, 0xFFD98A2B

# Boxes (x, y, width, height, color) in his own pixels: x from the middle, y from the
# top of his head, so anything above it is negative. He is 8 wide, and 6 without legs.
CLOTHES = {
    "scarf": [(-4.2, 3.2, 8.4, 1.1, RED), (1.6, 4.3, 1.4, 1.9, RED), (1.6, 5.7, 1.4, 0.5, WHITE)],
    "headband": [(-4.1, 0, 8.2, 0.7, RED), (4, 0.1, 1.2, 0.5, RED), (4.8, 0.5, 0.6, 1.3, RED)],
    "santa": [(-2.8, -1.7, 5.6, 1.1, RED), (-1.6, -2.5, 4.4, 0.9, RED), (0.2, -3.1, 3.2, 0.7, RED),
              (3, -2.8, 1.1, 1.1, WHITE), (-3.6, -0.7, 7.2, 1, WHITE)],
    "party": [(-2, -1, 4, 1.1, BLUE), (-1.4, -2, 2.8, 1, GOLD), (-0.8, -2.8, 1.6, 0.8, BLUE),
              (-0.5, -3.4, 1, 0.7, PINK)],
    "witch": [(-4.8, -0.6, 9.6, 0.7, DARK), (-2.6, -1.3, 5.2, 0.7, ORANGE),
              (-2.2, -2.1, 4.4, 0.8, DARK), (-1.2, -2.8, 3, 0.7, DARK), (0.2, -3.4, 2, 0.6, DARK)],
    "nightcap": [(-3, -1.5, 6, 0.9, BLUE), (-1.4, -2.2, 5.4, 0.8, BLUE), (3.4, -1.6, 1.2, 1.2, BLUE),
                 (3.4, -0.5, 1.2, 1.1, WHITE), (-3.6, -0.7, 7.2, 0.9, WHITE)],
    "flower": [(1.6, -1.8, 2.4, 0.8, PINK), (2.4, -2.6, 0.8, 2.4, PINK), (2.4, -1.8, 0.8, 0.8, GOLD),
               (2.6, -0.4, 0.4, 0.5, GREEN)],
    "shades": [(-3.4, -0.9, 2.8, 1.1, DARK), (0.6, -0.9, 2.8, 1.1, DARK), (-0.6, -0.8, 1.2, 0.4, DARK)],
    "leaf": [(-3, -0.8, 2.6, 0.8, ORANGE), (-2.4, -1.4, 1.6, 0.6, ORANGE), (-0.5, -0.5, 0.8, 0.4, DARK)],
}
TALL = ("santa", "party", "witch", "nightcap", "flower")

DAYS = {(12, 24): "christmas eve", (12, 25): "christmas", (12, 31): "new year's eve",
        (1, 1): "new year", (10, 31): "halloween", (4, 1): "april fools", (2, 29): "leap day"}
LINES = {
    "christmas eve": ["It's Christmas Eve! I'd hang up a stocking, but I have four feet.",
                      "Christmas Eve! I'm being very good. Tell them."],
    "christmas": ["Merry Christmas! I got you this pixel.", "Merry Christmas! It's snowing. Mostly on me."],
    "new year's eve": ["Last day of the year. We did all right.", "One more sleep until next year."],
    "new year": ["Happy New Year!", "Happy New Year! I resolve to sit on more windows."],
    "halloween": ["Boo! ...Did it work?", "I'm a witch. The hat does most of it."],
    "april fools": ["I've been a cat this whole time.", "Your semicolons are gone. April fool!"],
    "leap day": ["A whole extra day! Let's waste it.", "February 29. I leap every day, personally."],
    "anniversary": ["It's our anniversary! We met on this very day.", "Happy anniversary, you and me."],
}
EFFECTS = {"christmas eve": "flake", "christmas": "flake", "halloween": "bat",
           "new year's eve": "confetti", "new year": "confetti", "leap day": "confetti",
           "anniversary": "confetti"}
ROUTINE = {
    "morning": ["Oh. It's morning.", "Good morning!"],
    "lunch": ["Is it lunch? It feels like lunch.", "Have you eaten? I could eat."],
    "evening": ["Evening already.", "The light's gone all orange. I assume."],
    "night": ["It's getting late, you know.", "I'm in my pyjamas. Metaphorically."],
}
HABITS = {"morning": {"stretch": 10, "hop": 6}, "evening": {"think": 10}, "night": {"stretch": 14}}
SEASONS = {
    "winter": ["Is it cold in here, or is it winter?", "I like this scarf. It hides my lack of neck."],
    "spring": ["Something's growing. I can tell.", "Spring! Everything's in beta."],
    "summer": ["Too hot for legs.", "I'd like to see the sea. Is it big?"],
    "autumn": ["Leaves everywhere. Nobody's cleaning up.", "Good weather for soup."],
}


def part(hour):
    return "night" if hour < 5 or hour >= 23 else "morning" if hour < 12 else \
        "lunch" if hour < 14 else "afternoon" if hour < 18 else "evening"


def season(day):
    return ("winter", "spring", "summer", "autumn")[day.month % 12 // 3]


def occasion(day, met):
    """What is special about a day, or None. met is the day he and you first met."""
    if met and day.year > met.year and (day.month, day.day) == (met.month, met.day):
        return "anniversary"
    return DAYS.get((day.month, day.day))


def effect(day, met):
    """What may drift through the air around him that day."""
    return EFFECTS.get(occasion(day, met)) or ("flake" if season(day) == "winter" else None)


def outfit(now, met, asleep):
    """What he is wearing: names from CLOTHES, at most one of them a hat."""
    day, when = now.date(), (now.month, now.day)
    now_worn = ["scarf"] if season(day) == "winter" else []
    if asleep and (now.hour >= 22 or now.hour < 7):
        return now_worn + ["nightcap"]
    if (12, 18) <= when <= (12, 26):
        hat = "santa"
    elif (10, 25) <= when <= (10, 31):
        hat = "witch"
    elif occasion(day, met) in ("anniversary", "new year", "new year's eve", "leap day"):
        hat = "party"
    elif day.toordinal() % 3 == 0:         # not every day, or it would stop being nice
        hat = {"spring": "flower", "summer": "shades", "autumn": "leaf"}.get(season(day))
    else:
        hat = None
    return now_worn + ([hat] if hat else [])
