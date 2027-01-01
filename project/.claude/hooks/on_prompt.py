"""Notes what the person's last message said: go to a plan, merge, undo or allow. The scripts look at it."""

import json
import re
from pathlib import Path

import kit
import yes
from jobs import building

import plan
from place import BASE
from place import RELEASE as RELEASE_BRANCH

# Claude Code starts some turns itself: with a tag, or with what an agent reported.
NOT_FROM_THEM = ("<", "[Subagent hand-back]", "Another Claude session sent a message", "A peer session sent a message")
SAYS_MERGE = re.compile(r"\bmerge (it|this|that|them|both|all)( both| all)?( anyway)?\b", re.IGNORECASE)
SAYS_ALLOW = re.compile(r"\ballow (it|this|that)\b", re.IGNORECASE)
# Also relese and realease: somebody in a hurry typed that, and nothing happened.
RELEASE = r"re?a?l+e?a?s+a?e+"
SAYS_RELEASE = re.compile(rf"\b{RELEASE} (it|this|that)\b", re.IGNORECASE)
ABOUT_RELEASE = re.compile(rf"\b{RELEASE}\b", re.IGNORECASE)
NO_RELEASE = re.compile(r"\b(don'?t|do not|not yet|cancel|undo|wait|hold (on|up|off)|stop|never ?mind|nvm|take (it|that) back)\b|^\W*no\W*$", re.IGNORECASE)
SAYS_UNDO = re.compile(r"\bundo (it|this|that)\b", re.IGNORECASE)
# "Can you undo that?" asks for it. "Can I undo that later?" only wants to know.
ASKS_ABOUT_UNDO = re.compile(
    r"\W*((so|ok|okay|and|but|hey|hi|claude|thanks|cool|nice|great)\W+)*(how|what|why|where|who|which|is|are|does)\b"
    r"|\b(can|could|may|might|shall|will|would|do|did) (i|it|this|that|they|undo|an undo|the undo)\b"
    r"|\b(can|could|will|would)( \w+)? still\b"
    r"|\bundo (it|this|that) (later|tomorrow|afterwards?|another time|some ?day|any ?time|at any time|whenever|next)\b",
    re.IGNORECASE,
)
GO = r"go|go[ -]?ahead|go for it|build it|do it|make it so|start (it|building|the build)"
AROUND_IT = (
    r"ok|okay|agreed|yes|yea|yeah|yep|sure|cool|nice|good|great|perfect|alright|now|and|then|so|just|pls|please|lets|let's"
    r"|bro|dude|(it )?looks good|i like it|love it|thats it|that's it"
)
# "Release 0.7.4" is clear when that's the whole sentence. "Release 0.7.4 is broken" only talks about it.
RELEASES_A_VERSION = re.compile(rf"\W*(({AROUND_IT})\W+)*{RELEASE} (version |v)?\d+(\.\d+)+(\W+({AROUND_IT}))*[\s.!]*", re.IGNORECASE)
ONLY_YES = re.compile(rf"(({GO}|{AROUND_IT}|undo|it|that|that one|take (it|that) out|correct|right)( |$))+", re.IGNORECASE)
ONLY_GO = re.compile(rf"(({GO}|{AROUND_IT})( |$))+", re.IGNORECASE)
HAS_GO = re.compile(rf"\b({GO})\b", re.IGNORECASE)
MY_GO = re.compile(r"\bmy go[ -]?ahead\b", re.IGNORECASE)
ASKS = re.compile(r"\W*(so |ok |and |but )?((how|who|what|when|where|why)('?s)?|which|can|could|should|would|will|is|are|does|did|do (i|you|we))\b", re.IGNORECASE)
GO_WITH_CHANGE = re.compile(
    rf"\W*(({AROUND_IT})\W+)*(go|go[ -]?ahead|build it|start it)"
    r"(\s*[,:;(\u2013\u2014-]\s*\w|\s+(but|only|just)\b|\s+(with|for|on|to) (only |just )?(the )?(part|feature|first|whole|plan)\b)",
    re.IGNORECASE,
)
# "Go, then stop after part 1" is a go. "Go, actually stop" isn't.
STOPS_LATER = re.compile(r"\b(then stop|stop (after|when|there))\b", re.IGNORECASE)
CHANGES_THEIR_MIND = re.compile(r"\W*((ok|oh|no|actually|sorry|but)\W+)*(wait|hold|stop|no|not yet|never ?mind|nvm|don'?t)\b", re.IGNORECASE)
ADDS_A_CHANGE = re.compile(r"\W*(but|only|just|except|without)\b", re.IGNORECASE)
TAKES_BACK = re.compile(r"\b(wait|hold (on|up|off)|stop|never ?mind|nvm)\b", re.IGNORECASE)
SMALL = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
NUMBERS = [*SMALL, "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]
# Not the parts of twenty-five or two hundred. "One" is a number in "one at a time", and not in "that one".
SAYS_NUMBER = re.compile(
    rf"(?<!ty[ -])\b({'|'.join(NUMBERS[1:])})\b(?![ -](?:{'|'.join(SMALL)}|hundred|thousand|million)\b)"
    r"|(?:^\W*|\b(?:just|only|use|most) )(one)(?=\W*$)|(?<!ty[ -])\b(one)(?= (?:agent|builder|dollar|at a time|at once)\b)",
    re.IGNORECASE,
)
SAYS_WAIT = re.compile(r"\b(don'?t|not|never|before|until|unless|if|when|should|did)\b", re.IGNORECASE)


def written_by_claude(transcript: str) -> str:
    if not transcript or not Path(transcript).is_file():
        return ""
    entries = map(json.loads, filter(None, Path(transcript).read_text().splitlines()))
    return "\n".join(json.dumps(entry, ensure_ascii=False) for entry in entries if entry.get("type") == "assistant")


def their_words(prompt: str, transcript: str) -> str:
    """Tapping a button sends its name, and under it Claude's own explanation. Only the name counts."""
    name, _, below = prompt.strip().partition("\n")
    explanation = json.dumps(below.strip(), ensure_ascii=False)[1:-1]
    return name if explanation and explanation in written_by_claude(transcript) else prompt


def says_go(words: str) -> bool:
    """One sentence that says go and nothing else, or "you have my go ahead". A question is not a yes, and "wait" takes it back."""
    if TAKES_BACK.search(words):
        return False
    for sentence in re.findall(r"[^.?!\n]+[.?!]*", words):
        plain = " ".join(re.sub(r"[^\w' -]", " ", sentence).split())
        given = MY_GO.search(plain)
        if given and not ASKS.match(plain) and not SAYS_WAIT.search(plain[: given.start()]) and "?" not in sentence:
            return True
        if "?" not in sentence and ONLY_GO.fullmatch(plain) and HAS_GO.search(plain):
            return True
    return False


def says_go_with_a_change(words: str) -> bool:
    """Like "Go, only part 1". The draft has to match that first, so it can't start by itself."""
    return bool(GO_WITH_CHANGE.match(words)) and "?" not in words and not TAKES_BACK.search(STOPS_LATER.sub("", words))


def go(words: str) -> str:
    """"as it is", "with a change", or nothing. Below the first line is often Claude's explanation of a button, and that can say wait."""
    first, _, below = words.strip().partition("\n")
    if not CHANGES_THEIR_MIND.match(below):
        if says_go(first):
            return "with a change" if ADDS_A_CHANGE.match(below) else "as it is"
        if says_go_with_a_change(first):
            return "with a change"
    return "as it is" if says_go(words) else ""


def says_undo(words: str) -> bool:
    sentences = re.findall(r"[^.?!\n]+", words)
    return any(SAYS_UNDO.search(one) and not ASKS_ABOUT_UNDO.search(one) for one in sentences)


def says_release(words: str) -> bool:
    if "?" in words or TAKES_BACK.search(words):
        return False
    sentences = re.split(r"[!\n]+|\.(?!\d)", words)
    return bool(SAYS_RELEASE.search(words)) or any(RELEASES_A_VERSION.fullmatch(one) for one in sentences)


def numbers_in(words: str) -> list[float]:
    """Also eight, not only 8."""
    written = [NUMBERS.index(next(filter(None, found.groups())).lower()) + 1 for found in SAYS_NUMBER.finditer(words)]
    return [float(one) for one in [*re.findall(r"\d+(?:\.\d+)?", words), *written]]


def meaning(words: str) -> dict:
    merge = SAYS_MERGE.search(words)
    if SAYS_WAIT.search(words):
        return {"kind": "wait"} if merge else {}
    if says_undo(words):
        return {"kind": "undo"}
    if says_release(words):
        return {"kind": "release"}
    if merge:
        many = merge[1].lower() in ("them", "both", "all")
        tips = kit.git("for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads", where=kit.MAIN)
        kind = "anyway" if merge[3] else "many" if many else "one"
        return {"kind": kind, "branches": dict(line.split() for line in tips.splitlines())}
    asked = kit.NOTES / "asked.json"
    if SAYS_ALLOW.search(words) and asked.exists():
        return {"kind": "allow", "asked": json.loads(asked.read_text())}
    return {}


def is_yes(words: str) -> bool:
    plain = " ".join(re.sub(r"[^\w' -]", " ", words).split())
    return "?" not in words and bool(ONLY_YES.fullmatch(plain))


def undo(asked: str) -> dict:
    """The person hears what goes before it goes."""
    import merge   # It loads half of the checks, and most messages don't need it.

    said, told = merge.start_undo(kit.MAIN, asked)
    print(told)
    return said


def in_the_way() -> str:
    """What still stands between "release it" and the release."""
    import theirs   # It loads half of the checks, and most messages don't need it.

    jobs = kit.git("branch", "--format=%(refname:short)", "--no-merged", BASE, "--list", "job/*", where=kit.MAIN).splitlines()
    return "\n".join(filter(None, [
        f"Not merged yet, so not in this release: {', '.join(jobs)}." if jobs else "",
        "" if theirs.all_ran(kit.MAIN) else f"All tests run first. They take {theirs.minutes(theirs.known().get('seconds', 0))}.",
    ])) or "Nothing stands in the way."


def about_release(words: str, said: dict) -> None:
    """A yes is for one release, and stays until that is out or it is taken back. Claude hears it when the words don't count, or the person waits for nothing."""
    if said.get("kind") == "release":
        yes.release_it(kit.MAIN)
        print('The person said "release it". That counts for the next release, also when they write more in the meantime. Tell them in one line what is still in the way:\n'
              f"{in_the_way()}\nDo they mean work that isn't merged yet? Merge that first. Then run merge.py --release, without asking again.")
    elif NO_RELEASE.search(words):
        yes.no_release(kit.MAIN)
    elif ABOUT_RELEASE.search(words) and not yes.may_release(kit.MAIN):
        print('These words are about a release, and don\'t count as "release it". Do they want it out now? Then tell them right away to type only: release it')


event = kit.event()
prompt = event.get("prompt", "").replace("’", "'")
if not prompt.lstrip().startswith(NOT_FROM_THEM):
    building(event["session_id"]).unlink(missing_ok=True)
    words = their_words(prompt, event.get("transcript_path", ""))
    numbers = numbers_in(words)
    before, said = yes.read(kit.MAIN), meaning(words)
    if RELEASE_BRANCH:
        about_release(words, said)
    asked = before["undo"] if before.get("kind") == "asked" else ""
    undoes = said.get("kind") == "undo" or bool(asked) and is_yes(words)
    yes.write(kit.MAIN, {**(undo(asked) if undoes else said), **({"numbers": numbers} if numbers else {})})
    how = go(words) if not undoes and (kit.MAIN / plan.DRAFT).exists() else ""
    if how == "as it is":
        try:
            print("The person said go. " + plan.approve(kit.MAIN))
        except plan.NoPlan as reason:
            yes.write(kit.MAIN, plan.go_after_a_change(kit.MAIN))
            print(f"The person said go, but the draft can't start yet:\n{reason}\n{plan.HOW_TO_START}")
    if how == "with a change":
        yes.write(kit.MAIN, plan.go_after_a_change(kit.MAIN))
        print(f"The person said go, with a change: {words}\n{plan.HOW_TO_START}")
