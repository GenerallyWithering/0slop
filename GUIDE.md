# How to use 0Slop

This is for you, not for Claude. It isn't copied into your projects, so it never uses up a chat.

Everything happens in the Code tab of the Claude desktop app. You never need a terminal. Type `/0slop` to see the five first steps again.

The first time, it asks what it should call you, and which Claude plan you have if it can't see that. It only asks once, for all your projects.

## Start a new app

1. Make an empty folder and open it in a new chat.
2. Type `/new-project` and ramble about your idea.
3. Answer its questions and pick from the sketches. Then it sets everything up.
4. Open a **new chat in the same folder** and say: let's talk about the plan.
5. Go back and forth until you like it. Then say: go.

The rules only load in a new chat, so don't skip step 4.

## Use it on something you already have

Open that folder in a new chat and type `/existing-project`. It reads how your project is built, and none of your files change. Say "take 0Slop out" to remove all of it.

## Find out what is wrong, and fix it

Two commands, for any project, also one that was never made with 0Slop:

- **`/find-slop`** only looks. It goes through everything and gives you one numbered list, worst first, with a guess of how much of a week fixing it takes. Nothing in your app changes.
- **`/fix-slop`** fixes that list. Typing it is your "go". Every fix gets a test and its own undo, and at the end you hear what is fixed and what isn't.

`/fix-slop 1 3` only does numbers 1 and 3. Things that are ugly but work stay as they are, unless you name their number. Did it stop halfway, for example because your week is almost used up? Type `/fix-slop` again later, and it goes on.

**The code works, but it's sloppy?** That's `/clean-code`. It looks for 10 lines that could be 2, copied code and code nothing uses, and gives you a list. `/clean-code 1 3` cleans up only those, and `/clean-code all` does everything. Your app does exactly the same after it.

## Talk about a plan

The plan is a page called `new-plan.md`. Open the Diff view to read it. Hover over a line and click the **+** to comment on it, then press ⌘ and Return (Ctrl and Enter on Windows) to send all your comments. You can also just say it in the chat.

Each feature shows a guess of how much of a week's usage it takes, and a list of things that have to be true when it's finished.

When you say **go**, Claude stops asking and builds until every line is proven. One feature at a time.

## Ask for things

Say it in your own words. Claude picks the right way to work.

| You want | Say something like |
|---|---|
| Something new | "Add a search box above the list". You get a plan first |
| A fix | "When I press Save, nothing happens". No plan, it just gets fixed |
| An idea for later | "For later: a dark icon". It goes on the Next list |
| The last thing gone again | "Undo that" |
| To know where things stand | "What's going on right now?" |
| A mistake to never happen again | "Make that a check" |

For a bug, say the last thing you did before it broke. That helps more than anything else.

## Use pstack yourself

pstack is a toolbox of skills that Lauren Tan made. 0Slop opens the right one when a step needs it.

You can also run any part by name, in **every** project on your computer, also one without 0Slop:

| Type | What you get |
|---|---|
| `/pstack bro` | The last message again, in plain words |
| `/pstack ketchup` | What changed since your last message, and what waits for you |
| `/pstack teach how saving works` | Something explained step by step |
| `/pstack interrogate` | Agents try to break the newest change |
| `/pstack refactoring` | A cleanup of old code that doesn't change what the app does |
| `/pstack figure-it-out` | A plan for something very big, such as cleaning up an old project |
| `/pstack poteto-mode` and your question | Lauren's whole way of working, for one job |
| `/pstack` | Help with picking one |

Words like "arena" and "interrogate" start several agents, so they use up your limit faster.

## Read a QA report

QA is an agent that uses the app and tries to break it. For a feature a second one, the wanderer, just clicks around. They can't change the app.

| It says | What it means | What you do |
|---|---|---|
| Not ready | It found a bug that matters | Nothing. It gets fixed and tested again, as often as it takes. You only hear about it when three different fixes for one bug didn't work |
| Ready | It found nothing that matters | Nothing. It gets installed, and you get the pictures |
| Can wait | Small bugs. They go on the list in `docs/feature-map.md` | Say "fix the small bugs" when they bother you |
| Could not test | Only you can check this, such as Touch ID | Try it yourself |

## What it does without asking

When the tests pass and QA says it's ready, the work goes into your app by itself, and Claude tells you what changed. Quit the app and open it again to see it.

- **"Undo that"** takes the last job out again. Claude first says which one that is. It only asks if you mean it when that job isn't from today. Say it again for the one before. What you saved in the app stays.
- **"Don't merge it yet"** stops it until your next message.
- **"Merge it"** puts something in that QA hasn't looked at. Use it for something tiny.
- **"Merge it anyway"** and **"allow it"** are for when Claude wants to change a rule. It explains why first.

It always asks before it deletes your data, sends something to other people, or spends money.

Don't use the merge button on GitHub. It skips every check.

## Open your app

- **App:** it is in your Applications folder, or in the Start menu on Windows, like every other app. The first version is there once the first feature is done. If it is open when something new lands, quit it and open it again.
- **Website:** say "open the site".

## When an agent is stuck

1. Ask: "What is still broken, and what did you try?"
2. If it keeps trying the same thing, say: "Stop. Start a new agent with what you know."
3. If the chat gets long or confused, open a new chat in the folder and say: "Carry on with the open job." The notes are saved, so nothing is lost.

If a rule keeps getting in the way for no good reason, say so. Rules can be wrong too.

## Your Claude plan

0Slop builds with one agent at a time on Pro, up to five on Max, and as many as it can use on Ultra. If you pay for what you use, it asks how many dollars one feature may cost, and stops there. If you change your plan, it notices, or you can just say it.

## Use fewer tokens

- Start a new chat for each new job. Long chats cost the most.
- Ask for one clear thing. Guessing wrong and redoing it is expensive.
- Several agents at once are faster, but use up your limit faster too.
- pstack gives most jobs the strongest Opus setting. To use less, type `/pstack setup-pstack` and pick medium or small. It counts for every project, from the next chat on.
- For something tiny, say "small change". It needs no plan.

## Keep an older project up to date

Open the project and type `/update-project`. It gets the newest 0Slop and keeps your app and your decisions. If something doesn't work with the new rules, it puts everything back.
