# 0Slop

**Say what you want, plan it together, and get an app that works. No code reading, no terminal.**

> **Works on a Mac.** Windows is built in, but nobody has tried it on a real Windows computer yet.

0Slop goes into every project I make with Claude Code. It gives Claude a team of agents, a way of working, and rules that scripts enforce.

## Why I made it

I build apps by talking to Claude. The same things kept going wrong:

- One bot did everything, so it was slow.
- It said "done", and then I found the bugs.
- It kept asking me for permission, even for things it could have checked itself.
- I kept adding features before the first one was finished, until the project was too big and messy.
- The rules were in a text file, so nothing made Claude follow them.

0Slop is my answer to each of those.

## What it stands for

**1. Deeper, not bigger.** One feature gets finished before the next one starts. New ideas go on a list for later.

**2. Always a plan first.** You and Claude go back and forth until the plan is right. Then you say "go", and only what's in the plan gets built.

**3. Prove it, don't ask me.** Claude doesn't need my permission when it has proof: the tests pass, QA used the app, and there's a way back. If it can't prove it, that's its problem to fix.

**4. Rules are code.** A rule in a text file is a suggestion. In 0Slop, scripts check the work, and the strict ones send the agent back when it's wrong.

**5. If somebody's parents can't use it, it isn't done.** Every screen has to work with big text, on a TV, from the couch.

## How a job goes

1. **You ramble.** Claude asks one question at a time and tells you where the idea is weak.
2. **You plan it together.** Each feature shows about how much of a week's usage it takes.
3. **You say "go".**
4. **Several agents build it at the same time.** Each has its own copy of the project, so they don't get in each other's way.
5. **QA tries to break it.** One agent tests the new feature. Another just clicks around, like a real person.
6. **It checks itself against the plan**, line by line.
7. **It installs the app and tells you what changed.** An app lands in Applications, or in the Start menu on Windows, like every other app. You can say "undo that", and Claude first says what goes away.

If you report a bug, you skip the plan. It gets fixed, with a test so it doesn't come back.

It always asks before it deletes your data, sends something to other people, or spends money.

## What works today

Argus, a real Mac app that I use, was built with it. It also made changes in a copy of a large app that was there before, and a small website from start to finish.

| Part | Now |
|---|---|
| `/new-project` turns an idea into an app | Works for Mac apps and websites |
| `/existing-project` puts 0Slop in something you already have, without changing your files | Works |
| Several agents that build at the same time, each in its own copy | Works |
| QA that has to prove each bug with a failing test | Works |
| Real pictures to pick a look from, in light and dark | Works |
| Mac apps land in Applications, with their own icon | Works |
| "Undo that" | Works |
| 25 rules checked by scripts, for code, secrets and screens | Works. 6 send the agent back. The other 19 are on trial and only warn |
| Windows | Built, but nobody has tried it on a real Windows computer yet |

It also adjusts to your Claude plan. It sees which one you have, or asks once:

| You have | Agents that build at once |
|---|---|
| Pro | 1 |
| Max | 5 |
| Ultra | As many as there are separate parts |
| No plan, you pay for what you use | 3, and it stops at the dollars you allow for a feature |

## Start

You need the Claude desktop app and a Claude plan that includes Claude Code. The backup of a new app needs a free GitHub account. You never open a terminal.

1. Open the **Code** tab in the Claude app, and start a new chat in any folder.
2. Say: **Install 0Slop from** and paste the address of this page.
3. Say yes when Claude asks to install something that's missing, like git or Python. It tells you what each one is for.
4. Claude shows you five short steps. Open a new chat and start with the first one.

**Did someone give you 0Slop as a folder?** Then say: **Install 0Slop from the folder 0slop in my Downloads.**

To get the newest version later, say the same sentence again. Type `/0slop` to see the five steps again. [GUIDE.md](GUIDE.md) explains the rest.

### For Claude: how to install this

The person doesn't write code. Do all of this yourself, and only tell them in plain words what you do and what you need a yes for.

