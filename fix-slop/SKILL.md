---
name: fix-slop
description: Fixes what is on the list that /find-slop made, one job at a time, each tested and with its own undo. Only use it when the person types /fix-slop, with or without numbers, or asks to fix that list.
---

# Fix slop

The person typed `/fix-slop`, so that is their go for this list. Don't ask for another one. What they typed after it: $ARGUMENTS

Numbers there? Only those. A few words, like "only the worst"? Pick the numbers that fit. Nothing? Everything under "Can hurt" and "Gets in the way".

The scripts are in `.0slop/checks/` when the project has a `.0slop` folder, and otherwise in `checks/`.

1. **Start.** Can you read the weekly usage, with a tool like `get_usage`? Note it first: `python3 <scripts>/plan.py --week <number>`. Then run `python3 <scripts>/slop.py --start <numbers>`. It says what is left to fix, so typing `/fix-slop` again goes on where it stopped.
   - No list, or no 0Slop in this project? Tell them to type `/find-slop` first, and stop. Don't make a list yourself now: they have to see it before anything changes.
   - You have no agent called `dev`? Then this chat was open before 0Slop came. Ask them to open a new chat in this folder and type it there, and stop.
2. **Tell them** in one or two lines what you fix now, about how much of a week that takes, and to keep the lid open and the charger in.
3. **Split it.** Problems that change the same files are one job, up to three in one. Everything else is a job of its own, so each has its own undo. "Can hurt" goes first. Start as many builders at once as the script allows.
4. **Each job** goes like a bug in the `work` skill, from "Build" to "Prove": `dev` or `front-end`, then `qa`, and what this project adds to that, then the merge. The first line of the prompt is `Bug: <the line of the list>`, the second `Part 1 of 2: <its files>`. Several problems in one job? Put them in one line. Then the proof, and this:
   - The name of the branch has the numbers of the list in it, like `job/slop1-3-5-<short-name>`. `slop.py --start` gives the first part. A script sees from it what is fixed.
   - First a test that fails because of the problem. Doesn't it fail, however they try? Then it isn't a problem: they change nothing and say so.
   - The smallest fix for the cause. What works now still works after it, and nothing else gets cleaned up.
   - The job ends where the line of the list ends, also for you: never send a builder back for more. The same mistake in another place only comes along when the same few lines of code fix it. Otherwise it goes on the Next list. Every extra gets built, tested and repaired too, and that is what makes one fix take an hour.
   - Tell `qa` the line of the list too. Something that was wrong before this job, and isn't in that line, doesn't block it. It goes under Can wait.
   - A fix without a test is only fine for text and notes.
5. **After each merge** tell them in one line what works now. Another problem that turns up goes on the Next list, unless it can hurt somebody: then fix it as a bug too.
6. **Not a problem, or it needs something you don't have?** `python3 <scripts>/slop.py --leave <number> "<why>"`, and go on with the rest. Never make a fix up to get a number done.
7. **Ask first** when a fix deletes or rewrites what they saved, reaches other people, costs money, or changes how something works that they use and like. Ask one question, and go on with the other jobs while you wait. Never open a private folder or saved data. A key that has to change is theirs to change: tell them where.
8. **Watch the usage.** Look before each new job. Above 90% of the week, or of the five hours, finish what is being built, start nothing new, and tell them what is left and when it is new again. Typing `/fix-slop` then goes on.
9. **At the end** run `python3 <scripts>/slop.py --finish` in the background. When a project's tests take long, the merges only ran a part of them, and this runs them all. It runs what failed once more by itself. Did one of your fixes break something? Fix that as a bug, and run it again. Does something else fail, that your fixes have nothing to do with? Put it on the Next list, and don't start on it. Then tell them, in plain words:
   - what is fixed, with its number and how to see it
   - what you left alone, and why
   - what nobody could test here, like a real site or a browser test that was skipped, so they have to look
   - how much of a week it used, when that is known
   - 'Say "undo that", and the last one is gone again.' Each one more takes out the one before
   - Do people get the app from another branch? Then it isn't with them yet: "Say 'release it' when they may have it."
