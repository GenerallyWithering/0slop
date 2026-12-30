class Player:
    def __init__(self, queue):
        self.queue = queue
        self.position = 0
        self.skipped = False

    def skip(self, count=1):
        if self.position + count >= len(self.queue):
            raise IndexError("nothing to skip")
        self.position += count

    def play(self, *, skip=False):
        self.skipped = skip

    def next_song(self):
        self.skip()
        return self.queue[self.position]

    def shortcut(self, action):
        return {"skip": "Meta+Right", "back": "Meta+Left"}[action]

    @staticmethod
    def reason_code(reason):
        return ["skip", "xfail"].index(reason)


def skip(queue, count):
    return queue[count:]


def skip_if_short(lengths):
    return [length for length in lengths if length >= 10]
