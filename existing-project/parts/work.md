
# This project was here before you

These steps win over the ones above.

- **Plan:** read `docs/project.md` first. Say what is there already, and what the change touches. When the change can break something that people use now, that is a line of the plan too: "<it> still works like before".
- **Build:** the prompt of a `dev` also names the two or three files that are most like what it has to build. The first line of a job stays `Feature: `, `Bug: ` or `Small change: `. A small change by one agent is fine. The project's own notes about a change belong to that same builder, never to a job of their own.
- **Prove:** send `style` to the builder's branch at the same time as `qa`. It compares the new code with the code around it. Give it the branch and nothing else, on the cheapest model that is good enough. The merge needs its yes.
- **Merge** runs tests, and that can take long. Start it in the background, and tell the person how long the tests took last time. When all tests take over 10 minutes, it only runs the ones about the change, until a feature is finished. A failure that shows up then can come from an earlier job: fix it as a bug first.
- The merge can say that lines on `docs/project.md` are old. Correct them, then run `python3 checks/page.py --check`.
- **Tell the person** where the work is: on the working branch, only for them. If `.0slop/project.json` has a `release` branch, other people get it when the person says "release it" or "release 1.2.0". Never do that without those words.
- `verify-<app>`, `pictures.py` and `tests/screens/` don't exist here.
