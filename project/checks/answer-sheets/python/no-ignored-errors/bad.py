from contextlib import suppress


class HealthPage:
    def stop(self) -> None:
        for token in self.tokens:
            try:
                self.centre.removeObserver_(token)
            except Exception:  # BAD
                pass
        self.tokens = []


class ChatPane:
    def close(self) -> None:
        try:
            self.call(self.link.kill_chat(self.chat_id))
        except Exception:  # BAD
            pass

    def restore(self) -> None:
        with suppress(Exception):  # BAD
            self.composer.set_draft(self.session.draft)


def load_all(paths) -> list[str]:
    loaded = []
    for path in paths:
        try:
            loaded.append(path.read_text())
        except Exception:  # BAD
            continue
    return loaded


def ping(link) -> bool:
    try:
        return link.ping()
    except:  # BAD
        return False
