"""What differs between a Mac, Linux and Windows. Every other script only calls these.

place.py takes this in first, so it also makes Windows read and write every text the way a Mac does, and keeps windows hidden.
It runs on an old Python and without anything else of 0Slop, because the hooks and setup.py use it before the tools are there.
"""

from __future__ import annotations

import ctypes
import os
import posixpath
import re
import shutil
import signal
import stat
import subprocess
import sys
import sysconfig
from pathlib import Path, PurePath
from typing import IO

WINDOWS = sys.platform == "win32"
HOME = Path(__file__).resolve().parent.parent
# In a project that was there before, 0Slop's own tools are in .0slop/.
OWN_TOOLS = ".0slop/.venv" if HOME.name == ".0slop" else ".venv"
NO_WINDOW = 0x08000000
JUNCTION = 0xA0000003
HELD = (33, 997)   # What Windows says when another program holds a file.
OWN_WINDOW = 0x00000010 | 0x00000008   # A program that asked for a window of its own, or for none at all.
NO_MESSAGES = 0x0001 | 0x0002 | 0x8000   # No message for a missing disk, for a crash, or for a file that can't be opened.
# Python's own installer. It is the one that brings python3. An older Python can have the name py already, so this uses its other name.
GET_PYTHON = (
    "winget install 9NQ7512CXL7T -e --accept-package-agreements --disable-interactivity, then: pymanager install --configure -y, "
    "and: pymanager install 3.14"
)
OPEN_AGAIN = "Then they close the Claude app and open it again, or it doesn't find what is new."
NO_PYTHON3 = f"The command python3 doesn't work on this computer, and 0Slop's hooks need it. How: {GET_PYTHON}. {OPEN_AGAIN}"
ENDS_BY_NAME = [(r"\btaskkill\b(?=[^|;&\n]*/im\b)", "killall")]
# PowerShell's own names count everywhere. The short ones are also normal words, so only at the start of a command.
FIRST = r"(^|[;|&({\n]\s*)"
POWERSHELL = [
    (r"\bstop-process\b(?=[^|;&\n]*-n)", "killall"), (rf"{FIRST}spps\b(?=[^|;&\n]*-n)", r"\1killall"),
    (r"\b(set-content|add-content|out-file|clear-content|new-item|tee-object)\b", "tee"), (rf"{FIRST}(sc|ac|clc|ni)\b", r"\1tee"),
    (r"\bremove-item\b", "rm"), (rf"{FIRST}(del|erase|rd|ri|rmdir)\b", r"\1rm"),
    (r"\b(move|rename)-item\b", "mv"), (rf"{FIRST}(move|ren|mi|rni)\b", r"\1mv"),
    (r"\bcopy-item\b", "cp"), (rf"{FIRST}(copy|cpi)\b", r"\1cp"),
    (r"\b(start-process|invoke-item)\b", "open"), (rf"{FIRST}(start|saps|ii)\b", r"\1open"),
]


# ---------- texts and windows


def read_like_a_mac() -> None:
    """Before 3.15, Python on Windows reads files with an old alphabet and breaks on a word like café. This starts the script again without that."""
    if not WINDOWS or sys.flags.utf8_mode or os.environ.get("PYTHONUTF8") == "1":
        return
    os.environ["PYTHONUTF8"] = "1"
    words = getattr(sys, "orig_argv", [sys.executable, *sys.argv])[1:]
    sys.exit(subprocess.call([sys.executable, *words]))


def hide_windows() -> None:
    """On Windows, a program that prints gets a black window when the one that started it has none. This also keeps crash messages away."""
    if not WINDOWS or hasattr(subprocess.Popen, "stays_hidden"):
        return
    ctypes.windll.kernel32.SetErrorMode(NO_MESSAGES)
    start = subprocess.Popen.__init__

    def start_hidden(self, *given, **named) -> None:
        flags = named.get("creationflags", 0)
        start(self, *given, **{**named, "creationflags": flags if flags & OWN_WINDOW else flags | NO_WINDOW})

    subprocess.Popen.__init__ = start_hidden
    subprocess.Popen.stays_hidden = True


# ---------- where tools are


def program(environment: Path, name: str) -> Path:
    """A program in a Python environment, like .venv."""
    return environment / (f"Scripts/{name}.exe" if WINDOWS else f"bin/{name}")


def own_tool(name: str) -> Path:
    """A tool next to the Python that runs now."""
    return Path(sysconfig.get_path("scripts")) / (f"{name}.exe" if WINDOWS else name)


def python(main: Path) -> Path:
    """The Python with the tools, of the project in this folder."""
    return program(main / OWN_TOOLS, "python")


def web_tool(folder: Path, name: str) -> list[str]:
    """How to start a tool from node_modules/.bin. Windows can't start those itself, and its .cmd files break on long commands."""
    if not WINDOWS:
        return [str(folder / name)]
    starter = folder / f"{name}.cmd"
    lines = starter.read_text().splitlines() if starter.exists() else []
    inside = next((line.split('"%dp0%\\')[-1].partition('"')[0] for line in lines if line.rstrip().endswith("%*")), "")
    tool = str((folder / inside.replace("\\", "/")).resolve()) if inside else str(starter)
    return [command("node"), tool] if inside and not inside.endswith(".exe") else [tool]