1. **Python and git.** On a Mac, run `xcode-select -p` first. If it fails, both are missing: say so, and after a yes run `xcode-select --install`. They click Install in the window that opens. On Windows, `python3 --version` has to work. If it doesn't, after a yes: `winget install 9NQ7512CXL7T -e --accept-package-agreements --disable-interactivity`, `pymanager install --configure -y` and `pymanager install 3.14`. Then they close the Claude app and open it again.
2. **Get the folder.** Did they give you one, or a zip? Use that, and unpack a zip in a new temporary folder. Is `~/0slop` there already, and did they give you nothing? Go to step 3. Else run `git clone <address>` in a new temporary folder. Without git, download `<address>/archive/refs/heads/main.zip`. If GitHub says it doesn't exist, ask for the folder.
3. **Run the script** `install_skills.py` in that folder, or in `~/0slop`: `python3 "<folder>/install_skills.py"`. It puts everything in its place and can run again at any time.
4. **Do what it says,** until it gives you the five steps. Never delete or move something of theirs to make it fit without asking.

## What the scripts check

**The code**
- No errors that get swallowed without anyone knowing
- No random waits that hide a bug
- No passwords or keys
- No giant files and no leftovers
- No tests that are switched off

**The screens**
- Words you can read, in light and dark mode
- Buttons big enough to click
- Nothing cut off or overlapping, in small and large windows
- One main button per screen, and it never deletes anything
- Large text on a TV: everything fits and nothing looks squished

Agents can't loosen these rules. Every rule is also tested itself: it has to catch planted mistakes and leave good code alone. If it doesn't, it isn't used.

New rules start on trial, so they only warn. After 10 jobs, the ones with nothing left to complain about get to send an agent back. A new project starts with 6 strict rules: hidden errors, random waits, passwords, files that can't be read, comments that switch a check off, and a rule book that gets too long.

## What about pstack?

[pstack](https://github.com/cursor/plugins/tree/main/pstack) is Lauren Tan's set of skills for AI agents. It's really good, and I didn't want to reinvent it, so it's one of the tools in 0Slop.

| | pstack | 0Slop |
|---|---|---|
| What it is | Skills that tell an agent how to work | A whole way of making an app, from idea to installed |
| Made for | People who write code | People who talk to Claude and don't read code |
| Rules | Advice the agent should follow | Scripts that send the agent back |
| Testing | Agents review the code | QA uses the app and has to prove each bug |

You can use any part of it yourself, in any project: type `/pstack` and a name, like `/pstack bro` for "say that again in plain words".

## What's in the folder

| Folder | What it is |
|---|---|
| `install_skills.py` | Installs 0Slop, or brings it up to date |
| `0slop/` | The five first steps |
| `new-project/` | Turns an idea into a project, with a starter app for Mac and one for the web |
| `existing-project/` | Puts 0Slop in a project you already have, and takes it out again |
| `project/` | The part that gets copied into your project: agents, checks and rules |
| `update-project/` | Gives an older project the newest 0Slop, with `/update-project` |
| `tests/` and `trial/` | Tests for 0Slop itself |
| `GUIDE.md` | How to use it, for people |
| `TRY-THIS.md` | What still has to be tried on a real computer |

## Questions

**Does it cost anything?** 0Slop doesn't. It uses your Claude plan, and more agents use it up faster. It doesn't use anything paid on GitHub.

**Does my app go online?** The code of a new app goes to a private GitHub repo, as a backup. For something you already have, you decide. Nobody else can see it unless you share it.

**What if a rule is wrong?** Say so. Claude explains the problem, and you can allow an exception for one file.

**Can I use it in an app I already have?** Yes. Open it in a new chat and type `/existing-project`. None of your files change, and "take 0Slop out" removes all of it.

## License

[MIT](LICENSE). You can use it, change it and share it. There is no guarantee.

0Slop is not made by Anthropic, and has nothing to do with other tools called ZeroSlop.

## Thanks

- **Lauren Tan** for pstack (MIT license), and for showing that rules should be code
- **Meng To** for the skills against AI-looking design (MIT license)
- **Vorta, httpx, Epic Stack, Bulletproof React and Maccy**, the open-source apps that 0Slop links to as examples of good code
