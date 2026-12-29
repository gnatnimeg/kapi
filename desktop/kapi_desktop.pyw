"""Kapi on the desktop: a capybara who floats above every window and can be dragged anywhere.

A small frameless window with a transparent background, always on top. Kapi follows
the mood that her mod writes from every Claude Code session, one file per session
in ~/.claude/kapi/sessions/: she types while any session runs a tool, jumps when
it succeeds, sulks under a rain cloud when it fails, and goes for a walk when
nothing has happened for a while.

  Drag Kapi (hold left button)  move her anywhere
  Right-click                   skills, size, back to the corner, close
  Double-click                  Kapi jumps for joy

Kapi also works while Claude writes a reply in the Claude app, in the Chat tab
too: she asks Windows whether there is a Stop button in the Claude window (see
kapi_chat.py), without reading the chat.

When you type in any app, Kapi types along on her little laptop (Typing Buddy,
see kapi_typing.py); after 3 seconds without a keystroke, she stops.

Every time she appears (when Windows starts, when she is opened again, or when the
laptop wakes from sleep) Kapi waves and says "Hi!".

The colors of her effects, shadow and outline follow the Windows app theme (light
or dark), also when the theme changes while Kapi is showing.

To run: double-click this file, or `pythonw kapi_desktop.pyw`.
`python kapi_desktop.pyw --snapshot out.png` draws every state on one PNG;
`--skills out.png` draws each skill step by step; `--icon kapi.ico` makes the
icon for her shortcuts. Add `--dark` to see the dark theme version.
"""
import ctypes
import json
import os
import socket
import sys
import time
import tkinter as tk
import winreg
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter, ImageOps, ImageTk

import kapi_chat
import kapi_skills
import kapi_typing

HERE = Path(__file__).resolve().parent
FRAMES_JS = HERE.parent / 'kapi' / 'hooks' / 'frames.js'
DATA = Path(os.environ.get('USERPROFILE') or Path.home()) / '.claude' / 'kapi'
STATE_FILE = DATA / 'state.json'  # written by the first version of the mod, one session only
SESSIONS = DATA / 'sessions'      # one file per Claude Code session, each its own mood
# How long each mood in a file still counts. A session writes 'working' again every
# minute while its tool runs, so a 'working' left by a closed session fades soon.
MOOD_LASTS_S = {'success': 3, 'error': 5, 'working': 180}
MOOD_RANK = {'idle': 0, 'working': 1, 'success': 2, 'error': 3}  # several sessions: the strongest shows
GONE_AFTER_S = 24 * 3600  # a file a crashed session left behind is cleared away
SETTINGS_FILE = DATA / 'desktop.json'

KEY = '#ff00fe'  # the window's transparent color: never used by the sprite
SIZES = {'small': 2, 'medium': 3, 'large': 4}  # screen pixels per sprite pixel at 100%
TICK_MS = 40
ROAM_AFTER_S = 60
ROAM_FOR_S = 10
# The five behaviors, as the right-click menu lists them, and how long each
# plays when picked there (idle just stops whatever is playing).
BEHAVIORS = (
    ('idle', 'Relax (breathe + blink)'),
    ('working', 'Type on calculator'),
    ('success', 'Happy jump + stars'),
    ('error', 'Sulk under a rain cloud'),
    ('roam', 'Go for a walk'),
)
SIZE_LABELS = {'small': 'Small', 'medium': 'Medium', 'large': 'Large'}
PLAY_FOR_S = {'working': 5.0, 'success': 1.8, 'error': 3.0, 'roam': 10.0,
              **{mood: draw.duration for mood, (_, draw) in kapi_skills.SKILLS.items()}}
SINGLE_PORT = 47391  # one Kapi at a time
THEME_EVERY_S = 1.0  # how often she looks whether Windows is light or dark
WOKE_AFTER_S = 30  # a pause this long between frames means the computer was asleep

# The drawing, as in the mod's sprite.js: a 68x64 canvas, the 48x48 sprite at (SX, SY).
W, H = 68, 64
SX, SY = 10, 14
MID = SX + 23
FOOT_Y = SY + 47

