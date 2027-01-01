"""The only way to merge. It needs proof: the tests pass, and QA said that this version is ready.

    python3 checks/merge.py BRANCH "What this job does"
    python3 checks/merge.py --try BRANCH...              tests them together, without merging
    python3 checks/merge.py --undo                       takes the last job out again, after the person said "undo that" and heard what goes
    python3 checks/merge.py --release                    gives it to everyone, after the person said "release it"
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import cards
import computer
import make_app
import notes
import page
import pictures
import plan
import qa
import releasing
import style
import theirs
import times
import yes
from found import ChecksBroken
from go import MERGING, WRITING, alone, judge, link_packages, unsaved
from landed import JOB, UNDOES, day_of, jobs_in, parts_of, what_goes, what_stays
from place import ADDED, BASE, RELEASE, SENDS, SETTINGS, git, main_copy

from trial import count_job

CHOICES = "docs/choices.md"
FEATURES = "docs/feature-map.md"
MOST_LINES = 100
GUARDED = tuple(SETTINGS.get("guarded", [])) if ADDED else ("checks/", ".claude/", ".github/", "conftest.py", plan.PLAN)
PACKAGES = ("requirements.txt", "requirements-dev.txt", "package.json", "package-lock.json")
WAITS = "Another merge, undo or release is busy in this project. This one waits, and goes on by itself."
MOST_TRIES = 5


class Refused(Exception):
    pass


class Moved(Exception):
    """Something else came in, so what was tested isn't what would land."""


def one_at_a_time(work: Callable[[Path], str]) -> str:
    """What lands is exactly what was tested. Did an idea or a commit come in meanwhile? Then it is built and tested again, on top of that."""
    main = main_copy(Path.cwd())
    with alone(main, MERGING, WAITS):
        for _ in range(MOST_TRIES):
            try:
                return work(main)
            except Moved:
                print(f"Something else came in on {BASE} meanwhile, so this builds and tests again with that in it.", flush=True)
    raise Refused(f"{BASE} changed {MOST_TRIES} times while this was tested. Nothing is lost, and nothing went in. Find out what keeps changing it, and try again.")


def state(main: Path) -> tuple[str, dict[Path, bytes]]:
    """The last commit, and the notes that git doesn't have."""
    notes = (main / ".0slop/docs").rglob("*") if ADDED else ()
    return git("rev-parse", BASE, where=main), {file: file.read_bytes() for file in notes if file.is_file()}


def try_git(*command: str, where: Path) -> subprocess.CompletedProcess:
    if command[:2] == ("worktree", "remove"):
        computer.drop_links(Path(command[-1]))
    return try_run(["git", *command], where)


def try_run(command: list[str], where: Path) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=where, capture_output=True, text=True)


def guarded_changes(copy: Path) -> list[str]:
    """Existing rules that this branch changed or removed, and the plan. New rules are fine."""
    names = git("diff", "--no-renames", "--diff-filter=a", "--name-only", f"{BASE}...HEAD", where=copy).splitlines()
    return [name for name in names if name.startswith(GUARDED) and not name.startswith(".claude/skills/verify-")]


def test_the_checks(main: Path, copy: Path) -> None:
    """When a branch adds or changes a check, that check has to match its answer sheet."""
    if ADDED or not git("diff", "--name-only", BASE, "HEAD", "--", "checks", where=copy):
        return
    link_packages(main, copy)
    ran = try_run([str(computer.python(main)), "checks/check_the_checks.py"], copy)
    if ran.returncode:
        raise Refused(ran.stdout + ran.stderr)


def file_features(copy: Path, lines: list[str]) -> None:
    """Puts each feature in the feature map. The lines about a feature replace the old ones about it."""
    page = copy / FEATURES
    names = tuple(line.partition(":")[0] + ":" for line in lines)
    known = [old for old in page.read_text().splitlines() if not (names and old.startswith(names))]
    page.write_text("\n".join([*known, *lines]) + "\n")


