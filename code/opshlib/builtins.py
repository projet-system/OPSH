"""
builtins.py — Commandes internes et alias (Membre 2)
===================================================

Un *builtin* est exécuté DANS le processus du shell, sans fork/exec.
C'est obligatoire pour les commandes qui modifient l'état du shell :

  * go (cd) : le répertoire courant est un attribut du PROCESSUS. Si on
    faisait fork() puis chdir() dans l'enfant, seul l'enfant changerait de
    dossier, puis mourrait : le shell resterait au même endroit.
  * quit, export, unset, alias... : même raison (état du shell).

Un *alias* est un simple renommage : « list » est remplacé par « ls » avant
l'exécution, puis ls est lancé normalement par fork/exec.
"""

import os
import signal
import sys

from .errors import ShellExit, BreakLoop, ContinueLoop

# ---------------------------------------------------------------------------
# Table des alias imposée par le sujet (commande opsh -> commande Linux)
# ---------------------------------------------------------------------------
DEFAULT_ALIASES = {
    "list": "ls",
    "show": "cat",
    "copy": "cp",
    "move": "mv",
    "del": "rm",
    "newdir": "mkdir",
    "newfile": "touch",
}

# Si l'utilisateur tape une commande Bash renommée, on l'aide :
BASH_HINTS = {
    "cd": "go", "exit": "quit", "pwd": "path", "echo": "say",
    "help": "info", "history": "past",
}

OSINFO_TEXT = "Systèmes d’Exploitation –- UIR/ESIN"

BUILTINS = {}           # nom -> fonction(shell, args) -> code de retour


def builtin(*names):
    """Décorateur : enregistre une fonction comme builtin."""
    def deco(fn):
        for name in names:
            BUILTINS[name] = fn
        return fn
    return deco


