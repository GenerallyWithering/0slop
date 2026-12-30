# Good code, and real mistakes

Claude wrote none of these examples. Each one is good at one thing only, so copy that and nothing else. Open the link that fits your job before you write that kind of code. Copy the idea, not the text: the licenses differ.

| When you write | Look at | Don't copy |
|---|---|---|
| Work that runs outside the window (Python) | [Vorta: one small file per job](https://github.com/borgbase/vorta/blob/f08f381bc4570cc94e8820ff327311e69a6c6e5f/src/vorta/borg/prune.py) | Most functions have no types |
| Something that can fail (Python) | [Vorta: errors get reported](https://github.com/borgbase/vorta/blob/f08f381bc4570cc94e8820ff327311e69a6c6e5f/src/vorta/borg/jobs_manager.py) | Most functions have no types |
| A test that has to wait (Python) | [Vorta: waits for the real event](https://github.com/borgbase/vorta/blob/f08f381bc4570cc94e8820ff327311e69a6c6e5f/tests/unit/test_jobs_manager.py) | Most functions have no types |
| Functions with types (Python) | [httpx: types on every function](https://github.com/encode/httpx/blob/ae1b9f66238f75ced3ced5e4485408435de10768/httpx/_auth.py) | Its giant files. One has 2,019 lines |
| A form that saves (web) | [Epic Stack: a settings screen, from form to database](https://github.com/epicweb-dev/epic-stack/blob/10e58d85d2e1d2dd89a9f68526854b906c0489b2/app/routes/settings/profile/password.tsx) | The rest of its tools. It is a starter, not a finished app |
| A test of a whole feature (web) | [Epic Stack: uses the app like a person](https://github.com/epicweb-dev/epic-stack/blob/dafaa9650bdcbfc9ad5487afe3e228bd751f594c/tests/e2e/onboarding.test.ts) | The rest of its tools |
| A new feature folder (web) | [Bulletproof React: one folder per feature](https://github.com/alan2207/bulletproof-react/tree/4da36db6a1e98bd09722fb473fc9cf84a2374549/apps/react-vite/src/features/discussions) | It is a demo, so its features are thin |
| Swift | [Maccy: small, clear functions](https://github.com/p0deje/Maccy/blob/25a24e25a93c67bece010d2f9ddd38cbe64aa0cf/Maccy/Search.swift) | Nothing to avoid here, but only for apps in Swift |

# Mistakes that really happened

They all come from a real app that was built with AI. The check in the last column catches each one now.

| Mistake | Do this instead | Check |
|---|---|---|
| A fixed wait, because something wasn't ready yet | Wait for the signal that says it is done | `no-timer-fix` |
| An error that is caught and thrown away | Handle it, show it, or let it go up | `no-ignored-errors` |
| One giant file that does everything | One file per job | `short-files` |
| Functions without types | A type on everything that goes in and comes out | `types-match` |
| Dates and names in comments | Leave that to git. Say why the code is like this now | `no-history-comments` |
| Logic that can only be tested with a window open | Keep it in `core/`, without window code | `core-without-windows` |
| Leftovers that nothing uses | Delete them | `no-dead-code` |
| The same rule in several files, until they disagree | One place for each rule | `one-page` keeps `CLAUDE.md` short |

`checks/answer-sheets/` has code for each check that it has to catch, and code that it has to leave alone.
