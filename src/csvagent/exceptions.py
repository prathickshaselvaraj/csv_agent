"""Control flow. Raising Stop ends the run with a status, as mini-swe-agent does."""


class Stop(Exception):
    def __init__(self, status, answer=""):
        super().__init__(status)
        self.status, self.answer = status, answer
