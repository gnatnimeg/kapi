"""Typing Buddy: while you type, in any app, Kapi types along on a little laptop.

  1. You start typing: a laptop pops up in front of Kapi.
  2. She sets her calculator down behind her and sits at the laptop.
  3. She opens it and puts her paws on the keys.
  4. Each key you press, a paw strikes a key; now and then she leans in to look at
     the screen; a speech bubble's three dots light up one after another.
  5. Three seconds without a key: her paws slow down, she closes the laptop, picks up
     her calculator and stands; the laptop vanishes.

KeyActivity watches the keyboard with a Windows low-level keyboard hook. It only notes
WHEN a key goes down, never WHICH key: the key's details are never read, and nothing
is kept beyond a count and a few times, nor written anywhere.
"""
import collections
import ctypes
import ctypes.wintypes as wt
import threading
import time

from kapi_skills import FX, STAR_SMALL, blank, outlined

PAL = {'V': '#c9e7ff', 'v': '#4a78b8'}  # laptop screen, and the text on it

START_KEYS = 3      # this many key presses...
START_WINDOW = 1.5  # ...within this many seconds: Kapi starts typing along
QUIET = 3.0         # this long without a key: she stops
STRIKE = 0.1        # how long a paw stays down on a key

LAPTOP_AT = (47, 44)   # the laptop's top-left, in front of her (its bottom on the ground)
CALC_BEHIND = (2, 51)  # where her calculator waits, behind her
BUBBLE_AT = (51, 28)

DECK = [
    '....ooooooooooooooooo',
    '...oGKGKGKGKGKGKGKGo.',
    '..oGGKGKGKGKGKGKGGo..',
    '.oGGGGGGccccGGGGGo...',
    'oggggggggggggggggo...',
    '.oooooooooooooooo....',
]
LAPTOP = {
    'open': [
        '............ooooooooo',
        '............oVVVVVVVo',
        '............oVVVVVVVo',
        '............oVVVVVVVo',
        '...........oVVVVVVVo.',
        '...........oVVVVVVVo.',
        '...........oVVVVVVVo.',
        '...........oVVVVVVVo.',
        '..........oVVVVVVVo..',
        '..........oVVVVVVVo..',
        '..........oVVVVVVVo..',
        '..........ooooooooo..',
    ] + DECK,
    'half': ['.' * 21] * 4 + [
        '..oooooo.............',
        '..oGGGGGoo...........',
        '...ogGGGGGoo.........',
        '....oogGGGGGoo.......',
        '......oogGGGGGoo.....',
        '........oogGGGGGoo...',
        '..........oogGGGGGo..',
        '..........ooooooooo..',
    ] + DECK,
    'closed': ['.' * 21] * 12 + [
        '....ooooooooooooooooo',
        '...oGGGGGGGGYGGGGGGo.',
        '..oGGGGGGGGGGGGGGGo..',
        '.oGGGGGGGGGGGGGGGo...',
        'oggggggggggggggggo...',
        '.oooooooooooooooo....',
    ],
}
assert all(len(r) == 21 for rows in LAPTOP.values() for r in rows) and all(len(v) == 18 for v in LAPTOP.values())
# where text appears on the open screen, a pixel per key (row, first column, length)
SCREEN_TEXT = ((2, 14, 5), (4, 13, 5), (6, 13, 3), (8, 12, 5))

_BUBBLE = ['....WWWWWW....',
           '..WWWWWWWWWW..',
           '.WWWWWWWWWWWW.',
           'WWWWWWWWWWWWWW',
           'WW11WW22WW33WW',
           'WW11WW22WW33WW',
           'WWWWWWWWWWWWWW',
           '.WWWWWWWWWWWW.',
           '.WWWWWWWWWW...',
           '.WWWWWW.......',
           '.WWW..........',
           '.W............']


def bubble(lit):
    """The speech bubble with its three dots, dot `lit` (1-3) dark, the others pale."""
    rows = [''.join(('o' if ch == str(lit) else 'c') if ch in '123' else ch for ch in r) for r in _BUBBLE]
    return outlined(rows, 'W')


BUBBLES = {n: bubble(n) for n in range(4)}


def laptop(state, keys=0):
    rows = LAPTOP[state]
    if state == 'open' and keys:
        rows = [list(r) for r in rows]
        n = keys % (sum(length for _, _, length in SCREEN_TEXT) + 1)
        for row, x0, length in SCREEN_TEXT:
            for i in range(min(n, length)):
                rows[row][x0 + i] = 'v'
            n -= min(n, length)
        rows = [''.join(r) for r in rows]
    return rows


class KeyActivity:
    """Counts key presses anywhere in Windows, never noting which keys."""

    def __init__(self):
        self.count = 0
        self.last = float('-inf')
        self.recent = collections.deque(maxlen=8)
        self.ok = None  # whether the hook went in (None until tried)
        threading.Thread(target=self._run, name='kapi-keys', daemon=True).start()

    def _run(self):
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        proc_type = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wt.WPARAM, wt.LPARAM)
        user32.SetWindowsHookExW.restype = wt.HHOOK
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, proc_type, wt.HINSTANCE, wt.DWORD]
        user32.CallNextHookEx.restype = ctypes.c_ssize_t
        user32.CallNextHookEx.argtypes = [wt.HHOOK, ctypes.c_int, wt.WPARAM, wt.LPARAM]
        user32.UnhookWindowsHookEx.argtypes = [wt.HHOOK]
        kernel32.GetModuleHandleW.restype = wt.HMODULE

        def on_key(code, wparam, lparam):
            if code == 0 and wparam in (0x100, 0x104):  # WM_KEYDOWN, WM_SYSKEYDOWN
                now = time.monotonic()
                self.count += 1
                self.last = now
                self.recent.append(now)
            return user32.CallNextHookEx(None, code, wparam, lparam)

        self._proc = proc_type(on_key)  # kept, so it is not collected

        def hook():
            return user32.SetWindowsHookExW(13, self._proc, kernel32.GetModuleHandleW(None), 0)

        handle = hook()
        self.ok = bool(handle)
        # Windows drops a hook that is ever too slow to answer, without a word, so it is
        # put back in every few minutes.
        user32.SetTimer(None, 0, 5 * 60 * 1000, None)
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0113:  # WM_TIMER
                if handle:
                    user32.UnhookWindowsHookEx(handle)
                handle = hook()
                self.ok = bool(handle)
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))


