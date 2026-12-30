"""The checks for JavaScript, TypeScript and React."""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import computer
from found import ChecksBroken, Problem, start, start_json, too_long

SETTINGS = Path(__file__).resolve().parent / "web"
TOOLS = SETTINGS / "node_modules/.bin"

# These say which of the kit's rules they are about. Every other one is a mistake that ESLint knows by itself.
OURS = ("kit/comments", "no-restricted-syntax")

SCREENS = "tests/screens"
START = "tests/screens/start.json"
SCREEN_CODE = ("src/app/", "src/components/", "src/features/", "src/hooks/", "src/pages/", "src/routes/")
SHARED_CODE = ("src/components/", "src/hooks/", "src/lib/", "src/utils/", "src/types/")
ROUTE = re.compile(r"""<Route\b.*?\bpath=["']([^"'*]+)["']""")
HARD_STYLE = re.compile(
    r"#[0-9a-f]{3,8}\b(?=[^{]*(;|$))|\b(rgb|hsl|hwb|lab|lch|oklab|oklch)a?\(\s*\d"
    r"|\b(font|font-size|font-family|gap|border-radius|(padding|margin)[a-z-]*)\s*:[^;]*[1-9]\S*(px|rem|em)\b",
    re.IGNORECASE,
)


PLAIN = (".js", ".jsx", ".mjs", ".cjs")
# "This has no type" and "install types for this". Plain JavaScript has none, also when TypeScript reads it.
ABOUT_MISSING_TYPES = re.compile(r"TS(7\d{3}|2307|258\d|259\d):")
MODULE = re.compile(r"^\s*(import|export)\b|\brequire\(|\bmodule\.exports\b", re.MULTILINE)


def is_shared(root: Path, path: str, name: str) -> bool:
    """Scripts on one page can use each other's names, and a project can say that a name comes from somewhere else."""
    name = re.escape(name)
    ways = [rf"(window|globalThis|global|self)\.{name} *=", rf"/\* *globals?.*[^[:alnum:]_$]{name}([^[:alnum:]_$]|$)"]
    if not MODULE.search((root / path).read_text(errors="replace")):
        ways.append(rf"^(async )?(function[*]?|var|let|const|class) +{name}([^[:alnum:]_$]|$)")
    return says(root, ways, "*.js", "*.mjs", "*.cjs", "*.ts", "*.html") or says(root, [rf"(^|[^[:alnum:]_$]){name}([^[:alnum:]_$]|$)"], "*config*", ".eslintrc*", "package.json")


def says(root: Path, ways: list[str], *files: str) -> bool:
    command = ["git", "grep", "--untracked", "-qE", *(word for way in ways for word in ("-e", way)), "--", *files]
    return subprocess.run(command, cwd=root, capture_output=True).returncode == 0


def eslint(root: Path, files: list[str]) -> set[Problem]:
    config = ["--config", str(SETTINGS / "eslint.config.js"), "--no-inline-config", "--no-warn-ignored", "--format", "json"]
    problems = set()
    for file in start_json([*computer.web_tool(TOOLS, "eslint"), *config, "--", *files], root):
        path = Path(file["filePath"]).relative_to(root).as_posix()
        for item in file["messages"]:
            if item.get("fatal"):
                problems.add(Problem(path, item.get("line", 1), "file-must-parse", item["message"]))
            elif item["ruleId"].startswith("@typescript-eslint/"):
                problems.add(Problem(path, item["line"], "types-match", item["message"]))
            elif item["ruleId"] in OURS:
                problems.add(Problem(path, item["line"], item["message"]))
            elif item["ruleId"] != "no-undef" or not is_shared(root, path, item["message"].split("'")[1]):
                problems.add(Problem(path, item["line"], "breaks-when-it-runs", item["message"]))
    return problems


def styles(root: Path, files: list[str]) -> set[Problem]:
    """ESLint doesn't read style sheets. Only the ones in src/styles hold colors, fonts and spacing."""
    sheets = [name for name in files if name.endswith((".css", ".scss")) and not name.startswith("src/styles/")]
    return {
        Problem(name, number, "style-file-only")
        for name in sheets
        for number, line in enumerate((root / name).read_text().splitlines(), 1)
        if HARD_STYLE.search(line)
    }


