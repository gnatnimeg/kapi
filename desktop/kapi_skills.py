"""Kapi's skills for the desktop window: Dance party, Get shy, Take a nap, Think hard,
Calculator rage quit and Say hello.

Each skill is a timeline of steps, played once from the right-click menu. A step draws
one moment of the skill onto the 68x64 canvas, from the poses tools/gen_skills.py wrote
to skill_frames.json and the small effects below.
"""
import json
from pathlib import Path

from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
SKILL_FRAMES = HERE / 'skill_frames.json'

W, H = 68, 64
SX, SY = 10, 14
MID = SX + 23
CALC_GROUND = (53, 51)   # where Kapi sets her calculator down, in front of her feet
CALC_LANDS = (56, 51)    # where it lands when she throws it
WALK_TO_IT = 3           # how far she walks to pick it up again


# Colors that follow the Windows theme. Each still shows on the other kind of
# background too: a dark theme can have a white page open behind Kapi.
#   o  Kapi's own line       O  the line around an effect    i  the "..." dots, I their rim
#   u  her shadow            T  music notes                  A  stars and rays, a their core
THEMES = {
    'light': {'O': '#2a140b', 'i': '#2a140b', 'I': '#ffffff', 'u': '#2a140b',
              'T': '#4864ad', 'A': '#eda31c', 'a': '#ffd84f'},
    'dark': {'O': '#1a0d07', 'i': '#fffbe8', 'I': '#1a0d07', 'u': '#6e5a4d',
             'T': '#8fb0ff', 'A': '#f7cc45', 'a': '#fffbe8'},
}
# In a dark theme the outside of Kapi's line gets this color, or her shape sinks
# into the background; the lines inside her and around the effects stay dark (the
# effects' line is a shade of its own above, so it is not taken for hers).
RIM = {'light': None, 'dark': '#8a5f3c'}


def outlined(mask, fill, line='O'):
    """A small picture from a mask ('#' is `fill`, other letters are themselves),
    with a line around it so it shows on any wallpaper."""
    h, w = len(mask), len(mask[0])
    out = [['.'] * (w + 2) for _ in range(h + 2)]
    for y in range(h):
        for x in range(w):
            if mask[y][x] != '.':
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
                    if out[y + 1 + dy][x + 1 + dx] == '.':
                        out[y + 1 + dy][x + 1 + dx] = line
    for y in range(h):
        for x in range(w):
            ch = mask[y][x]
            if ch != '.':
                out[y + 1][x + 1] = fill if ch == '#' else ch
    return [''.join(r) for r in out]


FX = {
    'NOTE1': outlined(['..#..', '..##.', '..#.#', '..#..', '###..', '###..'], 'T'),
    'NOTE2': outlined(['..#####', '..#...#', '..#...#', '###.###', '###.###'], 'T'),
    'HEART': outlined(['.##.##.', '#W#####', '#######', '.#####.', '..###..', '...#...'], 'P'),
    'Z1': outlined(['####', '..#.', '.#..', '####'], 'W'),
    'Z2': outlined(['#####', '...#.', '..#..', '.#...', '#####'], 'W'),
    'QMARK': outlined(['.####.', '##..##', '....##', '...##.', '..##..', '..##..', '......',
                       '..##..', '..##..'], 'W'),
    'EXCL': outlined(['##', '##', '##', '##', '##', '..', '##', '##'], 'Y'),
    'BULB': outlined(['..###..', '.#WW##.', '#W#####', '#######', '#######', '.#####.', '..###..',
                      '..ccc..', '..CcC..', '...c...'], 'Y'),
    'ANGER': outlined(['.#.#.', '##.##', '.....', '##.##', '.#.#.'], 'Q'),
    'SWEAT': outlined(['..#.', '.##.', '####', '#W##', '.##.'], 'R'),
    'DUST': outlined(['.##.', '####'], 'C'),
    'HI': outlined(['.WWWWWWWWW.',  # a speech bubble saying Hi!
                    'WWWWWWWWWWW',
                    'WWnWnWnWnWW',
                    'WWnWnWWWnWW',
                    'WWnnnWnWnWW',
                    'WWnWnWnWWWW',
                    'WWnWnWnWnWW',
                    'WWWWWWWWWWW',
                    '.WWWWWWWWW.',
                    '.WWW.......',
                    '.W.........'], 'W'),
    'DOT': outlined(['.ii.', 'iiii', 'iiii', '.ii.'], 'i', 'I'),
}
STAR_BIG = ['...A...', '...A...', '..AaA..', 'AAaaaAA', '..AaA..', '...A...', '...A...']
STAR_SMALL = ['..A..', '..A..', 'AAaAA', '..A..', '..A..']
BULB_RAYS = [(34, 5), (35, 5), (49, 5), (50, 5), (35, 1), (36, 2), (48, 2), (49, 1), (42, -1)]


