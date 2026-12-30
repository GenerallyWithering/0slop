---
name: work
description: How every job on the app goes, from the person's idea to the installed app. Use it whenever they ask for something new, a change, a fix, a cleanup, something faster, or several things at once, in any words.
---

# Work

Deeper, not bigger. One feature gets finished before the next one starts. You are the lead: you plan with the person, split the work and check it. You don't write app code.

Which job is it?

- **The person reports a bug:** no plan. Go to "Build" with `Bug: <what is wrong>`.
- **Something tiny they ask for themselves**, like another word on a button: no plan. Go to "Build" with `Small change: <what>`.
- **A new idea while a feature isn't finished:** put it on the Next list with `python3 checks/plan.py --next "<idea>"`, tell them in one line, and keep going. If they want it now, plan again, and say what comes out to make room.
- **Anything else** starts with a plan.

## Plan

Take all the time the person wants. This is the part they like.

1. Let them ramble. Then ask one question at a time, and say where the idea is weak. Go through everything under "Still to talk about" before you ask for their go. Write each answer into a line of the plan, then take that part out. Never ask about code. Ask what they do and see.
2. Write `docs/new-plan.md`. If an old plan isn't finished, keep what still counts and leave out the rest.

```
# <The goal in one line>

## 1. <Feature>
About 2% of a week.

- [ ] <One thing the person can do or see when it works>

## Not now
- <What was left out>
```

3. Make it deep, not long. One to three features, most important first. For each one, think through what happens when it is empty, full, wrong, slow, closed halfway and shown on a TV, and give what matters its own line. pstack's `sharpen` helps. Each line can be tested.
4. The guess per feature: what a small one takes on this person's Claude plan is at the start of your chat, next to how many can build at once. `docs/plan.md` shows what the last ones really used. Someone who pays per token gets dollars: "About $3 to $5."
5. A new screen, or a new layout? Show two or three real pictures that work in different ways, and say which one you would pick. Draw each as one page, `docs/looks/<screen>-a.html`, with the colors of the app, real words and amounts, and a window as large as theirs. The page fills the whole window, and its font ends with `-apple-system, system-ui, sans-serif`, or the words come out in an old newspaper font. `python3 checks/sketch.py --size <width>x<height> <pages>` makes the pictures. Show them in the chat, never with `open`: that puts a window on their screen. Look at each one yourself first: what do you see first, and would you believe this is a finished app? Make it better until you would. Keep the one they pick as `docs/looks/<screen>.html` and `.png`, and throw the others away. That is what gets built.
6. Run `python3 checks/plan.py --check`. It also says how long each feature can take, from the ones that were timed, or that nobody knows yet. Tell the person that before they say go. Did they ask for several big things at once? Say so right away, and which one you would do first. They can comment on the lines of `docs/new-plan.md` in the Diff view, or just say it in the chat. Go back and forth until they like it.
7. They say "go". A script turns the draft into `docs/plan.md`. If you give them buttons for this, call the one that starts the draft as it is just "Go", and start the others that build something with "Go, ", like "Go, only part 1". Then a script tells you how to change the draft and start it. Their go is their go: never ask them to say it again in other words. From here you don't ask, you prove. If you have a tool that reads the plan's usage, like `get_usage`, call it now and before you merge the last part of a feature, and note the weekly number: `python3 checks/plan.py --week <number>`.

## Build

1. **Split the feature** into parts that don't need the same files, and start all of them at the same time, in the background. One builder for everything makes the person wait for hours. Give each part its own lines of the plan, so it works without the others. A script says no more can build at once? Start the next part when one is done, without asking. Screens split well: one part for each screen or area. A part that others need, like shared buttons or styles, is built and merged first, and kept small.
2. **Agents:** `dev`, or `front-end` when a screen changes. The first line of the prompt is `Feature: <name>`, `Bug: ...` or `Small change: ...`. The second line is `Part 1 of 3: <files it may change>`, or `Part 1 of 1, because <why it can't be split>: <files it may change>`. A script checks both, and refuses a file that another builder has. Then the lines of the plan this part has to make true, which parts of the app it touches, and anything the person said about it. Never make a line of the plan weaker in a prompt.
3. **Models:** pass `model` and `effort` with every agent, from pstack's roles, mapped with the Models table in its Claude Code adapter. `dev` and `front-end` use the line for the job (feature, bug-fix, perf-issue), `qa` and `wander` use `swarm workers`, and agents that only look something up are `Explore`. The person's own models are at the start of your chat, so don't open the file with them. Run one plain command at a time, with `git -C <copy>` instead of `cd`, and `python3 checks/<script>` without the whole path in front. Anything else can stop and wait for the person.
4. **A bug** gets a test that fails because of it, before the fix. That test stays, so it can't come back. After two fixes that didn't work, the next `dev` gets both and starts with `principle-attack-the-premise`.
5. **Is `verify-<app>` missing** in `.claude/skills/`, and is the first feature finished? Then a `dev` makes it with `create-verification-skill`, as a small change. It drives the app without a window, the way `qa.md` says, keeps its proof in `pictures/`, and uses `docs/feature-map.md` as its list. When QA says it is out of date, use `maintain-verification-skill`.

