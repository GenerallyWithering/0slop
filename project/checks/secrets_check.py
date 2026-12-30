"""Looks for passwords, keys and tokens in every file, with gitleaks."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import computer
from found import Problem, start_json

GITLEAKS = computer.own_tool("gitleaks")
BIGGEST = 5_000_000


def find(root: Path, files: list[str]) -> set[Problem]:
    """Only looks at files that git would send, so it copies those first."""
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder).resolve() / "files"
        for name in files:
            if (root / name).stat().st_size < BIGGEST:
                (copy / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(root / name, copy / name)
        if not copy.exists():
            return set()
        command = [str(GITLEAKS), "dir", str(copy), "--no-banner", "--log-level", "error", "--redact"]
        command += ["--ignore-gitleaks-allow", "--report-format", "json", "--report-path", "-"]
        found = start_json(command, copy)
        return {
            Problem(Path(item["File"]).relative_to(copy).as_posix(), item["StartLine"], "no-secrets", item["Description"])
            for item in found
        }
