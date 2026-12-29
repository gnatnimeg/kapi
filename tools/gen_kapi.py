"""Generates Kapi's 48x48 frames from round shapes and writes kapi/hooks/frames.js.

Run: python tools/gen_kapi.py [preview.png]
"""
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
N = 48

PAL = {
    'o': '#2a140b',  # outline
    'F': '#d9a262',  # fur
    'h': '#e7b679',  # fur highlight
    'H': '#f0c78f',  # fur shine
    'f': '#c08848',  # fur shade
    'd': '#aa743c',  # fur deep shade
    'm': '#aa743c',  # muzzle
    'M': '#946230',  # muzzle shade
    'E': '#b98048',  # ear inner
    'B': '#f0cd98',  # belly
    'b': '#e4b97f',  # belly shade
    'e': '#1c0a02',  # eye
    'w': '#ffffff',  # eye shine
    'n': '#3a1d0c',  # nose, mouth
    'r': '#f09a8a',  # blush
    'N': '#2b3d78',  # cap
    'D': '#1b2650',  # cap dark
    'L': '#4864ad',  # cap light
    'Y': '#f7cc45',  # tassel
    'y': '#cf9b24',  # tassel shade
    'G': '#b9c0c8',  # calculator
    'g': '#8e96a0',  # calculator shade
    'S': '#d4e6c6',  # screen
    's': '#5f7656',  # digits
    'K': '#5d656f',  # keys
}


def ellipse(cx, cy, rx, ry):
    return lambda px, py: ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 <= 1.0


def squircle(cx, top, bottom, a0, a1, n=2.35):
    cy = (top + bottom) / 2
    b = (bottom - top) / 2

    def inside(px, py):
        if not top <= py <= bottom:
            return False
        t = (py - top) / (bottom - top)
        a = a0 + (a1 - a0) * t
        return abs((px - cx) / a) ** n + abs((py - cy) / b) ** n <= 1.0
    return inside


def block(cx, cy, a, b, deg, n=3.0):
    """A rounded box of half-sizes a x b, tilted by deg; returns (inside, local) where
    local(px, py) gives (u, v) in -1..1 along and across it."""
    t = math.radians(deg)
    co, si = math.cos(t), math.sin(t)

    def local(px, py):
        dx, dy = px - cx, py - cy
        return (dx * co + dy * si) / a, (-dx * si + dy * co) / b

    def inside(px, py):
        u, v = local(px, py)
        return abs(u) ** n + abs(v) ** n <= 1.0
    return inside, local


def profile(left, right):
    """A shape bounded on each row by two edges, each a list of (y, x) points,
    joined by straight lines between them."""
    def at(pts, y):
        for (y0, x0), (y1, x1) in zip(pts, pts[1:]):
            if y0 <= y <= y1:
                return x0 + (x1 - x0) * (y - y0) / (y1 - y0)
        return None

    def inside(px, py):
        lo, hi = at(left, py), at(right, py)
        return lo is not None and hi is not None and lo <= px <= hi
    return inside


# The body's outline, standing: the back curves out to a low, round rump; in front,
# under the snout, the chin tucks in and the chest and belly round out again.
BACK = [(5.2, 20.0), (5.8, 17.0), (6.6, 15.4), (8, 14.0), (10, 12.8), (13, 11.6), (16, 10.6),
        (20, 9.4), (24, 8.3), (28, 7.5), (32, 7.0), (36, 6.9), (39, 7.3), (41, 8.1), (42.5, 9.2),
        (43.6, 10.6), (44.5, 12.6), (45.3, 16.0)]
FRONT = [(5.2, 25.0), (5.8, 27.0), (6.6, 28.2), (8, 29.4), (10, 30.5), (13, 32.0), (17, 33.0),
         (21, 33.4), (24, 33.8), (27, 35.0), (31, 36.0), (35, 36.4), (38, 36.2), (40.5, 35.4),
         (42.3, 34.2), (43.6, 32.6), (44.5, 30.6), (45.3, 27.0)]


def diamond(cx, cy, hw, hh):
    return lambda px, py: abs(px - cx) / hw + abs(py - cy) / hh <= 1.0


