---
name: clean-code
description: Finds code that works but is sloppy, like 10 lines that could be 2, copied code and code nothing uses, and gives a numbered list. With numbers or "all" behind it, it cleans those up without changing what the app does. Only use it when the person types /clean-code, or asks for shorter, simpler or cleaner code in the whole project.
---

# Clean code

This is about code that works. What is wrong with the app is for `/find-slop`. Write short plain sentences to the person.

What they typed after it: $ARGUMENTS

- **Nothing, or no numbers and not "all":** do part A. You only look, and no file of the project changes.
- **Numbers, or "all":** do part B. That is their go for those, so don't ask for another one.

The scripts are in `.0slop/checks/` when the project has a `.0slop` folder, and otherwise in `checks/`. Is neither there? Tell the person in one line that 0Slop has to learn this project first, and that none of their files change. Do everything in `${CLAUDE_SKILL_DIR}/../existing-project/SKILL.md`, without its last message, and come back here. Its `${CLAUDE_SKILL_DIR}` is that folder. Is there no `shorter.py` between the scripts? Then this 0Slop is older: do what `${CLAUDE_SKILL_DIR}/../update-project/SKILL.md` says first, unless agents work in this project now.

## A. Look

1. Tell the person that you only look, and that they get one list. Read `docs/project.md`, in `.0slop/docs/` or `docs/`, for how this project writes its code and what is odd on purpose.
2. Run `python3 <scripts>/slop.py --code --look`. It shows hints: what is said in too many words, the same lines in two places, and the longest files.
3. Send agents that only read, `Explore`, in the background, each with its own folders of the code. One for a small project, at most four for a big one, and on the Pro plan one after the other. Never more, and no workflow, also when Ultracode is on. Give each the hints about its folders, the folders that nobody may open (`private` in `project.json`), and this: "Only read. Find code that works and is sloppy: many lines for something the language, this project or a package it already has does in one or two; the same thing built twice; code that nothing uses; layers, settings and checks that no one needs; names that say something else than what it does. Leave out: anything that is only a matter of taste, tests, code that a tool made, text and data, and code that looks odd for a reason. Give your ten best. For each: the place as `file:line`, how many lines it is, the shorter version written out, why it does exactly the same, also with nothing, with an error and with the strangest input, which tests run that code, and who else calls it."
4. **Prove it.** Open each place yourself. It only goes on the list when all of this is true:
   - The shorter version does exactly the same, also when something fails. Is it different in one strange case? Then it isn't the same.
   - Somebody who doesn't know this code understands it faster than before. One dense line isn't better than ten clear ones.
   - "Nothing uses it" is searched in the whole project: by name, in text, in settings, and from outside.
   - It is worth a change: it saves about five lines or more, or takes away a copy that can get out of step.
   Did you find a real mistake on the way? That isn't for this list. Tell the person at the end, so `/fix-slop` or a normal bug can do it.
5. **The list.** At most 15, the ones that help most first. Code that changes often helps more than code nobody touches. Write it in a temporary folder outside the project and run `python3 <scripts>/slop.py --code --save <file>`. It says what is missing.

```
## Sloppy code
1. Adding up the total takes 14 lines, and 2 do the same
   Proof: `app/total.py:40-53` is `sum()` with a filter. `tests/test_total.py` runs it
   Files: app/total.py
   Takes: about 0.3% of a week
```

   The first line says in plain words what is long and how short it gets. The guess is for a small job on this person's plan: `python3 <scripts>/subscription.py` says it. Someone who pays per token gets dollars. No test runs that code? Say so in the proof: it needs one first, so it takes more.
6. **Tell the person.** One sentence first: how sloppy is it really? Nothing worth it is a fine answer, and then you save nothing. Then the lines that `--save` printed, word for word. Then that the app does the same after it, so it is no hurry, and that bugs from `/find-slop` go first when some are open. Last: "Type `/clean-code 1 3` for only those, or `/clean-code all`." Was 0Slop only added just now? Then in a new chat, because its rules only load there.

## B. Clean it up

1. Run `python3 <scripts>/slop.py --code --start <numbers>`, without numbers for "all". It says what is left, so typing the same again goes on where it stopped. No list yet? Then do part A, and stop there: they have to see it first. You have no agent called `dev`? Then this chat was open before 0Slop came: ask them to open a new chat here and type it there, and stop.
2. Work as steps 2, 3, 5, 6, 7 and 8 of `${CLAUDE_SKILL_DIR}/../fix-slop/SKILL.md` say, with `slop.py --code` everywhere instead of `slop.py`, and `/clean-code` instead of `/fix-slop`.
3. **Each job** goes like a small change in the `work` skill, from "Build" to "Prove": `dev`, then `qa`, and what this project adds to that, then the merge. The first line of the prompt is `Small change: <the line of the list>`, the second `Part 1 of 2: <its files>`. The name of the branch is what `--start` gives, with all numbers of the job in it, like `job/clean1-3-5-<short-name>`. Then the proof, and this:
   - The app does exactly the same after it, for everybody who uses this code. That is the whole job.
   - First run the tests about this code. Does none run it, or not the strange cases? Write a test that shows what it does now, see it pass on the old code, and commit it on its own. Only then change the code.
   - The same tests pass after it, and not one of them changed. Does a test have to change? Then it isn't the same anymore: put the old code back and say so.
   - Is the new version not shorter, or harder to read? Then the old one stays. Say so, change nothing.
   - Only the place on the list. A mistake you see goes in Can wait, and stays as it is.
   - Tell `qa` to look for one thing that is different from before, with nothing, with an error and with the strangest input.
4. **At the end** run `python3 <scripts>/slop.py --code --finish` in the background. Did one of these changes break something? Take that one out again, don't repair it further. Then tell them, in plain words: what got simpler, with its number and how many lines are gone, what stayed as it was and why, how much of a week it used when that is known, 'Say "undo that", and the last one is gone again', and that they shouldn't notice anything in the app. Do people get the app from another branch? Then add: "Say 'release it' when they may have it."
