"""Where code could be shorter or simpler, as far as a script can see. `slop.py --code --look` shows it. Nothing here is a mistake."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path

import computer
from found import ChecksBroken, start_json

# Ruff's own rules about the same thing in fewer words, leftovers, and too many branches.
RULES = "SIM,C4,C901,PIE,RET504,RET505,FURB,PERF,F401,F841,ERA,PLR1714,PLR1730,PLR5501"
ONLY_TASTE = "SIM300,C408,PERF203"
SAME_LINES = 8
MOST = 12
LONGEST_LINE = 300


def tips(root: Path, names: list[str]) -> list[str]:
    """For Python only. Per file, because one messy file is one job."""
    files = [name for name in names if name.endswith(".py")]
    if not files:
        return []
    tool = computer.own_tool("ruff")
    if not tool.exists():
        raise ChecksBroken("The tools for it are not installed. Run: python3 checks/install.py")
    found: dict[str, list[dict]] = defaultdict(list)
    for item in start_json([str(tool), "check", "--isolated", "--no-cache", "--select", RULES, "--ignore", ONLY_TASTE, "--output-format", "json", "--", *files], root):
        found[Path(item["filename"]).resolve().relative_to(root.resolve()).as_posix()].append(item)
    told = []
    for name in sorted(found, key=lambda one: -len(found[one]))[:MOST]:
        kinds = Counter(item["code"] or "?" for item in found[name])
        first = {item["code"] or "?": item for item in reversed(found[name])}
        examples = [f"{first[code]['message']} (line {first[code]['location']['row']})" for code, _ in kinds.most_common(3)]
        told.append(f"- {name}: {len(found[name])} places, like {'; '.join(examples)}")
    return told


def twice(root: Path, names: list[str]) -> list[str]:
    """The same lines in two places, whatever the language."""
    seen: dict[tuple[str, ...], tuple[str, int]] = {}
    pairs: dict[tuple[str, str], list[int]] = {}
    for name in names:
        text = (root / name).read_text(errors="replace")
        if text.lstrip().startswith("<?xml"):
            continue   # Translations for Qt end in .ts too.
        lines = [(number, line.strip()) for number, line in enumerate(text.splitlines(), 1)]
        # Brackets alone and long lines of data say nothing about copied code.
        lines = [(number, line) for number, line in lines if any(letter.isalnum() for letter in line) and len(line) < LONGEST_LINE]
        after = 0
        for start in range(len(lines) - SAME_LINES + 1):
            block = tuple(line for _, line in lines[start : start + SAME_LINES])
            if len(set(block)) < SAME_LINES - 2 or all(line.startswith(("import ", "from ", "#", "//")) for line in block):
                continue
            place = (name, lines[start][0])
            other = seen.setdefault(block, place)
            if other == place or start < after or other[0] == name and place[1] - other[1] < SAME_LINES:
                continue
            after = start + SAME_LINES
            pair = pairs.setdefault((other[0], name), [other[1], place[1], 0])
            pair[2] += SAME_LINES
    order = sorted(pairs.items(), key=lambda one: -one[1][2])
    return [f"- {one}:{at[0]} and {other}:{at[1]}, about {at[2]} lines" for (one, other), at in order[:MOST]]


def look(root: Path, names: list[str]) -> str:
    told = []
    try:
        shorter = tips(root, names)
        told += ["Python that says it in more words than it needs:", *shorter] if shorter else []
    except ChecksBroken as reason:
        told.append(f"NOT LOOKED AT: Python. {reason}")
    copied = twice(root, names)
    told += ["The same lines in two places:", *copied] if copied else []
    return "\n".join(["# What could be shorter", "Only hints. Open the place before you believe it.", *(told or ["Nothing."])])
