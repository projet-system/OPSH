"""
repl.py — Boucle interactive (Membre 1)
======================================

REPL = Read - Eval - Print - Loop :

    while True:
        ligne = input("opsh> ")       # READ   (lecture)
        arbre = parse(ligne)          #        (découpage, lexer + parser)
        execute(arbre)                # EVAL   (exécution via fork/exec)
                                      # PRINT  (les enfants écrivent eux-mêmes)

Ce module gère aussi :
  * la saisie sur plusieurs lignes (prompt de continuation « > ») ;
  * l'historique (module readline + fichier ~/.opsh_history), `!!` et `!n` ;
  * la complétion avec la touche Tab (commandes puis fichiers) ;
  * le fichier de démarrage ~/.opshrc.
"""

import glob
import os
import sys

from .builtins import BUILTINS, err
from .errors import ShellExit, BreakLoop, ContinueLoop
from .lexer import IncompleteInput, ShellSyntaxError
from .parser import parse

try:
    import readline
except ImportError:                     # ex. Windows : pas de readline
    readline = None

HISTORY_FILE = os.path.expanduser("~/.opsh_history")
RC_FILE = os.path.expanduser("~/.opshrc")
PROMPT = "opsh> "
PROMPT2 = "> "


class ReplMixin:

    # ------------------------------------------------------- historique
    def setup_readline(self):
        if readline is None:
            return
        try:
            readline.read_history_file(HISTORY_FILE)
        except (FileNotFoundError, OSError):
            pass
        readline.set_history_length(1000)
        self.history = [readline.get_history_item(i)
                        for i in range(1, readline.get_current_history_length() + 1)]
        readline.set_completer(self.complete)
        readline.set_completer_delims(" \t\n;&<>")
        if "libedit" in (readline.__doc__ or ""):   # macOS
            readline.parse_and_bind("bind ^I rl_complete")
        else:
            readline.parse_and_bind("tab: complete")

    def save_history(self):
        if readline is not None and self.interactive:
            try:
                readline.write_history_file(HISTORY_FILE)
            except OSError:
                pass

    def add_history(self, line):
        self.history.append(line)
        # (readline l'ajoute déjà tout seul quand on utilise input())

    def clear_history(self):
        self.history.clear()
        if readline is not None:
            readline.clear_history()

    def expand_history(self, line):
        """!! = dernière commande ; !n = commande numéro n."""
        s = line.strip()
        if s == "!!" and self.history:
            new = self.history[-1]
        elif s.startswith("!") and s[1:].isdigit():
            k = int(s[1:])
            if not 1 <= k <= len(self.history):
                err(f"{s} : événement introuvable")
                return None
            new = self.history[k - 1]
        else:
            return line
        print(new)
        if readline is not None:            # on remplace « !! » par la vraie commande
            n = readline.get_current_history_length()
            if n:
                readline.replace_history_item(n - 1, new)
        return new

    # -------------------------------------------------------- complétion
    def complete(self, text, state):
        """Appelée par readline : renvoie la `state`-ième proposition."""
        if state == 0:
            line = readline.get_line_buffer()
            before = line[:readline.get_begidx()].rstrip()
            first_word = (before == "" or before.endswith(("->", ";", "&&", "||", "&")))
            if first_word and "/" not in text:
                self._matches = sorted(c for c in self._command_names() if c.startswith(text))
            else:
                self._matches = self._file_matches(text)
        return self._matches[state] if state < len(self._matches) else None

    def _command_names(self):
        names = set(BUILTINS) | set(self.aliases)
        names |= {"if", "then", "else", "elif", "fi", "for", "while", "until", "do", "done"}
        for d in os.environ.get("PATH", "").split(":"):
            try:
                for f in os.listdir(d):
                    if os.access(os.path.join(d, f), os.X_OK):
                        names.add(f)
            except OSError:
                pass
        return [n + " " for n in names]

    def _file_matches(self, text):
        out = []
        for m in sorted(glob.glob(os.path.expanduser(text) + "*")):
            if text.startswith("~"):
                m = "~" + m[len(os.path.expanduser("~")):]
            out.append(m + "/" if os.path.isdir(os.path.expanduser(m)) else m + " ")
        return out

    # ------------------------------------------------------- démarrage
    def load_rc(self):
        if os.path.isfile(RC_FILE):
            self.run_guarded(f'source "{RC_FILE}"')

    def run_guarded(self, text):
        """Exécute du texte en rattrapant les « exceptions de contrôle »."""
        try:
            return self.run_string(text)
        except (BreakLoop, ContinueLoop):
            return 0
        except KeyboardInterrupt:
            print()
            self.last_status = 130
            return 130

    # ------------------------------------------------------- boucle
    def read_command(self):
        """Lit une commande complète (éventuellement sur plusieurs lignes)."""
        buffer = ""
        prompt = os.environ.get("OPSH_PROMPT", PROMPT)
        while True:
            line = input(prompt)
            buffer += line + "\n"
            try:
                parse(buffer)
                return buffer.rstrip("\n")
            except IncompleteInput:
                prompt = PROMPT2              # il manque la suite
            except ShellSyntaxError:
                return buffer.rstrip("\n")    # run_string affichera l'erreur

    def repl(self):
        self.setup_readline()
        self.load_rc()
        try:
            while True:
                self.print_notifications()
                try:
                    text = self.read_command()
                except KeyboardInterrupt:     # Ctrl-C au prompt
                    print()
                    self.last_status = 130
                    continue
                except EOFError:              # Ctrl-D
                    print()
                    break
                if not text.strip():
                    continue
                text = self.expand_history(text)
                if text is None:
                    continue
                self.add_history(text.replace("\n", " "))
                self.run_guarded(text)
        except ShellExit as e:
            self.last_status = e.code
        finally:
            self.save_history()
        return self.last_status

    def run_script_text(self, text):
        """Mode script / -c / entrée non interactive."""
        try:
            self.run_guarded(text)
        except ShellExit as e:
            return e.code
        return self.last_status
