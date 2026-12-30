"""Installs every tool the checks need, inside this project. Running it again only adds what is missing.

    python3 checks/install.py
    python3 checks/install.py --pstack      only Lauren Tan's skills
"""

from __future__ import annotations

import hashlib
import platform
import shutil
import subprocess
import sys
import tarfile
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import computer

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv"
OLDEST_PYTHON = (3, 11)
PSTACK = "3f7f415a493a0d5d42c8a178469f0146e8e7f6a1"
GITLEAKS = "8.30.1"
GITLEAKS_SUMS = {
    "darwin_arm64": "b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5",
    "darwin_x64": "dfe101a4db2255fc85120ac7f3d25e4342c3c20cf749f2c20a18081af1952709",
    "linux_arm64": "e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080",
    "linux_x64": "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb",
    "windows_arm64": "b95f5e4f5c425cedca7ee203d9afd29597e692c4924a12ed42f970537c72cc0f",
    "windows_x64": "d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e",
}


def newest_python() -> str:
    """The checks need Python 3.11. A Mac often has an older one first."""
    names = ["python3.14", "python3.13", "python3.12", "python3.11"]
    found = next(filter(None, map(shutil.which, names)), None)
    if found:
        return found
    if sys.version_info >= OLDEST_PYTHON:
        return sys.executable
    sys.exit("This needs Python 3.11 or newer.")


def install_python_tools() -> None:
    python = computer.program(VENV, "python")
    if not python.exists():
        subprocess.run([newest_python(), "-m", "venv", str(VENV)], check=True)
    lists = [name for name in ("requirements.txt", "requirements-dev.txt") if (ROOT / name).exists()]
    wanted = [word for name in lists for word in ("-r", str(ROOT / name))]
    pip = [str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check"]
    subprocess.run([*pip, *wanted], check=True)
    subprocess.run([str(computer.program(VENV, "pyright")), "--version"], check=True, stdout=subprocess.DEVNULL)


def install_gitleaks() -> None:
    """It is not on PyPI, so it comes from its own releases. The checksum proves it is the right file."""
    target = computer.program(VENV, "gitleaks")
    if target.exists():
        return
    chip = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
    build = f"{platform.system().lower()}_{chip}"
    kind = "zip" if computer.WINDOWS else "tar.gz"
    url = f"https://github.com/gitleaks/gitleaks/releases/download/v{GITLEAKS}/gitleaks_{GITLEAKS}_{build}.{kind}"
    download = subprocess.run(["curl", "-fsSL", url], check=True, capture_output=True).stdout
    if hashlib.sha256(download).hexdigest() != GITLEAKS_SUMS[build]:
        sys.exit("The gitleaks download is not the file it should be, so it was not installed.")
    if computer.WINDOWS:
        target.write_bytes(ZipFile(BytesIO(download)).read("gitleaks.exe"))
    else:
        with tarfile.open(fileobj=BytesIO(download)) as archive:
            target.write_bytes(archive.extractfile("gitleaks").read())
    target.chmod(0o755)


def install_pstack() -> None:
    """Lauren Tan's skills, for the agents to read. A fixed version, so it only changes when the kit changes."""
    target = ROOT / ".claude/pstack"
    marker = target / "WHOLE_VERSION"
    if marker.exists() and marker.read_text() == PSTACK:
        return
    url = f"https://codeload.github.com/cursor/plugins/tar.gz/{PSTACK}"
    download = subprocess.run(["curl", "-fsSL", url], check=True, capture_output=True).stdout
    inside = f"plugins-{PSTACK}/harness/pstack/claude-code/"
    with tarfile.open(fileobj=BytesIO(download)) as archive:
        for item in archive.getmembers():
            name = item.name.removeprefix(inside)
            wanted = name.startswith(("skills/", "agents/", "docs/", "README.md", "LICENSE")) and "/images/" not in name
            if item.isfile() and name != item.name and wanted and ".." not in name:
                (target / name).parent.mkdir(parents=True, exist_ok=True)
                (target / name).write_bytes(archive.extractfile(item).read())
    marker.write_text(PSTACK)


def install_web_tools() -> None:
    """The web checks have a package.json of their own, so they don't mix with the app's packages."""
    if not (ROOT / "package.json").exists():
        return
    if not shutil.which("npm"):
        sys.exit("This web project needs Node 22 or newer. Get it from https://nodejs.org")
    for folder in (ROOT / "checks/web", ROOT):
        command = "ci" if (folder / "package-lock.json").exists() else "install"
        subprocess.run([computer.command("npm"), command, "--no-fund", "--no-audit", "--loglevel=error"], cwd=folder, check=True)
    browser = [computer.command("npx"), "playwright", "install", "chromium", "--only-shell"]
    subprocess.run(browser, cwd=ROOT / "checks/web", check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    install_pstack()
    if "--pstack" not in sys.argv:
        if not computer.has_python3():
            sys.exit(computer.NO_PYTHON3)
        install_python_tools()
        install_gitleaks()
        install_web_tools()
    print("The tools are installed.")
