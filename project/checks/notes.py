"""Two jobs at the same time both add a line to the same notes, like a status page. Both lines can stay."""

import subprocess
import tempfile
from pathlib import Path


def git(copy: Path, *command: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *command], cwd=copy, capture_output=True)


def only_adds(folder: Path, side: str) -> bool:
    ran = git(folder, "diff", "--no-index", "--numstat", "before", side)
    return ran.stdout.split(b"\t")[1:2] in ([], [b"0"])


def keep_both(copy: Path, clash: list[str]) -> bool:
    """Finishes a merge when all that clashes is notes in which both sides only added lines. Otherwise nothing changes."""
    whole = {}
    for name in clash:
        if not name.endswith(".md"):
            return False
        with tempfile.TemporaryDirectory() as place:
            folder = Path(place)
            for stage, side in enumerate(("before", "ours", "theirs"), start=1):
                shown = git(copy, "show", f":{stage}:{name}")
                if shown.returncode:
                    return False   # New on both sides, or gone on one.
                (folder / side).write_bytes(shown.stdout)
            if not (only_adds(folder, "ours") and only_adds(folder, "theirs")):
                return False
            whole[name] = git(folder, "merge-file", "-p", "--union", "ours", "before", "theirs").stdout
    for name, text in whole.items():
        (copy / name).write_bytes(text)
    git(copy, "add", "--", *whole)
    return bool(whole) and not git(copy, "commit", "--quiet", "--no-verify", "--no-edit").returncode