def command(name: str) -> str:
    """npm is npm.cmd on Windows, and only its whole path can be started."""
    return (shutil.which(name) or name) if WINDOWS else name


def has_python3() -> bool:
    """Every hook and instruction starts with python3. Windows has a program with that name that only opens its store."""
    if not WINDOWS:
        return True
    found = shutil.which("python3")
    return bool(found) and subprocess.run([found, "-c", ""], capture_output=True, stdin=subprocess.DEVNULL).returncode == 0


def quote(word: str) -> str:
    """A name in a command that the computer's own shell reads."""
    if WINDOWS:
        return subprocess.list2cmdline([word])
    import shlex

    return shlex.quote(word)


def browser_downloads(home: Path) -> Path:
    """Where Playwright keeps its browsers."""
    return home / {"darwin": "Library/Caches", "win32": "AppData/Local"}.get(sys.platform, ".cache") / "ms-playwright"


def like_a_mac(typed: str, powershell: bool) -> str:
    """A command for Windows, with the names that the rules about commands know."""
    if powershell:
        typed = typed.replace("\\", "/")
    for theirs, ours in [*ENDS_BY_NAME, *(POWERSHELL if powershell else [])]:
        typed = re.sub(theirs, ours, typed, flags=re.IGNORECASE)
    return typed


# ---------- links


def link(place: Path, target: Path) -> None:
    """Windows only allows a real link in developer mode. A junction works for everyone, but only for a folder. A file gets a second name."""
    try:
        place.symlink_to(target, target_is_directory=target.is_dir())
    except OSError:
        if not WINDOWS:
            raise
        if target.is_dir():
            import _winapi

            _winapi.CreateJunction(str(target.resolve()), str(place))
        else:
            os.link(target, place)


def is_link(place: Path) -> bool:
    """Python doesn't call a junction a link."""
    if place.is_symlink():
        return True
    try:
        return WINDOWS and getattr(place.lstat(), "st_reparse_tag", 0) == JUNCTION
    except OSError:
        return False


def drop_links(copy: Path) -> None:
    """Call it before a copy is deleted. git on Windows walks through a junction, and empties the main copy's own packages."""
    if not WINDOWS or not (copy / ".git").is_file():
        return
    for folder, names, _ in os.walk(copy):
        for name in list(names):
            if is_link(Path(folder, name)):
                os.unlink(Path(folder, name))
                names.remove(name)


def remove(folder: Path) -> None:
    """git protects its own files, and Windows then refuses to delete them."""

    def unprotect(again, path: str, _) -> None:
        if again not in (os.unlink, os.rmdir) or os.path.islink(path):
            raise
        os.chmod(path, os.stat(path).st_mode | stat.S_IWRITE)
        again(path)

    shutil.rmtree(folder, **{"onexc" if sys.version_info >= (3, 12) else "onerror": unprotect})


# ---------- an app of the person's own


def file_name(name: str) -> str:
    """Windows doesn't allow some letters in the name of a file, and no point at the end."""
    return re.sub(r'[<>:"/\\|?*]', " ", name).rstrip(". ") if WINDOWS else name


def own_programs() -> Path:
    """Where Windows keeps programs of one person. Nobody has to be an administrator for it."""
    return Path(os.environ.get("ZERO_SLOP_APPS") or Path(os.environ["LOCALAPPDATA"]) / "Programs")