def is_installed() -> bool:
    """A computer without Node can still work on a project in another language."""
    return (TOOLS / "eslint").exists()


def quick(root: Path, files: list[str]) -> set[Problem]:
    """The checks that look at one file at a time."""
    code = [name for name in files if not name.endswith((".css", ".scss"))]
    return (eslint(root, code) if code else set()) | styles(root, files) | too_long(root, files)


def typescript(root: Path) -> set[Problem]:
    if not (root / "tsconfig.json").exists():
        return set()
    shown = start([*computer.web_tool(TOOLS, "tsc"), "--project", str(root), "--noEmit", "--strict", "--pretty", "false"], root, (0, 1, 2))
    found = re.findall(r"^(.+?)\((\d+),\d+\): error (TS\d+: .+)$", shown, re.MULTILINE)
    if not found and "error TS" in shown:
        raise ChecksBroken(f"TypeScript could not start:\n{shown}")
    return {
        Problem(path, int(line), "types-match", message)
        for path, line, message in found
        if not (path.endswith(PLAIN) and ABOUT_MISSING_TYPES.match(message))
    }


def imports(root: Path) -> dict[str, list[tuple[str, str, bool]]]:
    """For each file, what it imports: the words in the code, the file they lead to, and if it is only a type."""
    config = ["--config", str(SETTINGS / "cruise.json"), "--output-type", "json"]
    if (root / "tsconfig.json").exists():
        config += ["--ts-config", "tsconfig.json"]
    modules = start_json([*computer.web_tool(TOOLS, "depcruise"), *config, "src"], root)["modules"]
    return {
        module["source"]: [
            (found["module"], found["resolved"], "type-only" in found["dependencyTypes"]) for found in module["dependencies"]
        ]
        for module in modules
    }


def line_of(root: Path, path: str, words: str) -> int:
    lines = (root / path).read_text().splitlines()
    return next((number for number, line in enumerate(lines, 1) if re.search(rf"""["'`]{re.escape(words)}["'`]""", line)), 1)


def leaves_feature(path: str, target: str) -> bool:
    feature, wanted = (name.split("/")[2] if name.startswith("src/features/") else None for name in (path, target))
    if feature:
        return target.startswith("src/app/") or (wanted is not None and wanted != feature)
    return path.startswith(SHARED_CODE) and (wanted is not None or target.startswith("src/app/"))


def is_server(path: str) -> bool:
    return path.startswith("src/server/") or ".server." in Path(path).name


def reaches_server(path: str, graph: dict, seen: set[str]) -> bool:
    if is_server(path):
        return True
    if path in seen:
        return False
    seen.add(path)
    return any(reaches_server(target, graph, seen) for _, target, only_type in graph.get(path, []) if not only_type)


def borders(root: Path) -> set[Problem]:
    graph = imports(root)
    problems = set()
    for path, found in graph.items():
        for words, target, only_type in found:
            if leaves_feature(path, target):
                problems.add(Problem(path, line_of(root, path, words), "features-stay-apart"))
            if path.startswith(SCREEN_CODE) and not is_server(path) and not only_type and reaches_server(target, graph, set()):
                problems.add(Problem(path, line_of(root, path, words), "screens-without-server"))
    return problems


def knip(root: Path) -> set[Problem]:
    if not (root / "package.json").exists():
        return set()
    command = [*computer.web_tool(TOOLS, "knip"), "--directory", str(root), "--reporter", "json", "--no-progress"]
    problems = set()
    ours = [file for file in start_json(command, root)["issues"] if not file["file"].startswith("checks/")]
    for file in ours:
        for kind in ("files", "exports", "types", "enumMembers"):
            for item in file.get(kind, []):
                problems.add(Problem(file["file"], item.get("line", 1), "no-dead-code", f"unused: {item['name']}"))
    return problems


def free_port() -> int:
    with socket.socket() as one:
        one.bind(("127.0.0.1", 0))
        return one.getsockname()[1]


