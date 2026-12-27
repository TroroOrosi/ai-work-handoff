class QueueNo:
    """受付番号を出す。"""

    def __init__(self):
        self.next = 1
        self.waiting = []

    def take(self):
        n = self.next
        self.next += 1
        self.waiting.append(n)
        return n

    def call(self):
        return self.waiting.pop()

    def new_day(self):
        self.next = 1