def list_bugs(copy: Path, bugs: list[str]) -> None:
    page = copy / FEATURES
    known = page.read_text().splitlines() if page.exists() else []
    if bugs:
        page.write_text("\n".join([*known, *(line for line in dict.fromkeys(bugs) if line not in known)]) + "\n")


def small_bugs(copy: Path) -> list[str]:
    """The small bugs that wait in the feature map."""
    page = copy / FEATURES
    return [line for line in page.read_text().splitlines() if qa.SMALL in line] if page.exists() else []


def bug_changes(before: list[str], after: list[str]) -> str:
    """A bug that isn't fixed may not disappear without anyone seeing it."""
    gone = [line for line in before if line not in after]
    if not gone:
        return ""
    left = "\n".join(after) or "None."
    leaving = "These lines leave the list after this merge. Check that every one is really fixed:"
    return "\n".join([leaving, *gone]) + f"\n\nStill on the list:\n{left}"


def file_cards(copy: Path) -> None:
    """Moves the features and the decisions from the job cards into docs/, and deletes the cards."""
    decided = []
    for card in sorted((copy / "jobs").glob("*.md")):
        decided += cards.decisions(card)
        file_features(copy, cards.features(card))
        card.unlink()
    choices = copy / CHOICES
    known = choices.read_text()
    fresh = [line for line in decided if line not in known]
    choices.write_text(known.rstrip("\n") + "\n" + "".join(f"{line}\n" for line in fresh))
    if len(choices.read_text().splitlines()) > MOST_LINES:
        raise Refused(f"{CHOICES} may have {MOST_LINES} lines. Combine or remove some.")


def build(main: Path, copy: Path, branches: list[str]) -> tuple[str, str, str]:
    """Makes the merged result in a throwaway copy and judges it there.

    Returns the changed rules, what the person should hear, and what the checks said.
    """
    with alone(main, WRITING):
        git("worktree", "add", "--quiet", "--detach", str(copy), BASE, where=main)
        theirs.bring_notes(main, copy)
    both: list[str] = []
    for branch in branches:
        if try_git("merge", "--no-edit", branch, where=copy).returncode:
            clash = git("diff", "--name-only", "--diff-filter=U", where=copy)
            if notes.keep_both(copy, clash.splitlines()):
                both += clash.splitlines()
                continue
            other = BASE if len(branches) == 1 else f"{BASE} or another of these branches"
            raise Refused(f"{branch} clashes with {other} in:\n{clash}\nTake that in on the branch and fix it there.")
    guarded = guarded_changes(copy)
    changed = qa.changed_tests(copy)
    left = [f"Left from {card.stem}: {cards.next_step(card)}" for card in (copy / "jobs").glob("*.md") if cards.next_step(card)]
    problem = cards.problems(copy)
    if problem:
        raise Refused(problem)
    file_cards(copy)
    list_bugs(copy, [line for branch in branches for line in qa.last_said(main, branch, qa.CAN_WAIT)])
    plan.add_next(copy, left)
    feature = plan.current(copy)
    proven = plan.tick(copy, [line for branch in branches for line in qa.last_said(main, branch, qa.PROVEN)])
    finishes = bool(feature and proven) and set(proven) == set(feature.left)
    good, report = judge(copy, [], every=not ADDED or theirs.all_now(copy, finishes))
    if not good:
        raise Refused(report)
    test_the_checks(main, copy)
    told = {
        "Proven lines of the plan:": [f"- {line}" for line in proven],
        "These tests were there before and changed:": changed,
        "Not finished, so it goes on the Next list:": left,
        "Two jobs added lines to these notes, and both stay. Is a number in them used twice now? Then correct it:": [f"- {name}" for name in both],
    }
    return "\n".join(guarded), "\n\n".join("\n".join([title, *lines]) for title, lines in told.items() if lines), report


