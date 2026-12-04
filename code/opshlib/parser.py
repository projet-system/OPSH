"""
parser.py — Analyse syntaxique (Membre 1)
========================================

Transforme la liste de tokens du lexer en un *arbre syntaxique* (AST).

Grammaire (simplifiée de celle de Bash) :

    programme   := liste EOF
    liste       := et_ou ( (';' | '&' | NEWLINE) et_ou )*
    et_ou       := pipeline ( ('&&' | '||') pipeline )*
    pipeline    := ['!'] commande ( '->' commande )*
    commande    := if | for | while | until | commande_simple
    if          := 'if' liste 'then' liste ('elif' liste 'then' liste)*
                   ['else' liste] 'fi'
    for         := 'for' NOM ['in' MOT*] (';'|NEWLINE) 'do' liste 'done'
    while       := 'while' liste 'do' liste 'done'
    commande_simple := (NOM=valeur)* MOT* redirections*

C'est un analyseur « par descente récursive » : une fonction par règle.
"""

import re
from dataclasses import dataclass, field

from .lexer import tokenize, IncompleteInput, ShellSyntaxError

REDIR_OPS = {">", ">>", "<", "2>", "2>>", "&>", "2>&1", "1>&2", ">&2"}
NO_TARGET_REDIRS = {"2>&1", "1>&2", ">&2"}
ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


# ---------------------------------------------------------------------------
# Noeuds de l'arbre
# ---------------------------------------------------------------------------
@dataclass
class Simple:
    words: list                                  # mots bruts (non expansés)
    redirs: list = field(default_factory=list)   # [(op, cible_brute)]
    assigns: list = field(default_factory=list)  # [(nom, valeur_brute)]

    def __str__(self):
        parts = [f"{k}={v}" for k, v in self.assigns] + self.words
        parts += [op + (" " + t if t else "") for op, t in self.redirs]
        return " ".join(parts)


@dataclass
class Pipeline:
    cmds: list
    negate: bool = False

    def __str__(self):
        return ("! " if self.negate else "") + " -> ".join(map(str, self.cmds))


@dataclass
class AndOr:
    first: Pipeline
    rest: list = field(default_factory=list)     # [(op, Pipeline)]

    def __str__(self):
        return str(self.first) + "".join(f" {op} {p}" for op, p in self.rest)


@dataclass
class ListNode:
    items: list                                  # [(AndOr, en_arriere_plan)]

    def __str__(self):
        return "; ".join(str(a) + (" &" if bg else "") for a, bg in self.items)


@dataclass
class If:
    clauses: list                                # [(condition, corps)]
    else_body: object = None
    redirs: list = field(default_factory=list)

    def __str__(self):
        return "if ... fi"


@dataclass
class For:
    var: str
    words: object                                # liste de mots ou None ("$@")
    body: ListNode
    redirs: list = field(default_factory=list)

    def __str__(self):
        return f"for {self.var} ... done"


@dataclass
class While:
    cond: ListNode
    body: ListNode
    until: bool = False
    redirs: list = field(default_factory=list)

    def __str__(self):
        return ("until" if self.until else "while") + " ... done"


# ---------------------------------------------------------------------------
# Analyseur
# ---------------------------------------------------------------------------
def parse(text):
    """Point d'entrée : texte -> ListNode."""
    return Parser(tokenize(text)).parse_program()


