---
name: find-slop
description: Looks through a whole project for everything that is wrong with it and gives one numbered list, worst first, in plain words. It only looks and changes nothing in the app. Use it when the person types /find-slop, or asks what is wrong with their project or what needs fixing.
---

# Find slop

You only look. No file of the project changes, nothing gets fixed, also not something tiny. `/fix-slop` does that later, and only when the person types it. Write short plain sentences to the person.

## 1. Is 0Slop in this project?

- **`.0slop/` is there:** the scripts below are in `.0slop/checks/`.
- **`checks/merge.py` is there, and no `.0slop/`:** the scripts are in `checks/`.
- **Neither:** tell the person in one line that 0Slop has to learn this project first, and that none of their files change. Do everything in `${CLAUDE_SKILL_DIR}/../existing-project/SKILL.md`, without its last message. Its `${CLAUDE_SKILL_DIR}` is that folder. Then come back here.

Is there no `slop.py` between the scripts? Then this 0Slop is older: do what `${CLAUDE_SKILL_DIR}/../update-project/SKILL.md` says first, unless agents work in this project now.

Tell the person once that you look at everything, that this can take a while, and that they get one list at the end. Read `docs/project.md` and `docs/plan.md`, in `.0slop/docs/` or `docs/`. They say what the app is for, who uses it, and what is odd on purpose. That decides what is bad: losing a trip somebody typed in is worse than a slow report.

## 2. Look

Run `python3 <scripts>/slop.py --look`. It shows which tests fail or never ran, what the checks see in all of the code, the longest files, and what earlier jobs wrote down. "NOT LOOKED AT" means that nothing was checked there, so it isn't clean: fix that first, or tell the person at the end.

Then send agents that only read, `Explore`, all at the same time and in the background, each with one of these. On the Pro plan, one after the other. A small project needs two or three agents that share these. Never send more than these seven and `wander`, and no workflow, also when Ultracode is on: more agents use up the person's week, and you prove everything yourself anyway.

1. **What people made or typed.** Can it get lost, damaged or mixed up: closing halfway, two windows, a full disk, an old file, a wrong date or amount? Is there a backup, and does putting it back work?
2. **When something fails.** The internet is gone, a site answers something else, a file is broken. Does the person see that, or does the app act as if all is well? Look for errors that nobody sees. The app asks for many things in a row, and the first or only one of them is refused: what happens to the rest? A comment that says why something is refused can be wrong, so follow what the code does for every other reason.
3. **Getting it and keeping it.** Follow the instructions word for word, like somebody with a new computer. Do installing, starting and updating work, on each system that it is for? What happens to their data in an update? Which packages have known holes?
4. **What it says it can do.** Take the instructions, the menus and the buttons one by one, and follow each through the code to the end. What isn't there, isn't finished, or does something else?
5. **Who can get in.** Passwords and keys in the code, pages that anyone on the network can open, text from outside that ends up in a command or a query.
6. **The tests.** Which ones always pass, get skipped, or fail now and then? Which important part has none? What makes them slow?
7. **The same thing twice.** Code or numbers that live in two places and don't agree anymore, rules and notes that aren't true anymore, code that nothing uses.

Give each agent: what the app is for, what `--look` said about its part, the folders that nobody may open (`private` in `project.json`), and this: "Only read. Don't change, install or start anything, and open no saved data, keys or chats. Report only what you followed through the code yourself. For each problem: what the person notices, the steps that make it happen, the place as `file:line`, and how sure you are. No taste, no wishes for new features, nothing that is only ugly. Nothing found is a fine answer."

Does the app start without a window or in a browser? Send `wander` too, with the working branch and one sentence about what the app is for. Was 0Slop only added in this chat? Then that agent isn't loaded yet: send a `general-purpose` one with its own worktree, and tell it to follow the project's `.claude/agents/wander.md`. It works in a copy. Tell it to make one trip of about thirty steps instead of three. Only a big app needs that, not a library. The list never waits for it: when everything else is proven and it is still busy, stop it, remove its copy and its branches, and tell the person that nobody clicked through the whole app.

## 3. Prove it

Agents report things that aren't true. So nothing goes on the list because an agent said so. Open the place yourself and try to show that it is not a problem: something else catches it, it can't happen here, it is meant like this. A test that fails, or a small run in a copy outside the project, is the best proof. Try the worst ones hardest. 
Every line under "Written down earlier" gets the same check. At the end each one is on the list, or you know why not: fixed already, or an idea for something new.

- Shown: it goes on the list.
- Could be, but you can't show it: under "Can stay", starting with "Not sure:".
- The same cause behind several problems: one line.

## 4. The list

Write it in a temporary folder outside the project, and run `python3 <scripts>/slop.py --save <file>`. It says what is missing.

```
## Can hurt
1. Closing the app while it saves can lose the last trip
   Proof: `app/save.py:40` writes over the only copy. Stopping it halfway left an empty file
   Files: app/save.py, tests/test_save.py
   Takes: about 1% of a week
## Gets in the way
2. "Print" does nothing when the list is empty
   Proof: `app/print.py:12` returns without a word
   Files: app/print.py, tests/test_print.py
   Takes: about 0.5% of a week
## Can stay
3. One file has 2,400 lines. It works, so changing it is a risk without a gain
   Proof: `app/main.py`
   Files: app/main.py
```

- **Can hurt:** somebody loses work, money or privacy, sees something that isn't true, or can't use the app anymore.
- **Gets in the way:** it is broken or confusing, and there is a way around it.
- **Can stay:** ugly, long or old, but it works. `/fix-slop` leaves these alone, unless the person names the number.

The first line of each says what the person notices, in their words, without names of files or functions, and never more than the proof shows. Is it only sometimes? Then say when. Never write a password or key in it, only where it is. "Files" has the files that a fix would change, with its test. The guess is what a small job takes on this person's plan, and more for a big one: `python3 <scripts>/subscription.py` says it. Someone who pays per token gets dollars.

## 5. Tell the person

Show the lines that `--save` printed, word for word, because `/fix-slop` works with those. Before them, one sentence: how bad is it really? Say what is good too, if it is. After them: about how much of a week fixing it takes, which is a guess, and what you couldn't look at. Is it a password or key that others could have seen? Say that they have to make a new one, because taking it out of the code isn't enough.

Last: "Type `/fix-slop` to fix it, or `/fix-slop 1 3` for only those." Was 0Slop only added just now? Then: "Open a new chat in this folder and type `/fix-slop`", because its rules only load in a new chat.
