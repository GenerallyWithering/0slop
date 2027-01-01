---
name: existing-project
description: Puts 0Slop in a project that already exists. Reads how it is built, proves that its tests run, and changes none of its files. Also takes 0Slop out again. Use it when the person types /existing-project, or wants to use 0Slop on code that is already there.
---

# Existing project

You read first, and change nothing that is theirs. Everything goes in a folder of its own that git doesn't see. Write short plain sentences to the person. Never ask them about code: find that yourself. One question at a time, with the answer you would pick first.

They want it out again? Run `python3 "${CLAUDE_SKILL_DIR}/add.py" --remove "<the project folder>"`, tell them what it says, and stop here.

## 1. Look

First run `python3 "${CLAUDE_SKILL_DIR}/../project/checks/person.py"`. It says what they are called and which Claude plan they have, or what to ask. The scripts it names in `checks/` are in `${CLAUDE_SKILL_DIR}/../project/checks/`.

Run `python3 "${CLAUDE_SKILL_DIR}/add.py" --look "<the project folder>"`. If something isn't saved in git yet, ask the person what to do with it before anything else. Something in the way of 0Slop? Tell them, and stop. Is another chat at work here? Its half-finished work would get stuck on 0Slop's rules, so let the person finish or stop that one first.

Then read, in this order:

1. Every file under "Rules that are there", and what those point to. Do they name a branch for new work, like `develop`? Use that one.
2. How it is built, how GitHub tests it, and the settings of its tests. At the end of what `--look` said are the commands that a script found there, and from which file each one comes. Start from those, and check them against these files.
3. Where it starts, and from there one feature from the screen to where it is saved.
4. Six to ten more files: the ones that changed most lately, a typical one from each big folder, and two tests. Look at how they are alike: names, size, errors, comments, how a test is written.
5. Where the app saves things, and what it uses outside its folder: a real account, a key, the internet. Don't open saved data, keys or private chats, and nothing that `--look` lists as private, unless the person says yes.

A lot of code? Let up to three `Explore` agents each read one big part. On the Pro plan, read it yourself.

## 2. Ask

Only what you couldn't find, and what is theirs to decide:

- **Two rules disagree**, or the code does something else than the rules say: which one counts?
- **Do people get the app from GitHub**, or from a branch? Then finished work goes on another branch, and only goes to people when the person says "release it". If a project has such a branch already, use that one. `--look` names a branch that may be it.
- **No clear style?** Pick one that fits most of the code, show the person a short example of what it means for the app in plain words, and use it from then on.
- **Something only they know**, like what an odd part is for.

## 3. Add it

Write the answers to a JSON file in a temporary folder, not in the project. All of these have to be there. Use `""`, `[]` or `{}` for what doesn't exist.

```json
{
  "branch": "the branch that finished work goes on. The project has to be on it now",
  "release": "the branch that people download, if that is another one",
  "release_with": "",
  "send": false,
  "message_end": "",
  "guarded": ["AGENTS.md", "tools/check_numbers.py", ".githooks/"],
  "private": ["docs/chats/"],
  "link": [".venv", "node_modules"],
  "packages": ["requirements.txt"],
  "install": "python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt",
  "env": {"TRIPS_HOME": "{home}/trips"},
  "start_env": {"TRIPS_FAKE_PRICES": "1"},
  "start": ".venv/bin/python -m app",
  "checks": [".venv/bin/python -m ruff check ."],
  "tests": {"where": ["tests/"], "all": ".venv/bin/python -m pytest -q", "some": ".venv/bin/python -m pytest -q {files}"}
}
```

