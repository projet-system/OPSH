import subprocess


def execute_pipe(command1, command2):
    """Envoie la sortie de la première commande vers la deuxième."""

    first_process = subprocess.Popen(
        command1,
        stdout=subprocess.PIPE
    )

    second_process = subprocess.Popen(
        command2,
        stdin=first_process.stdout
    )

    first_process.stdout.close()

    second_process.wait()
    first_process.wait()