@contextmanager
def throwaway(main: Path) -> Iterator[Path]:
    folder = Path(tempfile.mkdtemp())
    try:
        yield folder / "merged"
    finally:
        try_git("worktree", "remove", "--force", str(folder / "merged"), where=main)
        shutil.rmtree(folder, ignore_errors=True)


def is_merged_piece(main: Path, commit: str, version: str, before: str) -> bool:
    """An earlier piece of this job: it has commits of its own, and all of them are in the merged version."""
    has_work = try_git("merge-base", "--is-ancestor", commit, before, where=main).returncode
    return bool(has_work) and not try_git("merge-base", "--is-ancestor", commit, version, where=main).returncode


def clear_away(main: Path, branch: str, version: str, before: str) -> list[str]:
    """Removes the merged branch and its copies. A copy with unsaved work stays. Returns the branches that are gone."""
    gone = {branch}
    for text in git("worktree", "list", "--porcelain", where=main).split("\n\n"):
        block = text.splitlines()
        folder = block[0].partition(" ")[2]
        if f"branch refs/heads/{branch}" in block:
            try_git("worktree", "unlock", folder, where=main)
            try_git("worktree", "remove", folder, where=main)
        elif is_merged_piece(main, block[1].partition(" ")[2], version, before):
            removed = try_git("worktree", "remove", folder, where=main).returncode == 0
            if removed and block[2].startswith("branch "):
                gone.add(block[2].removeprefix("branch refs/heads/"))
    # Claude Code makes a branch for every agent. Without work of its own it can go. Git keeps the ones that are in use.
    for name in git("branch", "--list", "worktree-agent-*", "--merged", before, "--format=%(refname:short)", where=main).splitlines():
        try_git("branch", "-D", name, where=main)
    # A plan or an earlier piece can also be a branch without a copy.
    for name in git("for-each-ref", "--format=%(refname:short)", "refs/heads", where=main).splitlines():
        if is_merged_piece(main, name, version, before):
            gone.add(name)
    return [name for name in gone if try_git("branch", "-D", name, where=main).returncode == 0]


def newest(main: Path, branch: str) -> str:
    """The branch's last commit."""
    if try_git("rev-parse", "--verify", f"refs/heads/{branch}", where=main).returncode:
        raise Refused(f"There is no branch called {branch}.")
    if not git("log", f"{BASE}..{branch}", "--oneline", where=main):
        raise Refused(f"{branch} has no commits that {BASE} doesn't have. Commit the work first.")
    return git("rev-parse", f"refs/heads/{branch}", where=main)


def new_looks(main: Path, before: Path, after: Path) -> str:
    """The screens that look different after the merge."""
    if ADDED or not git("diff", "--name-only", BASE, "HEAD", "--", "src", "tests/screens", where=after):
        return ""
    git("worktree", "add", "--quiet", "--detach", str(before), BASE, where=main)
    try:
        different = pictures.changed(main, before, after)
    except ChecksBroken:
        return "The pictures of before and after couldn't be made, so nothing shows if a screen changed. Tell the person."
    if not different:
        return "No screen looks different."
    return "These screens look different. Show the person, and name the ones this job wasn't about:\n" + "\n".join(different)


def try_out(branches: list[str]) -> str:
    """Judges the branches together. Main stays as it is."""
    main = main_copy(Path.cwd())
    for branch in branches:
        newest(main, branch)
    with throwaway(main) as copy, throwaway(main) as before:
        rules, told, report = build(main, copy, branches)
        planned = bug_changes(small_bugs(main), small_bugs(copy))
        looks = new_looks(main, before, copy)
    seen = "\n".join(qa.verdict(main, branch, newest(main, branch)) for branch in branches)
    result = f"Everything passes with {' and '.join(branches)} on {BASE}. Nothing is merged."
    warned = f"This changes the rules:\n{rules}" if rules else ""
    return "\n\n".join(filter(None, [result, theirs.not_tested(report), seen, planned, looks, told, warned]))