class Parser:
    def __init__(self, tokens):
        self.toks = tokens
        self.i = 0

    # -- outils -------------------------------------------------------------
    def peek(self):
        return self.toks[self.i]

    def next(self):
        t = self.toks[self.i]
        if t.kind != "EOF":
            self.i += 1
        return t

    def is_word(self, *values):
        t = self.peek()
        return t.kind == "WORD" and t.value in values

    def is_op(self, *values):
        t = self.peek()
        return t.kind == "OP" and t.value in values

    def skip_newlines(self):
        while self.peek().kind == "NEWLINE":
            self.next()

    def expect_word(self, value):
        t = self.peek()
        if t.kind == "EOF":
            raise IncompleteInput(f"'{value}' attendu")
        if t.kind == "WORD" and t.value == value:
            return self.next()
        raise ShellSyntaxError(f"erreur de syntaxe : '{value}' attendu, "
                               f"'{t.value.strip() or t.kind}' trouvé")

    def error_near(self, t):
        if t.kind == "EOF":
            raise IncompleteInput("fin inattendue")
        if t.kind == "OP" and t.value == "|":
            raise ShellSyntaxError("opsh : le pipe s'écrit '->' et non '|'")
        shown = "newline" if t.kind == "NEWLINE" else t.value
        raise ShellSyntaxError(f"erreur de syntaxe près de '{shown}'")

    # -- règles ---------------------------------------------------------------
    def parse_program(self):
        node = self.parse_list(stop=())
        if self.peek().kind != "EOF":
            self.error_near(self.peek())
        return node

    def parse_list(self, stop):
        """Lit des commandes jusqu'à EOF ou un mot réservé de `stop`."""
        items = []
        while True:
            self.skip_newlines()
            t = self.peek()
            if t.kind == "EOF" or (t.kind == "WORD" and t.value in stop):
                break
            andor = self.parse_andor()
            background = False
            t = self.peek()
            if t.kind == "OP" and t.value == ";":
                self.next()
            elif t.kind == "OP" and t.value == "&":
                self.next()
                background = True
            elif t.kind == "NEWLINE":
                self.next()
            elif t.kind == "EOF" or (t.kind == "WORD" and t.value in stop):
                pass
            else:
                self.error_near(t)
            items.append((andor, background))
        return ListNode(items)

    def parse_andor(self):
        node = AndOr(self.parse_pipeline())
        while self.is_op("&&", "||"):
            op = self.next().value
            self.skip_newlines()
            node.rest.append((op, self.parse_pipeline()))
        return node

    def parse_pipeline(self):
        negate = False
        if self.is_word("!"):
            self.next()
            negate = True
        cmds = [self.parse_command()]
        while self.is_op("->"):
            self.next()
            self.skip_newlines()
            cmds.append(self.parse_command())
        return Pipeline(cmds, negate)

    def parse_command(self):
        if self.is_word("if"):
            node = self.parse_if()
        elif self.is_word("for"):
            node = self.parse_for()
        elif self.is_word("while", "until"):
            node = self.parse_while()
        else:
            return self.parse_simple()
        # redirections possibles après une structure : « done > out.txt »
        while self.is_op(*REDIR_OPS):
            node.redirs.append(self.parse_redir())
        return node

    def parse_redir(self):
        op = self.next().value
        if op in NO_TARGET_REDIRS:
            return (op, None)
        t = self.peek()
        if t.kind != "WORD":
            self.error_near(t)
        return (op, self.next().value)

    def parse_simple(self):
        cmd = Simple(words=[])
        while True:
            t = self.peek()
            if t.kind == "WORD":
                if not cmd.words and ASSIGN_RE.match(t.value):
                    name, value = t.value.split("=", 1)
                    cmd.assigns.append((name, value))
                else:
                    cmd.words.append(t.value)
                self.next()
            elif t.kind == "OP" and t.value in REDIR_OPS:
                cmd.redirs.append(self.parse_redir())
            else:
                break
        if not (cmd.words or cmd.redirs or cmd.assigns):
            self.error_near(self.peek())
        return cmd

    def parse_if(self):
        self.next()                                   # 'if'
        clauses = []
        cond = self.parse_list(stop=("then",))
        self.expect_word("then")
        body = self.parse_list(stop=("elif", "else", "fi"))
        clauses.append((cond, body))
        else_body = None
        while True:
            if self.is_word("elif"):
                self.next()
                cond = self.parse_list(stop=("then",))
                self.expect_word("then")
                body = self.parse_list(stop=("elif", "else", "fi"))
                clauses.append((cond, body))
            elif self.is_word("else"):
                self.next()
                else_body = self.parse_list(stop=("fi",))
            else:
                break
        self.expect_word("fi")
        return If(clauses, else_body)

    def parse_for(self):
        self.next()                                   # 'for'
        t = self.peek()
        if t.kind == "EOF":
            raise IncompleteInput("nom de variable attendu")
        if t.kind != "WORD" or not NAME_RE.match(t.value):
            raise ShellSyntaxError(f"for : nom de variable invalide '{t.value}'")
        var = self.next().value
        words = None
        self.skip_newlines()
        if self.is_word("in"):
            self.next()
            words = []
            while self.peek().kind == "WORD":
                words.append(self.next().value)
        # séparateurs avant 'do'
        while self.is_op(";") or self.peek().kind == "NEWLINE":
            self.next()
        self.expect_word("do")
        body = self.parse_list(stop=("done",))
        self.expect_word("done")
        return For(var, words, body)

    def parse_while(self):
        until = self.next().value == "until"
        cond = self.parse_list(stop=("do",))
        self.expect_word("do")
        body = self.parse_list(stop=("done",))
        self.expect_word("done")
        return While(cond, body, until)
