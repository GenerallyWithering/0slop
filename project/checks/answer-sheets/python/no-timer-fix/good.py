from PyQt6.QtCore import QTimer


class ChatPane:
    def show_match(self, goal: dict) -> None:
        self.goal = goal
        self.model.modelReset.connect(self.seek)


class Clock:
    def start(self) -> None:
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.show_time)
        self.timer.start(1000)


def test_reply_arrives(qtbot, pane) -> None:
    with qtbot.waitSignal(pane.reply_received):
        pane.send("hi")
    assert pane.replies