def calc_rows():
    """The calculator on its own, as Kapi holds it (11x11, corners cut)."""
    rows = []
    for j in range(11):
        row = ''
        for i in range(11):
            corner = i in (0, 10) and j in (0, 10)
            if corner:
                row += '.'
            elif i in (0, 10) or j in (0, 10):
                row += 'o'
            elif j == 3 and 3 <= i <= 7:
                row += 'sssSs'[i - 3]
            elif 2 <= j <= 3 and 2 <= i <= 8:
                row += 'S'
            elif j in (5, 7, 9) and i in (2, 3, 5, 6, 8):
                row += 'K'
            else:
                row += 'G'
        rows.append(row)
    return rows


def load():
    data = json.loads(SKILL_FRAMES.read_text(encoding='utf-8'))
    return data['PAL'], data['POSES']


def blank():
    return Image.new('RGBA', (W, H), (0, 0, 0, 0))


def squeeze(img, s):
    """Kapi turning round: her picture narrowed to `s` of its width about her middle,
    mirrored when s < 0."""
    box = img.getbbox()
    if not box:
        return img
    left, top, right, bottom = box
    part = img.crop(box)
    w = max(1, round((right - left) * abs(s)))
    part = part.resize((w, bottom - top), Image.NEAREST)
    if s < 0:
        part = ImageOps.mirror(part)
    centre = MID + ((left + right) / 2 - MID) * s
    out = blank()
    out.paste(part, (round(centre - w / 2), top), part)
    return out


def inhale(img, row):
    """Breathing in while lying down: everything above `row` rises one pixel."""
    out = img.copy()
    out.paste(img.crop((0, 1, W, row + 1)), (0, 0))
    return out


def mirrored(img):
    """Facing left: mirrored about her middle."""
    out = blank()
    m = ImageOps.mirror(img)
    out.paste(m, (-(W - 2 * MID), 0), m)
    return out


# ---- what the steps share ----

def ground_calc(k, c, at=CALC_GROUND):
    k.put(c, k.calc, *at)


def stand(k, c, name=None, dx=0, dy=0, feet='FEET'):
    """Shadow, feet and a standing pose (or, with no name, Kapi holding her calculator)."""
    k.shadow(c, dx=dx)
    k.part(c, k.f[feet], dx=dx)
    if name:
        k.pose(c, name, dx, dy)
    else:
        k.standing(c, dx=dx, dy=dy)


def typing(k, c, t, speed=1.0, dx=0):
    t *= speed
    k.shadow(c, dx=dx)
    k.part(c, k.f['FEET'], dx=dx)
    digits = 'DIGITS_A' if (t % 0.5) < 0.25 else 'DIGITS_B'
    paws = (0 if (t % 0.34) < 0.17 else 1, 0 if ((t + 0.17) % 0.34) < 0.17 else 1)
    k.standing(c, dx=dx, digits=digits, paws=paws)


def notes(k, c, t):
    for x, y, name, delay in ((3, 30, 'NOTE1', 0.0), (54, 16, 'NOTE2', 0.35),
                              (8, 6, 'NOTE2', 0.7), (55, 36, 'NOTE1', 1.05)):
        p = ((t + delay) % 1.4) / 1.4
        if p < 0.8:
            k.put(c, FX[name], x + (1 if p > 0.4 else 0), y - int(p * 8))


def stars(k, c, t):
    for delay, (x, y, star) in ((0.0, (14, 2, STAR_BIG)), (0.3, (60, 2, STAR_SMALL)),
                                (0.6, (0, 46, STAR_SMALL)), (0.45, (2, 16, STAR_BIG))):
        q = ((t + delay) % 0.9) / 0.9
        if 0.25 <= q < 0.75:
            k.put(c, star, x, y)


