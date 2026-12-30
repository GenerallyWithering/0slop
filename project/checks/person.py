"""What the person is called. 0Slop asks once, and every project on this computer knows it.

    python3 checks/person.py                   the name and the Claude plan, or what to ask
    python3 checks/person.py --name "Maria"    after they said what they want to be called
    python3 checks/person.py --no-name         they'd rather not say, so nobody asks again
"""

from __future__ import annotations

import sys

import subscription

LONGEST = 40
ASK = (
    "0Slop doesn't know what this person is called. Ask it once, before anything else: What should I call you? Is the question about their Claude plan "
    'open too? Then ask both in one message. After that, run: python3 checks/person.py --name "<name>". '
    "If they'd rather not say: python3 checks/person.py --no-name"
)
THEY = "Write 'they', unless they said otherwise."


def name() -> str:
    return subscription.known().get("name") or ""


def who() -> str:
    """For every chat and agent."""
    called = name()
    return f"The person you work for is called {called}. {THEY}" if called else f"Nobody told you what the person you work for is called. {THEY}"


def to_ask() -> str:
    return "" if "name" in subscription.known() else ASK


def what_to_know() -> str:
    """For the chat that talks with the person."""
    return "\n\n".join(filter(None, [who(), to_ask(), subscription.what_to_know()]))


def set_name(said: str) -> str:
    called = " ".join(said.split())
    if not called or len(called) > LONGEST or not called.isprintable():
        sys.exit(f"NOT SAVED. A name has 1 to {LONGEST} letters. Only write the name itself.")
    subscription.keep({"name": called})
    return who()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(what_to_know())
    elif sys.argv[1] == "--name" and len(sys.argv) == 3:
        print(set_name(sys.argv[2]))
    elif sys.argv[1:] == ["--no-name"]:
        subscription.keep({"name": ""})
        print(who())
    else:
        sys.exit(__doc__)