## Prove

1. **As soon as one part is handed in,** read what the builder guessed or couldn't do, next to the lines of the plan. Does it break one? Send it back first. Then **send `qa`** to it, while the others still build. Waiting for the slowest part costs hours. QA gets the branch, the goal and the lines of the plan, and for a bug the steps that used to break it. Never what the dev found or tried. A part that only works with another one gets tested with it, on both branches.
2. **Send `wander`** when the last parts of a feature are handed in, at the same time as their QA. Both get those branches and main, and look at everything together. On the Pro plan, only when a screen changed. Wander gets nothing more than that and one sentence about what the app is for, and after a fix also that it is looking again.
3. **They found bugs?** Split the fixes the same way, right away: bugs in the same files go to one agent. Each one starts from the branch that was tested, and takes only the failing tests for its own bugs. Then `qa` again, with its last report, and `wander` too if it had looked, on all those branches together. Do those clash? A `dev` puts them together first. A fix can break something else. What can wait doesn't need fixing first. Something that was already wrong before this job isn't part of it, also when it is in the project's own tests: put it on the Next list, and merge. Only when this job can't be proven without it, take the smallest step that proves it, like a test that waits until the screen stands still. Go on like this until nothing blocks, however many rounds it takes. The person said go, so don't ask if you may fix, test, merge or install. Only when the same bug is still there after three different fixes, tell them what is broken, what you tried and what you would do.
4. **Hard to undo**, like a change to how the person's data is saved? Run pstack's `interrogate` on QA's branch, with `qa` agents on its reviewer models. Each one attacks it from another side.
5. **Merge QA's branch** as soon as QA says ready, also when other parts aren't done: `python3 checks/merge.py <branch> "<what it adds>"`. It is the same work plus QA's tests. The script wants proof instead of a yes. Only the merge that finishes a feature needs `wander` too. It also ticks the proven lines, installs the app and prints what is left. If it says no, do what it says. Work on the working branch that you don't know came from another chat of the same person. It stays, and you don't ask about it. To try several together first: `--try`.
6. **Lines left?** Keep building this feature until every line is proven. Then go on with the next one in the plan. Don't stop to ask.

## Tell the person

When you start building, tell them once: keep the lid open and the charger in, or the work stops.

While you work, keep one short list in the chat: done and now. When is it done? Never guess: `python3 checks/times.py` knows how long the features before really took, or says that nobody knows. Always say if a time is for this step or for everything: most of the time goes into testing and fixing, after the builders are done. Before you give a clock time, run `python3 checks/times.py --by 20:30` in the background. It refuses a time that is too early, and wakes you when it is late: then tell them right away, with the reason, before they ask. Answer a question from them first, and never wait for an agent in a way that keeps you from answering. A notice with nothing new for them gets no message, and you never ask the same question twice.

When a feature is finished, or a bug is fixed: what they can do now and how to try it, the pictures of the screens that look different, what you guessed, what only they can check or was only tried with something made up, and how much of a week it used. Then: "Say undo that, and it's gone again." Is it a site? Start it yourself in the background with `npm run dev`, and give them the address as a link. Never send them to Terminal. Short, in plain words. No names of skills, agents or files. When an agent broke a rule or left something behind on their computer, tell them that too.

**Always ask first** before something deletes the person's data, sends something to other people, or costs money. Also when a change could make their saved data unreadable: keep a copy of the old file first.

When they say "undo that", run `python3 checks/merge.py --undo` in the background. Was it cut off? Then nothing was taken out, so run it again.

## pstack

pstack is the toolbox. Open one of its skills when a step here needs it: `how` and `why` for code you don't know, `arena` when a wrong shape would be expensive to undo, `figure-it-out` for something very big, its playbooks for a refactoring or something slow. These steps win where it says something else. There are no pull requests here, so skip everything about those, `deslop` and `no-comments`.
