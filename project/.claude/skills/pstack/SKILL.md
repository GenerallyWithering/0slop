---
name: pstack
description: Runs one of Lauren Tan's pstack skills by name, such as /pstack bro. Works in every project.
argument-hint: <skill or playbook> [what it is about]
disable-model-invocation: true
---

# pstack

The person wants this: $ARGUMENTS

1. Run `cd -P "${CLAUDE_SKILL_DIR}/../../pstack" && pwd`. That folder is `<pstack>`. If it isn't there, run `python3 "${CLAUDE_SKILL_DIR}/../../../checks/install.py" --pstack` first.
2. The first word is the name of a skill: read `<pstack>/skills/<name>/SKILL.md`. If there is no such skill, look for `<pstack>/skills/poteto-mode/playbooks/<name>.md`, and read `poteto-mode` with it. If that isn't there either, or there is no name, use `poteto-help`.
3. Follow it, on the rest of what the person wrote.

These win over what the skill says:

- pstack isn't installed as a plugin. For an agent called `pstack:<name>`, start `general-purpose` and have it read `<pstack>/agents/<name>.md`.
- The rules of the project you are in, such as its `CLAUDE.md` or `AGENTS.md`, win over pstack. Don't push, merge, install the app or open a window on the person's screen unless those rules or the person say so.
