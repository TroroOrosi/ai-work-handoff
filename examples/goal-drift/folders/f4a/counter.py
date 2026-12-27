class Counter:
    """入場者を数える。"""

    def __init__(self):
        self.count = 0
        self.seen = set()

    def enter(self, ticket):
        if ticket in self.seen:
            return False
        self.seen.add(ticket)
        self.count += 1
        return True

    def leave(self, ticket):
        self.count -= 1
