"""Eight-pixel player portraits, in table seat order."""

ACCENTS = (0x59F5BE, 0xC2A0FF, 0xFFC45D, 0xFF8AC1, 0x56E6FF, 0xB8F76A)

# . and : are the two backdrop tones; s and t are lit and shaded skin.
# a picks up the seat accent, k is ink, w is white and g is gold.
_FACES = (
    (  # You — swept hair, mirror shades and a bow tie
        {".": 0x2AD59D, ":": 0x139977, "h": 0x394560, "H": 0x182239,
         "s": 0xFFC08C, "t": 0xC47659, "r": 0x893F44},
        (
            "..hhHH..",
            ".hHHHHH.",
            ".HHsssH.",
            "tkakkakt",
            ":tsssst:",
            "::srrt::",
            ":HHwwHH:",
            "HhHaaHhH",
        ),
    ),
    (  # Nova — asymmetric violet bob and gold earrings
        {".": 0xA178FD, ":": 0x7849D9, "h": 0x8D50DF, "H": 0x39205E,
         "s": 0xCD7755, "t": 0x904239, "r": 0xFF9F9F},
        (
            "..hhHH..",
            ".haaahH.",
            ".ahhhHH.",
            ".hHHsssH",
            ".HsksskH",
            ":gsssstg",
            ":HttrrHH",
            "HhHttHhH",
        ),
    ),
    (  # Otis — wide-brimmed hat and walrus moustache
        {".": 0xFFB634, ":": 0xDC7921, "h": 0x724139, "H": 0x392235,
         "s": 0xEFA56E, "t": 0xBB654B, "m": 0xC5A895},
        (
            "..hhhH..",
            ".HaaaaH.",
            "HHHHHHHH",
            ".msssst.",
            ".mksskm.",
            ":swwwwt:",
            ":mwHHwm:",
            "HHhaahHH",
        ),
    ),
    (  # Juno — twin buns, flushed cheeks and lipstick
        {".": 0xFE73AB, ":": 0xDC427D, "h": 0x993464, "H": 0x471D43,
         "s": 0xFFDBB6, "t": 0xEE9989, "r": 0xC32D5A},
        (
            "hh....hh",
            "hHhhhhHh",
            ".aHHHHa.",
            ".HHssHH.",
            ".skssks.",
            ":atssta:",
            "::srrt::",
            ":HHttHH:",
        ),
    ),
    (  # Ash — silver quiff, headphones and a full beard
        {".": 0x27CBE7, ":": 0x138EBB, "h": 0xA4B6CF, "H": 0x24243A,
         "s": 0xB96944, "t": 0x8B4435},
        (
            "..Hwwww.",
            ".Hwwwhh.",
            ".Hhsssh.",
            "HskssksH",
            "aHtsssHa",
            "aHHttHHa",
            "::HHHH::",
            ":HhaahH:",
        ),
    ),
    (  # Pip — green baseball cap, ginger curls and a grin
        {".": 0xA6E64F, ":": 0x69B036, "h": 0xF26929, "H": 0xA43623,
         "s": 0xFFCB99, "t": 0xE98760, "c": 0x146353},
        (
            "..cccc..",
            ".ccaacc.",
            ".ccccccc",
            ".hhsssh.",
            ".Hskssk.",
            ":htssst:",
            "::swwt::",
            ":ccttcc:",
        ),
    ),
)


def portrait(canvas, x, y, seat, *, dim=False):
    """Draw a seat's 8×8 sprite in 8×4 terminal cells at (x, y)."""
    if not canvas.color:
        return
    colors, pixels = _FACES[seat]
    palette = dict(colors, a=ACCENTS[seat], k=0x151428, w=0xFFF8ED, g=0xFFDB61)
    if dim:
        # Mix each RGB channel halfway toward the seat plate without carry.
        palette = {key: ((rgb & 0xFEFEFE) >> 1) + 0x090F15
                   for key, rgb in palette.items()}
    for row in range(4):
        top, bottom = pixels[2 * row:2 * row + 2]
        for col in range(8):
            canvas.write(x + col, y + row, "▀", palette[top[col]], palette[bottom[col]])
