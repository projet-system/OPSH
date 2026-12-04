"""
redirect.py — Redirections (Membre 2)
====================================

Rappel : tout processus démarre avec 3 descripteurs de fichiers ouverts
    0 = stdin    1 = stdout    2 = stderr
Une redirection = ouvrir un fichier (os.open) puis le « brancher » sur le bon
descripteur avec os.dup2(nouveau, ancien).

    >  f   : fd 1 -> f (écrasé)         2>  f : fd 2 -> f
    >> f   : fd 1 -> f (ajout à la fin) 2>> f : fd 2 -> f (ajout)
    <  f   : fd 0 <- f                  &>  f : fd 1 et 2 -> f
    2>&1   : fd 2 -> même chose que fd 1
    >&2    : fd 1 -> même chose que fd 2

Pour une commande externe on fait les dup2 dans l'ENFANT (après fork) : le
shell n'est pas modifié. Pour un builtin (exécuté dans le shell lui-même) on
sauvegarde d'abord les fd (os.dup), puis on les restaure après.
"""

import os
import sys
from contextlib import contextmanager

O_TRUNC = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
O_APPEND = os.O_WRONLY | os.O_CREAT | os.O_APPEND

# op -> (descripteurs ciblés, flags d'ouverture)
FILE_REDIRS = {
    ">": ((1,), O_TRUNC),
    ">>": ((1,), O_APPEND),
    "<": ((0,), os.O_RDONLY),
    "2>": ((2,), O_TRUNC),
    "2>>": ((2,), O_APPEND),
    "&>": ((1, 2), O_TRUNC),
}


class RedirectionError(Exception):
    pass


def apply_redirection(shell, op, raw_target, saved=None):
    """Applique UNE redirection. Si `saved` est un dict, on y sauvegarde
    l'ancien descripteur pour pouvoir le restaurer ensuite."""
    sys.stdout.flush()
    sys.stderr.flush()

    def save(fd):
        if saved is not None and fd not in saved:
            saved[fd] = os.dup(fd)

    if op == "2>&1":
        save(2)
        os.dup2(1, 2)
        return
    if op in (">&2", "1>&2"):
        save(1)
        os.dup2(2, 1)
        return

    fds, flags = FILE_REDIRS[op]
    target = shell.expand_string(raw_target)
    try:
        new_fd = os.open(target, flags, 0o644)
    except OSError as e:
        raise RedirectionError(f"{target} : {e.strerror}")
    for fd in fds:
        save(fd)
        os.dup2(new_fd, fd)
    os.close(new_fd)


@contextmanager
def redirected(shell, redirs):
    """Applique des redirections le temps d'un bloc `with`, puis restaure."""
    saved = {}
    try:
        for op, target in redirs:
            apply_redirection(shell, op, target, saved)
        yield
    finally:
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except (BrokenPipeError, OSError):
            pass
        for fd, copy in saved.items():
            os.dup2(copy, fd)
            os.close(copy)
