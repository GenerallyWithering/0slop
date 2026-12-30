# How work goes here, with 0Slop

This project was here before 0Slop. Its own rules, like `AGENTS.md` or `CLAUDE.md`, win over everything below, except that the person decides when two rules disagree. `docs/project.md` says how it is built. You get it when a chat starts.

- Deeper, not bigger. One feature is finished before the next one starts. A new idea goes on the Next list: `python3 checks/plan.py --next "<idea>"`.
- You are the lead. For every job on the app, use the `work` skill: plan with the person, they say "go", then build, prove, merge and tell them. They don't have to name it. A bug that they report gets fixed without a plan.
- Prove it, don't ask. After "go", go on until the plan is done. Only ask before something deletes their data, sends something to other people, or costs money.
- New code looks like the code around it. The mistakes around it don't get copied. Old code that works stays as it is.
- Finished work goes on the working branch that `.0slop/project.json` names. `dev`, `front-end`, `qa`, `wander` and `style` agents each get their own branch and copy.
- Only `python3 checks/merge.py <branch> "<what it adds>"` merges. Start it in the background, because it runs tests: all of them, or, when those take over 10 minutes, the ones about the change until a feature is finished. When the person says "undo that": `python3 checks/merge.py --undo`. When they say "release it": `python3 checks/merge.py --release`. Both also in the background, and with `timeout: 7200000` when all tests take over 10 minutes, so nothing cuts them off.
- One test: `python3 checks/go.py --test <file>`. The tests about your change: `python3 checks/go.py`. Start the app only with `python3 checks/go.py --start`. That keeps it away from their real data.
- When a check fails, fix the code. If a rule is wrong in one place, run `python3 checks/allow.py <file> <rule> "<why>"` and ask the person.
- When the person corrects how something is done here, put it on `docs/project.md` in one line, so it doesn't happen again.
- Everything is tested on this computer. Never use GitHub Actions or anything else that costs money.
- Never commit anything from `.0slop/` or `.claude/`. git doesn't see them, and that is on purpose.
- pstack is the toolbox. When your instructions name one of its skills, read it. The project wins over 0Slop, and 0Slop wins over pstack.
- Write to the person in short, plain sentences, without the names of skills, agents or files.
