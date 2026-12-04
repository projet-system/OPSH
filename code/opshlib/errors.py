"""errors.py — Exceptions internes partagées par tous les modules."""


class ShellExit(Exception):
    """Levée par `quit` : on remonte jusqu'à la boucle principale."""

    def __init__(self, code=0):
        super().__init__(code)
        self.code = code


class BreakLoop(Exception):
    """`break [n]` dans une boucle for/while."""

    def __init__(self, levels=1):
        super().__init__(levels)
        self.levels = levels


class ContinueLoop(Exception):
    """`continue [n]` dans une boucle for/while."""

    def __init__(self, levels=1):
        super().__init__(levels)
        self.levels = levels
