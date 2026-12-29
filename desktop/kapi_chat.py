"""Watches the Claude desktop app for a reply being written, in any of its tabs
(Chat included), so Kapi can work along and hop when it is done.

While Claude answers, its window shows a Stop button. Through Windows UI Automation
(the interface screen readers use), Kapi asks Windows, about twice a second, one
question: "is there a button named Stop in a Claude window?". Windows does the
matching and answers yes or no; Kapi never reads the chat, titles or any other text,
and keeps and writes nothing.
"""
import ctypes
import ctypes.wintypes as wt
import os
import threading
import time

POLL_S = 0.5
WINDOWS_EVERY_S = 5.0     # how often the list of Claude windows is looked up again
DONE_SHOWS_S = 1.5        # how long she hops after a reply is done
MIN_REPLY_S = 0.8         # a Stop button seen for less than this is not a reply

STOP_NAMES = ('Stop', 'Stop response', 'Stop generating', 'Stop responding')

UIA_ControlTypePropertyId = 30003
UIA_NamePropertyId = 30005
UIA_ButtonControlTypeId = 50000
TreeScope_Descendants = 4
PropertyConditionFlags_IgnoreCase = 1
VT_I4, VT_BSTR = 3, 8


class GUID(ctypes.Structure):
    _fields_ = [('d1', ctypes.c_uint32), ('d2', ctypes.c_uint16), ('d3', ctypes.c_uint16), ('d4', ctypes.c_ubyte * 8)]


class VARIANT(ctypes.Structure):
    _fields_ = [('vt', ctypes.c_ushort), ('r1', ctypes.c_ushort), ('r2', ctypes.c_ushort), ('r3', ctypes.c_ushort),
                ('val', ctypes.c_void_p), ('pad', ctypes.c_void_p)]


def _method(obj, index, *argtypes):
    """Method `index` of COM object `obj`'s table, ready to call."""
    table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    fn = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *argtypes)(table[index])
    return lambda *args: fn(obj, *args)


def _release(obj):
    if obj:
        _method(obj, 2)()


def _out():
    return ctypes.c_void_p()


class StopButtonWatch:
    """Asks Windows whether any Claude window has a Stop button; runs on its own thread."""

    def __init__(self):
        self.busy = False           # a reply is being written now
        self.busy_since = 0.0
        self.done_at = float('-inf')  # when the last reply finished
        self.ok = None              # whether UI Automation could be reached
        threading.Thread(target=self._run, name='kapi-claude-watch', daemon=True).start()

    def mood(self, now):
        """'working' while Claude writes a reply, 'success' just after, else 'idle'."""
        if self.busy:
            return 'working'
        if now - self.done_at < DONE_SHOWS_S:
            return 'success'
        return 'idle'

    def _seen(self, found, now):
        if found and not self.busy:
            self.busy, self.busy_since = True, now
        elif not found and self.busy:
            self.busy = False
            if now - self.busy_since >= MIN_REPLY_S:
                self.done_at = now

    # ---- talking to Windows ----

    def _run(self):
        ole32 = ctypes.windll.ole32
        ole32.CoInitializeEx(None, 0x0)  # this thread's own COM apartment
        try:
            self._setup()
            self.ok = True
        except OSError:
            self.ok = False
            return
        windows, looked = [], float('-inf')
        while True:
            now = time.monotonic()
            if now - looked >= WINDOWS_EVERY_S:
                windows, looked = self._claude_windows(), now
            try:
                found = any(self._has_stop(h) for h in windows)
            except OSError:
                found, looked = False, float('-inf')  # a window went away: look again
            self._seen(found, time.monotonic())
            time.sleep(POLL_S)

    def _setup(self):
        ole32 = ctypes.windll.ole32

        def guid(text):
            g = GUID()
            ole32.CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(g))
            return g

        self.uia = _out()
        ole32.CoCreateInstance(ctypes.byref(guid('{ff48dba4-60ef-4201-aa87-54103eef594e}')), None, 1,
                               ctypes.byref(guid('{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}')), ctypes.byref(self.uia))
        if not self.uia:
            raise OSError('UI Automation is not available')
        prop = _method(self.uia, 23, ctypes.c_int, VARIANT, ctypes.POINTER(ctypes.c_void_p))
        prop_ex = _method(self.uia, 24, ctypes.c_int, VARIANT, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))
        both = _method(self.uia, 25, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
        either = _method(self.uia, 28, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))

        is_button = _out()
        prop(UIA_ControlTypePropertyId, VARIANT(vt=VT_I4, val=UIA_ButtonControlTypeId), ctypes.byref(is_button))
        named = None
        for name in STOP_NAMES:
            text = ctypes.windll.oleaut32.SysAllocString
            text.restype = ctypes.c_void_p
            bstr = text(ctypes.c_wchar_p(name))
            this = _out()
            prop_ex(UIA_NamePropertyId, VARIANT(vt=VT_BSTR, val=bstr), PropertyConditionFlags_IgnoreCase,
                    ctypes.byref(this))
            ctypes.windll.oleaut32.SysFreeString(ctypes.c_void_p(bstr))
            if named is None:
                named = this
            else:
                joined = _out()
                either(named, this, ctypes.byref(joined))
                _release(named)
                _release(this)
                named = joined
        self.stop_button = _out()
        both(is_button, named, ctypes.byref(self.stop_button))
        _release(is_button)
        _release(named)
        if not self.stop_button:
            raise OSError('could not build the question')
        self.from_window = _method(self.uia, 6, wt.HWND, ctypes.POINTER(ctypes.c_void_p))

    def _has_stop(self, hwnd):
        root = _out()
        if self.from_window(hwnd, ctypes.byref(root)) != 0 or not root:
            raise OSError('window gone')
        try:
            hit = _out()
            _method(root, 5, ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))(
                TreeScope_Descendants, self.stop_button, ctypes.byref(hit))
            _release(hit)
            return bool(hit)
        finally:
            _release(root)

    @staticmethod
    def _claude_windows():
        """The visible windows of the Claude desktop app (found by its program's name)."""
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        kernel32.OpenProcess.restype = wt.HANDLE
        found, names = [], {}

        def program(pid):
            if pid not in names:
                name = ''
                handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
                if handle:
                    buf = ctypes.create_unicode_buffer(1024)
                    size = wt.DWORD(len(buf))
                    if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                        name = buf.value
                    kernel32.CloseHandle(handle)
                names[pid] = name
            return names[pid]

        @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
        def each(hwnd, _):
            if user32.IsWindowVisible(hwnd):
                pid = wt.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                path = program(pid.value)
                # The app, not Claude Code's own claude.exe (which has no windows anyway).
                if os.path.basename(path).lower() == 'claude.exe' and 'claude-code' not in path.lower():
                    found.append(hwnd)
            return True

        user32.EnumWindows(each, 0)
        return found
