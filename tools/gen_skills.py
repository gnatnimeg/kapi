"""Generates the poses Kapi's skills need (dance, shy, nap, think, rage quit) and writes
desktop/skill_frames.json for the desktop window.

Each pose is a whole picture on the desktop window's 68x64 canvas, cropped: [x, y, rows].
Standing poses leave the feet out (the window draws FEET, FEET_A or FEET_B under them).

Run: python tools/gen_skills.py [sheet.png]
"""
import json
import math
import sys

import gen_kapi as g

W, H = 68, 64          # the desktop canvas
SX, SY = 10, 14        # where the 48x48 drawing sits on it
PIVOT = (23.0, 46.5)   # Kapi leans about her feet

PAL = {
    'P': '#ff8fab',  # shy blush
    'p': '#e9607f',  # shy blush lines
    'Q': '#e5533d',  # angry red
}

HOLD = {'paw': (16.8, 30.6), 'paw2': (28.0, 30.0)}
TOGETHER = {'paw': (20.4, 35.6), 'paw2': (25.0, 35.4)}  # paws meeting under the calculator

# Arms: (name, shoulder, paw). Names ending in _b are behind the body.
SIDES = [('arm', (13.6, 25.0), (10.6, 31.8)), ('arm2', (30.4, 25.0), (33.0, 31.6))]  # empty-handed
SIT_SIDES = [(n, (a, b + 3), (c, d + 3)) for n, (a, b), (c, d) in SIDES]
ARMS_UP = [('arm', (14.0, 25.0), (7.6, 15.2)), ('arm2', (31.0, 27.0), (40.6, 19.6))]
ONE_UP = [SIDES[0], ('arm2', (31.0, 27.0), (39.6, 16.4))]
CHIN = [('arm2', (29.0, 30.5), (31.8, 24.4))]
SCRATCH_A = [('arm', (14.0, 26.0), (11.6, 10.6))]
SCRATCH_B = [('arm', (14.0, 26.0), (12.8, 9.0))]
RAISED_CALC = (15, -10)
RAISE = [('arm2_b', (27.0, 18.0), (26.6, -4.6)), ('arm', (12.6, 24.0), (14.2, -4.6))]
WIND_CALC = (9, -9)
WIND = [('arm2_b', (25.0, 18.0), (20.6, -3.6)), ('arm', (12.6, 24.0), (8.2, -3.6))]
THROW = [('arm2_b', (28.0, 22.0), (44.0, 14.0)), ('arm', (16.0, 27.0), (40.0, 24.6))]
WAVE_UP = [('arm', (13.6, 25.5), (8.4, 9.6))]  # the back paw raised beside the head to wave...
WAVE_A = [('arm', (13.6, 25.5), (5.8, 11.4))]  # ...from side
WAVE_B = [('arm', (13.6, 25.5), (11.0, 7.8))]  # to side
# Typing Buddy: sitting, the back paw (behind the body) and the front paw on a laptop's keys
def typing_arms(back=0.0, front=0.0):
    return [('arm_b', (30.0, 33.0), (40.4, 41.6 + back)), ('arm2', (31.0, 31.5), (44.4, 41.2 + front))]
SET_CALC = [('arm', (14.0, 33.0), (3.6, 42.0))]  # setting the calculator down behind her
REACH = [SIT_SIDES[0], ('arm2', (31.0, 33.0), (41.4, 41.6))]


def canvas(lean=0.0):
    t = math.radians(lean)
    co, si = math.cos(t), math.sin(t)
    px, py = PIVOT

    def warp(X, Y):  # canvas point -> drawing point (undo the lean, then the offset)
        x, y = X - SX - px, Y - SY - py
        return px + x * co + y * si, py - x * si + y * co

    def fwd(x, y):  # drawing pixel -> canvas pixel
        X, Y = x + 0.5 - px, y + 0.5 - py
        return math.floor(px + X * co - Y * si + SX), math.floor(py + X * si + Y * co + SY)
    return g.Canvas(W, H, warp, fwd)


