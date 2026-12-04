"""
shell.py — La classe Shell qui assemble tous les modules (travail commun)
=======================================================================

    Shell = ExpanderMixin   (expand.py,  Membre 4)  variables, $(...), $((...))
          + ExecutorMixin   (executor.py, Membre 3) fork/exec/wait, pipes
          + JobsMixin       (jobs.py,     Membre 3) &, SIGCHLD, jobs/fg/bg
          + ControlMixin    (control.py,  Membre 4) if/for/while
          + ReplMixin       (repl.py,     Membre 1) prompt, historique, .opshrc
    lexer.py + parser.py (Membre 1) ; builtins.py + redirect.py (Membre 2)
"""

import os
import sys

from .builtins import DEFAULT_ALIASES
from .control import ControlMixin
from .executor import ExecutorMixin
from .expand import ExpanderMixin
from .jobs import JobsMixin
from .repl import ReplMixin


class Shell(ExpanderMixin, ExecutorMixin, JobsMixin, ControlMixin, ReplMixin):

    def __init__(self, interactive, script_name="opsh", args=()):
        # --- état du shell --------------------------------------------------
        self.vars = {}                          # variables (non exportées)
        self.aliases = dict(DEFAULT_ALIASES)    # list -> ls, show -> cat, ...
        self.last_status = 0                    # $?
        self.last_bg_pid = None                 # $!
        self.script_name = script_name          # $0
        self.positional = list(args)            # $1 $2 ...
        self.loop_depth = 0
        self.history = []
        self.interactive = interactive
        self.job_control = interactive and sys.stdin.isatty()

        os.environ.setdefault("PWD", os.getcwd())
        self.init_jobs()
        self.setup_signals()