class Canvas:
    """A grid to paint shapes into. By default the grid is the 48x48 drawing itself;
    with `warp` (a grid point to a drawing point) and `fwd` (a drawing pixel to a grid
    pixel) it can be bigger than the drawing, and lean it or move it."""

    def __init__(self, w=N, h=N, warp=None, fwd=None):
        self.w, self.h = w, h
        self.warp, self.fwd = warp, fwd
        self.part = [[None] * w for _ in range(h)]
        self.col = [[None] * w for _ in range(h)]
        self.order = []

    def paint(self, name, shape, color, only=None):
        if name not in self.order:
            self.order.append(name)
        for y in range(self.h):
            for x in range(self.w):
                px, py, cx, cy = x + 0.5, y + 0.5, x, y
                if self.warp:
                    px, py = self.warp(px, py)
                    cx, cy = math.floor(px), math.floor(py)
                if shape(px, py) and (only is None or self.part[y][x] in only):
                    if only is None:
                        self.part[y][x] = name
                    self.col[y][x] = color(cx, cy) if callable(color) else color

    def pixels(self, name, pts, color):
        if name not in self.order:
            self.order.append(name)
        for x, y in pts:
            if self.fwd:
                x, y = self.fwd(x, y)
            if 0 <= x < self.w and 0 <= y < self.h:
                self.part[y][x] = name
                self.col[y][x] = color

    def outline(self, contour):
        out = [row[:] for row in self.col]
        w, h = self.w, self.h
        for y in range(h):
            for x in range(w):
                p = self.part[y][x]
                if p is None or p.startswith('_'):
                    continue
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    q = self.part[ny][nx] if 0 <= nx < w and 0 <= ny < h else None
                    if q is None:
                        out[y][x] = 'o'
                        break
                    if q != p and q in contour.get(p, ()) and \
                            self.order.index(q) < self.order.index(p):
                        out[y][x] = 'o'
                        break
        return out


# Which parts draw a line where they lie over another part.
CONTOUR = {
    'ear': {'body'},
    'ear2': {'body'},
    'foot': {'body', 'foot2'},
    'foot2': {'body'},
    'calc': {'body', 'snout', 'ear', 'ear2', 'cap', 'board', 'cord', 'tuft', 'arm_b', 'arm2_b'},
    'paw': {'body', 'calc'},
    'paw2': {'body', 'calc', 'snout', 'paw'},
    'cap': {'body', 'ear', 'ear2', 'snout'},
    'board': {'body', 'ear', 'ear2', 'cap', 'snout'},
    'tuft': {'body', 'cap'},
    # the skills' poses: arms in front of the body, arms behind it, a paw tucked in front
    'body': {'arm_b', 'arm2_b'},
    'arm': {'body', 'snout', 'calc', 'ear', 'ear2', 'cap', 'board', 'cord', 'tuft', 'paw', 'paw2', 'arm2'},
    'arm2': {'body', 'snout', 'calc', 'ear', 'ear2', 'cap', 'board', 'cord', 'tuft', 'paw', 'paw2'},
    'paw_f': {'body', 'snout'},
}

# Lying down (taking a nap): the head as when standing, lower, on a long loaf that
# runs back to a round rump. Edges as (y, x), like BACK and FRONT; LIE_DY moves the head.
LIE_DY = 16
LIE_BACK = [(21.2, 20.0), (21.8, 17.0), (22.6, 15.4), (24, 14.0), (26, 12.8), (27.2, 11.2),
            (28.5, 9.0), (30, 7.0), (32, 5.2), (34.5, 3.9), (37.5, 3.1), (40.5, 3.0), (43, 3.6),
            (44.8, 5.2), (45.9, 8.0), (46.5, 12.0)]
LIE_FRONT = [(21.2, 25.0), (21.8, 27.0), (22.6, 28.2), (24, 29.4), (26, 30.5), (29, 32.0),
             (33, 33.0), (36, 33.6), (39, 34.6), (41.5, 35.6), (43.5, 36.0), (45.2, 35.2),
             (46.5, 32.0)]