def look(root: Path, pages: list[dict], looks: dict | None = None, pictures: Path | None = None) -> list[list[str]]:
    wanted = {"pages": pages, "looks": looks or {}, "pictures": str(pictures) if pictures else None}
    return start_json(["node", str(SETTINGS / "look.js"), json.dumps(wanted)], root, (0,))


def looks_of(root: Path) -> dict:
    return json.loads((root / START).read_text()).get("looks", {})


def listed_pages(root: Path) -> list[dict]:
    """Every page in tests/screens/. An entry is an address, or {"name", "page", "saved"} for a page with things in it."""
    pages = []
    for file in sorted((root / SCREENS).glob("*.json")):
        if file.name == Path(START).name:
            continue
        for entry in json.loads(file.read_text()):
            one = {"page": entry} if isinstance(entry, str) else entry
            slug = re.sub(r"\W+", "-", one["page"]).strip("-") or "home"
            saved = {key: value if isinstance(value, str) else json.dumps(value) for key, value in one.get("saved", {}).items()}
            name = f"{file.stem}-{one['name']}" if "name" in one else slug
            pages.append({"name": name, "page": one["page"], "saved": saved, "file": file, "words": one.get("name", one["page"])})
    return pages


@contextmanager
def running(root: Path) -> Iterator[list[dict]]:
    """Starts the app, waits until it answers, and gives every listed page with its address."""
    port = str(free_port())
    address = f"http://localhost:{port}"
    command = [word.replace("{port}", port) for word in json.loads((root / START).read_text())["start"].split()]
    command[0] = computer.command(command[0])
    with subprocess.Popen(command, cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True) as app:
        try:
            wait = ["--retry", "30", "--retry-delay", "1", "--retry-connrefused"]
            if subprocess.run(["curl", "-s", "--noproxy", "localhost", "-o", os.devnull, *wait, address]).returncode:
                raise ChecksBroken(f"The app didn't start with: {' '.join(command)}")
            yield [{"name": one["name"], "url": address + one["page"], "saved": one["saved"]} for one in listed_pages(root)]
        finally:
            computer.stop(app, group=True)


def screens(root: Path) -> set[Problem]:
    """Opens every page in a hidden browser. See web/look.js."""
    pages = {one["name"]: one for one in listed_pages(root)}
    if not (root / START).exists() or not pages:
        missing = Problem("package.json", 1, "screens-listed", f"{START} or a list of pages is missing.")
        return {missing} if (root / "index.html").exists() else set()
    with running(root) as addresses:
        found = look(root, addresses, looks_of(root))
    problems = set()
    for name, rule, detail in found:
        file = pages[name]["file"].relative_to(root).as_posix()
        problems.add(Problem(file, line_of(root, file, pages[name]["words"]), rule, f"On {name}: {detail}"))
    return problems


def unlisted_pages(root: Path) -> set[Problem]:
    """Each <Route path> has to be in tests/screens/. A part like :id fits anything, and * is no page of its own."""
    pages = listed_pages(root)
    if not pages:
        return set()
    problems = set()
    for file in (one for one in (root / "src").rglob("*") if one.suffix in (".tsx", ".jsx", ".js")):
        for number, line in enumerate(file.read_text().splitlines(), 1):
            for path in ROUTE.findall(line):
                wanted = re.sub(r":\w+\??", "[^/]+", path.strip("/"))
                if not any(re.search(rf"(^|/){wanted}(/|$)", one["page"].partition("?")[0].strip("/")) for one in pages):
                    problems.add(Problem(file.relative_to(root).as_posix(), number, "screens-listed", f"{path} is missing."))
    return problems


def whole(root: Path) -> set[Problem]:
    """The checks that need the whole project. They don't wait for each other."""
    if not (root / "src").is_dir():
        return set()
    with ThreadPoolExecutor() as pool:
        return set().union(*pool.map(lambda find: find(root), (typescript, borders, knip, screens, unlisted_pages)))


if __name__ == "__main__":
    # pictures.py starts this, because it needs a newer Python than the hooks have.
    with running(Path.cwd()) as every_page:
        look(Path.cwd(), every_page, looks_of(Path.cwd()), pictures=Path(sys.argv[1]))
