
# OPSH — Python Mini-Shell

Projet du module **Systèmes d'Exploitation — UIR / ESIN**.

OPSH est un mini-shell développé en Python qui reproduit plusieurs mécanismes d'un interpréteur de commandes Unix. Il permet d'exécuter des commandes, de gérer les processus, d'utiliser des pipes et des redirections, ainsi que de manipuler les variables et les scripts shell.

Le projet utilise des appels système Unix tels que `fork()`, `execvp()`, `waitpid()`, `pipe()` et `dup2()`.

## 1. Prérequis

- Linux ou environnement Unix compatible (Ubuntu recommandé).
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

Pour quitter le shell :

```text
quit
```

Exécuter une commande directement :

```bash
./opsh -c "say Bonjour"
```

## 3. Commandes disponibles

### Commandes internes

| Commande OPSH | Équivalent Bash | Description |
|---|---|---|
| `go` | `cd` | Changer de répertoire |
| `quit` | `exit` | Quitter le shell |
| `path` | `pwd` | Afficher le répertoire courant |
| `say` | `echo` | Afficher du texte |
| `info` | `help` | Afficher l'aide |
| `past` | `history` | Consulter l'historique |
| `osinfo` | — | Afficher les informations du module |
| `export` | `export` | Définir une variable d'environnement |
| `unset` | `unset` | Supprimer une variable |
| `alias` | `alias` | Gérer les alias |
| `unalias` | `unalias` | Supprimer un alias |
| `jobs` | `jobs` | Afficher les tâches |
| `fg` | `fg` | Reprendre une tâche au premier plan |
| `bg` | `bg` | Reprendre une tâche en arrière-plan |
| `source` | `source` | Exécuter un script dans le shell courant |
| `read` | `read` | Lire une entrée standard |
| `true` | `true` | Retourner un statut de succès |
| `false` | `false` | Retourner un statut d'échec |
| `break` | `break` | Interrompre une boucle |
| `continue` | `continue` | Passer à l'itération suivante |

### Alias vers les commandes Linux

| Commande OPSH | Commande Linux | Description |
|---|---|---|
| `list` | `ls` | Lister les fichiers |
| `show` | `cat` | Afficher un fichier |
| `copy` | `cp` | Copier un fichier |
| `move` | `mv` | Déplacer un fichier |
| `del` | `rm` | Supprimer un fichier |
| `newdir` | `mkdir` | Créer un répertoire |
| `newfile` | `touch` | Créer un fichier |

## 4. Fonctionnalités principales

### 4.1 Exécution des commandes

- Interpréteur interactif avec le prompt `opsh>`.
- Analyse lexicale et syntaxique des commandes.
- Exécution des programmes externes avec `fork()` et `execvp()`.
- Gestion des commandes internes (builtins).
- Exécution de commandes et de scripts non interactifs.

### 4.2 Redirections et pipes

Redirections prises en charge :

- `>` : redirection de la sortie standard.
- `>>` : ajout à un fichier.
- `<` : redirection de l'entrée standard.
- `2>` et `2>>` : redirection de la sortie d'erreur.
- `&>` : redirection de stdout et stderr.
- `2>&1` : redirection de stderr vers stdout.

Les pipes utilisent l'opérateur `->`.

Exemple :

```bash
say Bonjour -> wc -c
```

### 4.3 Gestion des processus et des tâches (Job Control)

OPSH prend en charge la gestion des tâches au premier plan et en arrière-plan.

Commandes disponibles :

- `jobs` : afficher les tâches.
- `bg` : reprendre une tâche en arrière-plan.
- `fg` : reprendre une tâche au premier plan.
- `&` : lancer une commande en arrière-plan.

Gestion des signaux :

- `Ctrl+C` (`SIGINT`) : interrompre la commande au premier plan.
- `Ctrl+Z` (`SIGTSTP`) : suspendre la commande au premier plan.
- `SIGCHLD` : détecter les changements d'état des processus enfants.

