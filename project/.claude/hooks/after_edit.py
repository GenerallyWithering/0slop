"""After each edit: runs the checks on the changed file."""

import json
from pathlib import Path

import kit
from go import judge

from trial import warnings_in

path = Path(kit.event()["tool_input"].get("file_path", "")).resolve()
copy = kit.copy_of(path) if path.is_file() else None
if copy:
    good, report = judge(copy, [path.relative_to(copy.resolve()).as_posix()], tests=False)
    if not good:
        kit.send_back(report)
    if warnings_in(report):
        answer = {"hookEventName": "PostToolUse", "additionalContext": warnings_in(report)}
        print(json.dumps({"hookSpecificOutput": answer}))