EXTRA_PAL = {'C': '#d3d9e2', 'c': '#aab2c0', 'R': '#6fa8ea', 'W': '#fffbe8'}
CLOUD = [24, 1, [
    '.......oooo.........',
    '....oooCCCCoo.......',
    '...oCCCCCCCCCoooo...',
    '..oCCCCCCCCCCCCCCo..',
    '.oCCCCCCCCCCCCCCCCo.',
    'oCCCCCCCCCCCCCCCCCCo',
    'oCccCCCCcccCCCCccCCo',
    '.oooooooooooooooooo.',
]]
STAR_BIG, STAR_SMALL, DOT = kapi_skills.STAR_BIG, kapi_skills.STAR_SMALL, kapi_skills.FX['DOT']


def load_frames():
    text = FRAMES_JS.read_text(encoding='utf-8')
    return json.loads(text[text.index('{'):text.rindex('}') + 1])


def rgba(hex_color):
    h = hex_color.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)


def windows_theme():
    """'dark' or 'light': the mode Windows gives its apps (Settings, Personalization, Colors)."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
            return 'light' if winreg.QueryValueEx(key, 'AppsUseLightTheme')[0] else 'dark'
    except OSError:
        return 'light'


class Sprite:
    """Kapi's states as pictures at a moment `t` seconds into the state."""

    def __init__(self, frames, theme='light'):
        self.f = frames
        skill_pal, self.poses = kapi_skills.load()
        self.colors = {**frames['PAL'], **EXTRA_PAL, **skill_pal, **kapi_typing.PAL}
        self.calc = kapi_skills.calc_rows()
        self.use(theme)

    def use(self, theme):
        """Takes on the colors of a theme, 'light' or 'dark'."""
        self.theme = theme
        self.pal = {k: rgba(v) for k, v in {**self.colors, **kapi_skills.THEMES[theme]}.items()}
        self.rim = kapi_skills.RIM[theme] and rgba(kapi_skills.RIM[theme])
        self.cache = {}

    def rimmed(self, img):
        """Her line recolored where it meets the background, if the theme asks for it."""
        if not self.rim:
            return img
        r, g, b, alpha = img.split()
        edge = ImageChops.subtract(alpha, alpha.filter(ImageFilter.MinFilter(3)))
        for band, value in zip((r, g, b), self.pal['o']):
            edge = ImageChops.darker(edge, band.point([255 if v == value else 0 for v in range(256)]))
        img.paste(self.rim, (0, 0), edge)
        return img

    def layer(self, rows):
        key = ('L', tuple(rows))
        if key not in self.cache:
            img = Image.new('RGBA', (len(rows[0]), len(rows)), (0, 0, 0, 0))
            px = img.load()
            for y, row in enumerate(rows):
                for x, ch in enumerate(row):
                    if ch != '.':
                        px[x, y] = self.pal[ch]
            self.cache[key] = img
        return self.cache[key]

    def put(self, canvas, rows, x, y):
        img = self.layer(rows)
        canvas.alpha_composite(img, (x, y)) if x >= 0 and y >= 0 else canvas.paste(img, (x, y), img)

    def part(self, canvas, item, dx=0, dy=0):
        x, y, rows = item
        self.put(canvas, rows, SX + x + dx, SY + y + dy)

    def standing(self, canvas, dy=0, digits='DIGITS_A', paws=(0, 0), dx=0):
        self.put(canvas, self.f['BODY'], SX + dx, SY + dy)
        self.part(canvas, self.f[digits], dx=dx, dy=dy)
        self.part(canvas, self.f['PAW_NEAR'], dx=dx, dy=dy + paws[0])
        self.part(canvas, self.f['PAW_FAR'], dx=dx, dy=dy + paws[1])

    def pose(self, canvas, name, dx=0, dy=0):
        """One of the skills' poses, drawn on the whole canvas."""
        x, y, rows = self.poses[name]
        self.put(canvas, rows, x + dx, y + dy)

    def shadow(self, canvas, squash=1.0, dx=0):
        # Dithered, since the window has no half-transparent pixels.
        px = canvas.load()
        u = self.pal['u']
        for row, half in ((0, 14), (1, 11)):
            hw = max(3, round(half * squash))
            for x in range(MID - hw + dx, MID + hw + dx):
                if (x + row) % 2 == 0 and 0 <= x < W:
                    px[x, FOOT_Y + row] = u

    # ---- the five states ----

    def idle(self, t):
        c = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        breathe = 0 if (t % 2.6) < 1.3 else 1
        self.shadow(c)
        self.part(c, self.f['FEET'])
        self.standing(c, dy=breathe)
        if (t % 4.2) / 4.2 >= 0.94:
            self.part(c, self.f['BLINK'], dy=breathe)
        return c

    def working(self, t):
        c = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        self.shadow(c)
        self.part(c, self.f['FEET'])
        digits = 'DIGITS_A' if (t % 0.5) < 0.25 else 'DIGITS_B'
        paws = (0 if (t % 0.34) < 0.17 else 1, 0 if ((t + 0.17) % 0.34) < 0.17 else 1)
        self.standing(c, digits=digits, paws=paws)
        p = (t % 1.4) / 1.4
        for i, x in enumerate((46, 52, 58)):
            if p >= 0.2 * (i + 1):
                self.put(c, DOT, x - 1, 7)
        return c

    def success(self, t):
        c = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        p = (t % 0.9) / 0.9
        steps = ((0.10, 0), (0.18, -2), (0.28, -4), (0.40, -6), (0.50, -7),
                 (0.58, -6), (0.64, -4), (0.70, -2), (1.01, 0))
        lift = next(v for edge, v in steps if p < edge)
        squash = 1.0 if p < 0.08 or p >= 0.70 else 0.72
        self.shadow(c, squash)
        self.part(c, self.f['FEET'], dy=lift)
        self.standing(c, dy=lift)
        self.part(c, self.f['HAPPY'], dy=lift)
        for delay, (x, y, star) in ((0.0, (2, 18, STAR_BIG)), (0.3, (56, 10, STAR_SMALL)),
                                    (0.6, (58, 34, STAR_BIG))):
            q = ((t + delay) % 0.9) / 0.9
            if 0.25 <= q < 0.75:
                self.put(c, star, x, y)
        return c

    def error(self, t):
        c = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        self.shadow(c)
        self.put(c, self.f['SIT'], SX, SY)
        for name in ('DIGITS_A', 'SAD', 'FROWN'):
            self.part(c, self.f[name], dy=3)
        px = c.load()
        for delay, x in ((0.0, 28), (0.2, 32), (0.4, 37), (0.6, 41)):
            q = ((t + delay) % 0.8) / 0.8
            if q < 0.99:
                y = 10 + int(q * 5)
                px[x, y] = px[x, y + 1] = self.pal['R']
        bob = 0 if (t % 1.2) < 0.6 else 1
        cx, cy, rows = CLOUD
        self.put(c, rows, cx, cy + bob)
        return c

    def roam(self, t):
        p = (t % 10.0) / 10.0
        if p < 0.35:
            dx = int(p / 0.35 * 8)
        elif p < 0.42:
            dx = 8
        elif p < 0.78:
            dx = 8 - int((p - 0.42) / 0.36 * 16)
        elif p < 0.85:
            dx = -8
        else:
            dx = -8 + int((p - 0.85) / 0.15 * 8)
        body = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        self.part(body, self.f['FEET_A' if (t % 0.5) < 0.25 else 'FEET_B'])
        self.standing(body, dy=0 if (t % 0.5) < 0.25 else 1)
        shift = dx
        if 0.38 <= p < 0.81:  # facing left: mirror about MID
            body = ImageOps.mirror(body)
            shift = dx - (W - 2 * MID)
        c = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        self.shadow(c, dx=dx)
        c.paste(body, (shift, 0), body)
        return c

    def draw(self, mood, t, now=None, buddy=None):
        if mood == 'typing' and buddy:
            img = buddy.draw(self, now)
        elif mood in kapi_skills.SKILLS:
            img = kapi_skills.SKILLS[mood][1](self, t)
        else:
            img = getattr(self, mood, self.idle)(t)
        return self.rimmed(img)

    def picture(self, mood, t, scale, now=None, buddy=None):
        img = self.draw(mood, t, now, buddy)
        big = img.resize((W * scale, H * scale), Image.NEAREST)
        out = Image.new('RGB', big.size, KEY)
        out.paste(big, (0, 0), big)
        return out


