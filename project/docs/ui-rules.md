# UI rules

The same for every project. If two disagree, Apple wins on Mac and the accessibility standard wins on the web. What this app looks like is in `docs/design.md`.

"Code" rules are checked by a script. "QA" rules are looked at by an agent, one at a time, with a picture.

| Part | The rule | Checked by | From |
|---|---|---|---|
| Focus | Each screen has one main job. The most important thing is at the top or top left, and one button stands out. That button never deletes anything | Code counts the main buttons, QA the rest | [Apple: Buttons](https://developer.apple.com/design/human-interface-guidelines/buttons) |
| Looks finished | One thing is clearly the largest: the number or name you open the screen for, at least twice as large as the words. What belongs together has a surface of its own. No large part stays empty: a chart only shows the days that have something in them. Next to `example` in `pictures/`, or the approved picture in `docs/looks/`, it looks like the same app | QA says it for each screen, and "no" stops the merge | What went wrong in the first real app |
| Less on screen | Everything has a reason to be there. Things you rarely need sit one click away | QA | [NN/g: Ten heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/) |
| Grouping | Related things sit close together, with more space between groups than inside them. A label sits right next to what it names | QA | [NN/g: Visual design](https://www.nngroup.com/articles/principles-visual-design/) |
| Spacing | Only 4, 8, 12, 16, 24, 32 and 48 | Code | A common design convention, not research |
| Alignment | Things line up on shared edges. Indenting means "this belongs to the thing above" | QA | [Apple: Layout](https://developer.apple.com/design/human-interface-guidelines/layout) |
| Text size | Up to three sizes per screen. Mac: 13 pt normally, never under 10. Windows: 9.75 pt normally, never under 7.5, because a point is larger there. Web: 16 px or more for reading text, never under 12. No thin fonts | Code | [Apple: Typography](https://developer.apple.com/design/human-interface-guidelines/typography) |
| Long text | 45 to 90 characters per line, with line spacing of 120 to 145% | Code checks the length | [Practical Typography](https://practicaltypography.com/line-length.html) |
| Color | A neutral background, plus one accent color that is really a color and not gray, for what matters most. What went wrong is red and what needs attention is orange, from the style file. A color always means the same thing. Color is never the only sign of something | Code checks where colors come from, QA the rest | [NN/g: Color](https://www.nngroup.com/articles/color-enhance-design/) |
| Contrast | At least 4.5 to 1 for text, and 3 to 1 for large text and icons, in light and dark mode | Code | [WCAG 2.2](https://www.w3.org/TR/WCAG22/#contrast-minimum) |
| Familiar parts | Standard buttons, menus and shortcuts, where people expect them. On Mac, ⌘, opens settings (Ctrl+, on Windows) and every command is in the menu bar | QA | [Apple: Designing for macOS](https://developer.apple.com/design/human-interface-guidelines/designing-for-macos) |
| Finding your way | You can always tell where you are. Settings are split into pages, with the current one marked. Page names are one or two words | QA | [Apple: Settings](https://developer.apple.com/design/human-interface-guidelines/settings) |
| Click size | Mac: 28 pt normally, never under 20. Web: never under 24 px | Code | [WCAG 2.2](https://www.w3.org/TR/WCAG22/#target-size-minimum) |
| Feedback | Every click shows a reaction within 0.1 seconds. After 1 second there is a busy sign. After 10 seconds there is progress and a Cancel button | QA | [NN/g: Response times](https://www.nngroup.com/articles/response-times-3-important-limits/) |
| All states | Loading, empty, error, very short text and very long text all have a proper look. An empty screen says what to do next | Code opens the listed ones, QA looks at them | [NN/g: Ten heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/) |
| Mistakes | Anything that destroys data can be undone, or asks first. An error says what went wrong and how to fix it, next to the problem. What was typed is never lost | QA | [NN/g: Ten heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/) |
| Words | Buttons say what they do, like "Delete backup" instead of "OK". Plain words, and the same word for the same thing everywhere | QA | [Vercel: Web interface guidelines](https://github.com/vercel-labs/web-interface-guidelines) |
| Keyboard and names | Everything works with the keyboard, and you can see what is selected. Buttons with only an icon still have a name | Code checks the names, QA the rest | [WCAG 2.2](https://www.w3.org/TR/WCAG22/#name-role-value) |
| Window size | Nothing is cut off or overlapping in the smallest and largest window | Code | [WCAG 2.2](https://www.w3.org/TR/WCAG22/#reflow) |
| On the couch | With the largest text, on a TV, everything can be read, nothing is squished, and the space grows with the words | Code, and QA looks at the pictures with `-tv` in the name | [Apple: Typography](https://developer.apple.com/design/human-interface-guidelines/typography) |
| Movement | Animation only shows what changed. It stops when Reduce Motion is on | QA | [Apple: Accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility) |