def err(msg):
    print(f"opsh: {msg}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Builtins du sujet
# ---------------------------------------------------------------------------
@builtin("go")
def b_go(sh, args):
    """go [dossier] : change de répertoire (équivalent de cd)."""
    if not args:
        target = os.environ.get("HOME", "/")
    elif args[0] == "-":
        target = os.environ.get("OLDPWD")
        if not target:
            err("go: OLDPWD non défini")
            return 1
        print(target)
    else:
        target = args[0]
    old = os.getcwd()
    try:
        os.chdir(target)                 # appel système chdir()
    except FileNotFoundError:
        err(f"go: {target}: aucun fichier ou dossier de ce type")
        return 1
    except NotADirectoryError:
        err(f"go: {target}: n'est pas un dossier")
        return 1
    except PermissionError:
        err(f"go: {target}: permission refusée")
        return 1
    os.environ["OLDPWD"] = old
    os.environ["PWD"] = os.getcwd()
    return 0


@builtin("quit")
def b_quit(sh, args):
    """quit [code] : quitte le shell (équivalent de exit)."""
    code = sh.last_status
    if args:
        try:
            code = int(args[0]) & 0xFF
        except ValueError:
            err(f"quit: {args[0]}: argument numérique requis")
            code = 2
    raise ShellExit(code)


@builtin("path")
def b_path(sh, args):
    """path : affiche le répertoire courant (équivalent de pwd)."""
    print(os.getcwd())
    return 0


@builtin("say")
def b_say(sh, args):
    """say [-n] [-e] texte... : affiche du texte (équivalent de echo)."""
    newline, escapes = True, False
    while args and args[0] in ("-n", "-e", "-ne", "-en"):
        if "n" in args[0]:
            newline = False
        if "e" in args[0]:
            escapes = True
        args = args[1:]
    text = " ".join(args)
    if escapes:
        for a, b in (("\\n", "\n"), ("\\t", "\t"), ("\\e", "\x1b"),
                     ("\\033", "\x1b"), ("\\\\", "\\")):
            text = text.replace(a, b)
    sys.stdout.write(text + ("\n" if newline else ""))
    return 0


@builtin("info")
def b_info(sh, args):
    """info : affiche l'aide (équivalent de help)."""
    print("opsh — mini-shell en Python (UIR/ESIN)\n")
    print("Builtins (exécutés dans le shell) :")
    rows = [
        ("go [dir]", "cd", "changer de répertoire"),
        ("quit [n]", "exit", "quitter le shell"),
        ("path", "pwd", "afficher le répertoire courant"),
        ("say [-n] [-e] ...", "echo", "afficher du texte"),
        ("info", "help", "cette aide"),
        ("past [-c] [n]", "history", "historique des commandes"),
        ("osinfo", "", "infos du module"),
        ("export / unset", "", "variables d'environnement"),
        ("alias / unalias", "", "gérer les alias"),
        ("jobs / fg / bg", "", "contrôle des tâches"),
        ("source fichier", ".", "exécuter un script dans ce shell"),
        ("read VAR", "", "lire une ligne sur stdin"),
    ]
    for cmd, bash, desc in rows:
        print(f"  {cmd:<20} {bash:<8} {desc}")
    print("\nAlias (programmes externes lancés par fork/exec) :")
    for name, real in sh.aliases.items():
        print(f"  {name:<20} -> {real}")
    print("\nOpérateurs : cmd1 -> cmd2 (pipe)   > >> < 2> 2>&1 &>   &   ;   && ||")
    print("Variables  : $VAR ${VAR} ${VAR:-def} $? $! $$ $# $1 $@   export")
    print("Substitution : $(cmd)  `cmd`  $(( 1 + 2 ))")
    print("Scripts    : opsh script.opsh  (if / for / while / until)")
    return 0


@builtin("past")
def b_past(sh, args):
    """past [-c] [n] : historique (équivalent de history)."""
    if args and args[0] == "-c":
        sh.clear_history()
        return 0
    items = sh.history
    start = 0
    if args:
        try:
            start = max(0, len(items) - int(args[0]))
        except ValueError:
            err(f"past: {args[0]}: argument numérique requis")
            return 1
    for k in range(start, len(items)):
        print(f"{k + 1:5}  {items[k]}")
    return 0


@builtin("osinfo")
def b_osinfo(sh, args):
    print(OSINFO_TEXT)
    return 0


# ---------------------------------------------------------------------------
# Variables
# ---------------------------------------------------------------------------
@builtin("export")
def b_export(sh, args):
    """export VAR[=valeur] : la variable passe dans l'environnement, donc elle
    sera héritée par les processus enfants (copiée lors du fork/exec)."""
    if not args:
        for k in sorted(os.environ):
            print(f"export {k}={os.environ[k]!r}")
        return 0
    for a in args:
        if "=" in a:
            name, value = a.split("=", 1)
        else:
            name, value = a, sh.get_var(a)
        if not name.isidentifier():
            err(f"export: « {name} » : identifiant non valable")
            return 1
        sh.vars[name] = value
        os.environ[name] = value
    return 0


@builtin("unset")
def b_unset(sh, args):
    for name in args:
        sh.vars.pop(name, None)
        os.environ.pop(name, None)
    return 0


# ---------------------------------------------------------------------------
# Alias
# ---------------------------------------------------------------------------
@builtin("alias")
def b_alias(sh, args):
    if not args:
        for k, v in sh.aliases.items():
            print(f"alias {k}='{v}'")
        return 0
    status = 0
    for a in args:
        if "=" in a:
            name, value = a.split("=", 1)
            sh.aliases[name] = value
        elif a in sh.aliases:
            print(f"alias {a}='{sh.aliases[a]}'")
        else:
            err(f"alias: {a}: non trouvé")
            status = 1
    return status


@builtin("unalias")
def b_unalias(sh, args):
    for a in args:
        sh.aliases.pop(a, None)
    return 0


# ---------------------------------------------------------------------------
# Divers (utiles pour les scripts)
# ---------------------------------------------------------------------------
@builtin("source", ".")
def b_source(sh, args):
    if not args:
        err("source: nom de fichier requis")
        return 2
    try:
        with open(args[0], encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        err(f"source: {args[0]}: {e.strerror}")
        return 1
    return sh.run_string(text)


@builtin("read")
def b_read(sh, args):
    """read VAR... : lit une ligne sur l'entrée standard (fd 0)."""
    data = bytearray()
    while True:
        ch = os.read(0, 1)                # octet par octet : on ne doit pas
        if not ch or ch == b"\n":         # « manger » la suite de stdin
            break
        data += ch
    if not data and not ch:
        return 1                          # fin de fichier
    line = data.decode(errors="replace")
    names = args or ["REPLY"]
    parts = line.split(None, len(names) - 1)
    for k, name in enumerate(names):
        sh.set_var(name, parts[k] if k < len(parts) else "")
    return 0


@builtin("true", ":")
def b_true(sh, args):
    return 0


@builtin("false")
def b_false(sh, args):
    return 1


@builtin("break")
def b_break(sh, args):
    raise BreakLoop(int(args[0]) if args else 1)


@builtin("continue")
def b_continue(sh, args):
    raise ContinueLoop(int(args[0]) if args else 1)


# ---------------------------------------------------------------------------
# Gestion des tâches en arrière-plan
# ---------------------------------------------------------------------------
@builtin("jobs")
def b_jobs(sh, args):
    """jobs : affiche les tâches en arrière-plan."""
    sh.poll_jobs()

    for job in sh.jobs:
        print(f"[{job.id}] {job.state}\\t{job.text}")

    return 0


# ---------------------------------------------------------------------------
# Reprise des tâches : fg et bg
# ---------------------------------------------------------------------------
def find_job(sh, args, command):
    if len(args) > 1:
        err(f"{command}: usage : {command} [%numero]")
        return None

    sh.poll_jobs()
    active_jobs = [job for job in sh.jobs if job.state != "Done"]

    if not active_jobs:
        err(f"{command}: aucune tâche active")
        return None

    if not args:
        return active_jobs[-1]

    number = args[0].removeprefix("%")

    if not number.isdigit():
        err(f"{command}: identifiant invalide : {args[0]}")
        return None

    for job in active_jobs:
        if job.id == int(number):
            return job

    err(f"{command}: tâche introuvable : {args[0]}")
    return None


@builtin("fg")
def b_fg(sh, args):
    """fg [%numero] : reprend une tâche au premier plan."""
    job = find_job(sh, args, "fg")
    if job is None:
        return 1

    if job in sh.jobs:
        sh.jobs.remove(job)

    job.reported_state = "Running"
    print(job.text, flush=True)
    return sh.wait_foreground(job)


@builtin("bg")
def b_bg(sh, args):
    """bg [%numero] : reprend une tâche en arrière-plan."""
    job = find_job(sh, args, "bg")
    if job is None:
        return 1

    if job.state == "Stopped":
        try:
            os.killpg(job.pgid, signal.SIGCONT)
        except ProcessLookupError:
            sh.poll_jobs()
            err("bg: la tâche n'existe plus")
            return 1

        for pid in job.pids:
            if job.states[pid] == "stopped":
                job.states[pid] = "running"

        job.stop_signal = None
        job.reported_state = "Running"

    print(f"[{job.id}] {job.text}")
    return 0
