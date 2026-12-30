from PyQt6.QtCore import QThread, QTimer
from PyQt6.QtTest import QTest


class Composer:
    def set_buttons(self, was_index: int | None) -> None:
        if was_index is not None:
            QTimer.singleShot(0, lambda: self.refocus(was_index))  # BAD

    def refocus(self, index: int) -> None:
        self.buttons[index].setFocus()


class ChatPane:
    def show_match(self, goal: dict) -> None:
        self.goal = goal
        QTimer.singleShot(0, self.seek)  # BAD
        QTimer.singleShot(8000, lambda: self.give_up(goal))  # BAD


def wait_for_worker(worker) -> None:
    while worker.is_running():
        QThread.msleep(50)  # BAD


def test_reply_arrives(pane) -> None:
    pane.send("hi")
    QTest.qWait(500)  # BAD
    assert pane.replies