def timeline(*steps):
    """A skill: its steps as (seconds, draw(k, c, u, t)), u being the time into the step."""
    def draw(k, t):
        c = blank()
        start = 0.0
        for i, (secs, step) in enumerate(steps):
            if t < start + secs or i == len(steps) - 1:
                step(k, c, t - start, t)
                return c
            start += secs
    draw.duration = sum(secs for secs, _ in steps)
    draw.steps = [secs for secs, _ in steps]
    return draw


# ---- Dance party ----

def d_sway(k, c, u, t):  # body to the right, then to the left, twice
    right = int(u / 0.45) % 2 == 0
    dx = 2 if right else -2
    ground_calc(k, c)
    stand(k, c, 'DANCE_UP_R' if right else 'DANCE_UP_L', dx=dx)


def d_steps(k, c, u, t, extras=False):  # feet in turn, like dancing
    step = int(u / 0.2) % 2
    ground_calc(k, c)
    stand(k, c, 'DANCE_UP', dx=(-1, 1)[step], dy=step, feet=('FEET_A', 'FEET_B')[step])
    if extras:
        notes(k, c, t)
        stars(k, c, t)


def d_spin(k, c, u, t):  # all the way round, with a little hop
    widths = (1, 0.66, 0.33, -0.33, -0.66, -1, -0.66, -0.33, 0.33, 0.66, 1)
    i = min(len(widths) - 1, int(u / 0.09))
    hop = -2 if 2 <= i <= 8 else 0
    body = blank()
    k.part(body, k.f['FEET'], dy=hop)
    k.pose(body, 'DANCE_UP', 0, hop)
    ground_calc(k, c)
    k.shadow(c, squash=0.8 if hop else 1.0)
    spun = squeeze(body, widths[i])
    c.alpha_composite(spun)


def d_final(k, c, u, t):  # one paw up for the last pose
    ground_calc(k, c)
    stand(k, c, 'DANCE_ONE')
    stars(k, c, t)
    if u < 0.7:
        notes(k, c, t)


DANCE = timeline(
    (0.3, lambda k, c, u, t: stand(k, c)),
    (0.45, lambda k, c, u, t: (k.shadow(c), ground_calc(k, c), k.pose(c, 'REACH'))),
    (0.5, lambda k, c, u, t: (ground_calc(k, c), stand(k, c, 'DANCE_UP'))),
    (1.8, d_sway),
    (1.6, d_steps),
    (1.0, d_spin),
    (1.6, lambda k, c, u, t: d_steps(k, c, u, t, extras=True)),
    (1.3, d_final),
    (0.45, lambda k, c, u, t: (k.shadow(c), ground_calc(k, c), k.pose(c, 'REACH'))),
    (0.35, lambda k, c, u, t: stand(k, c)),
)


# ---- Get shy ----

def s_normal(k, c, u, t):
    stand(k, c, dy=0 if (u % 1.2) < 0.6 else 1)


def s_sway(k, c, u, t):  # a small sway, left and right, and a heart or two
    dx = (0, -1, -1, 0, 1, 1)[int(u / 0.18) % 6]
    stand(k, c, 'SHY_HANDS', dx=dx)
    for start, (x, y) in ((0.4, (45, 12)), (1.1, (54, 20))):
        p = (u - start) / 1.4
        if 0 <= p < 1:
            k.put(c, FX['HEART'], x + (1 if p > 0.5 else 0), y - int(p * 8))


SHY = timeline(
    (0.9, s_normal),
    (0.5, lambda k, c, u, t: stand(k, c)),  # stops still
    (0.6, lambda k, c, u, t: stand(k, c, 'SHY_BOW')),
    (0.6, lambda k, c, u, t: stand(k, c, 'SHY_BLUSH')),
    (0.5, lambda k, c, u, t: stand(k, c, 'SHY_HANDS')),
    (2.7, s_sway),
)


# ---- Take a nap ----

def n_sleep(k, c, u, t, name='LIE', zs=True):
    ground_calc(k, c)
    k.shadow(c)
    body = blank()
    k.pose(body, name)
    if zs and (u % 2.4) < 1.2:
        body = inhale(body, 54)
    c.alpha_composite(body)
    if zs:
        for start in (0.0, 1.2):  # a Z rises from her head, and another after it
            if u >= start:
                p = ((u - start) % 2.4) / 2.4
                k.put(c, FX['Z1' if p < 0.5 else 'Z2'], 44 + int(p * 9), 28 - int(p * 20))


