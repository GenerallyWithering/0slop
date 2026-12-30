"""Makes a tiny throwaway app with the kit installed.

    python3 trial/make_trial.py FOLDER
"""

import shutil
import subprocess
import sys
from importlib import import_module
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "new-project"))
new_project = import_module("setup")


def make(folder: Path) -> None:
    if folder.exists():
        sys.exit(f"{folder} already exists. Pick another name, so nothing gets overwritten.")
    new_project.put_kit(folder)
    shutil.copytree(KIT / "trial/app", folder, dirs_exist_ok=True, ignore=new_project.LEFT_OUT)
    subprocess.run([sys.executable, "checks/install.py"], cwd=folder, check=True)
    subprocess.run(["git", "init", "--quiet", "--initial-branch", "main"], cwd=folder, check=True)
    subprocess.run(["git", "add", "--all"], cwd=folder, check=True)
    subprocess.run(["git", "commit", "--quiet", "-m", "Start"], cwd=folder, check=True)
    subprocess.run([folder / ".venv/bin/python", "checks/check_the_checks.py"], cwd=folder, check=True)
    print(f"Ready. Open {folder} in Claude Code.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    make(Path(sys.argv[1]).expanduser().resolve())