def pose(lean=0.0, eyes='calm', mouth='calm', blush='calm', **kw):
    kw.setdefault('with_feet', False)
    c = g.build(canvas=canvas(lean), **kw)
    dy = g.LIE_DY if kw.get('lie') else (3 if kw.get('sit') else 0)
    grid = g.face(c.outline(g.CONTOUR), dy=dy, eyes=eyes, mouth=mouth, blush=blush, fwd=c.fwd)
    pts = [(x, y) for y in range(H) for x in range(W) if grid[y][x]]
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    return [x0, y0, [''.join(grid[y][x] or '.' for x in range(x0, x1 + 1)) for y in range(y0, y1 + 1)]]


def poses():
    hold = dict(paws=HOLD, digits=True)
    empty = dict(calc=False, paws=False, arms=SIDES)
    sit_empty = dict(sit=True, with_feet=True, calc=False, paws=False, arms=SIT_SIDES)
    return {
        # Dance party
        'DANCE_UP': pose(calc=False, paws=False, arms=ARMS_UP, eyes='happy'),
        'DANCE_UP_R': pose(6, calc=False, paws=False, arms=ARMS_UP, eyes='happy'),
        'DANCE_UP_L': pose(-6, calc=False, paws=False, arms=ARMS_UP, eyes='happy'),
        'DANCE_ONE': pose(3, calc=False, paws=False, arms=ONE_UP, eyes='happy', mouth='smile'),
        # putting the calculator down in front, and picking it up again
        'REACH': pose(sit=True, with_feet=True, calc=False, paws=False, arms=REACH),
        'REACH_SLEEPY': pose(sit=True, with_feet=True, calc=False, paws=False, arms=REACH, eyes='half'),
        'SIT_EMPTY': pose(**sit_empty),
        'SIT_DOZE': pose(eyes='blink', **sit_empty),
        # Get shy
        'SHY_BOW': pose(4, eyes='shy', **hold),
        'SHY_BLUSH': pose(4, eyes='shy', blush='shy', **hold),
        'SHY_HANDS': pose(4, eyes='shy', blush='shy', paws=TOGETHER, calc_at=(17, 23), digits=True),
        # Take a nap
        'YAWN': pose(-3, eyes='squeeze', mouth='yawn', **hold),
        'DROWSY': pose(eyes='half', **hold),
        'DOZE': pose(eyes='blink', **hold),
        'LIE': pose(lie=True, calc=False, paws=False, eyes='blink'),
        'LIE_HALF': pose(lie=True, calc=False, paws=False, eyes='half'),
        'LIE_AWAKE': pose(lie=True, calc=False, paws=False),
        # Think hard
        'THINK_CHIN': pose(paws={'paw': HOLD['paw']}, arms=CHIN, digits=True),
        'THINK_UP': pose(paws={'paw': HOLD['paw']}, arms=CHIN, digits=True, eyes='up'),
        'THINK_TILT': pose(-5, paws={'paw': HOLD['paw']}, arms=CHIN, digits=True, eyes='up'),
        'SCRATCH_A': pose(-5, paws={'paw2': HOLD['paw2']}, arms=SCRATCH_A, digits=True, eyes='squeeze'),
        'SCRATCH_B': pose(-5, paws={'paw2': HOLD['paw2']}, arms=SCRATCH_B, digits=True, eyes='squeeze'),
        'EUREKA': pose(eyes='happy', mouth='smile', **hold),
        # Calculator rage quit
        'LOOK_CALC': pose(eyes='look_down', **hold),
        'ANGRY': pose(eyes='angry', mouth='frown', blush='angry', **hold),
        'RAISE': pose(paws=False, arms=RAISE, calc_at=RAISED_CALC, calc_top=True, digits=True,
                      eyes='angry', mouth='frown', blush='angry'),
        'WINDUP': pose(-9, paws=False, arms=WIND, calc_at=WIND_CALC, calc_top=True, digits=True,
                       eyes='angry', mouth='frown', blush='angry'),
        'THROW': pose(8, calc=False, paws=False, arms=THROW, eyes='angry', mouth='yawn', blush='angry'),
        'SMUG': pose(eyes='happy', mouth='smile', **empty),
        'EMPTY': pose(**empty),
        'EMPTY_DOWN': pose(eyes='look_down', **empty),
        'REGRET': pose(5, eyes='sad', mouth='frown', **empty),
        'SAD_WALK': pose(eyes='sad', mouth='frown', **empty),
        'HOLD': pose(**hold),
        # Typing Buddy
        'SIT_SET_CALC': pose(sit=True, with_feet=True, calc=False, paws=False, arms=SET_CALC + SIT_SIDES[1:]),
        **{f'TYPE_{name}_{look}': pose(lean, sit=True, with_feet=True, calc=False, paws=False,
                                       arms=typing_arms(*lift), eyes=eyes)
           for name, lift in (('HOVER', (-1.6, -1.6)), ('DOWN', (0, 0)), ('L', (0, -2)), ('R', (-2, 0)))
           for look, lean, eyes in (('KEYS', 0, 'look_down'), ('SCREEN', 4, 'calm'))},
        # Say hello
        'HELLO_LOOK': pose(eyes='you', **hold),
        'HELLO_TILT': pose(5, eyes='you', **hold),
        'HELLO_UP': pose(5, eyes='you', paws={'paw2': HOLD['paw2']}, arms=WAVE_UP, digits=True),
        'HELLO_WAVE_A': pose(5, eyes='you', mouth='smile', paws={'paw2': HOLD['paw2']}, arms=WAVE_A, digits=True),
        'HELLO_WAVE_B': pose(5, eyes='you', mouth='smile', paws={'paw2': HOLD['paw2']}, arms=WAVE_B, digits=True),
        'HELLO_SMILE': pose(5, eyes='happy', mouth='smile', **hold),
    }


