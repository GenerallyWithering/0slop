"""Keeps tests away from the person: no icon in the Dock, no message that Python quit, and never their saved settings."""

import ctypes
import faulthandler
import os
import signal
import sys

CRASHES = [getattr(signal, name) for name in ("SIGABRT", "SIGSEGV", "SIGBUS", "SIGILL", "SIGFPE") if hasattr(signal, name)]
A_DAY = 24 * 60 * 60
NO_MESSAGES = 0x0001 | 0x0002 | 0x8000   # Windows, for a missing disk, a crash, and a file that can't be opened.


def no_crash_window() -> None:
    """A crash still stops the program and says where, but it ends before the computer notices and shows a message."""
    if sys.platform == "win32":
        # Without this, Qt only tells a debugger why it stopped, and nobody sees which button broke.
        os.environ["QT_FORCE_STDERR_LOGGING"] = "1"
        ctypes.windll.kernel32.SetErrorMode(NO_MESSAGES)
        ctypes.CDLL("ucrtbase")._set_abort_behavior(0, 3)
        faulthandler.enable()
        return
    c = ctypes.CDLL(None)
    c.signal.argtypes, c.signal.restype = [ctypes.c_int, ctypes.c_void_p], ctypes.c_void_p
    for crash in CRASHES:
        c.signal(crash, ctypes.cast(c._exit, ctypes.c_void_p))
    # This prints where it crashed, and then does what was set above.
    faulthandler.enable()


def no_dock_icon() -> None:
    """Call it before QApplication. A Mac reads this once, when a program first asks for its screen system."""
    if sys.platform != "darwin":
        return
    ctypes.CDLL("/System/Library/Frameworks/AppKit.framework/AppKit")
    objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
    pointer = ctypes.c_void_p
    objc.objc_getClass.argtypes, objc.objc_getClass.restype = [ctypes.c_char_p], pointer
    objc.sel_registerName.argtypes, objc.sel_registerName.restype = [ctypes.c_char_p], pointer

    def tell(target: int, message: bytes, *given: tuple[type, object]) -> int:
        kinds = [kind for kind, _ in given]
        send = ctypes.CFUNCTYPE(pointer, pointer, pointer, *kinds)(("objc_msgSend", objc))
        return send(target, objc.sel_registerName(message), *[value for _, value in given])

    def text(words: bytes) -> int:
        return tell(objc.objc_getClass(b"NSString"), b"stringWithUTF8String:", (ctypes.c_char_p, words))

    about = tell(tell(objc.objc_getClass(b"NSBundle"), b"mainBundle"), b"infoDictionary")
    tell(about, b"setObject:forKey:", (pointer, text(b"1")), (pointer, text(b"LSUIElement")))


def own_settings(folder: str) -> None:
    """Saves what the app saves in this folder. A pretend home isn't enough, because a Mac keeps settings in a program of its own."""
    if sys.platform == "win32":
        own_registry()
    try:
        from PyQt6 import QtCore
    except ImportError:
        return
    real, form, scope = QtCore.QSettings, QtCore.QSettings.Format, QtCore.QSettings.Scope
    for one in scope:
        real.setPath(form.IniFormat, one, folder)
    real.setDefaultFormat(form.IniFormat)

    class OwnSettings(real):
        def __init__(self, *given, **named) -> None:
            first, second = (*given, None, None)[:2]
            if isinstance(first, form):
                given = (form.IniFormat, *given[1:])
            elif isinstance(first, scope) and isinstance(second, str):
                given = (form.IniFormat, *given)
            elif isinstance(first, str) and not isinstance(second, form):
                given = (form.IniFormat, scope.UserScope, *given)
            elif isinstance(first, str) and second == form.NativeFormat and first.upper().startswith("HK"):
                # The app names a place in the registry of Windows itself.
                given = (folder + "/" + first.strip("\\").replace("\\", "-") + ".ini", form.IniFormat, *given[2:])
            super().__init__(*given, **named)

    QtCore.QSettings = OwnSettings


def own_registry() -> None:
    """Windows keeps settings in the registry, and a pretend home doesn't change that. This program gets an empty one of its own."""
    import atexit
    import time
    import winreg

    windows, real, pretend = ctypes.windll.advapi32, ctypes.c_void_p(winreg.HKEY_CURRENT_USER), "Software\\0slop-tests"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, pretend) as all_of_them:
        for name in [winreg.EnumKey(all_of_them, number) for number in range(winreg.QueryInfoKey(all_of_them)[0])]:
            # A program that was stopped couldn't clean up. Windows counts in tenths of a microsecond, from the year 1601.
            with winreg.OpenKey(all_of_them, name) as left:
                old = winreg.QueryInfoKey(left)[2] / 1e7 - 11_644_473_600 < time.time() - A_DAY
            if old or name == str(os.getpid()):
                windows.RegDeleteTreeW(real, f"{pretend}\\{name}")
    own = f"{pretend}\\{os.getpid()}"
    empty = winreg.CreateKey(winreg.HKEY_CURRENT_USER, own)
    problem = windows.RegOverridePredefKey(real, ctypes.c_void_p(int(empty)))
    if problem:
        raise OSError(problem, "Windows gave no empty registry, so this could change real settings")

    def give_back() -> None:
        windows.RegOverridePredefKey(real, None)
        windows.RegDeleteTreeW(real, own)

    atexit.register(give_back)


def type_every_letter() -> None:
    """QTest.keyClicks stops all of Python at a letter like é or an emoji. This types those too."""
    try:
        from PyQt6.QtCore import QEvent, Qt
        from PyQt6.QtGui import QKeyEvent
        from PyQt6.QtTest import QTest
        from PyQt6.QtWidgets import QApplication
    except ImportError:
        return
    plain, one_key = QTest.keyClicks, QTest.keyClick

    def key_click(widget, key, modifier=Qt.KeyboardModifier.NoModifier, delay: int = -1) -> None:
        if isinstance(key, str) and not key.isascii():
            key_clicks(widget, key, modifier, delay)
        else:
            one_key(widget, key, modifier, delay)

    def key_clicks(widget, words: str, modifier=Qt.KeyboardModifier.NoModifier, delay: int = -1) -> None:
        for letter in words:
            if letter.isascii():
                plain(widget, letter, modifier, delay)
                continue
            for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                QApplication.sendEvent(widget, QKeyEvent(kind, 0, modifier, letter))

    QTest.keyClicks, QTest.keyClick = key_clicks, key_click


def stay_on_this_computer() -> None:
    """A test with a typing mistake in an address may not reach a real server, on the internet or at home."""

    def look(event: str, about: tuple) -> None:
        if event != "socket.connect" or not isinstance(about[1], tuple):
            return
        address = str(about[1][0])
        if address not in ("localhost", "::1", "") and not address.startswith("127."):
            raise PermissionError(f"A test tried to reach {address}. Start a small server on 127.0.0.1 in the test, and use that.")

    sys.addaudithook(look)