def ready_main(main: Path) -> tuple[str, dict[Path, bytes]]:
    """Returns what is there now. The result has to land on exactly that."""
    with alone(main, WRITING):
        if git("branch", "--show-current", where=main) != BASE or unsaved(main):
            raise Refused(f"{main} has to be on {BASE}, with nothing unsaved in it.")
        return state(main)


def allowed(main: Path, copy: Path, branch: str, version: str, rules: str) -> None:
    """Proof is enough. Without it, or when the rules themselves change, the person decides."""
    said = yes.read(main)
    kind = said.get("kind") if said.get("branches", {}).get(branch) == version else None
    if said.get("kind") == "wait":
        raise Refused("The person said to wait with merging.")
    if rules and kind != "anyway":
        raise Refused(f'This changes the rules or the plan, and only the person decides about those:\n{rules}\n\nTell them why. They can say "merge it anyway".')
    missing = qa.why_not_ready(main, copy, branch, version) or style.why_not_ready(main, branch)
    if missing and kind not in ("one", "many", "anyway"):
        raise Refused(missing)


def put_on_main(main: Path, copy: Path, message: str, before: tuple[str, dict[Path, bytes]]) -> str:
    """Returns the new commit."""
    git("add", "--all", where=copy)
    message = "\n\n".join(filter(None, [message, SETTINGS.get("message_end", "")]))
    commit = git("commit-tree", git("write-tree", where=copy), "-p", before[0], "-m", message, where=copy)
    with alone(main, WRITING):
        if state(main) != before:
            raise Moved
        if git("branch", "--show-current", where=main) != BASE:
            raise Refused(f"{main} isn't on {BASE} anymore. Go back to {BASE} there, and try again.")
        landed = try_git("merge", "--quiet", "--ff-only", commit, where=main)
        if landed.returncode and state(main) != before:
            raise Moved
        if landed.returncode:
            raise Refused(f"Nothing went in. git said this about {main}:\n{landed.stderr}")
        theirs.remember_notes(main, commit)
        theirs.keep_notes(main, copy)
    return commit


def install(main: Path, before: str) -> str:
    """Gets new packages. A Mac app in Python becomes a real app in Applications. A site runs from this folder, so it is new right away."""
    if ADDED:
        return theirs.install(main, before)
    if git("diff", "--name-only", before, BASE, "--", *PACKAGES, where=main):
        ran = try_run([sys.executable, "checks/install.py"], main)
        if ran.returncode:
            return f"NOT INSTALLED. The app may not start. This failed:\n{ran.stdout}{ran.stderr}"
    try:
        made = make_app.make(main)
    except make_app.NotMade as reason:
        return f"NOT INSTALLED. The person still has the app from before. Get this fixed now, as a bug:\n{reason}"
    return made or "It is installed. If the app is open, quit it and open it again."


def names_of(main: Path, branch: str, version: str) -> list[str]:
    """This branch, and the ones of the builders that are in it. slop.py sees from them which problems are fixed."""
    built = git("for-each-ref", f"--merged={version}", f"--no-merged={BASE}", "--format=%(refname:short)", "refs/heads", where=main).splitlines()
    return [branch, *(name for name in built if name != branch)]


def merge(branch: str, title: str) -> str:
    return one_at_a_time(lambda main: merge_now(main, branch, title))