Les scénarios de suspension et de reprise des tâches ont été testés manuellement.

### 4.4 Variables et expansions

Le shell prend en charge :

- Variables d'environnement : `$VAR` et `${VAR}`.
- Variables spéciales : `$?` et `$!`.
- Paramètres positionnels : `$0`, `$1`, `$2`, etc.
- Affectation et exportation de variables avec `export`.
- Expansion des variables dans les commandes et les redirections.

Le lexer reconnaît également les formes de substitution `$(...)`, `$((...))` et les backticks. Leur exécution complète nécessite des vérifications complémentaires.

### 4.5 Structures de contrôle et scripts

Structures de contrôle présentes dans le projet :

- `if`, `elif`, `else`.
- `for`, `while`, `until`.
- `break` et `continue`.
- Commentaires avec `#`.

Autres fonctionnalités :

- Fichier de configuration `~/.opshrc`.
- Historique des commandes dans `~/.opsh_history`.
- Complétion automatique avec la touche Tab.
- Opérateurs de séquencement `;`, `&&` et `||`.

## 5. Exemples d'utilisation

Afficher les fichiers :

```text
opsh> list
```

Afficher le répertoire courant :

```text
opsh> path
```

Afficher un message :

```text
opsh> say Bonjour
```

Effectuer une redirection :

```text
opsh> say Bonjour > resultat.txt
opsh> show resultat.txt
```

Utiliser un pipe :

```text
opsh> say Bonjour -> wc -c
```

Lancer une tâche en arrière-plan :

```text
opsh> sleep 10 &
opsh> jobs
```

Exemple de gestion d'une tâche :

```text
opsh> sleep 30
```

Appuyer sur `Ctrl+Z` pour suspendre la tâche, puis :

```text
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
├── code/
│   ├── __init__.py
│   ├── pipes.py
│   ├── redirections.py
│   └── opshlib/
│       ├── __init__.py
│       ├── lexer.py
│       ├── parser.py
│       ├── repl.py
│       ├── builtins.py
│       ├── redirect.py
│       ├── executor.py
│       ├── jobs.py
│       ├── expand.py
│       ├── control.py
│       ├── errors.py
│       └── shell.py
├── rapport.pdf
└── README.md
```

Le lanceur `opsh` ajoute automatiquement le dossier `code/` au chemin de recherche Python afin de pouvoir importer les modules du paquet `opshlib`.

### Rôle des modules principaux

| Module | Responsabilité |
|---|---|
| `opsh` | Point d'entrée du programme |
| `code/opshlib/lexer.py` | Découpage des commandes en tokens |
| `code/opshlib/parser.py` | Analyse syntaxique |
| `code/opshlib/repl.py` | Boucle interactive, historique et complétion |
| `code/opshlib/builtins.py` | Gestion des commandes internes et alias |
| `code/opshlib/executor.py` | Exécution des commandes et pipelines |
| `code/opshlib/jobs.py` | Gestion des processus et des tâches |
| `code/opshlib/redirect.py` | Gestion des redirections |
| `code/opshlib/expand.py` | Expansion des variables |
| `code/opshlib/control.py` | Exécution des structures de contrôle |
| `code/opshlib/shell.py` | Coordination des modules |
| `code/opshlib/errors.py` | Gestion des erreurs |
| `code/pipes.py` | Module complémentaire consacré aux pipes |
| `code/redirections.py` | Module complémentaire consacré aux redirections |

## 7. Limites connues

Certaines fonctionnalités avancées de Bash ne sont pas entièrement prises en charge ou restent à vérifier, notamment les fonctions shell, les sous-shells `( ... )`, les here-documents `<<` et la structure `case`.

La substitution de commandes, l'expansion arithmétique et le globbing nécessitent également des vérifications complémentaires.

---

**Projet OPSH — Systèmes d'Exploitation — UIR / ESIN**
