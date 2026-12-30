"""Tests may never open a real window or touch the real home folder. This stops them before they start."""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "checks"))
import computer
import quiet

if "G_KIT_HOME" not in os.environ or os.environ.get("QT_QPA_PLATFORM") != "offscreen" or os.environ["HOME"] != os.environ["G_KIT_HOME"]:
    pytest.exit("Run the tests with: python3 checks/go.py --test tests/...", returncode=1)

# Tests run in several programs at once. Each one gets a pretend home of its own, so none sees what another one saved.
if worker := os.environ.get("PYTEST_XDIST_WORKER"):
    own = Path(os.environ["G_KIT_HOME"], worker)
    own.mkdir(exist_ok=True)
    os.environ.update(computer.pretend_home(str(own)), G_KIT_HOME=str(own))

quiet.no_crash_window()
quiet.own_settings(os.environ["G_KIT_HOME"])
quiet.type_every_letter()
quiet.stay_on_this_computer()