def merge_now(main: Path, branch: str, title: str) -> str:
    start = ready_main(main)
    version, before, feature = newest(main, branch), start[0], plan.current(main)
    verdict, planned = qa.verdict(main, branch, version), small_bugs(main)
    with throwaway(main) as work, throwaway(main) as copy, throwaway(main) as old:
        git("worktree", "add", "--quiet", "--detach", str(work), version, where=main)
        allowed(main, work, branch, version, "\n".join(guarded_changes(work)))
        _, told, report = build(main, copy, [version])
        looks, gone_plans = new_looks(main, old, copy), bug_changes(planned, small_bugs(copy))
        commit = put_on_main(main, copy, f"{title}\n\n{JOB}{' '.join(names_of(main, branch, version))}", start)
        theirs.note_all_ran(main, report)
        qa.remember_part(main, work, version, commit)
    gone = clear_away(main, branch, version, before)
    if yes.read(main).get("kind") == "one":
        yes.use_up(main)
    said = [f"Merged {branch} into {BASE} as one commit.", install(main, before), verdict, told, gone_plans, looks]
    if feature and plan.current(main) != feature:
        said.append(progress(main, feature.name))
    said.append(theirs.not_tested(report))
    return "\n\n".join(filter(None, [*said, count_job(main, report), send(main, gone), page.stale(main) if ADDED else ""]))


def progress(main: Path, name: str) -> str:
    now = plan.current(main)
    if now and now.name == name:
        return plan.standing(main)
    used = f"{plan.measured(main, name)} {times.finished(main, name)}".strip()
    plan.start_measuring(main)
    parts = parts_of(main, name)
    many = f'{name} came in {len(parts)} parts, and "undo that" only takes out the last one: "{parts[0]}". Say it like that to the person.' if len(parts) > 1 else ""
    return "\n".join(filter(None, [f"{name} is finished. {used}", many, plan.standing(main)]))


def last_job(main: Path) -> tuple[str, str]:
    found = next(jobs_in(main), None)
    if not found:
        raise Refused("There is no job left to undo.")
    return found


def start_undo(main: Path, asked: str) -> tuple[dict, str]:
    """What on_prompt.py notes when the person says undo, and what Claude hears.

    "Undo that" is a yes for something from today. An older job may not be the one they mean, so then it asks once. `asked` is
    the job it asked about.
    """
    try:
        commit, title = last_job(main)
    except Refused as reason:
        return {"kind": "undo"}, f"They said undo. {reason} Tell them."
    told = what_goes(main, commit, title)
    if commit != asked and day_of(main, commit) != date.today():
        return {"kind": "asked", "undo": commit}, f"They said undo, but the last job isn't from today. Don't undo yet. Tell them this, and ask if that is what they mean: {told}"
    return {"kind": "undo", "undo": commit}, f"They said undo, so don't ask again. First tell them this, in the same message: {told} Then run: python3 checks/merge.py --undo"


def was_there_before(main: Path, copy: Path) -> bool:
    """Is this, file for file, what the person had before? Then there is nothing to test, and an undo takes seconds instead of an hour."""
    git("add", "--all", where=copy)
    return git("write-tree", where=copy) in git("log", "--format=%T", BASE, where=main).split()


def undo(main: Path) -> str:
    """Takes the last job out with a new commit, so even this can be undone. Data that the app saved stays."""
    said = yes.read(main)
    if said.get("kind") == "asked":
        raise Refused("The last job isn't from today, so the person has to say first that they mean that one.")
    if said.get("kind") != "undo":
        raise Refused('Only when the person says "undo that".')
    start = ready_main(main)
    commit, title = last_job(main)
    if commit != said.get("undo"):
        raise Refused(f"Another job came in after they said it. Tell them this, and ask if that is what they mean: {what_goes(main, commit, title)}")
    stays = what_stays(main, commit)
    with throwaway(main) as copy:
        git("worktree", "add", "--quiet", "--detach", str(copy), start[0], where=main)
        if try_git("revert", "--no-commit", commit, where=copy).returncode:
            clash = git("diff", "--name-only", "--diff-filter=U", where=copy).splitlines()
            code = [name for name in clash if name not in (plan.PLAN, plan.NEXT, CHOICES, FEATURES)]
            if code:
                raise Refused(f'Later work builds on "{title}", in: {", ".join(code)}. Give a dev the job to take it out.')
            git("checkout", "--ours", "--", *clash, where=copy)
            if plan.PLAN in clash:
                plan.open_again(copy, git("show", f"{commit}^:{plan.PLAN}", where=main))
        good, report = (True, "") if was_there_before(main, copy) else judge(copy, [], every=not ADDED or theirs.all_now(copy, finishes=False))
        if not good:
            raise Refused(f'Without "{title}" this fails:\n{report}')
        put_on_main(main, copy, f"Undo: {title}\n\n{UNDOES}{commit}", start)
        with alone(main, WRITING):
            plan.open_again(main, theirs.notes_from_before(main, commit))
    yes.use_up(main)
    said = f'"{title}" is out again.{stays} What they saved in the app stays.'
    return "\n\n".join(filter(None, [said, theirs.not_tested(report) if report else "", install(main, start[0]), send(main, [])]))


