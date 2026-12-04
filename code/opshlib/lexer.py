"""
lexer.py — Analyse lexicale (Membre 1)
=====================================

Transforme une chaîne de caractères en une liste de *tokens* :

    say "bonjour $USER" > f.txt -> wc -l &
    └──┘ └────────────┘ ┘ └───┘ └┘ └┘ └┘ ┘
    WORD     WORD       OP WORD OP WORD WORD OP

Principe : on lit caractère par caractère. On garde les mots *bruts*
(guillemets compris) : c'est le module expand.py qui retirera les guillemets
et fera les substitutions ($VAR, $(...), ...). Le lexer doit seulement savoir
où un mot commence et se termine.

Particularité d'opsh : le pipe s'écrit  ->  (et non  | ).
"""

from dataclasses import dataclass


class IncompleteInput(Exception):
    """L'entrée n'est pas terminée (guillemet non fermé, 'if' sans 'fi'...).
    Le REPL affiche alors un prompt de continuation '> '."""


class ShellSyntaxError(Exception):
    """Vraie erreur de syntaxe (ex. 'fi' tout seul)."""


@dataclass
class Token:
    kind: str    # 'WORD', 'OP', 'NEWLINE' ou 'EOF'
    value: str

    def __repr__(self):
        return f"{self.kind}({self.value!r})"


# Opérateurs, du plus long au plus court (on cherche toujours le plus long).
# Les opérateurs commençant par un chiffre (2>, 2>>, 2>&1) ne sont reconnus
# qu'au début d'un mot :  « echo a2>b »  n'est pas une redirection de fd 2.
OPERATORS = [
    "2>&1", "1>&2", "2>>",
    ">&2", "&>", "2>", ">>", "->", "&&", "||",
    ">", "<", "&", ";", "|",
]


def tokenize(text):
    """Découpe `text` en tokens. Lève IncompleteInput si l'entrée est coupée."""
    tokens = []
    i = 0
    n = len(text)
    word = []          # caractères du mot en cours (forme brute)

    def end_word():
        if word:
            tokens.append(Token("WORD", "".join(word)))
            word.clear()

    while i < n:
        c = text[i]

        # --- continuation de ligne : backslash + retour à la ligne ---------
        if c == "\\" and i + 1 < n and text[i + 1] == "\n":
            i += 2
            continue

        # --- séparateurs --------------------------------------------------
        if c in " \t":
            end_word()
            i += 1
            continue
        if c == "\n":
            end_word()
            tokens.append(Token("NEWLINE", "\n"))
            i += 1
            continue

        # --- commentaire : '#' au début d'un mot ---------------------------
        if c == "#" and not word:
            while i < n and text[i] != "\n":
                i += 1
            continue

        # --- opérateurs ---------------------------------------------------
        op = _match_operator(text, i, at_word_start=not word)
        if op:
            end_word()
            tokens.append(Token("OP", op))
            i += len(op)
            continue

        # --- échappement hors guillemets ----------------------------------
        if c == "\\":
            if i + 1 >= n:
                raise IncompleteInput("backslash final")
            word.append(text[i:i + 2])
            i += 2
            continue

        # --- guillemets simples : tout est littéral jusqu'au prochain ' ---
        if c == "'":
            j = text.find("'", i + 1)
            if j == -1:
                raise IncompleteInput("guillemet simple non fermé")
            word.append(text[i:j + 1])
            i = j + 1
            continue

        # --- guillemets doubles -------------------------------------------
        if c == '"':
            j = _scan_double_quotes(text, i)
            word.append(text[i:j])
            i = j
            continue

        # --- substitution de commande $( ... ) et arithmétique $(( ... )) -
        if c == "$" and i + 1 < n and text[i + 1] == "(":
            j = _scan_parens(text, i + 1)
            word.append(text[i:j])
            i = j
            continue

        # --- ${VAR} --------------------------------------------------------
        if c == "$" and i + 1 < n and text[i + 1] == "{":
            j = text.find("}", i)
            if j == -1:
                raise IncompleteInput("accolade non fermée")
            word.append(text[i:j + 1])
            i = j + 1
            continue

        # --- backticks `...` ---------------------------------------------
        if c == "`":
            j = text.find("`", i + 1)
            if j == -1:
                raise IncompleteInput("backtick non fermé")
            word.append(text[i:j + 1])
            i = j + 1
            continue

        # --- caractère ordinaire -----------------------------------------
        word.append(c)
        i += 1

    end_word()
    tokens.append(Token("EOF", ""))
    return tokens


def _match_operator(text, i, at_word_start):
    for op in OPERATORS:
        if text.startswith(op, i):
            if op[0].isdigit() and not at_word_start:
                continue
            return op
    return None


def _scan_double_quotes(text, i):
    """Renvoie l'indice juste après le " fermant (i pointe sur le " ouvrant)."""
    j = i + 1
    n = len(text)
    while j < n:
        c = text[j]
        if c == "\\":
            j += 2
            continue
        if c == '"':
            return j + 1
        if c == "$" and j + 1 < n and text[j + 1] == "(":
            j = _scan_parens(text, j + 1)
            continue
        if c == "`":
            k = text.find("`", j + 1)
            if k == -1:
                raise IncompleteInput("backtick non fermé")
            j = k + 1
            continue
        j += 1
    raise IncompleteInput("guillemet double non fermé")


def _scan_parens(text, i):
    """i pointe sur '(' ; renvoie l'indice après la ')' correspondante.
    On compte la profondeur pour gérer $( $( ) ) et $(( 1 + (2) ))."""
    depth = 0
    j = i
    n = len(text)
    while j < n:
        c = text[j]
        if c == "\\":
            j += 2
            continue
        if c == "'":
            k = text.find("'", j + 1)
            if k == -1:
                raise IncompleteInput("guillemet simple non fermé")
            j = k + 1
            continue
        if c == '"':
            j = _scan_double_quotes(text, j)
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    raise IncompleteInput("parenthèse non fermée")
