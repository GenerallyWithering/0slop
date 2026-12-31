"""Which tests are about a file, and which files a failed test is in."""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

from place import git, is_test

CODE = (".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".vue", ".svelte", ".go", ".rs", ".rb", ".php", ".java", ".kt", ".cs", ".swift", ".c", ".cc", ".cpp", ".dart", ".ex", ".exs", ".cxx", ".lua")
# In these a test can use a file without naming it: the class is enough, or the folder.
BY_CLASS, BY_FOLDER = (".java", ".kt", ".cs", ".swift", ".php"), (".go",)
TESTS_INSIDE = re.compile(r"^\s*#\[(?:cfg\(test\)|(?:\w+::)*test\b)", re.MULTILINE)   # Rust keeps tests in the file itself
# When more than this fails, it isn't chance.
MOST_AGAIN = 30


def tests_about(copy: Path, name: str) -> list[str]:
    """The tests that take in this file, or name it."""
    path = Path(name)
    stem = path.parent.name if path.stem in ("index", "__init__", "mod", "main") else path.stem
    named = rf"\b{re.escape(stem)}\b"
    takes_in = rf"^.*(import|require|from|include|use|open|read|load).*{named}"
    # A test can also start a script by its name. One plain word in quotes can mean anything, so it needs its ending or an _ in it.
    by_name = rf"[\"'/]{re.escape(stem)}({re.escape(path.suffix)}{'|' if re.search('[_-]', stem) else ''})[\"']"
    word = re.compile(named if path.suffix in BY_CLASS else rf"{takes_in}|{by_name}", re.MULTILINE)
    same_name = re.compile(rf"(^|[_.-])(Test)?{re.escape(stem)}(Tests?|TestCase|Spec|IT)?([_.-]|$)")
    tests = [one for one in git("ls-files", "--cached", "--others", "--exclude-standard", where=copy).splitlines() if is_test(one) and one.endswith(CODE) and (copy / one).is_file()]
    beside = [one for one in tests if path.suffix in BY_FOLDER and Path(one).parent == path.parent]
    inside = [name] if path.suffix == ".rs" and TESTS_INSIDE.search((copy / name).read_text(errors="replace")) else []
    return inside + [one for one in tests if one in beside or same_name.search(Path(one).name) or word.search((copy / one).read_text(errors="replace"))]


def files_of(copy: Path, failed: Iterable[str]) -> list[str]:
    """The files to run once more. None when one of these tests doesn't say where it is, or when too much fails."""
    failed, found = list(failed), set()
    for name in failed:
        words = [word for word in re.split(r"::|[\s,]+", name) if is_test(word) and (copy / word).is_file()]
        if not words or len(failed) > MOST_AGAIN:
            return []
        found.update(words)
    return sorted(found)
