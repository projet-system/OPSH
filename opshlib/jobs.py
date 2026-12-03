import os
import signal


class Job:

    next_id = 1

    def __init__(self, pgid, pids, text):

        self.id = Job.next_id
        Job.next_id += 1

        self.pgid = pgid
        self.pids = pids
        self.text = text


class JobsMixin:

    def init_jobs(self):
        self.jobs = []

    def setup_signals(self):

        signal.signal(signal.SIGINT, self.sigint_handler)
        signal.signal(signal.SIGCHLD, self.sigchld_handler)

    def sigint_handler(self, signum, frame):
        print()

    def sigchld_handler(self, signum, frame):

        while True:

            try:

                pid, status = os.waitpid(-1, os.WNOHANG)

                if pid == 0:
                    break

            except ChildProcessError:
                break

    def add_job(self, job):
        self.jobs.append(job)

    def wait_foreground(self, job):

        status = 0

        for pid in job.pids:

            try:
                _, s = os.waitpid(pid, 0)

                if os.WIFEXITED(s):
                    status = os.WEXITSTATUS(s)

                elif os.WIFSIGNALED(s):
                    status = 128 + os.WTERMSIG(s)

            except ChildProcessError:
                pass

        return status

    def give_terminal(self, pgid):
        pass

    def become_child(self):
        pass

    def print_notifications(self):
        pass
