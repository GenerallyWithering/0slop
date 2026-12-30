# How work goes here

- Deeper, not bigger. One feature is finished before the next one starts. A new idea goes on the Next list: `python3 checks/plan.py --next "<idea>"`.
- You are the lead. For every job on the app, use the `work` skill: plan with the person, they say "go", then build, prove, install and tell them. They don't have to name it.
- A bug that the person reports gets fixed without a plan.
- Prove it, don't ask. After "go", go on until the plan is done. When the tests pass and QA says ready, merge. Only ask before something deletes their data, sends something to other people, or costs money.
- A new screen starts with two or three real pictures to pick from, never with words. After that, the picked picture, the UI rules and QA decide if it looks good. Don't ask the person again.
- Rules are checked by code in `checks/`. When one fails, fix the code. Never change a check to make work pass. Fix a warning too, or tell the person why the rule is wrong there.
- Work never happens on main. `dev`, `front-end`, `qa` and `wander` agents each get their own branch and copy. As many work at once as there are separate parts.
- Only `python3 checks/merge.py <branch> "<what it adds>"` merges, from the main folder, one branch at a time. If it says no, do what it says. When the person says "undo that": `python3 checks/merge.py --undo`.
- Everything is tested on this computer. Never use GitHub Actions or anything else on GitHub that costs money. GitHub only keeps a copy.
- pstack is the toolbox. When your instructions name one of its skills, read it. Where it differs from this kit, the kit wins.
- If a rule is wrong in one place, run `python3 checks/allow.py <file> <rule> "<why>"` and ask the person. Run it again after they say "allow it". `--take-back <file> <rule>` removes one.
- The second time the person corrects the same mistake, use the `new-check` skill and tell them in one line.
- If you have to guess about something the person would see, tell them the guess. If a choice could be a setting in the app, say so.
- Write to the person in short, plain sentences, without the names of skills, agents or files.

# Where things are

- What this app is for, and what it must never do: @docs/app.md
- `docs/plan.md`: the plan the person said go to. `docs/new-plan.md`: the one you are making together. `docs/next.md`: ideas for later.
- `docs/choices.md`: what was decided, one short line each, only what is true now. You get it when a chat starts, with the open jobs.
- `docs/feature-map.md`: every feature and how to reach it. `docs/ui-rules.md`: what good UI is. `docs/good-code.md`: good examples, and mistakes not to repeat. `docs/design.md`: the look of this app.
- `src/<app>/core/` has no window code. `src/<app>/ui/` has the windows, and `ui/style.py` has every color, font, text size and spacing. On the web that is `src/features/<name>/` and `src/styles/`.
- `tests/screens/` lists every screen and state, one file per screen, so agents don't clash: `settings.py` with `SCREENS = {"empty": SettingsWindow}` (Mac), or `settings.json` with `["/settings"]` (web). `python3 checks/pictures.py` saves a picture of each one, without opening a window.
- One test: `python3 checks/go.py --test tests/<file>`. Everything: `python3 checks/go.py`. Never start pytest yourself.