def sheet(all_poses, out):
    from PIL import Image, ImageDraw
    pal = {**g.PAL, **PAL}
    s, cols = 4, 6
    names = list(all_poses)
    rows_n = (len(names) + cols - 1) // cols
    img = Image.new('RGB', (cols * (W * s + 8), rows_n * (H * s + 26)), '#6b7a8f')
    d = ImageDraw.Draw(img)
    for i, name in enumerate(names):
        ox, oy = (i % cols) * (W * s + 8), (i // cols) * (H * s + 26)
        d.rectangle([ox, oy, ox + W * s - 1, oy + H * s - 1], fill='#7d8ba0')
        x0, y0, rows = all_poses[name]
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch != '.':
                    X, Y = ox + (x0 + x) * s, oy + (y0 + y) * s
                    d.rectangle([X, Y, X + s - 1, Y + s - 1], fill=pal[ch])
        d.text((ox + 4, oy + H * s + 6), name, fill='white')
    img.save(out)


def faces(all_poses, names, out):
    from PIL import Image
    pal = {**g.PAL, **PAL}
    s = 9
    img = Image.new('RGB', (len(names) * (30 * s + 6), 26 * s), '#7d8ba0')
    for i, name in enumerate(names):
        x0, y0, rows = all_poses[name]
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                X, Y = x0 + x - 24, y0 + y - 12
                if ch != '.' and 0 <= X < 30 and 0 <= Y < 26:
                    for dx in range(s):
                        for dy in range(s):
                            img.putpixel((i * (30 * s + 6) + X * s + dx, Y * s + dy), tuple(int(pal[ch][k:k + 2], 16) for k in (1, 3, 5)))
    img.save(out)


def main():
    all_poses = poses()
    out = g.ROOT / 'desktop' / 'skill_frames.json'
    out.write_text(json.dumps({'PAL': PAL, 'POSES': all_poses}), encoding='utf-8')
    print(f'{len(all_poses)} poses, {out.stat().st_size} bytes -> {out}')
    if len(sys.argv) > 1:
        sheet(all_poses, sys.argv[1])
    if len(sys.argv) > 2:
        faces(all_poses, sys.argv[3].split(','), sys.argv[2])


if __name__ == '__main__':
    main()