# How the visit goes, in seconds from the start of each part.
ENTER = 1.9     # laptop appears ... paws on the keys
SLOWING = 0.9   # her last few, slower taps (typing again here carries on)
LEAVE = 2.3     # ... standing, the laptop gone


class TypingBuddy:
    def __init__(self):
        self.phase = None  # None, 'enter', 'typing' or 'leave'
        self.since = 0.0
        self.seen = 0
        self.taps = 0
        self.last_key = float('-inf')

    @property
    def active(self):
        return self.phase is not None

    def update(self, now, keys):
        new = keys.count - self.seen
        self.seen = keys.count
        if new > 0:
            self.taps += new
            self.last_key = keys.last
        if self.phase is None:
            if sum(1 for t in list(keys.recent) if now - t <= START_WINDOW) >= START_KEYS:
                self.phase, self.since = 'enter', now
        elif self.phase == 'enter':
            if now - self.since >= ENTER:
                self.phase, self.since = 'typing', now
        elif self.phase == 'typing':
            if now - self.last_key >= QUIET:
                self.phase, self.since = 'leave', now
        elif self.phase == 'leave':
            u = now - self.since
            if u < SLOWING and self.last_key > self.since:  # typing again: carry on
                self.phase, self.since = 'typing', now - ENTER
            elif u >= LEAVE:
                self.phase = None
        return self.active

    def draw(self, k, now):
        c = blank()
        u = now - self.since
        k.shadow(c)
        if self.phase == 'enter':
            self._enter(k, c, u)
        elif self.phase == 'typing':
            self._typing(k, c, u, now)
        elif self.phase == 'leave':
            self._leave(k, c, u, now)
        return c

    # ---- the parts ----

    def _laptop(self, k, c, state, keys=0):
        k.put(c, laptop(state, keys), *LAPTOP_AT)

    def _poof(self, k, c):
        x, y = LAPTOP_AT
        k.put(c, FX['DUST'], x - 2, y + 12)
        k.put(c, FX['DUST'], x + 15, y + 11)
        k.put(c, STAR_SMALL, x + 5, y + 4)
        k.put(c, STAR_SMALL, x + 15, y + 1)

    def _enter(self, k, c, u):
        if u < 0.35:  # the laptop pops up beside her
            if u >= 0.1:
                self._laptop(k, c, 'closed')
                self._poof(k, c)
            k.part(c, k.f['FEET'])
            k.standing(c)
        elif u < 0.8:  # the calculator goes down behind her
            k.put(c, k.calc, *CALC_BEHIND)
            self._laptop(k, c, 'closed')
            k.pose(c, 'SIT_SET_CALC')
        else:  # she sits at it, opens it, paws on the keys
            k.put(c, k.calc, *CALC_BEHIND)
            self._laptop(k, c, 'closed' if u < 1.2 else ('half' if u < 1.45 else 'open'))
            k.pose(c, 'TYPE_HOVER_KEYS' if u < 1.45 else 'TYPE_DOWN_KEYS')

    def _typing(self, k, c, u, now):
        k.put(c, k.calc, *CALC_BEHIND)
        self._laptop(k, c, 'open', self.taps)
        if now - self.last_key < STRIKE:  # a paw down on a key, the other up, in turn
            paws = 'L' if self.taps % 2 else 'R'
        else:
            paws = 'HOVER'
        look = 'SCREEN' if (u % 4.2) > 3.3 else 'KEYS'  # now and then she leans in to read
        k.pose(c, f'TYPE_{paws}_{look}')
        if now - self.last_key < 1.0:  # the dots light up one after another while you type
            k.put(c, BUBBLES[1 + int(u / 0.3) % 3], *BUBBLE_AT)
        else:
            k.put(c, BUBBLES[0], *BUBBLE_AT)

    def _leave(self, k, c, u, now):
        if u < SLOWING:  # a few last taps, slower and slower
            k.put(c, k.calc, *CALC_BEHIND)
            self._laptop(k, c, 'open', self.taps)
            tapping = any(t <= u < t + STRIKE for t in (0.0, 0.3, 0.65))
            k.pose(c, ('TYPE_L_KEYS' if int(u / 0.3) % 2 else 'TYPE_R_KEYS') if tapping else 'TYPE_HOVER_KEYS')
            if u < 0.6:
                k.put(c, BUBBLES[0], *BUBBLE_AT)
        elif u < 1.4:  # she closes the laptop
            k.put(c, k.calc, *CALC_BEHIND)
            self._laptop(k, c, 'half' if u < 1.15 else 'closed')
            k.pose(c, 'TYPE_HOVER_KEYS')
        elif u < 1.85:  # picks up her calculator
            k.put(c, k.calc, *CALC_BEHIND)
            self._laptop(k, c, 'closed')
            k.pose(c, 'SIT_SET_CALC')
        else:  # stands, and the laptop is gone
            if u < 2.1:
                self._poof(k, c)
            k.part(c, k.f['FEET'])
            k.standing(c)
