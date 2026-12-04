import os
import re


class ExpansionError(Exception):
    pass


class ExpanderMixin:

    def set_var(self, name, value):
        self.vars[name] = value

    def get_var(self, name):

        if name == "?":
            return str(self.last_status)

        if name == "!":
            return "" if self.last_bg_pid is None else str(self.last_bg_pid)

        if name == "0":
            return self.script_name

        if name.isdigit():

            n = int(name)

            if 1 <= n <= len(self.positional):
                return self.positional[n - 1]

            return ""

        if name in self.vars:
            return str(self.vars[name])

        return os.environ.get(name, "")

    def expand_string(self, text):

        # Expansion arithmetique : $((expression))
        def replace_arithmetic(match):
            expression = match.group(1)

            # Remplacer les variables par leurs valeurs
            def replace_variable(var_match):
                name = var_match.group(1)
                value = self.get_var(name)

                if not value:
                    return "0"

                return value

            expression = re.sub(
                r'\b([A-Za-z_][A-Za-z0-9_]*)\b',
                replace_variable,
                expression
            )

            # Autoriser uniquement les operations arithmetiques simples
            if not re.fullmatch(r'[0-9+\-*/%() <>=!&|]+', expression):
                raise ExpansionError(
                    f"expression arithmetique invalide : {expression}"
                )

            try:
                result = eval(expression, {"__builtins__": {}}, {})
                return str(result)
            except Exception:
                raise ExpansionError(
                    f"expression arithmetique invalide : {expression}"
                )

        text = re.sub(
            r'\$\(\((.*?)\)\)',
            replace_arithmetic,
            text
        )

        # Expansion des variables classiques
        pattern = r"\$\{([^}]+)\}|\$([A-Za-z_][A-Za-z0-9_]*|\?|\!|[0-9]+)"

        def replace(match):
            var = match.group(1) or match.group(2)
            return self.get_var(var)

        return re.sub(pattern, replace, text)

    def expand_words(self, words):

        expanded = []

        for word in words:
            expanded.append(self.expand_string(word))

        return expanded
