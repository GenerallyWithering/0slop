
# This project was here before you

These steps win over the ones above.

- **Before you write code,** read `docs/project.md`, and the rules it names. Then open two or three files that already do something similar, as close as you can find. Copy how they are built: the names, how the file is split up, how errors are handled, how much is commented, how the test is written. Follow the style, not the mistakes.
- Put those files on the job card, under one more heading: `## Copied from`, with a line like "- `app/trips.py`: how it loads and saves".
- There is nothing similar? Say so under Decisions, pick the simplest way that fits the rest, and use it everywhere.
- Change as little as you can. Don't clean up, rename or reformat code that your job isn't about.
- Tests go where this project keeps its tests, in the same tool. Does no test cover the code you are going to change? First write one that shows what it does now, and commit it on its own.
- Never make an existing test weaker. Never change a file that `.0slop/project.json` lists under `guarded`.
- Does this project want a line in its own notes for every change, like a status page or a list of decisions? Write it in the same branch as the change. Are those numbered? Take the next free number, and look again before you hand in: another builder may have taken it.
- 0Slop's notes are in `.0slop/`. git doesn't see that folder, so never commit it.
- Start the app only with `python3 checks/go.py --start`. Another way can open the person's real data.