def send(main: Path, gone: list[str]) -> str:
    """Puts main on GitHub, if the project is there, and removes the merged branches."""
    if not SENDS or try_git("remote", "get-url", "origin", where=main).returncode:
        return ""
    pushed = try_git("push", "--quiet", "origin", BASE, where=main)
    if pushed.returncode:
        return f"It is not on GitHub yet, because the push failed:\n{pushed.stderr}"
    for branch in gone:
        try_git("push", "--quiet", "origin", "--delete", branch, where=main)
    return "It is on GitHub too."


def release(main: Path) -> str:
    """Gives everyone what is finished. Only a branch that people download needs this."""
    if not RELEASE:
        raise Refused("This project has no other branch that people download, so there is nothing to release.")
    if yes.read(main).get("kind") != "release":
        raise Refused('Only when the person says "release it".')
    tested, own = ready_main(main)[0], SETTINGS.get("release_with", "")
    there = releasing.on_github(main) or RELEASE
    if not own and any(try_git("merge-base", "--is-ancestor", one, tested, where=main).returncode for one in {there, RELEASE}):
        raise Refused(f"{there} has work that {BASE} doesn't have. Take that in first, as a normal job. Does this project release with commits of its own? Then project.json needs its own way, under release_with.")
    news = git("log", "--format=- %s", f"{there}..{tested}", where=main)
    if not news or not try_git("diff", "--quiet", there, tested, where=main).returncode:
        raise Refused("Everything is released already.")
    if not theirs.all_ran(main):
        with throwaway(main) as copy:
            git("worktree", "add", "--quiet", "--detach", str(copy), tested, where=main)
            good, report = judge(copy, [], every=True)
        if not good:
            raise Refused(f"{RELEASE} stays as it is, because this fails:\n{report}")
    if own:
        moved, said = releasing.their_way(main, own, tested, there)
        if not moved:
            raise Refused(f"{there} is still what it was, or the release stopped halfway. Look before you try again. The project's own release said:\n{said}")
        yes.use_up(main)
        return f"Released to {RELEASE}, the project's own way:\n{said}"
    if not try_git("remote", "get-url", "origin", where=main).returncode:
        pushed = try_git("push", "--quiet", "origin", f"{tested}:refs/heads/{RELEASE}", where=main)
        if pushed.returncode:
            raise Refused(f"GitHub or this project's own rules said no:\n{pushed.stderr}")
    git("branch", "--force", RELEASE, tested, where=main)
    yes.use_up(main)
    return f"Released to {RELEASE}:\n{news}"


def main() -> str:
    words = sys.argv[1:]
    if words == ["--release"]:
        return one_at_a_time(release)
    if words == ["--undo"]:
        return one_at_a_time(undo)
    if words[:1] == ["--try"] and len(words) > 1:
        return try_out(words[1:])
    if len(words) != 2 or words[0].startswith("-"):
        sys.exit(__doc__)
    return merge(*words)


if __name__ == "__main__":
    try:
        print(main())
    except Refused as reason:
        print(f"NOT DONE. {reason}")
        sys.exit(1)
