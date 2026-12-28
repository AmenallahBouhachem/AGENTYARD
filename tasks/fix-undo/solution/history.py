class History:
    def __init__(self, content):
        self.states = [content]
        self.position = 0

    def change(self, content):
        self.states = [*self.states[: self.position + 1], content]
        self.position += 1

    def undo(self):
        self.position = max(0, self.position - 1)

    def redo(self):
        self.position = min(len(self.states) - 1, self.position + 1)

    def content(self):
        return self.states[self.position]


def run(start, steps):
    """Steps are ["add", shape], ["undo"], ["redo"] or ["clear"]. Returns the list of shapes after each step."""
    history = History(list(start))
    seen = []
    for step in steps:
        if step[0] == "add":
            history.change([*history.content(), step[1]])
        elif step[0] == "clear":
            history.change([])
        elif step[0] == "undo":
            history.undo()
        else:
            history.redo()
        seen.append(list(history.content()))
    return seen
