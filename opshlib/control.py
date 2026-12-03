"""
control.py — Structures de contrôle (if, for, while, until)
"""

from .parser import If, For, While
from .errors import BreakLoop, ContinueLoop
from .redirect import redirected


class ControlMixin:

    def run_compound(self, node):
        """Exécute une structure de contrôle."""
        try:
            with redirected(self, node.redirs):
                if isinstance(node, If):
                    return self.run_if(node)

                if isinstance(node, For):
                    return self.run_for(node)

                if isinstance(node, While):
                    return self.run_while(node)

                return 0

        except Exception:
            raise

    def run_if(self, node):
        """Exécute if / elif / else."""
        for condition, body in node.clauses:
            status = self.run_list(condition)

            if status == 0:
                return self.run_list(body)

        if node.else_body is not None:
            return self.run_list(node.else_body)

        return self.last_status

    def run_for(self, node):
        """Exécute une boucle for."""
        if node.words is None:
            values = list(self.positional)
        else:
            values = [self.expand_string(word) for word in node.words]

        self.loop_depth += 1

        try:
            for value in values:
                self.vars[node.var] = value

                try:
                    self.run_list(node.body)

                except ContinueLoop as e:
                    if e.levels > 1:
                        e.levels -= 1
                        raise
                    continue

                except BreakLoop as e:
                    if e.levels > 1:
                        e.levels -= 1
                        raise
                    break

            return self.last_status

        finally:
            self.loop_depth -= 1

    def run_while(self, node):
        """Exécute while ou until."""
        self.loop_depth += 1

        try:
            while True:
                status = self.run_list(node.cond)

                # while : continue si la condition réussit
                # until : continue si la condition échoue
                should_continue = status != 0 if node.until else status == 0

                if not should_continue:
                    break

                try:
                    self.run_list(node.body)

                except ContinueLoop as e:
                    if e.levels > 1:
                        e.levels -= 1
                        raise
                    continue

                except BreakLoop as e:
                    if e.levels > 1:
                        e.levels -= 1
                        raise
                    break

            return self.last_status

        finally:
            self.loop_depth -= 1
