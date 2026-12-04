import os
import signal
import sys


class Job:

    next_id = 1

    def __init__(self, pgid, pids, text):
        self.id = Job.next_id
        Job.next_id += 1

        self.pgid = pgid
        self.pids = pids
        self.text = text

        self.states = {pid: "running" for pid in pids}
        self.exit_codes = {}
        self.stop_signal = None
        self.reported_state = "Running"

    @property
    def state(self):
        if all(state == "done" for state in self.states.values()):
            return "Done"

        if all(state in ("done", "stopped")
               for state in self.states.values()):
            return "Stopped"

        return "Running"


class JobsMixin:

    def init_jobs(self):
        self.jobs = []
        self.sigchld_received = False

    def setup_signals(self):
        signal.signal(signal.SIGINT, self.sigint_handler)
        signal.signal(signal.SIGCHLD, self.sigchld_handler)

        self.shell_pgid = os.getpgrp()
        self.terminal_fd = sys.stdin.fileno()

        if self.job_control:
            signal.signal(signal.SIGTTIN, signal.SIG_DFL)

            try:
                while os.tcgetpgrp(self.terminal_fd) != self.shell_pgid:
                    os.killpg(self.shell_pgid, signal.SIGTTIN)
            except OSError:
                self.job_control = False

            if self.job_control:
                signal.signal(signal.SIGTSTP, signal.SIG_IGN)
                signal.signal(signal.SIGTTIN, signal.SIG_IGN)
                signal.signal(signal.SIGTTOU, signal.SIG_IGN)
                signal.signal(signal.SIGQUIT, signal.SIG_IGN)

    def sigint_handler(self, signum, frame):
        print()

    def sigchld_handler(self, signum, frame):
        # On signale qu'un enfant a changé d'état.
        # La récupération du processus sera faite par le shell,
        # et non dans le gestionnaire de signal.
        self.sigchld_received = True

    def add_job(self, job):
        self.jobs.append(job)

    def record_status(self, job, pid, status):
        if os.WIFSTOPPED(status):
            job.states[pid] = "stopped"
            job.stop_signal = os.WSTOPSIG(status)

        elif os.WIFEXITED(status):
            job.states[pid] = "done"
            job.exit_codes[pid] = os.WEXITSTATUS(status)

        elif os.WIFSIGNALED(status):
            job.states[pid] = "done"
            job.exit_codes[pid] = 128 + os.WTERMSIG(status)

        elif hasattr(os, "WIFCONTINUED") and os.WIFCONTINUED(status):
            job.states[pid] = "running"

    def wait_foreground(self, job):
        status = 0

        if self.job_control:
            self.give_terminal(job.pgid)

        try:
            if job.state == "Stopped":
                try:
                    os.killpg(job.pgid, signal.SIGCONT)
                except ProcessLookupError:
                    for pid in job.pids:
                        if job.states[pid] != "done":
                            job.states[pid] = "done"
                            job.exit_codes.setdefault(pid, 1)
                else:
                    for pid in job.pids:
                        if job.states[pid] == "stopped":
                            job.states[pid] = "running"
                    job.stop_signal = None

            while job.state == "Running":
                for pid in job.pids:
                    if job.states[pid] != "running":
                        continue

                    while True:
                        try:
                            waited, child_status = os.waitpid(
                                pid, os.WUNTRACED
                            )
                            break
                        except InterruptedError:
                            continue
                        except ChildProcessError:
                            job.states[pid] = "done"
                            job.exit_codes.setdefault(pid, 0)
                            waited = 0
                            break

                    if waited:
                        self.record_status(job, pid, child_status)

                    if job.state == "Stopped":
                        break

            if job.state == "Stopped":
                if job not in self.jobs:
                    self.add_job(job)
                status = 128 + (job.stop_signal or signal.SIGTSTP)
            else:
                status = job.exit_codes.get(job.pids[-1], 0)

        finally:
            self.sigchld_received = False
            if self.job_control:
                self.restore_terminal()

        return status

    def give_terminal(self, pgid):
        try:
            os.tcsetpgrp(self.terminal_fd, pgid)
        except OSError:
            pass

    def restore_terminal(self):
        try:
            os.tcsetpgrp(self.terminal_fd, self.shell_pgid)
        except OSError:
            pass

    def become_child(self):
        # Le groupe de processus est déjà défini dans executor.py.
        pass

    def poll_jobs(self):
        flags = os.WNOHANG | os.WUNTRACED
        if hasattr(os, "WCONTINUED"):
            flags |= os.WCONTINUED

        for job in self.jobs:
            for pid in job.pids:
                if job.states[pid] == "done":
                    continue

                try:
                    waited, status = os.waitpid(pid, flags)
                except InterruptedError:
                    continue
                except ChildProcessError:
                    job.states[pid] = "done"
                    job.exit_codes.setdefault(pid, 0)
                    continue

                if waited:
                    self.record_status(job, waited, status)

        self.sigchld_received = False

    def print_notifications(self):
        self.poll_jobs()

        for job in list(self.jobs):
            if job.state == "Done":
                if job.reported_state != "Done":
                    print(f"[{job.id}] Done\\t{job.text}")
                self.jobs.remove(job)

            elif job.state == "Stopped":
                if job.reported_state != "Stopped":
                    print(f"[{job.id}] Stopped\\t{job.text}")
                    job.reported_state = "Stopped"
