"""Finds the open jobs and lists them in NOW.md."""

from pathlib import Path

import kit

import cards
import computer
import plan
import qa
import yes
from place import BASE


def open_jobs() -> dict[str, str]:
    """Every open job card, by branch. The copy on disk wins, since it can be newer than the last commit."""
    found = {}
    for branch in kit.git("for-each-ref", "--format=%(refname:short)", "refs/heads", where=kit.MAIN).splitlines():
        for name in kit.git("ls-tree", "--name-only", branch, "jobs/", where=kit.MAIN).splitlines():
            if name.endswith(".md"):
                found[f"{branch}: {name}"] = kit.git("show", f"{branch}:{name}", where=kit.MAIN)
    for block in kit.git("worktree", "list", "--porcelain", where=kit.MAIN).split("\n\n"):
        fields = dict(line.partition(" ")[::2] for line in block.splitlines())
        branch = fields.get("branch", "").removeprefix("refs/heads/") if "branch" in fields else "no branch"
        for card in sorted(Path(fields["worktree"], "jobs").glob("*.md")):
            found[f"{branch}: jobs/{card.name}"] = f"Its files are in {fields['worktree']}\n\n{card.read_text()}"
    return found


def write_now(jobs: dict[str, str]) -> None:
    listed = "\n".join(f"- {name}" for name in jobs) or "None."
    (kit.HOME / "NOW.md").write_text(f"# Open jobs\n\nMade by a script from the job cards. Don't edit it.\n\n{listed}\n")


def agents_at_work() -> bool:
    return computer.agents_at_work(kit.git("worktree", "list", "--porcelain", where=kit.MAIN))


def building(chat: str) -> Path:
    """This note is there while a chat builds the plan: from its first agent until the person's next message."""
    return kit.NOTES / f"building-{chat}"


def waits_for_qa(name: str) -> list[str]:
    """The parts of this feature that a builder finished, and that no tester has yet."""
    seen = {**qa.read(kit.MAIN), **qa.read(kit.MAIN, qa.WANDERED)}
    found = []
    for block in kit.git("worktree", "list", "--porcelain", where=kit.MAIN).split("\n\n"):
        fields = dict(line.partition(" ")[::2] for line in block.splitlines())
        branch, version = fields.get("branch", "").removeprefix("refs/heads/"), fields["HEAD"]
        if branch in ("", BASE) or "locked" in fields or version in seen or ("Feature", name) not in cards.jobs(Path(fields["worktree"])):
            continue
        # A tester starts its own branch from the part, so then the last commit is on two branches.
        if len(kit.git("for-each-ref", "--contains", version, "--format=x", "refs/heads", where=kit.MAIN).split()) == 1:
            found.append(branch)
    return found


def why_go_on(chat: str) -> str:
    """The person said go to the whole plan, so a chat that builds it doesn't stop halfway to ask if it may go on."""
    feature = plan.current(kit.MAIN)
    if not feature or not building(chat).exists() or yes.read(kit.MAIN).get("kind") == "wait":
        return ""
    if agents_at_work():
        parts, told = waits_for_qa(feature.name), kit.NOTES / f"waits-{chat}"
        if not parts or (told.exists() and told.read_text() == str(parts)):
            return ""
        told.write_text(str(parts))
        return f"Finished, and no tester has it yet: {', '.join(parts)}. Send qa to each one now. Don't wait for the builders that still work."
    return (
        f"{feature.name} isn't finished, and no agent is working on it. The person already said go, and that covers fixing, testing again, "
        "merging and installing. Don't ask them about those. Go on now.\n\n"
        "Only stop when the next step deletes their data, sends something to other people or costs money, when they have to answer how "
        "something should work, or when the same bug is still there after three different fixes. Then just end your turn again."
    )
