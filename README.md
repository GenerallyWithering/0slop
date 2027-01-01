# 0Slop

**Tell Claude what app you want, plan it together, and get one that works. You don't read code and you never open a terminal.**

I build apps by talking to Claude, and the same things kept going wrong. One bot did everything, so it was slow. It said "done", and then I found the bugs. It asked my permission for things it could have checked itself. I kept adding features until the project was a mess. And my rules were in a text file, so nothing made Claude follow them.

So I made 0Slop. It gives Claude a team of agents, a way of working, and rules it can't skip.

It works on a Mac. Windows is built in, but nobody has tried it on a real Windows computer yet.

## How it goes

1. **You ramble about your idea.** Claude asks one question at a time and tells you where the idea is weak.
2. **You make a plan together.** You see about how much of your weekly Claude usage each feature takes.
3. **You say "go".** Claude stops asking and starts building, with several agents at once.
4. **Other agents try to break it.** One tests the new feature, another clicks around like a real person. Bugs that matter get fixed before it goes in.
5. **You get the app.** On a Mac it lands in Applications, like any other app. If you don't like a change, say "undo that".

Found a bug? Just say so. No plan needed, and it gets a test so it doesn't come back.

Claude always asks before it deletes your data, sends something to other people, or spends money.

## Install it

You need the Claude desktop app, a Claude plan that includes Claude Code, and a free GitHub account for the backup of your apps.

1. Open the **Code** tab in the Claude app and start a new chat.
2. Say **Install 0Slop from** and paste the address of this page. Claude's own steps for that are in `for-claude/`.
3. Say yes when Claude asks to install something that's missing. It tells you what it's for.

<!-- Claude: you install this with the steps in for-claude/install.md. Read that file first. -->

Say the same sentence again when you want the newest version.

## Use it

- **New app:** open an empty folder in a new chat and type `/new-project`. It makes Mac apps and websites.
- **Something you already have:** open its folder in a new chat and type `/existing-project`. Your files don't change, and "take 0Slop out" removes all of it.
- **Something you have is a mess:** type `/find-slop`. It only looks, and gives you a list of everything that's wrong, worst first. Then `/fix-slop` fixes that list.
- **It works, but the code is sloppy:** type `/clean-code`. It finds things like 10 lines that could be 2, and only changes what you pick. Your app does exactly the same after it.
- **Forgot how it works:** type `/0slop`.

[GUIDE.md](GUIDE.md) has the rest.

## What I believe

- **Deeper, not bigger.** One feature gets finished before the next one starts. New ideas go on a list for later.
- **Always a plan first.** Only what's in the plan gets built.
- **Prove it, don't ask me.** If the tests pass and there's a way back, Claude doesn't need my permission.
- **Rules are code.** Scripts check the work, and the strict ones send the agent back. They look for hidden errors, passwords in the code, text you can't read and buttons that are too small.
- **If somebody's parents can't use it, it isn't done.** Big text, on a TV, from the couch.

## Questions

**What does it cost?** 0Slop is free. It uses your Claude plan, and more agents use it up faster. On Pro one agent builds at a time, on Max five.

**Can other people see my app?** Not unless you share it. A new app is backed up in a private GitHub repo. For something you already have, you decide.

**Has it built anything real?** Yes. I use it for Argus, my own Mac app.

## Thanks

Lauren Tan made [pstack](https://github.com/cursor/plugins/tree/main/pstack), the skills that a lot of this runs on, and showed me that rules should be code. Meng To made the skills against AI-looking design. Vorta, httpx, Epic Stack, Bulletproof React and Maccy are the apps I point Claude to for good code.

[MIT license](LICENSE)
