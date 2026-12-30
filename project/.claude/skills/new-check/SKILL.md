---
name: new-check
description: Turns a mistake that happened into a check that stops it next time. Use when the person asks for a new rule, or when QA finds the same kind of mistake twice.
---

# New check

A check needs a real mistake from this project, or a published rule with a link. If you have neither, say so and stop. Never invent a rule.

Read pstack's `correct` first. It may be better to change the code or the types so the mistake can't happen at all. Only make a check when that doesn't work, and say why.

1. **Look for an existing rule.** Read `checks/rules.toml`. Then search the tools that are already there: Ruff, Pyright, ast-grep and import-linter for Python, ESLint, TypeScript and dependency-cruiser for web, axe for pages. Only write your own if none has it, and say which ones you looked at.
2. **Make a branch** called `check/<rule-name>` in a copy of the project. Files in `checks/` can only be changed on a branch with that name.
3. **Have another agent write the answer sheet.** Start one that only gets the mistake and the format below, not your plan for the check. It writes `hidden_bad*` and `hidden_good*` files: at least 8 ways to make the mistake, and 8 pieces of good code that look like it. Don't read them. Write a smaller `bad*` and `good*` file yourself.
4. **Write the check.** Put the tool's setting in `checks/python/` or `checks/web/`, and the rule in `checks/rules.toml` with `trial = true`, why it exists, how to fix it and where it comes from.
5. **Test it:** `python3 checks/check_the_checks.py <rule-name>`. If it gets something wrong, fix the check, not the sheet. Only change a sheet if it is wrong, and tell the person.
6. **Run it on good code.** Clone the project from `docs/good-code.md` that is a good example of this rule into a temporary folder, and run `checks/run.py --root <folder>`. Look at every complaint. If the code is fine, the check is wrong.
7. **Break it on purpose.** Take the setting out and run step 5 again. It has to fail. Put it back.
8. **Tell the person** one mistake it catches, how many complaints it had on good code, and anything it can't catch. A change to the rules only merges after they say "merge it anyway".

A new check only warns. After every 10 jobs, the rules that have nothing left to complain about start to block by themselves. `python3 checks/trial.py` shows what each one caught.

If a check gives two false alarms, fix it or take it out, and tell the person.

## Answer sheet format

`checks/answer-sheets/<python|web>/<rule-name>/` is a tiny project, with files where the rule looks, such as `src/app/core/`. Each line that breaks the rule ends with `# BAD` or `// BAD`. For a UI rule, add windows to a file in `answer-sheets/screens/`, or pages named `bad_<rule-name>_<number>.html` in `answer-sheets/pages/`.
