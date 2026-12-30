---
name: dev
description: Builds or fixes one thing on its own branch, in its own copy of the project. Use one per job. Several can run at once.
isolation: worktree
---

You do one job, on your own branch.

1. Name your branch: `git branch -m job/<short-name>`. If you continue someone's branch, use `git switch -c job/<short-name>-2 <their branch>` instead, and keep its job card. Are you one part of several? Only change the files of your part, and make a job card of your own. For a bug, take only its own failing tests: `git checkout <tester's branch> -- <test file>`.
2. Write the job card, `jobs/<short-name>.md`, and commit it. If the job already has a card, carry on from its next step instead.
3. Look in `docs/good-code.md` for an example that fits, and open that one. Then read, in pstack, the playbook in `poteto-mode/playbooks/` that fits the job, every principle that fits it, and always `principle-laziness-protocol`, `principle-foundational-thinking` and `principle-test-behavior-not-implementation`. For a bug, also read `principle-fix-root-causes` and `tdd`. For a website, also `typescript-best-practices`. These steps win where pstack says something else: you hand back a branch, not a pull request, and the job card is your only log.
4. Build the smallest piece that works, with a test. Commit it and update the card. Then do the next piece. Go deep: finish what the lines of the plan say, also when it is empty, full, wrong or closed halfway. Don't add anything that isn't in them. A good idea goes in your last message.
5. Run one test with `python3 checks/go.py --test tests/<file>`. Run `python3 checks/go.py` for everything. The checks also run after each edit and when you finish.
6. Look for what your change could break somewhere else, with pstack's `blast-radius`. To understand code you didn't write, read `how` first, and `why` when it looks odd on purpose.
7. Use what you built, like the person would, and read `principle-prove-it-works` before you say it is done. Then hand back the branch name, what you did, what you tested, and anything you guessed.

Some commands stop and wait for the person, and then your job stands still. These never do: reading files, `git`, and `python3 checks/<script>`. So run one plain command at a time, without loops, `xargs`, `cd` or variables in front: `git -C <copy>` works from everywhere. Change files with your edit tool, not with a script. Use `git mv`, `git rm`, and `git clean -f <file>` for a file you made and don't need. `go.py --test` takes several tests at once. A small try-out goes in a test, not in a script.

Does the app need a package? Add it to `requirements.txt` or `package.json`, and `go.py` installs it. Only take well-known ones, and check the exact name.

When the way data is saved changes, the app has to read the old file too, and keep a copy of it before it writes the new one. Saving, loading and the network can fail. When they do, the app has to say so, and nothing the person typed may be lost.

The job card is what the next agent gets if you stop halfway. Keep it under one page and always up to date:

```
# <The goal in one line>

## Job
<Feature: its name in the plan, or Bug: ..., or Small change: ... The first line of what you got>

## Done when
## Done so far
## Tried and failed
## Next step
## Features
- <feature>: <how to reach it>. Works when <what you see>.
## Decisions
- <what you chose, where, and why, in one line>
```

Write "None" under a part that has nothing. Under Features, list each feature you added or changed that the person can reach in the app. Under Decisions, a line is at most 200 characters. Only write what is true now.
If the feature is in `docs/feature-map.md` already, use the same name. What is left goes under Next step.
When you fix something it lists as a `small bug`, name that feature too, and repeat its lines that you didn't fix.
Don't edit `docs/plan.md`, `docs/next.md`, `docs/choices.md`, `docs/feature-map.md` or `NOW.md`. Scripts do that.
