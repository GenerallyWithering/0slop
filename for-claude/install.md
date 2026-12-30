# How to install 0Slop, for Claude

The person doesn't write code. Do all of this yourself, and only tell them in plain words what you do and what you need a yes for.

1. **Python and git.** On a Mac, run `xcode-select -p` first. If it fails, both are missing: say so, and after a yes run `xcode-select --install`. They click Install in the window that opens. On Windows, `python3 --version` has to work. If it doesn't, after a yes: `winget install 9NQ7512CXL7T -e --accept-package-agreements --disable-interactivity`, `pymanager install --configure -y` and `pymanager install 3.14`. Then they close the Claude app and open it again.
2. **Get the folder.** Did they give you one, or a zip? Use that, and unpack a zip in a new temporary folder. Is `~/0slop` there already, and did they give you nothing? Go to step 3. Else run `git clone <address>` in a new temporary folder. Without git, download `<address>/archive/refs/heads/main.zip`. If GitHub says it doesn't exist, ask for the folder.
3. **Run the script** `install_skills.py` in that folder, or in `~/0slop`: `python3 "<folder>/install_skills.py"`. It puts everything in its place and can run again at any time.
4. **Do what it says,** until it gives you the five steps. Never delete or move something of theirs to make it fit without asking.
