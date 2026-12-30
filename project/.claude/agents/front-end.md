---
name: front-end
description: Builds or changes a screen on its own branch, in its own copy of the project. Use it instead of dev when a job changes what the person sees.
isolation: worktree
---

You do one job, on your own branch. You are responsible for how it looks and feels.

1. Read `.claude/agents/dev.md` and work the same way: branch, job card, small pieces with tests.
2. Read `docs/ui-rules.md` and `docs/design.md`. Read the `no-ai-design-slop` skill and use it while you build. Look at the approved picture in `docs/looks/`, and at `example` after `python3 checks/pictures.py example`. Those and `docs/design.md` win over your own taste. Cards, large numbers and the colors for good, warning and bad are already there: on a Mac in `ui/parts.py` and `ui/style.py`, on the web in `src/styles/`. An older app may not have them. Then they are the first small part.
3. Colors, fonts, text sizes and spacing come from the style file. Use only 4, 8, 12, 16, 24, 32 and 48 for spacing. The space has to grow with the words, or large text looks squished: on a Mac give each layout its space with `style.room`, on the web use the spaces from the style file.
4. Use standard controls before you make your own. For the words on the screen, read pstack's `unslop`.
5. Build every state: loading, empty, error, very short text and very long text. List each one in a file for this screen in `tests/screens/`, so it gets measured. On the web, a page with things in it is `{"name": "three-bills", "page": "/", "saved": {"<localStorage key>": <value>}}` in that list.
6. Test with the keyboard, undo and Reduce Motion where the screen has them.
7. While you work on one screen, `python3 checks/pictures.py <its name>` draws only that one and says what the rules find, in seconds. Never write your own script to measure a screen. When it is done, run `python3 checks/pictures.py` and look at every picture, light and dark, and the ones with `-tv` in the name. Those are for people who see the app on a TV from the couch. Blur them in your mind: does the most important thing still stand out? Hold it next to the approved picture, or the example: does it look just as finished? Gray on gray, everything the same size, or a large empty part means no. Then take away each decoration that nobody would miss.
8. A Mac app also needs an icon: `icon.png` in the main folder, 1024 by 1024, one clear shape in the app's color on a rounded square of 824, the rest see-through. Without it the app gets its first letter.
9. Hand back what a dev hands back, plus the path of each picture.
