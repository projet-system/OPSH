"""
executor.py — Exécution : fork / exec / wait et pipes (Membre 3)
===============================================================

Lancer un programme externe (ex. `ls -l`) se fait en 3 appels système :

    pid = os.fork()          # duplique le processus shell
    if pid == 0:             # ENFANT : se remplace par le programme
        os.execvp("ls", ["ls", "-l"])   # ne revient jamais si succès
    else:                    # PARENT (le shell) : attend la fin
        os.waitpid(pid, 0)

Pipe  `show f.txt -> wc -l`  :
    r, w = os.pipe()         # tuyau dans le noyau (IPC)
    enfant 1 : dup2(w, 1)  -> sa sortie standard va dans le tuyau
    enfant 2 : dup2(r, 0)  -> son entrée standard vient du tuyau
    le parent ferme r et w (sinon wc n'aurait jamais EOF !)
"""

import os
import signal
import sys

from .builtins import BUILTINS, BASH_HINTS, err
from .errors import ShellExit
from .expand import ExpansionError
from .jobs import Job
from .lexer import IncompleteInput, ShellSyntaxError
from .parser import parse, Simple, Pipeline, AndOr, ListNode
from .redirect import apply_redirection, redirected, RedirectionError


class ExecutorMixin:

    # ------------------------------------------------------------ entrées
    def run_string(self, text):
        """Analyse puis exécute un texte complet (ligne, script, $(...))."""
        try:
            tree = parse(text)
        except IncompleteInput as e:
            err(f"erreur de syntaxe : fin de fichier inattendue ({e})")
            self.last_status = 2
            return 2
        except ShellSyntaxError as e:
            err(str(e))
            self.last_status = 2
            return 2
        return self.execute(tree)

    def execute(self, node):
        """Exécute n'importe quel noeud de l'arbre."""
        if isinstance(node, ListNode):
            return self.run_list(node)
        if isinstance(node, AndOr):
            return self.run_andor(node)
        if isinstance(node, Pipeline):
            return self.run_pipeline(node)
        if isinstance(node, Simple):
            return self.run_pipeline(Pipeline([node]))
        return self.run_compound(node)          # if / for / while (control.py)

    def run_list(self, node):
        status = self.last_status
        for andor, background in node.items:
            if background:
                status = self.run_background(andor)
            else:
                status = self.run_andor(andor)
        return status

    def run_andor(self, node):
        """a && b : b seulement si a réussit ; a || b : b seulement si a échoue."""
        status = self.run_pipeline(node.first)
        for op, pipeline in node.rest:
            if (op == "&&" and status == 0) or (op == "||" and status != 0):
                status = self.run_pipeline(pipeline)
        return status

    # ------------------------------------------------------------ pipeline
    def run_pipeline(self, pl):
        try:
            if len(pl.cmds) == 1:
                status = self.run_single(pl.cmds[0])
            else:
                status = self.launch_job(pl.cmds, background=False, text=str(pl))
        except (ExpansionError, RedirectionError) as e:
            err(str(e))
            status = 1
        if pl.negate:
            status = 0 if status else 1
        self.last_status = status
        return status

    def run_single(self, cmd):
        """Une seule commande, au premier plan."""
        if not isinstance(cmd, Simple):
            return self.run_compound(cmd)       # if/for/while dans le shell

        argv = self.expand_command(cmd)
        assigns = [(n, self.expand_string(v)) for n, v in cmd.assigns]

        if not argv:                            # « VAR=valeur » tout seul
            for name, value in assigns:
                self.set_var(name, value)
            with redirected(self, cmd.redirs):  # « > f.txt » crée le fichier
                pass
            # code de retour = celui d'un éventuel $(...), sinon 0
            used_subst = any("$(" in v or "`" in v for _, v in cmd.assigns)
            return self.last_status if used_subst else 0

        if argv[0] in BUILTINS:                 # builtin : PAS de fork
            return self.run_builtin(argv, cmd.redirs, assigns)

        return self.launch_job([cmd], background=False, text=str(cmd),
                               pre_expanded=(argv, assigns))

    def expand_command(self, cmd):
        """Expansion des mots + remplacement d'alias sur le 1er mot."""
        argv = self.expand_words(cmd.words)
        seen = set()
        while argv and argv[0] in self.aliases and argv[0] not in seen:
            seen.add(argv[0])
            argv = self.aliases[argv[0]].split() + argv[1:]
        return argv

    def run_builtin(self, argv, redirs, assigns=()):
        saved_env = {}
        for name, value in assigns:            # VAR=x builtin : temporaire
            saved_env[name] = os.environ.get(name)
            os.environ[name] = value
        try:
            with redirected(self, redirs):
                status = BUILTINS[argv[0]](self, argv[1:])
                sys.stdout.flush()
        except BrokenPipeError:
            status = 1
        finally:
            for name, old in saved_env.items():
                if old is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = old
        return status or 0

    # ---------------------------------------------------- arrière-plan
    def run_background(self, andor):
        if not andor.rest:
            cmds = andor.first.cmds
            text = str(andor.first)
        else:                                   # « a && b & » : un seul enfant
            cmds = [andor]
            text = str(andor)
        try:
            return self.launch_job(cmds, background=True, text=text)
        except (ExpansionError, RedirectionError) as e:
            err(str(e))
            return 1

    # ------------------------------------------------------- fork/exec
    def launch_job(self, cmds, background, text, pre_expanded=None):
        """Crée un processus par commande, reliés par des pipes."""
        pids = []
        pgid = 0
        prev_read = None
        n = len(cmds)

        for k, cmd in enumerate(cmds):
            last = (k == n - 1)
            if not last:
                r, w = os.pipe()
            sys.stdout.flush()
            sys.stderr.flush()

            pid = os.fork()
            if pid == 0:
                # =========================== ENFANT ===========================
                status = 1
                try:
                    if self.job_control:
                        os.setpgid(0, pgid)       # même groupe que la tâche
                        if not background:
                            self.give_terminal(pgid or os.getpid())
                    self.reset_child_signals(background)
                    if prev_read is not None:     # entrée = sortie du précédent
                        os.dup2(prev_read, 0)
                        os.close(prev_read)
                    if not last:                  # sortie = entrée du suivant
                        os.dup2(w, 1)
                        os.close(w)
                        os.close(r)
                    if background and not self.job_control:
                        devnull = os.open(os.devnull, os.O_RDONLY)
                        os.dup2(devnull, 0)
                        os.close(devnull)
                    self.become_child()
                    status = self.exec_in_child(cmd, pre_expanded)
                except ShellExit as e:
                    status = e.code
                except KeyboardInterrupt:
                    status = 130
                except BaseException as e:      # noqa : jamais remonter dans l'enfant
                    try:
                        err(str(e))
                    except Exception:
                        pass
                finally:
                    try:
                        sys.stdout.flush()
                        sys.stderr.flush()
                    except Exception:
                        pass
                    os._exit(status & 0xFF)
            # ============================ PARENT ==============================
            if self.job_control:
                try:
                    os.setpgid(pid, pgid or pid)
                except (PermissionError, ProcessLookupError):
                    pass                # l'enfant l'a déjà fait (ou a fini)
            pgid = pgid or pid
            pids.append(pid)
            if prev_read is not None:
                os.close(prev_read)
            if not last:
                os.close(w)
                prev_read = r

        job = Job(pgid, pids, text)
        if background:
            self.add_job(job)
            self.last_bg_pid = pids[-1]
            if self.interactive:
                print(f"[{job.id}] {pids[-1]}")
            return 0
        return self.wait_foreground(job)

    def reset_child_signals(self, background):
        """L'enfant retrouve le comportement par défaut des signaux.
        (Python ignore SIGPIPE : il faut le remettre, sinon `yes -> head`
        ne s'arrêterait pas correctement.)"""
        for s in (signal.SIGINT, signal.SIGQUIT, signal.SIGTSTP,
                  signal.SIGTTIN, signal.SIGTTOU, signal.SIGCHLD, signal.SIGPIPE):
            signal.signal(s, signal.SIG_DFL)
        if background and not self.job_control:
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            signal.signal(signal.SIGQUIT, signal.SIG_IGN)

    def exec_in_child(self, cmd, pre_expanded=None):
        """Code exécuté dans l'enfant après fork()."""
        if not isinstance(cmd, Simple):                 # bloc ou a && b
            return self.execute(cmd)

        if pre_expanded:
            argv, assigns = pre_expanded
        else:
            argv = self.expand_command(cmd)
            assigns = [(n, self.expand_string(v)) for n, v in cmd.assigns]

        for op, target in cmd.redirs:                   # dup2 dans l'enfant
            apply_redirection(self, op, target)
        if not argv:
            return 0
        if argv[0] in BUILTINS:                         # builtin dans un pipe
            status = BUILTINS[argv[0]](self, argv[1:])
            sys.stdout.flush()
            return status or 0

        for name, value in assigns:                     # VAR=x cmd
            os.environ[name] = value
        try:
            os.execvp(argv[0], argv)                    # remplace le processus
        except FileNotFoundError:
            hint = BASH_HINTS.get(argv[0])
            if hint:
                err(f"{argv[0]}: commande introuvable (dans opsh, utilisez « {hint} »)")
            else:
                err(f"{argv[0]}: commande introuvable")
            return 127
        except PermissionError:
            err(f"{argv[0]}: permission refusée")
            return 126
        except OSError as e:
            err(f"{argv[0]}: {e.strerror}")
            return 126
