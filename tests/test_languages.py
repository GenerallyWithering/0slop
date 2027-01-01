"""0Slop has to know the tests of any project, not only the ones in Python and TypeScript."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(KIT / "project/checks"), str(KIT / "existing-project")]
import add
import commands
import theirs

# What the real tools printed about a small test that fails. Only long lists of code lines were taken out.
PRINTED = {
    "jest": {"jest/sum.test.js", "sum › adds one, in jest/sum.test.js"},
    "vitest": {"adds one", "vitest/sum.test.js > sum > adds one"},
    "mocha": {"stands alone", "sum inner adds: one"},
    "mocha-dot": {"stands alone", "sum inner adds: one"},
    "jasmine": {"sum adds one"},
    "ava": {"[fail]: b › adds one", "[fail]: sum › adds one"},
    "ava-tap": {"adds one"},
    "node-tap": {f"{name}, in /tmp/lang/node/nodetest/sum.test.js" for name in ("sum", "adds one", "alone")},
    "node-spec": {"sum", "adds one, in sum.test.js", "alone, in sum.test.js"},
    "playwright": {"playwright/a.spec.mjs › sum › adds one"},
    "pytest": {"test_sum.py::T::test_add"},
    "unittest": {"test_add (test_sum.T.test_add)"},
    "go": {"TestSum, in t", "TestSum/adds_one, in t", "t"},
    "cargo": {"tests::adds_one"},
    "minitest": {"TestSum#test_add"},
    "minitest-spec": {"sum of things#test_adds one", "sum of things#test_blows up"},
    "test-unit": {"test_add(TestSum)"},
    "rspec": {"sum adds one"},
    "phpunit": {"SumTest::testAdds", "SumTest::testBoom"},
    "phpunit-risky": {"MoreTest::testN#0 with data (2)", "MoreTest::testN@one with data (1)"},
    "phpunit-testdox": {"Sum: Adds", "Sum: Boom"},
    "pest": {"Pest\\SumTest", "Pest\\SumTest > adds one", "Pest\\SumTest > `sum` → it adds two", "P\\Pest\\SumTest::__pest_evaluable_adds_one", "P\\Pest\\SumTest::__pest_evaluable__sum__→_it_adds_two"},
    "maven": {"SumTest.addsOne", "SumTest.boom", "a.SumTest.addsOne", "a.SumTest.boom"},
    "maven-surefire-2": {"SumTest.addsOne", "SumTest.boom", "addsOne", "boom"},
    "gradle": {":test", "KSumTest > adds two things()", "SumTest > addsOne()", "SumTest > boom()"},
    "ctest": {"adds_one"},
    "dart": {"test/sum_test.dart: sum adds one", "test/two_test.dart: sum adds two"},
}
# These tools can't be installed where this was written. The lines are put together from their own source code.
FROM_THEIR_SOURCE = [
    ("  Failed Trips.Tests.SumTests.Adds [12 ms]", {"Trips.Tests.SumTests.Adds"}),
    ("failed Trips.Tests.SumTests.Adds (12ms)", {"Trips.Tests.SumTests.Adds"}),
    ("Test Case 'SumTests.testAdds' failed (0.004 seconds)", {"SumTests.testAdds"}),
    ('✘ Test "adds one" failed after 0.001 seconds with 1 issue.', {'"adds one"'}),
    ("✘ Test run with 2 tests in 1 suite failed after 0.001 seconds with 1 issue.", set()),
    ("  1) test adds one (Trips.SumTest)\n     test/sum_test.exs:4", {"test adds one (Trips.SumTest)"}),
    ("> Task :test FAILED\n", set()),
    ("  ● Console\n  ● adds", {"adds"}),
    ("[  FAILED  ] Sum.Adds (0 ms)\n[  FAILED  ] 1 test, listed below:", {"Sum.Adds"}),
]


@pytest.mark.parametrize("tool", sorted(PRINTED))
def test_a_failed_test_is_named_from_what_its_tool_really_prints(tool) -> None:
    assert theirs.failures((KIT / f"tests/failed_tests/{tool}.txt").read_text()) == PRINTED[tool]


@pytest.mark.parametrize(("shown", "names"), FROM_THEIR_SOURCE)
def test_a_failed_test_is_named_from_what_the_source_of_its_tool_says(shown, names) -> None:
    assert theirs.failures(shown) == names


def test_every_saved_output_is_used() -> None:
    assert {file.stem for file in (KIT / "tests/failed_tests").iterdir()} == set(PRINTED)


@pytest.mark.parametrize(("before", "after"), [
    ("rspec ./spec/a_spec.rb:2 # adds", "rspec ./spec/a_spec.rb:9 # adds"),
    ("  1) a.spec.ts:3:5 › adds ───", "  4) a.spec.ts:30:7 › adds ───"),
    ("✖ adds (0.5ms)", "✖ adds (12.25ms)"),
    ("  1) Failure:\nsum#test_0001_adds [a.rb:3]:", "  2) Failure:\nsum#test_0002_adds [a.rb:9]:"),
    ("[ERROR]   SumTest.adds:3 expected: <3>", "[ERROR]   SumTest.adds:33->help:4 expected: <3>"),
])
def test_a_name_stays_the_same_when_lines_move(before, after) -> None:
    """Otherwise a test that failed for years counts as broken by the next job."""
    assert theirs.failures(before) == theirs.failures(after) != set()


# ---------- suggesting the commands


def made(folder: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text)
    return folder


def suggested(folder: Path, files: dict[str, str]) -> dict:
    made(folder, files)
    return commands.together(commands.places(folder, sorted(files)))


def said(folder: Path, files: dict[str, str]) -> str:
    return commands.show(made(folder, files), sorted(files))


CSPROJ = '<Project Sdk="Microsoft.NET.Sdk{web}"><ItemGroup><PackageReference Include="{package}" /></ItemGroup></Project>'
# What is there, and then the commands: all tests, start, checks.
FOUND = {
    "python": ({"pyproject.toml": '[project]\nname = "trips"\n[build-system]\nrequires = []\n[tool.ruff]\n[tool.pytest.ini_options]\n', "src/trips/__main__.py": "x = 1\n", "tests/test_a.py": "def test_a(): pass\n"},
               ".venv/bin/python -m pytest -q", ".venv/bin/python -m trips", [".venv/bin/python -m ruff check ."]),
    "django": ({"requirements.txt": "django\n", "manage.py": "", "trips/tests.py": "from django.test import TestCase\n"}, ".venv/bin/python manage.py test", ".venv/bin/python manage.py runserver", []),
    "javascript": ({"package.json": json.dumps({"scripts": {"test": "vitest", "dev": "vite", "lint": "eslint .", "lint:fix": "eslint . --fix"}, "devDependencies": {"vitest": "1"}}), "yarn.lock": "", "src/a.test.js": ""},
                   "yarn test", "BROWSER=none yarn run dev", ["yarn run lint"]),
    "go": ({"go.mod": "module t\n", "cmd/trips/main.go": "package main\n", "a_test.go": "package t\n", ".golangci.yml": ""}, "go test ./...", "go run ./cmd/trips", ["golangci-lint run"]),
    "rust": ({"Cargo.toml": "[package]\n", "src/main.rs": "#[test]\nfn a() {}\n"}, "cargo test --no-fail-fast", "cargo run", []),
    "ruby": ({"Gemfile": "gem 'rails'\n", "bin/rails": "", "test/a_test.rb": "", ".rubocop.yml": ""}, "bin/rails test", "bin/rails server", ["bundle exec rubocop"]),
    "php": ({"composer.json": '{"require-dev": {"phpunit/phpunit": "11"}}', "phpunit.xml": "", "tests/ATest.php": "", "phpstan.neon": "", "public/index.php": ""},
            "composer install -q --no-interaction && vendor/bin/phpunit", "composer install -q --no-interaction && php -S 127.0.0.1:8000 -t public", ["composer install -q --no-interaction && vendor/bin/phpstan analyse"]),
    "maven": ({"pom.xml": "<artifactId>spring-boot-maven-plugin</artifactId>", "mvnw": "", "src/test/java/ATest.java": ""}, "./mvnw -fae -B -q test", "./mvnw spring-boot:run", []),
    "gradle": ({"build.gradle.kts": 'plugins { application; id("io.gitlab.arturbosch.detekt") }\n    application\n', "gradlew": "", "src/test/kotlin/ATest.kt": ""}, "./gradlew --continue test", "./gradlew run", ["./gradlew detekt"]),
    "c#": ({"Trips.sln": "", "Trips/Trips.csproj": CSPROJ.format(web=".Web", package="x"), "Trips.Tests/Trips.Tests.csproj": CSPROJ.format(web="", package="xunit"), "Trips.Tests/ATests.cs": ""}, "dotnet test", "dotnet run --project Trips/Trips.csproj", []),
    "c++": ({"CMakeLists.txt": "add_test(NAME a COMMAND a)\n", "a.cpp": ""}, 'cmake -S . -B "$HOME/build" > /dev/null && cmake --build "$HOME/build" && ctest --test-dir "$HOME/build" --output-on-failure', "", []),
    "c++ with make": ({"Makefile": "all:\n\tcc a.c\n\ntest: all\n\t./a --test\n", "a.c": ""}, "make test", "", []),
    "swift": ({"Package.swift": ".executableTarget(name: \"trips\")", "Sources/trips/main.swift": "print(1)\n", "Tests/ATests.swift": "", ".swiftlint.yml": ""}, "swift test", "swift run", ["swiftlint"]),
    "dart": ({"pubspec.yaml": "name: t\n", "bin/t.dart": "", "test/a_test.dart": "", "analysis_options.yaml": ""}, "dart test", "dart run bin/t.dart", ["dart analyze"]),
    "elixir": ({"mix.exs": "{:phoenix, \"~> 1.7\"}", "test/a_test.exs": "", ".credo.exs": ""}, "mix test", "mix phx.server", ["mix credo"]),
}


@pytest.mark.parametrize("kind", sorted(FOUND))
def test_the_commands_come_from_the_files_that_are_there(tmp_path, kind) -> None:
    files, every, start, checks = FOUND[kind]
    found = suggested(tmp_path, files)
    assert (found["tests"]["all"], found["start"], found["checks"]) == (every, start, checks)
    assert found["tests"]["where"]


def test_every_suggestion_says_where_it_comes_from(tmp_path) -> None:
    shown = said(tmp_path, FOUND["javascript"][0])
    assert 'tests: yarn test   (from package.json, "test")' in shown
    assert "install: yarn install --frozen-lockfile   (from yarn.lock)" in shown


WORKFLOW = """jobs:
  test:
    steps:
      - uses: actions/checkout@v4
      - name: Test
        run: |
          uv sync
          uv run pytest -x --cov=app \\
            --cov-report=xml
      - run: cd web && npm ci && npm run test:unit
      - name: Lint
        working-directory: server
        run: "ruff check app"
      - run: pytest --deploy ${{ secrets.KEY }}
