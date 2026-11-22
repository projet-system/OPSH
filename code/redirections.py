
import subprocess


def redirect_output(command, filename):
    """Redirige la sortie standard vers un fichier (>)."""

    with open(filename, "w") as file:
        subprocess.run(command, stdout=file)


def redirect_append(command, filename):
    """Ajoute la sortie standard à la fin d'un fichier (>>)."""

    with open(filename, "a") as file:
        subprocess.run(command, stdout=file)


def redirect_input(command, filename):
    """Utilise un fichier comme entrée standard (<)."""

    with open(filename, "r") as file:
        subprocess.run(command, stdin=file)