def arm(start, end, r=2.3):
    """A short round arm from the shoulder `start` to the paw `end`, lit from the top right."""
    (x0, y0), (x1, y1) = start, end
    dx, dy = x1 - x0, y1 - y0
    l2 = dx * dx + dy * dy or 1.0
    l = math.sqrt(l2)
    nx, ny = -dy / l, dx / l
    if nx - ny < 0:
        nx, ny = -nx, -ny

    def near(px, py):
        t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / l2))
        return x0 + t * dx, y0 + t * dy

    def inside(px, py):  # the arm, with a round paw a little wider at its end
        cx, cy = near(px, py)
        return (px - cx) ** 2 + (py - cy) ** 2 <= r * r or (px - x1) ** 2 + (py - y1) ** 2 <= (r + 0.6) ** 2

    def col(x, y):
        px, py = x + 0.5, y + 0.5
        cx, cy = near(px, py)
        d = (px - cx) * nx + (py - cy) * ny
        return 'h' if d > r * 0.45 else ('f' if d < -r * 0.45 else 'F')
    return inside, col


# Where the face sits (standing); patches below are placed from these.
EYE = (24, 10)
NOSE = (35, 14)
SNOUT_DX = 0.0
MOUTH = ((34, 19), (34, 20), (33, 21))
FROWN_MOUTH = ((34, 20), (33, 20), (32, 21))
BLUSH = ((21, 14), (22, 14), (23, 14), (21, 15), (22, 15), (23, 15))


