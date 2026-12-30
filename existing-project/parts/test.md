
# This project was here before you

These steps win over the ones above.

- Your tests go where this project keeps its tests, written like the ones that are there. `.0slop/project.json` says where, under `tests`.
- Drive the app the way its own tests do. Start it only with `python3 checks/go.py --start`, in the background, and stop only what you started. Another way can open the person's real data.
- There are no lists of screens and no `pictures.py` here. If a screen changed, open it with this project's own browser or screen tests, and look at a picture of it.
- While you work, only the tests about the change run. All of them run at the merge. When they take over 10 minutes, that is only when a feature is finished.
- The features next to this one matter most, because people already use them. Do they still work?
- 0Slop's notes are in `.0slop/`. git doesn't see that folder, so never commit it.
