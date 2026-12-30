"""What each language needs before its project can be tested: from the files that are there, never from what is usual somewhere else."""

from __future__ import annotations

import json
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path

# Free checkers that many people use. 0Slop only offers them: adding one is up to the person.
CHECKERS = {
    "Python": "Ruff: python3 -m pip install ruff, then ruff check .",
    "JavaScript": "ESLint: npm init @eslint/config@latest, then npx eslint .",
    "Go": "go vet ./... is part of Go",
    "Rust": "Clippy is part of Rust: cargo clippy",
    "Ruby": "RuboCop: bundle add rubocop, then bundle exec rubocop",
    "PHP": "PHPStan: composer require --dev phpstan/phpstan, then vendor/bin/phpstan analyse src",
    "Java": "Checkstyle, with its plugin for Maven or Gradle",
    "Kotlin": "detekt, with its plugin for Gradle",
    "C#": "dotnet format --verify-no-changes is part of .NET",
    "C++": "clang-tidy, which comes with LLVM",
    "Swift": "SwiftLint: brew install swiftlint, then swiftlint",
    "Dart": "dart analyze is part of Dart",
    "Elixir": "Credo: add credo to mix.exs, then mix credo",
}
ENDINGS = {
    "Python": (".py",), "JavaScript": (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte"), "Go": (".go",), "Rust": (".rs",),
    "Ruby": (".rb",), "PHP": (".php",), "Java": (".java", ".kt"), "C#": (".cs",), "C++": (".c", ".cc", ".cpp", ".cxx"), "Swift": (".swift",), "Dart": (".dart",), "Elixir": (".ex", ".exs"),
}
WINDOW = "It opens a window on the screen and can't be hidden, so 0Slop doesn't start it. The person tries it."
# Folders that hold all tests, and names of files that are a test wherever they are.
TEST_FOLDERS = re.compile(r"^((?:[^/]+/)?(?:tests?|specs?|Tests|e2e|cypress|[\w.]+\.Tests?))/")
TEST_NAMES = (
    (r"\.(test|spec)\.\w+$", lambda name: "*" + "".join(Path(name).suffixes[-2:])),
    (r"_(test|spec)\.\w+$", lambda name: "*_" + name.rpartition("_")[2]),
    (r"^test_.*\.py$", lambda name: "test_*.py"),
    (r"^tests\.py$", lambda name: name),
    (r"(?<=[a-z\d])(Tests?|IT|Spec)\.(java|kt|cs|swift|php)$", lambda name: "*" + re.search(r"(Tests?|IT|Spec)\.\w+$", name)[0]),
)
IN_TEST_FOLDER = re.compile(r"(^|/)(tests?|specs?|__tests__|Tests|e2e|cypress|[\w.]+\.Tests?)/")
HELPER = re.compile(r"(^|/)(__init__|conftest|mod|[\w.-]*(helpers?|setup|utils|fixtures?|mocks?|support))\.\w+$", re.IGNORECASE)


def tests_in(files: list[str]) -> list[str]:
    """The files that are really a test. Where a language names its tests, everything else in the folder is a helper."""
    code = [name for name in files if name.endswith(tuple(ending for endings in ENDINGS.values() for ending in endings))]
    named = {name for name in code if any(re.search(one, Path(name).name) for one, _ in TEST_NAMES)}
    kinds = {Path(name).suffix for name in named}
    return [name for name in code if name in named or (IN_TEST_FOLDER.search(name) and Path(name).suffix not in kinds and not HELPER.search(name))]


@dataclass
class Place:
    """One folder of the project with code in one language."""

    root: Path
    at: str                       # "" for the project folder itself, or like "web/"
    language: str
    files: list[str]              # what git has in this folder, seen from this folder
    commands: list[tuple[str, str]]   # what its Makefile and GitHub run here, and where that was found
    link: list[str] = field(default_factory=list)
    packages: list[str] = field(default_factory=list)
    install: str = ""
    checks: list[str] = field(default_factory=list)
    all: list[str] = field(default_factory=list)
    some: str = ""
    start: str = ""
    env: dict[str, str] = field(default_factory=dict)
    where: list[str] = field(default_factory=list)
    from_file: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def has(self, *names: str) -> str:
        """The first of these files that is there."""
        return next((name for name in names if name in self.files), "")

    def like(self, pattern: str) -> list[str]:
        return [name for name in self.files if re.search(pattern, name)]

    def read(self, name: str) -> str:
        file = self.root / self.at / name
        return file.read_text(errors="replace") if name and file.is_file() else ""

    def on_disk(self, name: str) -> bool:
        """There, but not in git: installed packages."""
        return (self.root / self.at / name).exists() and not any(one.startswith(f"{name}/") for one in self.files)

    def take(self, what: str, value: str | list | dict, source: str) -> None:
        setattr(self, what, value)
        self.from_file[what] = source

    def own(self, pattern: str) -> list[tuple[str, str]]:
        """The project's own commands that do this. The same tool counts once."""
        found: dict[str, tuple[str, str]] = {}
        for command, source in self.commands:
            tool = re.search(pattern, command)
            if tool:
                found.setdefault(tool[0], (command, source))
        return list(found.values())

    def tests(self) -> list[str]:
        """The files with tests in this language."""
        mine = [name for name in self.files if name.endswith(ENDINGS[self.language])]
        named = [name for name in mine if any(re.search(one, Path(name).name) for one, _ in TEST_NAMES)]
        return named + [name for name in mine if TEST_FOLDERS.match(name) and name not in named]

    def test_with(self, own: str, usual: str, some: str, why: str) -> None:
        """Its own command for all tests wins from the usual one."""
        mine = self.own(own)[:1]
        self.take("all", [to_the_end(mine[0][0] if mine else usual)], mine[0][1] if mine else why)
        self.some = some

    def check_with(self, own: str, usual: dict[str, str]) -> None:
        """What it checks with already: its own commands, or the tools that have settings here."""
        mine = self.own(own)
        there = {name: command for name, command in usual.items() if self.has(name)}
        if mine:
            self.take("checks", [command for command, _ in mine], ", ".join(dict.fromkeys(source for _, source in mine)))
        elif there:
            self.take("checks", list(dict.fromkeys(there.values())), ", ".join(there))

    def started_by(self, *ways: tuple[bool | str | list, str, str]) -> None:
        """The first way that fits: a condition, the command, and the file that shows it."""
        for fits, command, source in ways:
            if fits:
                return self.take("start", command, source)
        return None


def to_the_end(command: str) -> str:
    """One old failure may not hide the tests after it. And a report for GitHub would stay behind as a new file."""
    command = re.sub(r" (-x|--exitfirst|--maxfail[= ]\d+|--bail(=\d+)?|-failfast|--fail-fast)(?= |$)", "", command)
    command = re.sub(r" --?(coverprofile|covermode|coverpkg|cov-report|junitxml|junit-xml)[= ]\S+", "", command)
    for tool, flag in ((r"\bcargo test\b", "--no-fail-fast"), (r"\bmvnw?\b", "-fae"), (r"\bgradlew?\b", "--continue")):
        if flag not in command:
            command = re.sub(tool, lambda found, flag=flag: f"{found[0]} {flag}", command, count=1)
    return command


def table(text: str, name: str) -> str:
    """One part of a TOML or ini file. Python only reads TOML by itself since 3.11, and this has to work on 3.9."""
    found = re.search(rf"^\[{re.escape(name)}\][ \t]*(?:#.*)?\n(.*?)(?=^\[|\Z)", text, re.MULTILINE | re.DOTALL)
    return found[1] if found else ""


# ---------- one function for each language


def python(place: Place) -> None:
    project, setup = place.read("pyproject.toml"), place.read("setup.cfg")
    wanted = place.like(r"^(requirements[\w.-]*\.txt|Pipfile|requirements/[\w-]+\.txt)$")
    needs = project + setup + "".join(map(place.read, [*wanted, "setup.py", "tox.ini"]))
    folder = next((name for name in (".venv", "venv", "env") if place.on_disk(name)), ".venv")
    itself = bool(table(project, "project") or table(project, "tool.poetry") or place.has("setup.py")) and bool(table(project, "build-system") or place.has("setup.py"))
    extras = [name for name in re.findall(r"^([\w-]+)\s*=", table(project, "project.optional-dependencies"), re.MULTILINE) if name in ("dev", "test", "tests", "testing")]
    listed = " ".join(f"-r {name}" for name in wanted if re.search(r"^requirements([-_.]?(dev|test|tests|testing))?\.txt$", name))
    pip = f"python3 -m venv {folder} && {folder}/bin/python -m pip install -q"
    ways = [
        ("uv.lock", "uv sync"), ("poetry.lock", "POETRY_VIRTUALENVS_IN_PROJECT=true poetry install"), ("pdm.lock", "pdm install"),
        ("Pipfile", "PIPENV_VENV_IN_PROJECT=1 pipenv install --dev"), (listed and wanted[0], f"{pip} {listed}{' -e .' if itself else ''}"),
        (itself and (place.has("pyproject.toml") or "setup.py"), f"{pip} -e {shlex.quote('.[' + ','.join(extras) + ']') if extras else '.'}"),
    ]
    source, install = next(((name, command) for name, command in ways if name and place.has(name)), ("", ""))
    if install:
        place.take("install", install, source)
        place.take("packages", [name for name in ("pyproject.toml", "setup.py", "setup.cfg", "uv.lock", "poetry.lock", "pdm.lock", "Pipfile.lock", *wanted) if place.has(name)], source)
    run = f"{folder}/bin/python" if install or place.on_disk(folder) else "python3"
    if run != "python3":
        place.take("link", [folder], source or folder)
    if itself:
        inside = "src" if place.like(r"^src/.+\.py$") else ""
        place.take("env", {"PYTHONPATH": f"{{copy}}/{place.at}{inside}".rstrip("/")}, "the project is installed in its own packages, and those lead to the first copy")
    place.commands = [(in_environment(command, run), source) for command, source in [*place.commands, *from_tox(place)]]
    tests = place.tests()
    # A plain "test_*" function only runs with pytest. unittest would find nothing and call that fine.
    classes = any("TestCase" in place.read(name) for name in tests)
    pytest = "pytest" in needs or place.own(r"\bpytest\b") or any("import pytest" in place.read(name) for name in tests[:20]) or not classes
    if tests and (pytest or place.has("pytest.ini", "conftest.py", "tests/conftest.py")):
        place.test_with(r"\bpytest\b", f"{run} -m pytest -q", f"{run} -m pytest -q {{files}}", next((name for name in ("pytest.ini", "tox.ini", "pyproject.toml", "setup.cfg", *wanted) if "pytest" in place.read(name)), tests[0]))
    elif tests and place.has("manage.py"):
        place.test_with(r"manage\.py test", f"{run} manage.py test", "", "manage.py")
    elif tests:
        start = "discover -s tests -t ." if place.has("tests/__init__.py") else "discover -s tests" if place.like(r"^tests/test_") else "discover"
        place.test_with(r"\bunittest\b", f"{run} -m unittest {start}", f"{run} -m unittest {{files}}", tests[0])
    tools = {"ruff": "ruff check .", "mypy": "mypy .", "flake8": "flake8", "pyright": "pyright", "pylint": "pylint src"}
    place.check_with(rf"\b({'|'.join(tools)}|black|isort)\b", {})
    if not place.checks:
        there = [name for name in tools if place.has(f"{name}.toml", f".{name}.toml", f"{name}.ini", f".{name}", f"{name}config.json", f".{name}rc") or f"[tool.{name}" in project or f"[{name}]" in setup]
        if there:
            place.take("checks", [f"{run} -m {tools[name]}" for name in there], place.has("ruff.toml", ".ruff.toml", "mypy.ini", ".flake8", "pyrightconfig.json", ".pylintrc", "pyproject.toml", "setup.cfg"))
    main = place.like(r"^(src/)?[\w-]+/__main__\.py$")
    first = place.has("main.py", "app.py", "run.py", "server.py", "src/main.py")
    code = place.read(first) + "".join(map(place.read, main))
    module = Path(first).stem
    if re.search(r"\b(tkinter|pygame|arcade|kivy|wx|pyglet)\b", needs + code):
        place.notes.append(f"Start: {WINDOW}")
        return
    place.started_by(
        (place.has("manage.py"), f"{run} manage.py runserver", "manage.py"),
        (main, f"{run} -m {main and Path(main[0]).parent.name}", main and main[0]),
        ("FastAPI(" in code and first, f"{run} -m uvicorn {module}:app", first),
        ("Flask(" in code and "app.run(" not in code, f"{run} -m flask --app {module} run", first),
        ("streamlit" in code, f"{run} -m streamlit run {first} --server.headless true", first),
        (first, f"{run} {first}", first),
    )


def in_environment(command: str, run: str) -> str:
    """GitHub and a Makefile count on tools that were switched on before. Here they come from the project's own packages."""
    command = re.sub(r"\b(uv|poetry|pipenv|pdm|hatch) run (--?[\w-]+ )*", "", command)
    command = re.sub(r"^((?:\w+=\S+ )*)(pytest|ruff|mypy|pyright|flake8|pylint|black|isort)\b", rf"\1{run} -m \2", command)
    return re.sub(r"^((?:\w+=\S+ )*)python3?(?= )", rf"\1{run}", command)


def from_tox(place: Place) -> list[tuple[str, str]]:
    found = re.search(r"^commands\s*=(.*(?:\n[ \t]+.*)*)", table(place.read("tox.ini"), "testenv"), re.MULTILINE)
    lines = [re.sub(r"\s*\{posargs[^}]*\}", "", line).strip() for line in (found[1] if found else "").splitlines()]
    return [(line, "tox.ini") for line in lines if line and "{" not in line]


RUNNERS = {
    "vitest": "npx vitest run {files}", "jest": "npx jest {files}", "react-scripts": "npx react-scripts test {files}", "mocha": "npx mocha {files}",
    "jasmine": "npx jasmine {files}", "ava": "npx ava {files}", "node --test": "node --test {files}",
}
SCREEN_TESTS = {"playwright": "npx playwright test", "cypress": "npx cypress run"}
LOCKS = {
    "package-lock.json": ("npm", "npm ci"), "npm-shrinkwrap.json": ("npm", "npm ci"), "pnpm-lock.yaml": ("pnpm", "pnpm install --frozen-lockfile"),
    "yarn.lock": ("yarn", "yarn install --frozen-lockfile"), "bun.lock": ("bun", "bun install --frozen-lockfile"), "bun.lockb": ("bun", "bun install --frozen-lockfile"),
}


def javascript(place: Place) -> None:
    if not place.has("package.json"):
        place.take("start", "python3 -m http.server 8000 --bind 127.0.0.1", "index.html")
        return
    try:
        package = json.loads(place.read("package.json"))
    except ValueError:
        place.notes.append("package.json can't be read. Fix that first.")
        return
    scripts = {name: text for name, text in package.get("scripts", {}).items() if isinstance(text, str)}
    needs = {**package.get("dependencies", {}), **package.get("devDependencies", {})}
    lock = place.has(*LOCKS)
    tool, install = LOCKS.get(lock, ("npm", "npm install"))
    if needs or lock:
        place.take("link", ["node_modules"], "package.json")
        place.take("packages", ["package.json", *([lock] if lock else [])], "package.json")
        place.take("install", install, lock or "package.json")

    def script(*names: str) -> str:
        name = next((name for name in names if name in scripts), "")
        return "" if not name else f"{tool} {name}" if name in ("test", "start") else f"{tool} run {name}"

    test = scripts.get("test", "")
    if "no test specified" in test:
        test = ""
    unit = next((name for name in ("test:unit", "unit", "test") if scripts.get(name) and not any(one in scripts[name] for one in SCREEN_TESTS) and (name != "test" or test)), "")
    text = scripts.get(unit, "")
    runner = next((name for name in RUNNERS if re.search(rf"(^|[\s/]){name}\b", text)), "") or ("" if text else next((name for name in RUNNERS if name in needs), ""))
    if not runner and not text and any("node:test" in place.read(name) for name in place.tests()[:20]):
        runner = "node --test"
    every = []
    if unit and "--watch" not in text.replace("--watchAll=false", "").replace("--watch=false", ""):
        every.append((script(unit), f'package.json, "{unit}"'))
    elif runner:
        every.append((RUNNERS[runner].replace(" {files}", ""), "package.json"))
    place.some = RUNNERS.get(runner, "")
    if runner in ("jest", "mocha", "jasmine", "ava", "node --test") and re.fullmatch(rf"{runner}\b[^&|;]*", text) and "--watch" not in text:
        # Its own options stay. The folders and patterns are what one test replaces.
        kept = " ".join(word for word in text.split() if not re.search(r"/['\"]?$|\*", word))
        place.some = f"{'' if runner.startswith('node') else 'npx '}{to_the_end(kept)} {{files}}"
    for name, usual in SCREEN_TESTS.items():
        config = next(iter(place.like(rf"^{name}\.config\.\w+$")), "")
        if not (config or name in needs or f"@{name}/test" in needs):
            continue
        # "--headed" and "--ui" open a browser that the person sees.
        mine = next((one for one, line in scripts.items() if re.search(usual[4:], line) and not re.search(r"--(headed|ui|debug)\b|codegen", line)), "")
        every.append((script(mine) if mine else usual, f'package.json, "{mine}"' if mine else config or "package.json"))
        examples = [one for one in place.tests() if re.search(rf"@?{name}|cy\.", place.read(one))]
        place.notes.append(f"Screens are tested with {name.capitalize()} already. Keep it, and write new tests for screens the same way" + (f", like {place.at}{examples[0]}." if examples else "."))
    if len(every) > 1:
        place.some = ""
    if every and (place.tests() or unit):
        place.take("all", [command for command, _ in every], ", ".join(source for _, source in every))
    else:
        place.some = ""
    checks = [name for name in scripts if re.fullmatch(r"(lint|typecheck|type-check|types|check-types|check:types|tsc|check|format:check|check:format|lint:\w+)", name)]
    checks = [name for name in checks if not re.search(r"--fix|--write|--watch|\b(npm|pnpm|yarn|bun) (run )?test\b", scripts[name]) and "fix" not in name]
    # One that another one already runs would only run twice.
    checks = [name for name in checks if not any(re.search(rf"\brun {re.escape(name)}(?![\w:-])", scripts[other]) for other in checks if other != name)]
    if checks:
        place.take("checks", [f"{tool} run {name}" for name in checks], "package.json")
    else:
        place.check_with(r"\beslint\b|\bbiome\b|\btsc\b", {**{name: "npx eslint ." for name in place.like(r"^(eslint\.config\.\w+|\.eslintrc(\.\w+)?)$")}, "biome.json": "npx biome check ."})
        if place.has("tsconfig.json") and "typescript" in needs and not any("tsc" in one for one in place.checks):
            place.take("checks", [*place.checks, "npx tsc --noEmit"], ", ".join(filter(None, [place.from_file.get("checks"), "tsconfig.json"])))
    opens = next((name for name in ("electron", "@tauri-apps/cli", "nw", "react-native", "expo") if name in needs), "")
    way = next((name for name in ("dev", "start", "serve", "develop") if name in scripts), "")
    if opens or (way and re.search(r"(webpack|parcel|live-server|browser-sync).*( --open| -o\b|$)", scripts[way]) and "--no-open" not in scripts[way] and re.search(r"--open|live-server|browser-sync", scripts[way])):
        place.notes.append(f"Start: {WINDOW}")
        return
    server = place.has("server.js", "index.js", "app.js", "src/index.js", "src/server.js")
    # Vite and others open the browser of the person, unless this says no.
    place.started_by((way, f"BROWSER=none {script(way)}", f'package.json, "{way}"'), ("listen(" in place.read(server), f"node {server}", server), (place.has("index.html"), "python3 -m http.server 8000 --bind 127.0.0.1", "index.html"))


def go(place: Place) -> None:
    place.take("packages", [name for name in ("go.mod", "go.sum") if place.has(name)], "go.mod")
    place.take("install", "go mod download", "go.mod")
    if place.tests():
        # Go tests a folder at a time.
        place.test_with(r"\bgo test\b", "go test ./...", "go test $(printf './%s\\n' {files} | xargs -n1 dirname | sort -u)", "go.mod")
    settings = {name: "golangci-lint run" for name in (".golangci.yml", ".golangci.yaml", ".golangci.toml")}
    place.check_with(r"\bgo vet\b|\bgolangci-lint\b|\bstaticcheck\b", settings)
    programs = place.like(r"^cmd/[^/]+/main\.go$")
    if re.search(r"fyne\.io|gioui\.org|ebiten", place.read("go.mod")):
        place.notes.append(f"Start: {WINDOW}")
        return
    place.started_by((place.has("main.go"), "go run .", "main.go"), (programs, f"go run ./{programs and Path(programs[0]).parent.as_posix()}", programs and programs[0]))
    if len(programs) > 1:
        place.notes.append(f"There are {len(programs)} programs: {', '.join(programs)}")


def rust(place: Place) -> None:
    text = place.read("Cargo.toml")
    place.take("packages", [name for name in ("Cargo.toml", "Cargo.lock") if place.has(name)], "Cargo.toml")
    place.take("install", "cargo fetch", "Cargo.toml")
    inside = next((name for name in place.files if name.endswith(".rs") and re.search(r"#\[(\w+::)*test\b", place.read(name))), "")
    if inside:
        place.test_with(r"\bcargo test\b", "cargo test --workspace" if "[workspace]" in text else "cargo test", "", inside)
    place.check_with(r"\bcargo clippy\b|\bcargo fmt\b.*--check", {"clippy.toml": "cargo clippy", ".clippy.toml": "cargo clippy"})
    if re.search(r"^(eframe|iced|bevy|tauri|gtk4?|slint|winit|macroquad)\b", text, re.MULTILINE) or place.has("src-tauri/Cargo.toml"):
        place.notes.append(f"Start: {WINDOW}")
        return
    place.started_by((place.has("src/main.rs") or "[[bin]]" in text, "cargo run", place.has("src/main.rs") or "Cargo.toml"))


def ruby(place: Place) -> None:
    gems = place.read("Gemfile")
    front = "bundle exec " if gems else ""
    if gems:
        place.take("packages", [name for name in ("Gemfile", "Gemfile.lock") if place.has(name)], "Gemfile")
        place.take("install", "bundle install", "Gemfile")
        inside = [name for name in ("vendor/bundle", ".bundle") if place.on_disk(name)]
        if inside:
            place.take("link", inside, "Gemfile")
    one_by_one = f"""{front}ruby -Ilib -Itest -e 'ARGV.each {{ |one| require "./#{{one}}" }}'"""
    if place.like(r"_spec\.rb$"):
        place.test_with(r"\brspec\b", f"{front}rspec", f"{front}rspec {{files}}", place.has(".rspec") or place.like(r"_spec\.rb$")[0])
    elif place.has("bin/rails") and place.like(r"^test/"):
        place.test_with(r"\brails test\b", "bin/rails test", "bin/rails test {files}", "bin/rails")
    elif place.tests():
        task = re.search(r"Rake::TestTask|task\s+:?test\b|Minitest::TestTask", place.read("Rakefile"))
        usual = f"{front}rake test" if task else f"{one_by_one} $(git ls-files '*_test.rb' '*/test_*.rb')"
        place.test_with(r"\brake test\b", usual, f"{one_by_one} {{files}}", "Rakefile" if task else place.tests()[0])
    place.check_with(r"\brubocop\b|\bstandardrb\b", {".rubocop.yml": f"{front}rubocop", ".standard.yml": f"{front}standardrb"})
    place.started_by((place.has("bin/rails"), "bin/rails server", "bin/rails"), (place.has("config.ru"), f"{front}rackup", "config.ru"), (place.has("app.rb"), f"{front}ruby app.rb", "app.rb"))


def php(place: Place) -> None:
    try:
        package = json.loads(place.read("composer.json") or "{}")
    except ValueError:
        place.notes.append("composer.json can't be read. Fix that first.")
        return
    scripts, needs = package.get("scripts", {}), json.dumps([package.get("require", {}), package.get("require-dev", {})])
    # Composer's packages remember where the project is, so a linked folder would test the code of the first copy.
    ready = "composer install -q --no-interaction && " if package and not place.like(r"^vendor/autoload\.php$") else ""
    if package:
        place.take("packages", [name for name in ("composer.json", "composer.lock") if place.has(name)], "composer.json")
        place.take("install", "composer install --no-interaction", "composer.json")
    tool = "vendor/bin/pest" if "pestphp/pest" in needs else "vendor/bin/phpunit" if "phpunit" in needs or place.has("phpunit.xml", "phpunit.xml.dist") else ""
    if tool and place.tests():
        # PHPUnit takes one file at a time.
        some = f'{ready}{{ bad=0; for one in {{files}}; do {tool} "$one" || bad=1; done; [ $bad = 0 ]; }}'
        usual, why = ("composer test", 'composer.json, "test"') if "test" in scripts else (tool, place.has("phpunit.xml", "phpunit.xml.dist", "composer.json"))
        place.test_with(r"\bcomposer (run )?test\b|\bphpunit\b|\bpest\b|\bartisan test\b", usual, some, why)
        place.all = [ready + place.all[0]]
    mine = {"phpstan.neon": "vendor/bin/phpstan analyse", "phpstan.neon.dist": "vendor/bin/phpstan analyse", "psalm.xml": "vendor/bin/psalm", "phpcs.xml": "vendor/bin/phpcs", "phpcs.xml.dist": "vendor/bin/phpcs", "pint.json": "vendor/bin/pint --test"}
    place.check_with(r"\bphpstan\b|\bpsalm\b|\bphpcs\b|\bpint --test\b|\bphp-cs-fixer\b.*--dry-run", mine)
    place.checks = [ready + command for command in place.checks]
    place.started_by((place.has("artisan"), f"{ready}php artisan serve", "artisan"), (place.has("public/index.php"), f"{ready}php -S 127.0.0.1:8000 -t public", "public/index.php"), (place.has("index.php"), f"{ready}php -S 127.0.0.1:8000", "index.php"))


def java(place: Place) -> None:
    """Kotlin too: both are built with Maven or Gradle."""
    maven = place.has("pom.xml")
    build = maven or place.has("build.gradle.kts", "build.gradle", "settings.gradle.kts", "settings.gradle")
    text = "".join(map(place.read, [build, *place.like(r"/(pom\.xml|build\.gradle(\.kts)?)$")]))
    place.take("packages", [build], build)
    wrapped = place.has("mvnw" if maven else "gradlew")
    tool = f"./{wrapped}" if wrapped else "mvn" if maven else "gradle"
    many = len(place.like(r"(^|/)(pom\.xml|build\.gradle(\.kts)?)$")) > 1
    phone = "com.android.application" in text
    if place.tests():
        names = "$(basename -a {files} | sed 's/\\.[a-z]*$//'"
        if maven:
            place.test_with(r"\bmvnw? .*\b(test|verify)\b", f"{tool} -B -q test", "" if many else f"{tool} -B -q test -Dtest={names} | paste -sd, -)", build)
        else:
            place.test_with(r"\bgradlew? .*\b\w*[tT]est\b", f"{tool} {'testDebugUnitTest' if phone else 'test'}", "" if many or phone else f"{tool} test {names} | sed 's/^/--tests */')", build)
    own = r"\bcheckstyle\w*|\bspotless\w*(?<!Apply)\b|\bdetekt\b|\bktlint\w*|\bspotbugs\w*"
    place.check_with(own, {})
    plugin = re.search(r"checkstyle|spotless|detekt|ktlint", text)
    if plugin and not place.checks:
        goal = {"checkstyle": "checkstyle:check" if maven else "checkstyleMain", "spotless": "spotless:check" if maven else "spotlessCheck", "detekt": "detekt", "ktlint": "ktlintCheck"}[plugin[0]]
        place.take("checks", [f"{tool} {goal}"], build)
    if phone or re.search(r"javafx|compose\.desktop", text) or any(re.search(r"import javax?\.(swing|awt)", place.read(name)) for name in place.like(r"\.(java|kt)$")[:200]):
        place.notes.append("Start: it needs a phone, or one that is made up on the computer, so 0Slop doesn't start it. The person tries it." if phone else f"Start: {WINDOW}")
        return
    place.started_by(("spring-boot-maven-plugin" in text, f"{tool} spring-boot:run", build), ("org.springframework.boot" in text and not maven, f"{tool} bootRun", build), (re.search(r"^\s*(id\s*\(?[\"'])?application\b", text, re.MULTILINE) and not maven, f"{tool} run", build))


def csharp(place: Place) -> None:
    projects = place.like(r"\.csproj$")
    build = next(iter([*place.like(r"^[^/]+\.slnx?$"), *projects]), "")
    place.take("packages", projects, build)
    place.take("install", "dotnet restore", build)
    if any(re.search(r"Microsoft\.NET\.Test\.Sdk|xunit|NUnit|MSTest|TUnit", place.read(name)) for name in projects):
        place.test_with(r"\bdotnet test\b", "dotnet test", "dotnet test --filter \"$(basename -a {files} | sed 's/\\.cs$//; s/^/FullyQualifiedName~/' | paste -sd '|' -)\"", build)
    place.check_with(r"\bdotnet format\b.*--verify-no-changes", {})
    texts = {name: place.read(name) for name in projects}
    if any(re.search(r"UseWPF|UseWindowsForms|UseMaui|Avalonia", text) for text in texts.values()):
        place.notes.append(f"Start: {WINDOW}")
        return
    program = next((name for name, text in texts.items() if re.search(r"Microsoft\.NET\.Sdk\.Web|<OutputType>Exe", text) and "Test.Sdk" not in text), "")
    place.started_by((program, f"dotnet run --project {shlex.quote(program)}", program))


def cplusplus(place: Place) -> None:
    if not place.has("CMakeLists.txt"):
        mine = [command for command, source in place.commands if source == "Makefile" and command.startswith("make test")]
        if mine:
            place.take("all", mine, "Makefile")
        return
    text = "".join(map(place.read, ["CMakeLists.txt", *place.like(r"/CMakeLists\.txt$")]))
    # What it makes goes to the pretend home, so nothing new is left in the project.
    build = 'cmake -S . -B "$HOME/build" > /dev/null && cmake --build "$HOME/build"'
    if re.search(r"\b(add_test|gtest_discover_tests|catch_discover_tests)\s*\(", text):
        place.take("all", [f'{build} && ctest --test-dir "$HOME/build" --output-on-failure'], "CMakeLists.txt")
    place.check_with(r"\bcppcheck\b|\bclang-tidy\b", {})
    place.notes.append("Start: CMakeLists.txt doesn't say which program is the app. Find it, and start it from \"$HOME/build\" after building.")


def swift(place: Place) -> None:
    text = place.read("Package.swift")
    place.take("packages", [name for name in ("Package.swift", "Package.resolved") if place.has(name)], "Package.swift")
    if place.tests():
        place.test_with(r"\bswift test\b", "swift test", "swift test --filter \"$(basename -a {files} | sed 's/\\.swift$//' | paste -sd '|' -)\"", "Package.swift")
    place.check_with(r"\bswiftlint\b|\bswift-?format\b.*lint", {".swiftlint.yml": "swiftlint"})
    if any(re.search(r"^import (SwiftUI|AppKit|UIKit)", place.read(name), re.MULTILINE) for name in place.like(r"\.swift$")[:200]):
        place.notes.append(f"Start: {WINDOW}")
        return
    place.started_by(("executableTarget" in text, "swift run", "Package.swift"))


def dart(place: Place) -> None:
    text = place.read("pubspec.yaml")
    flutter = bool(re.search(r"^\s+sdk:\s*flutter", text, re.MULTILINE))
    tool = "flutter" if flutter else "dart"
    place.take("packages", [name for name in ("pubspec.yaml", "pubspec.lock") if place.has(name)], "pubspec.yaml")
    place.take("install", f"{tool} pub get", "pubspec.yaml")
    if place.tests():
        place.test_with(rf"\b{tool} test\b", f"{tool} test", f"{tool} test {{files}}", "pubspec.yaml")
    place.check_with(r"\b(dart|flutter) analyze\b", {"analysis_options.yaml": f"{tool} analyze"})
    if flutter:
        place.notes.append(f"Start: {WINDOW}")
        return
    place.started_by((place.like(r"^bin/\w+\.dart$"), f"dart run {''.join(place.like(r'^bin/[a-z0-9_]+[.]dart$')[:1])}", "pubspec.yaml"))


def elixir(place: Place) -> None:
    text = place.read("mix.exs")
    place.take("packages", [name for name in ("mix.exs", "mix.lock") if place.has(name)], "mix.exs")
    place.take("install", "mix deps.get", "mix.exs")
    place.take("link", ["deps"], "mix.exs")
    if place.tests():
        place.test_with(r"\bmix test\b", "mix test", "mix test {files}", "mix.exs")
    place.check_with(r"\bmix (credo|dialyzer)\b|\bmix format\b.*--check-formatted", {".credo.exs": "mix credo"})
    place.started_by((":phoenix," in text, "mix phx.server", "mix.exs"), (re.search(r"\bmod: \{", text), "mix run --no-halt", "mix.exs"))


READERS = {"Python": python, "JavaScript": javascript, "Go": go, "Rust": rust, "Ruby": ruby, "PHP": php, "Java": java, "C#": csharp, "C++": cplusplus, "Swift": swift, "Dart": dart, "Elixir": elixir}


def where_tests_are(place: Place) -> list[str]:
    """Folders that only hold tests, or the names that tests have. From the files that are there."""
    found = []
    for name in place.tests():
        folder = TEST_FOLDERS.match(name)
        if folder:
            found.append(f"{place.at}{folder[1]}/")
        else:
            found += [ending(Path(name).name) for one, ending in TEST_NAMES if re.search(one, Path(name).name)][:1]
    return list(dict.fromkeys(found))