def build(sit=False, feet='stand', paws=True, with_feet=True, calc=True, lie=False, arms=(),
          calc_at=None, calc_top=False, digits=False, canvas=None):
    """Kapi's parts painted into `canvas`.

    paws: True for both paws on the calculator, False for none, or a dict of paw name
    ('paw', 'paw2') to its centre. arms: (name, shoulder, paw) for arms drawn as limbs;
    a name ending in '_b' is behind the body. calc_at: the calculator's top-left corner
    instead of at the chest; calc_top paints it over the cap.
    """
    c = canvas or Canvas()
    dy = LIE_DY if lie else (3 if sit else 0)
    # one loaf, narrower at the top, no neck
    if lie:
        body = profile(LIE_BACK, LIE_FRONT)
    elif sit:  # squashed down onto the ground and a little wider
        k = (46.2 - 8.4) / (45.3 - 5.2)
        fit = lambda pts: [(8.4 + (y - 5.2) * k, 22.0 + (x - 22.0) * (1.0 + 0.08 * (y - 5.2) / 40.1))
                           for y, x in pts]
        body = profile(fit(BACK), fit(FRONT))
    else:
        body = profile(BACK, FRONT)
    edges = {}
    for y in range(N):
        xs = [x for x in range(N) if body(x + 0.5, y + 0.5)]
        if xs:
            edges[y] = (xs[0], xs[-1])
    top, bottom = min(edges), max(edges)

    for name, start, end in arms:  # arms behind the body come first
        if name.endswith('_b'):
            shape, col = arm(start, end)
            c.paint(name, shape, col)

    # tiny ears on top of the head, behind it
    c.paint('ear2', ellipse(26.6, 6.4 + dy, 1.9, 1.9), lambda x, y: 'f')
    c.paint('ear', ellipse(14.8, 7.6 + dy, 2.3, 2.2),
            lambda x, y: 'E' if (x + 0.5 - 15.1) ** 2 + (y + 0.5 - 7.9 - dy) ** 2 < 1.2 else 'F')

    def fur(x, y):
        lo, hi = edges[y] if y in edges else edges[min(edges, key=lambda r: abs(r - y))]
        u = (x - lo) / max(1, hi - lo)
        v = (y - top) / (bottom - top)
        lit = (u - 0.5) * 1.25 - (v - 0.5) * 0.95
        if lit < -0.92:
            return 'd'
        if lit < -0.52:
            return 'f'
        if lit > 0.78 and v < 0.3:
            return 'H'
        if lit > 0.52:
            return 'h'
        return 'F'
    c.paint('body', body, fur)

    # the snout: a long, deep, blunt block that carries on the line of the forehead
    # (no step between brow and nose), tipped slightly down
    snout, sl = block(31.0 + SNOUT_DX, 15.8 + dy, 8.2, 6.2, 17, n=3.4)

    def snout_col(x, y):
        u, v = sl(x + 0.5, y + 0.5)
        if u > 0.58:
            return 'M' if v > 0.45 else 'm'
        if v > 0.62 and u > 0.05:
            return 'f'
        if v < -0.5 and u > -0.35:
            return 'h'
        return 'F'
    c.paint('snout', snout, snout_col)

    # belly
    if not lie:
        by = 37.0 + dy * 0.5
        c.paint('belly', ellipse(23.4, by, 10.8, 8.4),
                lambda x, y: 'b' if (y + 0.5 - by) > 4.8 or (x + 0.5 - 23.4) < -8.2 else 'B',
                only={'body'})

    # feet
    if lie:  # a front paw tucked under the chin
        c.paint('paw_f', ellipse(34.6, 45.4, 3.2, 1.9),
                lambda x, y: 'h' if y + 0.5 < 45.0 and x + 0.5 > 34.0 else 'F')
    elif with_feet:
        if sit:
            c.paint('foot', ellipse(24.0, 45.6, 4.4, 2.2), lambda x, y: 'f')
            c.paint('foot2', ellipse(33.4, 45.0, 4.2, 2.2), lambda x, y: 'F')
        else:
            lift = {'stand': (0, 0), 'a': (-2, 0), 'b': (0, -2)}[feet]
            c.paint('foot', ellipse(16.2, 45.5 + lift[0], 4.2, 2.2), lambda x, y: 'f')
            c.paint('foot2', ellipse(30.0, 45.5 + lift[1], 4.2, 2.2), lambda x, y: 'F')

    # calculator, with cut corners, held at the chest
    x0, y0 = calc_at or (17, 25 + dy)
    x1, y1 = x0 + 10, y0 + 10

    def calc_shape(px, py):
        x, y = math.floor(px), math.floor(py)
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            return False
        return not ((x in (x0, x1)) and (y in (y0, y1)))

    def calc_col(x, y):
        i, j = x - x0, y - y0
        if digits and j == 3 and 3 <= i <= 7:
            return 'sssSs'[i - 3]
        if 2 <= j <= 3 and 2 <= i <= 8:
            return 'S'
        if j in (5, 7, 9) and i in (2, 3, 5, 6, 8):
            return 'K'
        return 'G'
    if calc and not calc_top:
        c.paint('calc', calc_shape, calc_col)

    # paws holding it
    if paws is True:
        paws = {'paw': (16.8, 30.6), 'paw2': (28.0, 30.0)}
    if paws:
        if 'paw' in paws:
            px_, py_ = paws['paw']
            py_ += dy
            c.paint('paw', ellipse(px_, py_, 2.9, 2.6),
                    lambda x, y: 'h' if y + 0.5 < py_ - 0.6 and x + 0.5 > px_ - 0.4 else ('f' if y + 0.5 > py_ + 1.4 else 'F'))
        if 'paw2' in paws:
            qx_, qy_ = paws['paw2']
            qy_ += dy
            c.paint('paw2', ellipse(qx_, qy_, 2.6, 2.4),
                    lambda x, y: 'h' if y + 0.5 < qy_ - 0.6 else ('f' if y + 0.5 > qy_ + 1.2 else 'F'))

    # graduation cap: skull cap on the crown, the square board above it (seen as a diamond)
    cx = 20.6
    c.paint('cap', lambda px, py: ellipse(cx, 6.4 + dy, 4.8, 2.4)(px, py) and py > 4.2 + dy,
            lambda x, y: 'D' if y + 0.5 > 7.6 + dy else 'N')
    bcy = 3.2 + dy
    board = diamond(cx, bcy, 7.8, 2.1)
    board_low = diamond(cx, bcy + 1.0, 7.8, 2.1)

    def board_col(x, y):
        px, py = x + 0.5, y + 0.5
        if not board(px, py):
            return 'D'
        if py < bcy and px < cx:
            return 'L'
        return 'N'
    c.paint('board', lambda px, py: board(px, py) or (board_low(px, py) and py > bcy), board_col)
    r = int(bcy)
    c.pixels('board', [(20, r), (21, r)], 'Y')
    c.pixels('board', [(19, r + 1), (18, r + 1)], 'Y')
    c.pixels('cord', [(17, r + 2), (17, r + 3), (17, r + 4), (17, r + 5)], 'Y')
    tuft = ellipse(17.5, r + 7.6, 1.7, 2.3)
    c.paint('tuft', tuft, lambda x, y: 'y' if x + 0.5 > 18.0 or y + 0.5 > r + 8.8 else 'Y')

    if calc and calc_top:  # held up over the head
        c.paint('calc', calc_shape, calc_col)
    for name, start, end in arms:
        if not name.endswith('_b'):
            shape, col = arm(start, end)
            c.paint(name, shape, col)
    return c