def work_area():
    """The screen minus the taskbar, as (left, top, right, bottom)."""
    try:
        rect = (ctypes.c_long * 4)()
        ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rect), 0)
        return tuple(rect)
    except Exception:
        return None


def virtual_screen():
    try:
        m = ctypes.windll.user32.GetSystemMetrics
        x, y = m(76), m(77)
        return x, y, x + m(78), y + m(79)
    except Exception:
        return None


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return default


class KapiWindow:
    def __init__(self):
        self.sprite = Sprite(load_frames(), windows_theme())
        self.theme_read_at = time.monotonic()
        self.settings = load_json(SETTINGS_FILE, {})
        if self.settings.get('size') not in SIZES:
            self.settings['size'] = 'medium'

        self.root = tk.Tk()
        self.root.title('Kapi')
        self.root.overrideredirect(True)
        self.root.attributes('-topmost', True)
        self.root.attributes('-transparentcolor', KEY)
        self.root.config(bg=KEY)
        self.dpi = max(1.0, self.root.winfo_fpixels('1i') / 96.0)
        self.label = tk.Label(self.root, bg=KEY, bd=0, highlightthickness=0, cursor='fleur')
        self.label.pack()

        self.size_var = tk.StringVar(value=self.settings['size'])
        self.menu = tk.Menu(self.root, tearoff=False)
        acts = tk.Menu(self.menu, tearoff=False)
        for mood, label in BEHAVIORS:
            acts.add_command(label=label, command=lambda m=mood: self.play(m))
        for mood, (label, _) in kapi_skills.SKILLS.items():
            acts.add_command(label=label, command=lambda m=mood: self.play(m))
        self.menu.add_cascade(label='Skills', menu=acts)
        sizes = tk.Menu(self.menu, tearoff=False)
        for name in SIZES:
            sizes.add_radiobutton(label=SIZE_LABELS[name], value=name, variable=self.size_var,
                                  command=lambda n=name: self.resize(n))
        self.menu.add_cascade(label='Size', menu=sizes)
        self.menu.add_command(label='Back to bottom-right corner', command=self.to_corner)
        self.menu.add_separator()
        self.menu.add_command(label='Close Kapi', command=self.quit)

        self.label.bind('<ButtonPress-1>', self.press)
        self.label.bind('<B1-Motion>', self.drag)
        self.label.bind('<ButtonRelease-1>', lambda e: self.save())
        self.label.bind('<Double-Button-1>', lambda e: self.play('success'))
        self.label.bind('<Button-3>', self.popup)

        self.file_moods, self.files_read_at, self.parsed = [], float('-inf'), {}
        self.shown, self.t0 = None, time.monotonic()
        self.idle_since = time.monotonic()
        self.played = None  # (mood, until): a behavior picked by hand
        self.last_shown = None
        self.photo = None
        self.awake_at = time.time()
        self.keys = kapi_typing.KeyActivity()  # when you type, anywhere (never what)
        self.claude = kapi_chat.StopButtonWatch()  # Claude writing a reply, in any tab (Chat too)
        self.buddy = kapi_typing.TypingBuddy()
        self.place(initial=True)
        self.play('hello')  # every time she appears: at sign-in, or opened again
        self.tick()

    def popup(self, e):
        self.menu.tk_popup(e.x_root, e.y_root)
        self.awake_at = time.time()  # a menu left open is not the computer sleeping

    # ---- placement ----

    def scale(self, size=None):
        return max(1, round(SIZES[size or self.size_var.get()] * self.dpi))

    def dims(self, size=None):
        s = self.scale(size)
        return W * s, H * s

    def to_corner(self):
        w, h = self.dims()
        area = work_area() or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        self.move(area[2] - w - 16, area[3] - h - 4)
        self.save()

    def place(self, initial=False):
        w, h = self.dims()
        x, y = self.settings.get('x'), self.settings.get('y')
        screen = virtual_screen()
        if x is None or y is None or (screen and not (
                screen[0] - w // 2 <= x <= screen[2] - w // 2 and screen[1] <= y <= screen[3] - h // 2)):
            self.to_corner()
        else:
            self.move(x, y)

    def move(self, x, y):
        w, h = self.dims()
        self.root.geometry(f'{w}x{h}+{x}+{y}')
        self.settings['x'], self.settings['y'] = x, y

    def press(self, e):
        self.grab = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())

    def drag(self, e):
        gx, gy = getattr(self, 'grab', (0, 0))
        self.move(e.x_root - gx, e.y_root - gy)

    def resize(self, name):
        old_w, old_h = self.dims(self.settings['size'])
        new_w, new_h = self.dims(name)
        x = self.settings.get('x', 0) + (old_w - new_w) // 2
        y = self.settings.get('y', 0) + old_h - new_h  # keep her feet where they were
        self.settings['size'] = name
        self.last_shown = None
        self.move(x, y)
        self.save()

    def save(self):
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            SETTINGS_FILE.write_text(json.dumps(self.settings), encoding='utf-8')
        except OSError:
            pass

    def play(self, mood):
        """Plays one behavior for a moment; Claude's own news still comes first."""
        now = time.monotonic()
        self.played = None if mood == 'idle' else (mood, now + PLAY_FOR_S[mood])
        self.idle_since = now
        self.shown = None  # start its animation from the top, even if it is playing

    def quit(self):
        self.save()
        self.root.destroy()

    # ---- mood ----

    def mood_from_file(self):
        """What Claude is up to: over all Claude Code sessions at once (their files),
        and in the Claude app's window (a reply being written, in Chat too). An error
        or a success just now shows first, then work anywhere, else nothing."""
        wall = time.time()
        if wall - self.files_read_at >= 0.25:
            self.files_read_at = wall
            self.file_moods = self.read_moods(wall)
        best = self.claude.mood(time.monotonic()) if getattr(self, 'claude', None) else 'idle'
        for mood, mtime, lasts in self.file_moods:
            if wall - mtime <= lasts.get(mood, 0) and MOOD_RANK[mood] > MOOD_RANK[best]:
                best = mood
        return best

    def read_moods(self, wall):
        found = []
        files = [(STATE_FILE, {**MOOD_LASTS_S, 'working': 900})]
        try:
            files += [(Path(f.path), MOOD_LASTS_S) for f in os.scandir(SESSIONS) if f.name.endswith('.json')]
        except OSError:
            pass
        seen = {}
        for path, lasts in files:
            try:
                mtime = path.stat().st_mtime
            except OSError:
                continue
            if path.parent == SESSIONS and wall - mtime > GONE_AFTER_S:
                try:
                    path.unlink()
                except OSError:
                    pass
                continue
            mood = self.parsed.get(path, (None, None))
            if mood[0] != mtime:
                mood = (mtime, load_json(path, {}).get('mood', 'idle'))
            seen[path] = mood
            if mood[1] in MOOD_RANK:
                found.append((mood[1], mtime, lasts))
        self.parsed = seen
        return found

    def tick(self):
        wall = time.time()
        if wall - self.awake_at > WOKE_AFTER_S:  # back from sleep: say hello again
            self.play('hello')
        self.awake_at = wall
        now = time.monotonic()
        if now - self.theme_read_at >= THEME_EVERY_S:
            self.theme_read_at = now
            theme = windows_theme()
            if theme != self.sprite.theme:
                self.sprite.use(theme)
        mood = self.mood_from_file()
        # Your typing comes before Claude's long work and anything picked from the menu;
        # only Claude's quick news (a success, an error) comes before it.
        if self.buddy.update(now, self.keys) and mood not in ('success', 'error'):
            mood = 'typing'
            self.played = None
            self.idle_since = now
        else:
            if self.played and now >= self.played[1]:
                self.played = None
                self.idle_since = now
            if self.played and mood == 'idle':
                mood = self.played[0]
            elif mood == 'idle':
                spent = now - self.idle_since
                if spent >= ROAM_AFTER_S + ROAM_FOR_S:
                    self.idle_since = now
                elif spent >= ROAM_AFTER_S:
                    mood = 'roam'
            else:
                self.idle_since = now
        if mood != self.shown:
            self.shown, self.t0 = mood, now
        t = round((now - self.t0) / 0.02) * 0.02
        img = self.sprite.picture(mood, t, self.scale(), now, self.buddy)
        data = img.tobytes()
        if data != self.last_shown:  # redraw only when a pixel changed
            self.photo = ImageTk.PhotoImage(img)
            self.label.config(image=self.photo)
            self.last_shown = data
        self.root.after(TICK_MS, self.tick)


BACKDROP = {'light': (255, 255, 255), 'dark': (30, 30, 30)}  # behind the checking sheets


def snapshot(out, theme='light'):
    """Every state at a few moments, side by side, for checking without a window."""
    sprite = Sprite(load_frames(), theme)
    moments = {
        'idle': (0.0, 1.5, 4.1),
        'working': (0.0, 0.2, 1.3),
        'success': (0.0, 0.4, 0.6),
        'error': (0.0, 0.3, 0.7),
        'roam': (1.5, 5.0, 9.0),
    }
    s = 3
    cols = sum(len(v) for v in moments.values())
    sheet = Image.new('RGB', (cols * (W * s + 6), H * s), BACKDROP[theme])
    x = 0
    for mood, ts in moments.items():
        for t in ts:
            img = sprite.draw(mood, t).resize((W * s, H * s), Image.NEAREST)
            sheet.paste(img, (x, 0), img)
            x += W * s + 6
    sheet.save(out)


def skills_sheet(out, only=None, s=2, theme='light'):
    """Each skill as a row of moments, one or more for every step, for checking."""
    from PIL import ImageDraw
    sprite = Sprite(load_frames(), theme)
    rows = []
    for mood, (label, draw) in kapi_skills.SKILLS.items():
        if only and mood not in only:
            continue
        ts, start = [], 0.0
        for secs in draw.steps:
            n = 1 if secs < 0.9 else (2 if secs < 2 else 4)
            ts += [start + secs * (i + 0.5) / n for i in range(n)]
            start += secs
        rows.append((label, ts))
    cols = max(len(ts) for _, ts in rows)
    sheet = Image.new('RGB', (cols * (W * s + 4), len(rows) * (H * s + 14)), BACKDROP[theme])
    d = ImageDraw.Draw(sheet)
    for r, (label, ts) in enumerate(rows):
        mood = next(m for m, (l, _) in kapi_skills.SKILLS.items() if l == label)
        for i, t in enumerate(ts):
            img = sprite.draw(mood, t).resize((W * s, H * s), Image.NEAREST)
            x, y = i * (W * s + 4), r * (H * s + 14)
            sheet.paste(img, (x, y), img)
            d.text((x + 2, y + H * s + 1), f'{t:.1f}s', fill='#888888')
    sheet.save(out)


def make_icon(out):
    """Kapi as a Windows icon, for her shortcuts: crisp pixels where the size allows."""
    sprite = Sprite(load_frames())
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    sprite.part(img, sprite.f['FEET'])
    sprite.standing(img)
    img = img.crop(img.getbbox())
    side = max(img.size) + 2
    square = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    square.paste(img, ((side - img.width) // 2, (side - img.height) // 2), img)
    sizes = []
    for n in (256, 128, 64, 48, 32, 24, 16):
        k = n // side
        if k >= 1:
            big = square.resize((side * k, side * k), Image.NEAREST)
            pic = Image.new('RGBA', (n, n), (0, 0, 0, 0))
            pic.paste(big, ((n - big.width) // 2, (n - big.height) // 2), big)
        else:
            pic = square.resize((n, n), Image.LANCZOS)
        sizes.append(pic)
    sizes[0].save(out, format='ICO', sizes=[p.size for p in sizes], append_images=sizes[1:])


def main():
    theme = 'dark' if '--dark' in sys.argv else 'light'
    if theme == 'dark':
        sys.argv.remove('--dark')
    if '--icon' in sys.argv:
        make_icon(sys.argv[sys.argv.index('--icon') + 1])
        return
    if '--snapshot' in sys.argv:
        snapshot(sys.argv[sys.argv.index('--snapshot') + 1], theme)
        return
    if '--skills' in sys.argv:
        i = sys.argv.index('--skills')
        skills_sheet(sys.argv[i + 1], sys.argv[i + 2].split(',') if len(sys.argv) > i + 2 else None, theme=theme)
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass
    lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        lock.bind(('127.0.0.1', SINGLE_PORT))
    except OSError:
        return  # Kapi is already on the desktop
    KapiWindow().root.mainloop()
    lock.close()


if __name__ == '__main__':
    main()
