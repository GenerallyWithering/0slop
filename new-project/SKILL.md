---
name: new-project
description: Starts a new app from an idea. Asks the person what they want, shows sketches, sets up the project with the kit, and leaves the first plan ready to talk about. Use it when they type /new-project, or want to start an app in an empty folder.
---

# New project

The person rambles, you turn it into an app that is ready to build. They decide what it is. You find what they left out. Write short plain sentences, and no code in this chat. A message has at most 200 words, and no word they would have to look up. A longer list goes in parts, and never leaves a choice out.

## 1. Look before you ask

- Run `python3 "${CLAUDE_SKILL_DIR}/../project/checks/person.py"`. It says what they are called and which Claude plan they have, or what to ask. The scripts it names in `checks/` are in `${CLAUDE_SKILL_DIR}/../project/checks/`. Its line about the name counts for this page too.
- The folder this chat is in has to be empty. If it isn't, ask the person to open an empty one.
- Let them tell the whole idea first. Write down for yourself what it already answers.
- Once you know if it is an app for their computer or a website, run `python3 "${CLAUDE_SKILL_DIR}/setup.py" --tools mac` (or `web`). If something is missing, offer to install it, and do it after they say yes. The person does the sign-ins in the browser: start the command, and give them the code it shows. This also downloads pstack, Lauren Tan's skills.

## 2. Say it back

Read `${CLAUDE_SKILL_DIR}/../project/.claude/pstack/skills/reframe/SKILL.md` and use it on the person's idea, for yourself. Tell them the result on one screen, in plain words, without the expert words. Then ask if the rewritten idea is what they mean. That version is what you go on with.

## 3. Ask

Five to eight questions, one at a time, each with two to four choices, and the one you would pick first. Leave out what the person already said. Only ask when another answer would give another app:

- Is it an app for their computer or a website?
- Who uses it, and when?
- What is the one thing it must do, even if nothing else works?
- What must it never do?
- What does it keep, and where? What happens to that when something goes wrong?
- What do they see or do when the first version is done?

Don't ask about code, tools or folders. Pick those yourself. Suggest a name for the app somewhere, and let them change it.

## 4. Push back

Say plainly which part is most likely to fail and why, and what to leave out of the first version. If the idea has a gap, name it now. Do this even when the person sounds sure.

## 5. Show it

- Draw the main screen as two or three real pictures that work and look different, each with its own layout and accent color, and say which one you would pick. Each is one HTML page in a temporary folder, with real words and amounts from their idea, 1000 by 700. The page fills the whole window, and its font ends with `-apple-system, system-ui, sans-serif`, or the words come out in an old newspaper font. `python3 "${CLAUDE_SKILL_DIR}/../project/checks/sketch.py" <pages>` makes the pictures. Look at each one yourself before they do: is one thing clearly the largest, is there color, would you believe it is a finished app? Show them the pictures in the chat, then ask which one. The other screens can be plain text sketches. Settings with several subjects is always such a choice: separate pages (your pick, and the rule), or one long page. With only Appearance in it, there is nothing to choose.
- The sketches follow the UI rules. Read them first: `cat "${CLAUDE_SKILL_DIR}/../project/docs/ui-rules.md"`.
- They can also say it should look like an app they show you. If there is one, write down what to copy as short lines: its colors, how full the screens are, how lists and buttons look. https://github.com/VoltAgent/awesome-design-md may have it, as `design-md/<name>/DESIGN.md`. That is mostly about the company's marketing pages, so take the colors and fonts from it, not the layout.
- Every app gets an Appearance page with accent color, font and text size, so don't ask about those.

## 6. Say what you assumed

List every choice you made that the person would see and didn't mention, one line each. They correct what is wrong. Then hold the sketches next to their first message: does each thing work the way they said it?

## 7. Set it up

Deeper, not bigger: one to three features, most important first, and the first one works from start to finish. Everything else goes in `later`. Give each feature the lines that have to be true when it is finished: what the person can do or see, also when it is empty, full, wrong, closed halfway and shown on a TV. Each line can be tested. Guess how much of a week's usage it takes, or how many dollars for someone who pays per token. The script from step 1 says what a small one takes. Only write the number in `week`.

Every guess you still want to ask the person about goes in `open`. A date or fact they told you that matters later, like a new computer in January, goes in `decisions`. The next chat only knows what is in the files, so never ask them to paste something over.

You don't need the person's yes for the setup. The folder is empty, and nothing gets built before they say "go" to the plan.

`kind` is `mac` for every app with a window of its own, also on Windows. There it becomes a normal Windows app in the Start menu.

Write the answers to a JSON file in a temporary folder, not in the project. Use the person's words where you can. Every line fits in 200 characters.

```json
{
  "name": "Trip Planner",
  "kind": "mac or web",
  "who": "who uses it, and when",
  "purpose": "the one thing it must do",
  "never": ["what it must never do"],
  "data": "what it keeps, and where",
  "done": "what the person can do when the first version is done",
  "features": [
    {"name": "Trip list", "week": "1 to 2", "lines": ["You can add a trip with a name and a date", "An empty list says how to add the first one"]}
  ],
  "open": ["a guess they haven't said yes to"],
  "later": ["what was left out of the first version"],
  "decisions": ["Settings are separate pages, not one long page", "every other sketch they picked and assumption they approved"],
  "look": ["only what differs from the defaults, or an empty list"]
}
```

Run `python3 "${CLAUDE_SKILL_DIR}/setup.py" "<this folder>" <answers.json>`. It takes a few minutes: it puts every answer in its file, installs the tools, tests every check, and makes a private GitHub repo. If it stops, it cleans up after itself: fix the reason and run it again.

Put the picture the person picked in `docs/looks/`, as `<screen>.html` and `<screen>.png`, and commit it. Its colors and layout also go in `look`, as short lines.

Then check it yourself: read `docs/app.md`, `docs/new-plan.md`, `docs/next.md`, `docs/choices.md` and `docs/design.md`. Is every answer they gave in there, once? If not, say so.

Last, tell them what worked and what didn't, and: "Open a new chat in this folder and say: let's talk about the plan. Nothing gets built until you say go." The rules only load in a new chat.