EYES = {
    'calm': {(0, 0): 'e', (1, 0): 'w', (0, 1): 'e', (1, 1): 'e', (0, 2): 'e', (1, 2): 'e'},
    'blink': {(0, 1): 'e', (1, 1): 'e', (-1, 1): 'e'},
    'happy': {(-1, 2): 'e', (0, 1): 'e', (1, 1): 'e', (2, 2): 'e'},  # ^
    # sad: eye half shut and looking down, brow raised toward the snout
    'sad': {(0, 1): 'e', (1, 1): 'e', (0, 2): 'e', (1, 2): 'e', (-1, 0): 'n', (0, -1): 'n', (1, -1): 'n'},
    # the skills' faces
    'shy': {(-1, 1): 'e', (0, 2): 'e', (1, 2): 'e', (2, 1): 'e'},  # closed, curved down
    'look_down': {(0, 1): 'e', (1, 1): 'w', (0, 2): 'e', (1, 2): 'e', (0, 3): 'e', (1, 3): 'e'},
    'up': {(0, -1): 'e', (1, -1): 'e', (0, 0): 'e', (1, 0): 'e', (0, 1): 'w', (1, 1): 'w'},  # rolled up
    'half': {(-1, 1): 'e', (0, 1): 'e', (1, 1): 'e', (2, 1): 'e', (0, 2): 'e', (1, 2): 'e'},
    # looking out at the person: wider, the shine in the middle
    'you': {(-1, 0): 'e', (0, 0): 'w', (1, 0): 'e', (-1, 1): 'e', (0, 1): 'e', (1, 1): 'e',
            (-1, 2): 'e', (0, 2): 'e', (1, 2): 'e'},
    'squeeze': {(-1, 0): 'e', (0, 1): 'e', (1, 1): 'e', (-1, 2): 'e'},  # >
    'angry': {(0, 1): 'e', (1, 1): 'e', (0, 2): 'e', (1, 2): 'e',  # a heavy lid slanting to the snout
              (-1, -1): 'e', (0, -1): 'e', (0, 0): 'e', (1, 0): 'e', (2, 0): 'e', (2, 1): 'e'},
}
MOUTHS = {
    'calm': [(x, y, 'n') for x, y in MOUTH],
    'frown': [(x, y, 'n') for x, y in FROWN_MOUTH],
    'yawn': [(33, 19, 'n'), (34, 19, 'n'), (32, 20, 'n'), (33, 20, 'n'), (34, 20, 'n'), (35, 20, 'n'),
             (32, 21, 'n'), (33, 21, 'r'), (34, 21, 'r'), (35, 21, 'n'), (33, 22, 'n'), (34, 22, 'n')],
    'smile': [(35, 19, 'n'), (34, 20, 'n'), (33, 21, 'n'), (32, 21, 'n')],
}
BLUSHES = {
    'calm': [(x, y, 'r') for x, y in BLUSH],
    'shy': [(x, y, 'P') for x in range(20, 25) for y in (14, 15)] + [(21, 14, 'p'), (23, 14, 'p')],
    'angry': [(x, y, 'Q') for x in range(21, 24) for y in (14, 15)] + [(20, 14, 'p'), (24, 15, 'p')],
}


def face(grid, dy=0, eyes='calm', mouth='calm', blush='calm', fwd=None):
    def group(anchor, pix):  # one feature moves as one piece, so it keeps its shape
        ox = oy = 0
        if fwd:
            ax, ay = anchor[0], anchor[1] + dy
            fx, fy = fwd(ax, ay)
            ox, oy = fx - ax, fy - ay
        for x, y, ch in pix:
            grid[y + dy + oy][x + ox] = ch

    ex, ey = EYE
    group(EYE, [(ex + i, ey + j, ch) for (i, j), ch in EYES[eyes].items()])
    nx, ny = NOSE
    # nostril: a short dark slit on top of the snout's tip
    group(NOSE, [(nx, ny, 'n'), (nx + 1, ny, 'n'), (nx + 1, ny + 1, 'n')])
    # mouth: small, under the front of the snout
    group(MOUTH[1], MOUTHS[mouth])
    group(BLUSH[1], BLUSHES[blush])
    group((14, 14), [(x, y, 'f') for x, y in ((13, 14), (15, 13), (14, 16), (16, 15))])
    return grid