"""


def test_what_github_runs_wins_from_what_is_usual(tmp_path) -> None:
    assert commands.github_runs(WORKFLOW) == [
        ("", "uv sync"), ("", "uv run pytest -x --cov=app --cov-report=xml"), ("web/", "npm ci"), ("web/", "npm run test:unit"), ("server/", "ruff check app"), ("", "pytest --deploy ${{ secrets.KEY }}"),
    ]
    files = {"uv.lock": "", "pyproject.toml": "[project]\n", "test_a.py": "import pytest\n", ".github/workflows/ci.yml": WORKFLOW}
    # -x would stop at a test that failed for years, and the report would stay behind as a new file.
    assert suggested(tmp_path, files)["tests"]["all"] == ".venv/bin/python -m pytest --cov=app"


def test_a_makefile_wins_when_it_tests_this_language(tmp_path) -> None:
    files = {"go.mod": "module t\n", "a_test.go": "package t\n", "Makefile": "VERSION := 1\n\ntest: build\n\tgo test -race ./...\n\nrun:\n\t./start.sh\n"}
    found = suggested(tmp_path, files)
    assert (found["tests"]["all"], found["start"]) == ("make test", "make run")


def test_a_server_and_a_site_both_get_their_commands(tmp_path) -> None:
    files = {"server/requirements.txt": "pytest\n", "server/tests/test_a.py": "import pytest\n", "web/package.json": '{"scripts": {"test": "jest"}, "devDependencies": {"jest": "1"}}', "web/a.test.js": ""}
    found = suggested(tmp_path, files)
    # A list, because "&&" would skip the second one after an old failure in the first.
    assert found["tests"] == {"where": ["server/tests/", "*.test.js"], "all": ["(cd server/ && .venv/bin/python -m pytest -q)", "(cd web/ && npm test)"], "some": ""}
    assert found["link"] == ["server/.venv", "web/node_modules"]


def test_playwright_stays_and_new_tests_are_written_like_it(tmp_path) -> None:
    package = {"scripts": {"test": "vitest run", "test:e2e": "playwright test", "test:show": "playwright test --headed"}, "devDependencies": {"vitest": "1", "@playwright/test": "1"}}
    files = {"package.json": json.dumps(package), "src/a.test.ts": "", "e2e/trips.spec.ts": "import { test } from '@playwright/test'\n"}
    assert suggested(tmp_path, files)["tests"]["all"] == ["npm test", "npm run test:e2e"]
    assert "write new tests for screens the same way, like e2e/trips.spec.ts" in said(tmp_path, files)


def test_one_test_alone_keeps_the_options_of_the_project(tmp_path) -> None:
    files = {"package.json": '{"scripts": {"test": "mocha --require test/env --bail test/ \'test/**/*.js\'"}}', "test/a.js": ""}
    assert suggested(tmp_path, files)["tests"]["some"] == "npx mocha --require test/env {files}"


def test_a_free_checker_is_offered_and_never_added(tmp_path) -> None:
    files = {"go.mod": "module t\n", "a.go": "package t\n"}
    assert suggested(tmp_path, files)["checks"] == []
    assert "Never add it without a yes: go vet" in said(tmp_path, files)
    assert "No checker" not in said(tmp_path, {**files, ".golangci.yml": ""})


@pytest.mark.parametrize("files", [
    {"package.json": '{"scripts": {"start": "electron ."}, "devDependencies": {"electron": "30"}}', "a.js": ""},
    {"main.py": "import tkinter\n", "requirements.txt": ""},
    {"App.sln": "", "App.csproj": "<UseWPF>true</UseWPF>", "a.cs": ""},
    {"Package.swift": "", "Sources/App.swift": "import SwiftUI\n"},
])
def test_an_app_that_opens_a_window_is_not_started(tmp_path, files) -> None:
    assert suggested(tmp_path, files)["start"] == ""
    assert "can't be hidden" in said(tmp_path, files)


def test_a_project_without_tests_hears_what_that_means(tmp_path) -> None:
    files = {"package.json": '{"scripts": {"test": "echo \\"Error: no test specified\\" && exit 1"}}', "a.js": ""}
    assert suggested(tmp_path, files)["tests"] == {}
    assert "Then nothing shows if a change works" in said(tmp_path, files)


def test_an_unknown_language_is_not_guessed(tmp_path) -> None:
    assert "doesn't know this language yet. Its Makefile has test: make test" in said(tmp_path, {"a.zig": "", "Makefile": "test:\n\tzig build test\n"})


@pytest.mark.skipif(not shutil.which("python3.9"), reason="The oldest Python that 0Slop has to run on isn't here")
def test_looking_works_with_an_old_python(tmp_path) -> None:
    made(tmp_path, FOUND["python"][0])
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "Start"]):
        subprocess.run(["git", *command], cwd=tmp_path, check=True)
    ran = subprocess.run(["python3.9", str(KIT / "existing-project/add.py"), "--look", str(tmp_path)], capture_output=True, text=True)
    assert "tests: .venv/bin/python -m pytest -q" in ran.stdout, ran.stderr


# ---------- the real thing, with the tools that are on this computer

ADD = "return a + b"
REAL = {
    "go": ("go", {"go.mod": "module t\n\ngo 1.20\n", "sum.go": f"package t\n\nfunc Sum(a, b int) int {{ {ADD} }}\n",
                  "sum_test.go": 'package t\n\nimport "testing"\n\nfunc TestSum(t *testing.T) {\n\tif Sum(1, 1) != 2 {\n\t\tt.Fatal()\n\t}\n}\n\nfunc TestOld(t *testing.T) { t.Fatal() }\n'}, "TestOld"),
    "javascript": ("node", {"package.json": '{"scripts": {"test": "node --test"}}', "sum.js": f"exports.sum = (a, b) => {{ {ADD}; }};\n",
                            "sum.test.js": "const test = require('node:test');\nconst assert = require('assert');\nconst { sum } = require('./sum');\ntest('adds', () => assert.equal(sum(1, 1), 2));\ntest('old', () => assert.equal(1, 2));\n"}, "old"),
    "rust": ("cargo", {"Cargo.toml": '[package]\nname = "t"\nversion = "0.1.0"\nedition = "2021"\n', ".gitignore": "target\nCargo.lock\n",
                       "src/lib.rs": "pub fn sum(a: i32, b: i32) -> i32 {\n    a + b\n}\n\n#[cfg(test)]\nmod tests {\n    #[test]\n    fn adds() {\n        assert_eq!(super::sum(1, 1), 2);\n    }\n\n    #[test]\n    fn old() {\n        panic!();\n    }\n}\n"}, "tests::old"),
    "ruby": ("ruby", {"Rakefile": "", "lib/sum.rb": f"def sum(a, b)\n  {ADD}\nend\n",
                      "test/sum_test.rb": 'require "minitest/autorun"\nrequire "sum"\n\nclass SumTest < Minitest::Test\n  def test_adds\n    assert_equal 2, sum(1, 1)\n  end\n\n  def test_old\n    assert false\n  end\nend\n'}, "SumTest#test_old"),
    "python": ("python3", {"sums.py": f"def add(a, b):\n    {ADD}\n",
                           "test_sums.py": "import unittest\n\nfrom sums import add\n\n\nclass Sums(unittest.TestCase):\n    def test_adds(self):\n        self.assertEqual(add(1, 1), 2)\n\n    def test_old(self):\n        self.fail()\n"}, "test_old (test_sums.Sums"),
    "c++": ("cmake", {"CMakeLists.txt": "cmake_minimum_required(VERSION 3.20)\nproject(t CXX)\nenable_testing()\nadd_executable(sum_test tests/sum_test.cpp sum.cpp)\nadd_test(NAME adds COMMAND sum_test)\nadd_test(NAME old COMMAND ${CMAKE_COMMAND} -E false)\n",
                      "sum.cpp": f"int sum(int a, int b) {{ {ADD}; }}\n", "tests/sum_test.cpp": "int sum(int, int);\nint main() { return sum(1, 1) != 2; }\n"}, "old"),
}


@pytest.fixture
def real(request, tmp_path, monkeypatch) -> tuple[Path, str]:
    """A small project with one good test and one that failed for years, with 0Slop and its own suggestion in it."""
    tool, files, old = REAL[request.param]
    if not shutil.which(tool):
        pytest.skip(f"{tool} isn't on this computer")
    folder = made(tmp_path.resolve() / "their app", {".gitignore": "__pycache__\n", **files})
    for command in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-qm", "Start"]):
        subprocess.run(["git", *command], cwd=folder, check=True)
    monkeypatch.setattr(add, "install", lambda folder: (folder / ".0slop/.venv").symlink_to(sys.prefix))
    found = commands.together(commands.places(folder, sorted(files)))
    add.add(folder, {"branch": "main", "release": "", "release_with": "", "send": False, "message_end": "", "guarded": [], "private": [], "start_env": {}, **found})
    return folder, old


@pytest.mark.parametrize("real", sorted(REAL), indirect=True)
def test_a_suggestion_is_proven_with_the_real_tool(real) -> None:
    folder, old = real
    ran = subprocess.run(["python3", ".0slop/checks/theirs.py", "--prove"], cwd=folder, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert "was broken on purpose in an extra copy, and the tests noticed" in ran.stdout
    assert any(name.startswith(old) for name in json.loads((folder / ".0slop/known.json").read_text())["tests"])
    code = next(file for file in folder.rglob("*") if file.stem in ("sum", "sums", "lib") and file.is_file())
    test = ["python3", ".0slop/checks/go.py", "--test"]
    assert subprocess.run(test, cwd=folder, capture_output=True).returncode == 0
    # Another length too, because Python can miss a change in the same second that leaves a file as long as it was.
    code.write_text(code.read_text().replace("a + b", "a - b - b"))
    broken = subprocess.run(test, cwd=folder, capture_output=True, text=True)
    assert "These fail now, and didn't before" in broken.stdout, broken.stdout
    assert subprocess.run(["git", "status", "--porcelain"], cwd=folder, capture_output=True, text=True).stdout.count("\n") == 1


def test_a_new_app_without_tests_says_so(project) -> None:
    project.git("rm", "-q", "tests/test_old.py")
    project.git("commit", "-qm", "No tests")
    assert "nothing was tested" in project.script("go.py").stdout


def test_a_check_that_another_one_runs_is_not_run_twice(tmp_path) -> None:
    scripts = {"test": "node --test", "check": "npm run check:types && npm run check:format", "check:format": "prettier --check .", "check:types": "tsc", "lint": "eslint ."}
    files = {"package.json": json.dumps({"scripts": scripts}), "package-lock.json": "", "a.test.js": ""}
    assert suggested(tmp_path, files)["checks"] == ["npm run check", "npm run lint"]
