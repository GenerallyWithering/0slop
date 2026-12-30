---
name: update-project
description: Brings an older project up to date with the newest kit. Use it when the person types /update-project in a project that has the kit, or asks for the newest rules there.
---

# Update project

1. Run `git -C "${CLAUDE_SKILL_DIR}/.." rev-parse --show-toplevel` to find the kit, then `git -C <kit> pull --ff-only`. If that fails, tell the person and go on with the kit as it is.
   Does the project have a `.0slop` folder? Then it was there before 0Slop: run `python3 "${CLAUDE_SKILL_DIR}/../existing-project/add.py" --update "<the project folder>"`, tell them what it says, and stop here.
2. Run `python3 "${CLAUDE_SKILL_DIR}/update.py" "<the project folder>"`. It replaces the kit's files, keeps the app and everything the person decided, and tests all of it. If anything fails, it puts everything back.
3. **It says both changed the same lines:** show the person each file, what the project changed and what the kit changed, and say which one you would take. After they pick, run it again with `--keep <files>` for the project's version or `--take <files>` for the kit's.
4. **The project fails with the new kit:** nothing was changed. Tell the person what fails, and offer to fix that as a normal job first.
5. Tell them in a few lines what is new, in plain words, and to open a new chat.
