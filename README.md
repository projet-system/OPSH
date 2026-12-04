
# OPSH — Python Mini-Shell

Projet du module **Systèmes d'Exploitation — UIR / ESIN**.

OPSH est un mini-shell développé en Python qui reproduit plusieurs mécanismes d'un interpréteur de commandes Unix. Il permet d'exécuter des commandes, de gérer les processus, d'utiliser des pipes et des redirections, ainsi que de manipuler les variables et les scripts shell.

Le projet utilise les appels système Unix tels que `fork()`, `execvp()`, `waitpid()`, `pipe()` et `dup2()`.

## 1. Prérequis

- Linux ou environnement Unix compatible.
- Python 3.9 ou version supérieure.
- Aucune bibliothèque Python externe nécessaire.

## 2. Installation et lancement

Cloner le dépôt :

```bash
git clone https://github.com/projet-system/OPSH.git
cd OPSH
```

Lancer le shell interactif :

```bash
./opsh
```

Le prompt suivant apparaît :

```text
opsh>
```

Pour quitter :

```bash
quit
```

## 3. Commandes disponibles

| Commande Bash | Commande OPSH | Description |
|---|---|---|
| `cd` | `go` | Changer de répertoire |
| `exit` | `quit` | Quitter le shell |
| `pwd` | `path` | Afficher le répertoire courant |
| `echo` | `say` | Afficher du texte |
| `help` | `info` | Afficher l'aide |
| `history` | `past` | Consulter l'historique |
| `ls` | `list` | Lister les fichiers |
| `cat` | `show` | Afficher un fichier |
| `cp` | `copy` | Copier un fichier |
| `mv` | `move` | Déplacer un fichier |
| `rm` | `del` | Supprimer un fichier |
| `mkdir` | `newdir` | Créer un répertoire |
| `touch` | `newfile` | Créer un fichier |

Autres commandes internes :

`export`, `unset`, `alias`, `unalias`, `osinfo`, `jobs`, `fg`, `bg`, `wait`, `source`, `read`, `true`, `false`, `break`, `continue`.

## 4. Fonctionnalités principales

### 4.1 Exécution des commandes

- Interpréteur interactif avec prompt `opsh>`.
- Analyse lexicale et syntaxique des commandes.
- Exécution des programmes externes avec `fork()` et `execvp()`.
- Gestion des commandes internes (builtins).

### 4.2 Redirections et pipes

Redirections :

- `>` : redirection de la sortie.
- `>>` : ajout à un fichier.
- `<` : redirection de l'entrée.
- `2>` et `2>>` : redirection de la sortie d'erreur.
- `&>` : redirection de stdout et stderr.
- `2>&1` : redirection de stderr vers stdout.

Les pipes utilisent l'opérateur `->` :

```bash
say hello -> wc -c
```

### 4.3 Gestion des processus et des tâches (Job Control)

OPSH prend en charge la gestion des tâches en arrière-plan et au premier plan.

Commandes disponibles :

- `jobs` : afficher les tâches.
- `bg` : reprendre une tâche en arrière-plan.
- `fg` : reprendre une tâche au premier plan.
- `&` : lancer une commande en arrière-plan.

Gestion des signaux :

- `Ctrl+C` (`SIGINT`) : interrompre la commande au premier plan.
- `Ctrl+Z` (`SIGTSTP`) : suspendre la commande au premier plan.
- `SIGCHLD` : détecter les changements d'état des processus enfants.

Les scénarios de suspension, de reprise au premier plan et en arrière-plan ont été testés manuellement.

### 4.4 Variables et expansions

Le shell prend en charge :

- `$VAR` et `${VAR}`.
- `${VAR:-défaut}`.
- `${#VAR}`.
- `$?`, `$!`, `$$`.
- `$#`, `$0` à `$9`, `$@`.
- `VAR=x cmd`.
- `$(...)` et les substitutions arithmétiques `$((...))`.
- Expansion de `~` et globbing.

### 4.5 Structures de contrôle et scripts

Structures documentées :

- `if`, `elif`, `else`.
- `for`, `while`, `until`.
- `break` et `continue`.
- Commentaires commençant par `#`.

Autres fonctionnalités :

- Fichier de configuration `~/.opshrc`.
- Historique persistant `~/.opsh_history`.
- Complétion avec la touche Tab.
- Opérateurs `;`, `&&` et `||`.

## 5. Exemples d'utilisation

```bash
opsh> list
opsh> go ..
opsh> path
opsh> say Bonjour
opsh> say Bonjour > resultat.txt
opsh> show resultat.txt
opsh> show resultat.txt -> wc -l
opsh> sleep 10 &
opsh> jobs
```

Exemple de gestion d'une tâche :

```bash
opsh> sleep 30
```

Appuyer sur `Ctrl+Z` pour suspendre la tâche, puis :

```bash
opsh> jobs
opsh> bg %1
opsh> jobs
opsh> fg %1
```

Appuyer sur `Ctrl+C` pour interrompre la commande au premier plan.

## 6. Architecture du projet

```text
OPSH/
├── opsh
├── opshlib/
│   ├── __init__.py
│   ├── lexer.py
│   ├── parser.py
│   ├── repl.py
│   ├── builtins.py
│   ├── redirect.py
│   ├── executor.py
│   ├── jobs.py
│   ├── expand.py
│   ├── control.py
│   ├── errors.py
│   └── shell.py
├── code/
│   ├── __init__.py
│   ├── pipes.py
│   └── redirections.py
└── README.md
```

### Rôle des modules principaux

| Module | Responsabilité |
|---|---|
| `opsh` | Point d'entrée du programme |
| `lexer.py` | Découpage des commandes en tokens |
| `parser.py` | Analyse syntaxique |
| `repl.py` | Boucle interactive et historique |
| `builtins.py` | Commandes internes |
| `executor.py` | Exécution des commandes et pipelines |
| `jobs.py` | Gestion des processus et des tâches |
| `redirect.py` | Gestion des redirections |
| `expand.py` | Expansion des variables et expressions |
| `control.py` | Structures de contrôle |
| `shell.py` | Coordination des modules |
| `errors.py` | Gestion des erreurs |

## 7. Limites connues

Certaines fonctionnalités avancées de Bash ne sont pas prises en charge, notamment les fonctions shell, les sous-shells `( ... )`, les here-documents `<<` et la structure `case`.

Le globbing est limité aux motifs `*`, `?` et `[...]`.

---

**Projet OPSH — Systèmes d'Exploitation — UIR / ESIN**