def start_menu() -> Path:
    return Path(os.environ.get("ZERO_SLOP_APPS") or Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs")


def start_menu_entry(name: str, program: Path, icon: Path) -> Path:
    """A shortcut can only be made by asking Windows for it. The numbers are the places of its functions in that part of Windows."""
    pointer, com = ctypes.c_void_p, ctypes.windll.ole32

    def known(text: str) -> ctypes.Array:
        number = ctypes.create_string_buffer(16)
        if com.CLSIDFromString(ctypes.c_wchar_p(text), number) != 0:
            raise OSError(f"Windows doesn't know {text}")
        return number

    def ask(part: ctypes.c_void_p, place: int, *given: object) -> None:
        functions = ctypes.cast(part, ctypes.POINTER(ctypes.POINTER(pointer))).contents
        answer = ctypes.WINFUNCTYPE(ctypes.c_long, pointer, *map(type, given))(functions[place])(part, *given)
        if answer < 0:
            raise OSError(f"Windows couldn't make the entry in the Start menu ({answer & 0xFFFFFFFF:#x})")

    text = ctypes.c_wchar_p
    com.CoInitialize(None)
    shortcut, file = pointer(), pointer()
    made = com.CoCreateInstance(known("{00021401-0000-0000-C000-000000000046}"), None, 1, known("{000214F9-0000-0000-C000-000000000046}"), ctypes.byref(shortcut))
    if made != 0:
        raise OSError(f"Windows couldn't make the entry in the Start menu ({made & 0xFFFFFFFF:#x})")
    ask(shortcut, 20, text(str(program)))
    ask(shortcut, 9, text(str(program.parent)))
    ask(shortcut, 17, text(str(icon)), ctypes.c_int(0))
    ask(shortcut, 0, ctypes.cast(known("{0000010B-0000-0000-C000-000000000046}"), pointer), ctypes.cast(ctypes.byref(file), pointer))
    entry = start_menu() / f"{name}.lnk"
    entry.parent.mkdir(parents=True, exist_ok=True)
    ask(file, 6, text(str(entry)), ctypes.c_int(1))
    ask(file, 2)
    ask(shortcut, 2)
    return entry


# ---------- files


def names_inside(main: PurePath, text: str) -> str:
    """The same text, with every path in this project written from its top. Windows has three ways to write a whole path."""
    top = re.escape(main.as_posix())
    if WINDOWS:
        text = text.replace("\\", "/")
        top = re.sub(r"^(\w):", r"(?:\1:|/\1)", top)
    return re.sub(rf"(?<![\w/.-]){top}(?![\w.-])", ".", text, flags=re.IGNORECASE if WINDOWS else 0)


def one_name(name: str) -> str:
    """src//app/list.py and src/app/../app/list.py are both src/app/list.py. The whole project is a point."""
    return posixpath.normpath(name.rstrip("/*")) if name.rstrip("/*") else ""


def text_in(file: Path) -> bytes:
    """What is in a file, with the line ends that git keeps. git on Windows can change those when it writes a file."""
    return file.read_bytes().replace(b"\r\n", b"\n") if WINDOWS else file.read_bytes()


# ---------- other programs


def lock(file: IO, wait: bool = True) -> bool:
    """Waits until no other program holds this file, or says that one does. Closing it lets go."""
    if not WINDOWS:
        import fcntl

        try:
            fcntl.flock(file, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return True
    import msvcrt

    windows, only_me, at_once, start_of_file = ctypes.WinDLL("kernel32", use_last_error=True), 2, 1, ctypes.create_string_buffer(32)
    if not windows.LockFileEx(ctypes.c_void_p(msvcrt.get_osfhandle(file.fileno())), only_me if wait else only_me | at_once, 0, 1, 0, start_of_file):
        if not wait and ctypes.get_last_error() in HELD:
            return False
        raise ctypes.WinError(ctypes.get_last_error())
    return True


def is_running(number: int) -> bool:
    """Is there a program with this number? The way to ask on a Mac ends the program on Windows."""
    if WINDOWS:
        return _is_running_on_windows(number)
    try:
        os.kill(number, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _is_running_on_windows(number: int) -> bool:
    look, not_allowed, still_busy = 0x1000 | 0x00100000, 5, 0x102
    windows = ctypes.WinDLL("kernel32", use_last_error=True)
    windows.OpenProcess.restype = ctypes.c_void_p
    windows.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    windows.CloseHandle.argtypes = [ctypes.c_void_p]
    found = windows.OpenProcess(look, False, number)
    if not found:
        return ctypes.get_last_error() == not_allowed
    busy = windows.WaitForSingleObject(found, 0) == still_busy
    windows.CloseHandle(found)
    return busy


def agents_at_work(copies: str) -> bool:
    """In what `git worktree list --porcelain` says. Claude Code locks the copy of a running agent and writes its number there.

    One that was cut off leaves its lock behind."""
    for lock in re.findall(r"^locked.*$", copies, re.MULTILINE):
        number = re.search(r"\bpid (\d+)", lock)
        if not number or is_running(int(number[1])):
            return True
    return False


def stop(started: subprocess.Popen, group: bool = False) -> None:
    """Stops a program that a script started. With group also what that one started, which on Windows is always so."""
    if WINDOWS:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(started.pid)], capture_output=True)
    elif group:
        os.killpg(started.pid, signal.SIGTERM)
    else:
        started.terminate()


def send(numbers: list[int], what: int) -> None:
    for number in numbers:
        try:
            os.kill(number, what)
        except (ProcessLookupError, PermissionError):
            continue   # It stopped by itself.


def stop_group(started: subprocess.Popen) -> None:
    """A site that a test left behind would be tested by the next copy."""
    if WINDOWS:
        return
    try:
        os.killpg(started.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        return   # Nothing was left.


def pretend_home(home: str) -> dict[str, str]:
    """What makes a program use this folder as the home folder."""
    names = ("USERPROFILE", "APPDATA", "LOCALAPPDATA") if WINDOWS else ("CFFIXED_USER_HOME",)
    return dict.fromkeys(("HOME", *names), home)


def environment(more: dict[str, str]) -> dict[str, str]:
    """For a tool that should only get these. On Windows no program starts without the computer's own ones."""
    return {**os.environ, **more} if WINDOWS else more


read_like_a_mac()
hide_windows()