def diff(a, b, dy=0):
    """The pixels where b differs from a, cropped, '.' elsewhere: [x, y - dy, rows]."""
    pts = [(x, y) for y in range(len(a)) for x in range(len(a[0])) if a[y][x] != b[y][x]]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    out = [''.join(b[y][x] if a[y][x] != b[y][x] else '.' for x in range(x0, x1 + 1))
           for y in range(y0, y1 + 1)]
    return [x0, y0 - dy, out]


def rows(grid):
    return [''.join(ch or '.' for ch in row) for row in grid]


def layer(full, base_part, names):
    """The pixels of `full` whose part is one of `names`, cropped: [x, y, rows]."""
    pts = [(x, y) for y in range(len(base_part)) for x in range(len(base_part[0])) if base_part[y][x] in names]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    out = []
    for y in range(y0, y1 + 1):
        out.append(''.join(full[y][x] if base_part[y][x] in names else '.' for x in range(x0, x1 + 1)))
    return [x0, y0, out]


def patch(x, y, rows_):
    return [x, y, rows_]


def main():
    stand = build()
    full = face(stand.outline(CONTOUR))
    body_only = build(paws=False, with_feet=False)
    body = face(body_only.outline(CONTOUR))
    blink = face(body_only.outline(CONTOUR), eyes='blink')
    happy = face(body_only.outline(CONTOUR), eyes='happy')
    feet = layer(full, stand.part, {'foot', 'foot2'})
    fa_c = build(feet='a')
    feet_a = layer(fa_c.outline(CONTOUR), fa_c.part, {'foot', 'foot2'})
    fb_c = build(feet='b')
    feet_b = layer(fb_c.outline(CONTOUR), fb_c.part, {'foot', 'foot2'})
    paw = layer(full, stand.part, {'paw'})
    paw2 = layer(full, stand.part, {'paw2'})
    sit_c = build(sit=True)
    sit = face(sit_c.outline(CONTOUR), dy=3)
    sad = face(sit_c.outline(CONTOUR), dy=3, eyes='sad')
    frown = face(sit_c.outline(CONTOUR), dy=3, mouth='frown')

    frames = {
        'N': N,
        'PAL': PAL,
        'BODY': rows(body),
        'SIT': rows(sit),
        'FEET': feet,
        'FEET_A': feet_a,
        'FEET_B': feet_b,
        'PAW_NEAR': paw,
        'PAW_FAR': paw2,
        'BLINK': diff(body, blink),
        'HAPPY': diff(body, happy),
        'SAD': diff(sit, sad, dy=3),
        'FROWN': diff(sit, frown, dy=3),
        'DIGITS_A': patch(20, 28, ['sssSs']),
        'DIGITS_B': patch(20, 28, ['sSsss']),
    }
    js = ('// Generated by tools/gen_kapi.py: Kapi\'s pixel frames. Edit the generator, not this file.\n'
          'export const FRAMES = ' + json.dumps(frames, indent=1) + '\n')
    (ROOT / 'kapi' / 'hooks' / 'frames.js').write_text(js, encoding='utf-8')

    if len(sys.argv) > 1:
        from PIL import Image, ImageDraw
        s = 8
        pics = [rows(full), rows(sit)]
        img = Image.new('RGB', ((N * s + 20) * len(pics) * 2 + 20, N * s + 40), '#888')
        d = ImageDraw.Draw(img)
        x0 = 20
        for g in pics:
            for bg in ('#ece7dd', '#2a2a2f'):
                d.rectangle([x0, 20, x0 + N * s - 1, 20 + N * s - 1], fill=bg)
                for y, row in enumerate(g):
                    for x, ch in enumerate(row):
                        if ch in PAL:
                            d.rectangle([x0 + x * s, 20 + y * s, x0 + x * s + s - 1, 20 + y * s + s - 1], fill=PAL[ch])
                x0 += N * s + 20
        img.save(sys.argv[1])


if __name__ == '__main__':
    main()