NAP = timeline(
    (0.3, lambda k, c, u, t: stand(k, c)),
    (1.3, lambda k, c, u, t: stand(k, c, 'YAWN')),
    (0.8, lambda k, c, u, t: stand(k, c, 'DROWSY')),
    (0.5, lambda k, c, u, t: stand(k, c, 'DOZE')),
    (0.4, lambda k, c, u, t: stand(k, c, 'DROWSY')),
    (0.6, lambda k, c, u, t: stand(k, c, 'DOZE')),
    (0.6, lambda k, c, u, t: (k.shadow(c), ground_calc(k, c), k.pose(c, 'REACH_SLEEPY'))),
    (0.4, lambda k, c, u, t: (k.shadow(c), ground_calc(k, c), k.pose(c, 'SIT_DOZE'))),
    (0.4, lambda k, c, u, t: (k.shadow(c), ground_calc(k, c), k.pose(c, 'SIT_DOZE', 0, 1))),
    (6.0, n_sleep),
    (0.8, lambda k, c, u, t: n_sleep(k, c, u, t, 'LIE_HALF', zs=False)),
    (0.6, lambda k, c, u, t: n_sleep(k, c, u, t, 'LIE_AWAKE', zs=False)),
    (0.5, lambda k, c, u, t: (k.shadow(c), ground_calc(k, c), k.pose(c, 'SIT_EMPTY'))),
    (0.5, lambda k, c, u, t: (k.shadow(c), ground_calc(k, c), k.pose(c, 'REACH'))),
    (0.4, lambda k, c, u, t: stand(k, c)),
)


# ---- Think hard ----

def t_question(k, c, u, t, name='THINK_TILT'):
    stand(k, c, name)
    k.put(c, FX['QMARK'], 40, 1 + (1 if (u % 0.6) < 0.3 else 0))


def t_scratch(k, c, u, t):
    t_question(k, c, u, t, ('SCRATCH_A', 'SCRATCH_B')[int(u / 0.14) % 2])


def t_bulb(k, c, u, t, name=None):
    stand(k, c, name)
    k.put(c, FX['BULB'], 38, 0)
    if (u % 0.4) < 0.25:
        px = c.load()
        for x, y in BULB_RAYS:
            if 0 <= y < H:
                px[x, y] = k.pal['A']


THINK = timeline(
    (0.8, lambda k, c, u, t: stand(k, c, 'THINK_CHIN')),
    (0.7, lambda k, c, u, t: stand(k, c, 'THINK_UP')),
    (0.6, lambda k, c, u, t: stand(k, c, 'THINK_TILT')),
    (1.0, t_question),
    (1.3, t_scratch),
    (0.6, lambda k, c, u, t: (stand(k, c), k.put(c, FX['EXCL'], 42, 2))),
    (0.9, t_bulb),
    (1.2, lambda k, c, u, t: t_bulb(k, c, u, t, 'EUREKA')),
)


# ---- Calculator rage quit ----

THROW_AT = None  # set below: when the calculator leaves her paws


def r_stare(k, c, u, t):  # stops, and stares at the screen, puzzled
    stand(k, c, 'LOOK_CALC')
    if (u % 0.3) < 0.15:  # the screen blinks
        k.part(c, k.f['DIGITS_B'])
    if u > 0.5:
        k.put(c, FX['QMARK'], 40, 4)


def r_angry(k, c, u, t, shake=False):
    dx = (-1, 1)[int(u / 0.05) % 2] if shake else 0
    stand(k, c, 'ANGRY', dx=dx)
    k.put(c, FX['ANGER'], 38 + dx, 7 if (u % 0.3) < 0.15 else 6)


def flying_calc(k, c, t):
    """The thrown calculator: up a little, spinning, then down to the ground with a bump."""
    p = (t - THROW_AT) / 0.8
    if p < 0:
        return
    x0, y0 = 47, 13
    x1, y1 = CALC_LANDS
    if p < 1:
        x = round(x0 + (x1 - x0) * p)
        y = round(y0 + (y1 - y0) * p - 90 * p * (1 - p))
        img = k.layer(k.calc)
        for _ in range(int(p * 8) % 4):
            img = img.transpose(Image.ROTATE_270)
        c.paste(img, (x, y), img)
    else:
        bump = -2 if p < 1.15 else 0
        ground_calc(k, c, (x1, y1 + bump))
        if p < 1.35:
            k.put(c, FX['DUST'], x1 - 6, y1 + 6)
            k.put(c, FX['DUST'], x1 + 6, y1 + 6)