- `release_with` stays empty when a plain push to the release branch is enough. Does the project have its own way, like a lock in a git hook, a commit of its own, or a version number? Then it is the project's own command for that. Are it only steps in its rules? Write them in `.0slop/release.sh`, exactly as the rules say, after 0Slop is added, and put `sh .0slop/release.sh` here. It gets the tested commit in `RELEASE_COMMIT`, and it may never skip one of the project's locks. Read it again with the person's rules next to it: nobody can try it out without releasing.
- `send` is only true when the person wants every finished job on GitHub right away, and the project's rules allow it.
- `message_end` goes under the message of every commit that 0Slop makes. Do the project's rules, or its last commits, always have the same words, like `[skip ci]` to keep GitHub from starting a paid run? Then put those here.
- `guarded` has its rule files, its git hooks like `.githooks/`, and what its rules say nobody may change.
- `private` has folders and files of the project that no agent may read, like saved chats, a diary or keys. A folder ends with `/`. Start with what `--look` calls private, and add what the project's own rules say.
- `link` has the folders with installed packages, and files that git ignores but the app needs, like a version file that the installation makes. No secrets and no saved data. Are they missing here? Install them first, the way the project says.
- `env` keeps the app away from the person's real data, keys and accounts. `{home}` is a pretend home folder, and `{copy}` is the copy of the project that is being tested. Read in the code which settings it has for that. `start_env` is only for starting the app, such as made-up data, because the tests may need it off. If you can't find a way, leave `start` empty and tell the person why.
- The commands at the end of `--look` are a guess. Copy them, correct what you read differently, and trust them only after `--prove`.
- On Windows, a program in a Python environment is at `.venv\\Scripts\\python.exe`, not `.venv/bin/python`.
- `checks` and `tests` are the project's own commands. Don't add a tool it doesn't have. When `--look` says that there is no checker, offer the free one that it names, in one line. Only a yes adds it, as a job of its own.
- The project tests its screens with Playwright or Cypress? That stays, and new tests are written the same way.
- `start` opens a window that can't be hidden? Leave it empty. Otherwise try it once before you trust it: see step 4.
- `where` has folders like `tests/`, or endings like `*.test.js`.
- One test tool only? Then one command. More of them: make `all` a list, like `["go test ./...", "(cd web && npm test)"]`, and leave `some` empty. Never join them with `&&`: an old failure in the first one would hide the others.
- `"alone": true` under `tests` means that only one copy is tested at a time, for tests that start a site on a fixed port or use one database. `--look` and `--prove` fill it in when they see it, and say why. Without it, a builder can test the copy of another one. Unit tests don't need it, and then builders don't wait for each other: `"alone": false`. Does the project's own test script already decide how many run at once? Then `false` too, or they wait in two lines.

Run `python3 "${CLAUDE_SKILL_DIR}/add.py" "<the project folder>" <answers.json>`. If it stops, it has put everything back: fix the reason and run it again.

## 4. Prove it

In the project folder, run `python3 .0slop/checks/theirs.py --prove`, in the background, because it runs all the tests. Tell the person how long that may take. It says every minute that it is still busy, and it notes which tests fail already, so only new failures count later. If it isn't proven, it says what to do, like installing the packages or correcting `.0slop/project.json`. Do that and run it again. When one old test ends the whole run, nothing shows what else breaks: leave that test out in the command, and tell the person. A run that never ends is stopped, also later: tests may take six times as long as they did here, and at least two minutes. A project without tests that can run, or an app that 0Slop can't start, is fine. The script says so, and every merge repeats it. Tell the person what that means, in plain words: nobody but them sees if a change works, so they have to try it. The first job on each part starts with a test, if that can be done. Were tests skipped because something is missing here, like a browser for Playwright? Install it, add it to `install`, and prove it again. Tell the person what still isn't tested.

Do all tests take over 10 minutes? Then a merge only runs the ones about its change. All of them run when a feature is finished, and before a release. Tell the person that.

Is there a `start`? Try it once: run `python3 .0slop/checks/go.py --start` in the background, look if the app really answers and if what it saves goes to the pretend home folder that it names, and stop it. Does it fail? Correct `start` in `.0slop/project.json`. If you can't get it to work, leave it empty and tell the person.

## 5. Write the page

Write `.0slop/docs/project.md`, at most 80 lines. Every chat and every builder gets it, so only write what helps to change this project. Each line names a real file or folder between backticks as proof. Only write what you read.

```
# <The app in one line>

## What it does
- <What people do with it>: `app/trips.py`
## Folders
- `app/api/`: <what goes here, and what doesn't>
## Style
- <What the code does everywhere, so new code does it too>, like `app/trips.py:40`
## Start and test
- <How it starts, how a test is written, what takes long>: `pyproject.toml`
## Its own rules
- <The rules that matter most, and where the rest is>: `AGENTS.md`
## Careful
- <What breaks easily, what holds real data, what looks odd on purpose>: `app/save.py`
```

Style gets the most care. Look for what a stranger would get wrong: names, where things go, how errors are shown, how long a file gets, how much is commented, the words on the screen. Then run `python3 .0slop/checks/page.py --check`.

## 6. Tell the person

Say what the app is in two lines, so they can see that you understood it. Then what surprised you, which tests failed already, and what you couldn't prove. Nothing of theirs changed, and "take 0Slop out" undoes all of it. Last: "Open a new chat in this folder and say what you want to change. Nothing gets built until you say go." The rules only load in a new chat.
