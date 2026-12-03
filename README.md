# opsh — Mini-shell en Python

Projet 2 du module **Systèmes d'Exploitation** (UIR/ESIN).
`opsh` est un interpréteur de commandes écrit en Python. Il lit une commande, la découpe, puis la lance avec les vrais appels système Unix (`fork`, `execvp`, `waitpid`, `pipe`, `dup2`, signaux). Il reprend les mécanismes de Bash avec des commandes renommées et un pipe qui s'écrit `->`.

## Installation et lancement

Il faut Linux (ou macOS) et Python ≥ 3.9. Aucune bibliothèque externe.

```bash
git clone <url-du-depot> && cd <depot>
chmod +x code/opsh
./code/opsh                          # mode interactif
./code/opsh code/examples/demo.opsh Alice Bob   # mode script
./code/opsh -c 'say hello -> wc -c'  # une seule commande
python3 code/tests/run_tests.py      # tests automatiques
```

Optionnel : `cp code/examples/opshrc.example ~/.opshrc` (exécuté au démarrage).

## Commandes

| Bash | opsh | Type |
|---|---|---|
| `cd` | `go` | builtin |
| `exit` | `quit` | builtin |
| `pwd` | `path` | builtin |
| `echo` | `say` | builtin |
| `help` | `info` | builtin |
| `history` | `past` | builtin |
| — | `osinfo` | builtin |
| `ls` / `cat` / `cp` / `mv` / `rm` / `mkdir` / `touch` | `list` / `show` / `copy` / `move` / `del` / `newdir` / `newfile` | alias → programme externe |
| `\|` | `->` | pipe |

Autres builtins : `export`, `unset`, `alias`, `unalias`, `jobs`, `fg`, `bg`, `wait`, `source` (`.`), `read`, `true`, `false`, `break`, `continue`.

## Fonctionnalités (jalons du sujet)

1. **REPL** : prompt `opsh>`, lexer + parser, exécution par `os.fork()` + `os.execvp()`. Une saisie incomplète (`if` sans `fi`, guillemet ouvert) affiche le prompt de continuation `>`.
2. **Builtins et alias** de la table ; **redirections** `>`, `>>`, `<`, `2>`, `2>>`, `&>`, `2>&1`.
3. **Pipes** `->` (n commandes), **arrière-plan** `&`, **signaux** : Ctrl-C (`SIGINT`) n'interrompt que la commande au premier plan, et `SIGCHLD` récolte les tâches de fond (pas de zombies). Opérateurs `;`, `&&` et `||`.
4. **Variables** : `$VAR`, `${VAR}`, `${VAR:-défaut}`, `${#VAR}`, `export`, `$?`, `$!`, `$$`, `$#`, `$0..$9`, `$@`, `VAR=x cmd`.
5. **Substitution** `$(...)` et `` `...` ``, arithmétique `$((...))`, `~/.opshrc`, historique persistant (`~/.opsh_history`, `past`, `!!`, `!n`), **complétion Tab** (commandes puis fichiers).
6. **Mode script** `opsh script.opsh` avec `if/elif/else`, `for`, `while`, `until`, `break`, `continue`, commentaires `#`. Option : **job control** `jobs`, `fg`, `bg` et Ctrl-Z.

## Démo de soutenance

```
opsh> list
opsh> go ..
opsh> path
opsh> say hello > f.txt
opsh> show f.txt
opsh> show f.txt -> wc -l
opsh> sleep 10 &
opsh> ps
opsh> osinfo
```

## Architecture

```
code/
├── opsh                  point d'entrée (interactif / script / -c)
├── opshlib/
│   ├── lexer.py          texte → tokens (mots, ->, >, &, ;, ...)
│   ├── parser.py         tokens → arbre (Simple, Pipeline, AndOr, If, For, While)
│   ├── repl.py           boucle, prompt, historique, complétion, .opshrc
│   ├── builtins.py       go, quit, path, say, info, past, osinfo, export, alias...
│   ├── redirect.py       open + dup2 sur les descripteurs 0/1/2
│   ├── executor.py       fork / execvp / waitpid, pipes
│   ├── jobs.py           arrière-plan, SIGCHLD, SIGINT, jobs/fg/bg
│   ├── expand.py         $VAR, $(...), $((...)), ~, *, guillemets
│   ├── control.py        if / for / while / until
│   ├── errors.py         exceptions internes
│   └── shell.py          classe Shell qui assemble tous les modules
├── examples/             demo.opsh, opshrc.example
└── tests/run_tests.py    tests automatiques (un par fonctionnalité)
```

Le chemin d'une commande : `repl.py` lit la ligne → `lexer.py` la découpe → `parser.py` construit l'arbre → `executor.py` le parcourt. Pour chaque commande simple, `expand.py` développe les mots. Un builtin s'exécute dans le shell, avec `redirect.py` qui sauvegarde puis restaure les descripteurs. Un programme externe est lancé par `fork` + `execvp`.

## Limites connues

Pas de fonctions shell, de sous-shells `( ... )`, de here-documents `<<`, ni de `case`. Le globbing ne gère que `* ? [...]`.
