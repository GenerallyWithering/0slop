---
name: 0slop
description: Shows in five short steps how 0Slop works, from asking for something to undoing it. Use it when the person types /0slop, or asks how this works, what they can say, or how to start.
---

# How 0Slop works

Show the person these five steps, word for word:

<!-- steps -->
1. **Ask for something.** Type `/new-project` in an empty folder and tell Claude your idea, or `/existing-project` in the folder of something you already have.
2. **Talk about the plan.** Claude asks one question at a time, and you change what you don't like.
3. **Say "go".** Then Claude builds it and tests it.
4. **Look at what changed.** Claude tells you what is new, shows you pictures, and says how to try it.
5. **Say "undo that" if you don't like it.** Claude says what goes away, and what you saved in the app stays.
<!-- end -->

Did they ask something else? Look it up in `${CLAUDE_SKILL_DIR}/../GUIDE.md`, and answer only that, in short plain words. They don't write code, so never talk about code, files or a terminal. Then ask what they want to make, if they aren't making something already.