def r_after(name, fx=None):
    def step(k, c, u, t):
        flying_calc(k, c, t)
        stand(k, c, name)
        if fx:
            fx(k, c, u)
    return step


def r_walk(k, c, u, t):  # to the calculator, sadly
    dx = min(WALK_TO_IT, int(u / 0.6 * (WALK_TO_IT + 1)))
    step = int(u / 0.15) % 2
    ground_calc(k, c, CALC_LANDS)
    stand(k, c, 'SAD_WALK', dx=dx, dy=step, feet=('FEET_A', 'FEET_B')[step])


def r_back(k, c, u, t):  # and back again, facing the way she walks
    dx = WALK_TO_IT - min(WALK_TO_IT, int(u / 0.7 * (WALK_TO_IT + 1)))
    step = int(u / 0.15) % 2
    body = blank()
    k.part(body, k.f[('FEET_A', 'FEET_B')[step]])
    k.standing(body, dy=step)
    if u < 0.7:
        body = mirrored(body)
    k.shadow(c, dx=dx)
    c.paste(body, (dx, 0), body)


RAGE_STEPS = [
    (1.4, lambda k, c, u, t: typing(k, c, u)),
    (1.2, lambda k, c, u, t: typing(k, c, u, speed=3.0)),
    (1.3, r_stare),
    (0.6, r_angry),
    (0.9, lambda k, c, u, t: r_angry(k, c, u, t, shake=True)),
    (0.6, lambda k, c, u, t: (stand(k, c, 'RAISE'), k.put(c, FX['ANGER'], 44, 12))),
    (0.45, lambda k, c, u, t: stand(k, c, 'WINDUP')),
    (0.35, r_after('THROW')),
    (0.7, r_after('THROW')),
    (1.2, r_after('SMUG')),
    (0.45, lambda k, c, u, t: (ground_calc(k, c, CALC_LANDS), stand(k, c, 'EMPTY_DOWN'))),
    (0.7, lambda k, c, u, t: (ground_calc(k, c, CALC_LANDS), stand(k, c, 'EMPTY'),
                              k.put(c, FX['EXCL'], 42, 2))),
    (1.3, lambda k, c, u, t: (ground_calc(k, c, CALC_LANDS), stand(k, c, 'REGRET'),
                              k.put(c, FX['SWEAT'], 17, 15 + int(u * 3)))),
    (0.6, r_walk),
    (0.5, lambda k, c, u, t: (k.shadow(c, dx=WALK_TO_IT), ground_calc(k, c, CALC_LANDS),
                              k.pose(c, 'REACH', WALK_TO_IT))),
    (0.25, lambda k, c, u, t: stand(k, c, dx=WALK_TO_IT)),
    (0.95, r_back),
]
THROW_AT = sum(secs for secs, _ in RAGE_STEPS[:7])
RAGE = timeline(*RAGE_STEPS)


# ---- Say hello (also played each time Kapi appears) ----

def h_hi(k, c, u):  # the bubble pops up, then sits still
    k.put(c, FX['HI'], 46, 2 if u < 0.12 else 3)


def h_wave(k, c, u, t):  # the paw goes side to side, three times
    stand(k, c, ('HELLO_WAVE_A', 'HELLO_WAVE_B')[int(u / 0.25) % 2])
    h_hi(k, c, u)


HELLO = timeline(
    (0.5, lambda k, c, u, t: stand(k, c)),
    (0.7, lambda k, c, u, t: stand(k, c, 'HELLO_LOOK')),
    (0.6, lambda k, c, u, t: stand(k, c, 'HELLO_TILT')),
    (0.4, lambda k, c, u, t: stand(k, c, 'HELLO_UP')),
    (1.5, h_wave),
    (0.4, lambda k, c, u, t: (stand(k, c, 'HELLO_UP'), h_hi(k, c, 1))),
    (1.4, lambda k, c, u, t: (stand(k, c, 'HELLO_SMILE'), u < 0.6 and h_hi(k, c, 1))),
)


SKILLS = {
    'dance': ('Dance party', DANCE),
    'shy': ('Get shy', SHY),
    'nap': ('Take a nap', NAP),
    'think': ('Think hard', THINK),
    'rage': ('Calculator rage quit', RAGE),
    'hello': ('Say hello', HELLO),
}
