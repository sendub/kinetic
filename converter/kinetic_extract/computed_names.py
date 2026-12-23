"""The label names a computed jump or call makes, read from the scripts
(docs/plan.md Phase 68 item 16d; docs/extracting.md, "Computed targets").

`jump expression X`, `call expression X`, `$ renpy.jump(X)` and `$
renpy.call(X)` name their label when the game runs. Two forms say which
labels, and in what order, without running it:

- **A list's entries.** `DAYS[n - 1]['label']`, with `DAYS` a list (or a
  dict) written in the script: every entry's `'label'`, in the list's
  order. `DAYS[n]` names the entries of a list of names, and
  `DAYS.get(...)`, `entry.get('label')` and an entry kept in a variable
  first (`$ day = DAYS[n]`) are read too.
- **A format string.** `"part_{}".format(n)`, `"part_%d" % n` or
  `f"part_{n}"`, with `n` a variable: a name for each literal value the
  script gives `n` (`$ n = 2`, `default n = 0`, a button's
  `SetVariable("n", 3)`), in the order it gives them. A counter (`$ n +=
  1`) counts on from each of those while the name it makes is a label,
  and its names come in counting order.

A variable between (`$ lbl = DAYS[n]['label']`, then `$ renpy.call(lbl)`)
is followed through its assignments in the site's own label and outside
every label. Only names the scripts define as labels count. A name made
from an object's attribute, a function's result, or two variables is not
read: nothing in the script says which it is, or when.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Container
from typing import Any

from . import values
from .parser import FileParse

_DEPTH = 4       # variables followed one from another
_COUNT_MAX = 1000   # values of one variable tried


def expression(statement: str) -> str | None:
    """A computed jump's or call's expression (`jump expression X`,
    `call expression X pass (a)`, `$ renpy.jump(X)`), None when none can
    be read."""
    text = re.sub(r"\s+from\s+\w+\s*$", "", statement.strip())
    m = re.match(r"(?:jump|call)\s+expression\s+(.*)$", text)
    if m:
        expr = re.sub(r"\s+pass\s*\(.*\)\s*$", "", m.group(1)).strip()
        return expr if values.parse_expr(expr) is not None else None
    m = re.match(r"\$?\s*(renpy\.\w+)\s*\((.*)\)\s*$", text, re.S)
    if m is None:
        return None
    node = values.parse_expr(f"f({m.group(2)})")
    if not isinstance(node, ast.Call) or not node.args:
        label = next((k.value for k in getattr(node, "keywords", [])
                      if k.arg == "label"), None)
        return ast.unparse(label) if label is not None else None
    return ast.unparse(node.args[0])


class ComputedNames:
    """The names computed jumps and calls make in a project (module
    doc): ``parses`` its scripts, ``labels`` the labels they define."""

    def __init__(self, parses: list[FileParse], labels: Container[str]
                 ) -> None:
        self.labels = labels
        # Variable -> (scope, expression) of each assignment, in script
        # order, and the literal steps `+=` and `-=` move it by.
        self.assigned: dict[str, list[tuple[str | None, str]]] = {}
        self.steps: dict[str, set[int]] = {}
        for parsed in parses:
            for var, scope, value in parsed.assignments:
                self.assigned.setdefault(var, []).append((scope, value))
            for a in parsed.assignment_scan:
                if a.op in ("+=", "-="):
                    step = _constant(a.value)
                    if type(step) is int and step:
                        self.steps.setdefault(a.var, set()).add(
                            step if a.op == "+=" else -step)

    def of(self, statement: str, scope: str | None) -> list[str]:
        """The labels the computed jump or call ``statement``, in the
        global label ``scope``, names by one of the forms read, in the
        script's order; none for any other."""
        text = expression(statement)
        if text is None:
            return []
        names = self._names(values.parse_expr(text), scope, 0)
        return [n for n in dict.fromkeys(names) if n in self.labels]

    def _names(self, node: ast.AST | None, scope: str | None, depth: int
               ) -> list[str]:
        if node is None or depth > _DEPTH:
            return []
        if isinstance(node, ast.Name):
            return [name for value in self._set_to(node.id, scope)
                    for name in self._names(value, scope, depth + 1)]
        if _is_format(node):
            return self._formatted(node)
        return [text for entry in self._entries(node, scope, depth)
                if (text := _text(entry)) is not None]

    def _set_to(self, var: str, scope: str | None) -> list[ast.AST]:
        """The expressions ``var`` is set to in the label ``scope`` and
        outside every label, one that reads itself (`x = p + x`) left
        out."""
        out = []
        for where, value in self.assigned.get(var, []):
            node = values.parse_expr(value) \
                if where is None or where == scope else None
            if node is not None and var not in values.names_read(node):
                out.append(node)
        return out

    # -- a list's entries --------------------------------------------------

    def _entries(self, node: ast.AST, scope: str | None, depth: int
                 ) -> list[ast.AST]:
        """The expressions one item of a list or dict written in the
        script can be: ``node`` takes it (`DAYS[n]`, `DAYS[n]['label']`),
        or is a variable set to one."""
        if depth > _DEPTH:
            return []
        if isinstance(node, ast.Name):
            return [entry for value in self._set_to(node.id, scope)
                    for entry in self._entries(value, scope, depth + 1)]
        taken = _taken(node)
        if taken is None:
            return []
        held, key = taken
        if isinstance(held, ast.Name):
            tables = [value for value in self._set_to(held.id, scope)
                      if isinstance(value, (ast.List, ast.Tuple, ast.Dict))]
        else:
            tables = []
        # The table itself, else an entry of one: `DAYS[n]['label']`.
        tables = tables or self._entries(held, scope, depth + 1)
        return [entry for table in tables for entry in _items(table, key)]

    # -- a format string ---------------------------------------------------

    def _formatted(self, node: ast.AST) -> list[str]:
        """The labels a format string makes with the values of the one
        variable it reads."""
        names = values.names_read(node)
        var = next(iter(names)) if len(names) == 1 else ""
        if not var.isidentifier():
            return []

        def made(value: Any) -> str | None:
            text = values.evaluate(node, lambda _name: value)
            return text if isinstance(text, str) and text in self.labels \
                else None

        given: list[Any] = []
        for _scope, text in self.assigned.get(var, []):
            value = _constant(text)
            if type(value) in (int, str) and value not in given:
                given.append(value)
        steps = self.steps.get(var, set())
        if steps:
            numbers = [v for v in given if type(v) is int]
            for value in numbers:   # grows as it is read
                for step in steps:
                    ahead = value + step
                    if ahead not in numbers and len(numbers) < _COUNT_MAX \
                            and made(ahead) is not None:
                        numbers.append(ahead)
            given = sorted(numbers, reverse=max(steps) < 0) \
                + [v for v in given if type(v) is not int]
        return [name for v in given if (name := made(v)) is not None]


def _constant(text: str) -> Any:
    """A literal's value, None for any other expression."""
    node = values.parse_expr(text)
    try:
        return ast.literal_eval(node) if node is not None else None
    except (ValueError, TypeError, SyntaxError, MemoryError,
            RecursionError):
        return None


def _text(node: ast.AST) -> str | None:
    return node.value if isinstance(node, ast.Constant) \
        and isinstance(node.value, str) else None


def _is_format(node: ast.AST) -> bool:
    """Whether ``node`` fills a string literal (`"a_{}".format(n)`,
    `"a_%d" % n`, `f"a_{n}"`)."""
    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        return _text(node.left) is not None
    return isinstance(node, ast.Call) \
        and isinstance(node.func, ast.Attribute) \
        and node.func.attr == "format" and _text(node.func.value) is not None


def _taken(node: ast.AST) -> tuple[ast.AST, ast.AST] | None:
    """What ``node`` takes an item from and the key it takes (`x[k]`,
    `x.get(k)`), None for any other expression."""
    if isinstance(node, ast.Subscript) \
            and not isinstance(node.slice, ast.Slice):
        return node.value, node.slice
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
            and node.func.attr == "get" and node.args:
        return node.func.value, node.args[0]
    return None


def _items(table: ast.AST, key: ast.AST) -> list[ast.AST]:
    """The items of a list or dict written out that ``key`` takes: the
    one a literal key names, every one for a key worked out as the game
    runs."""
    fixed = isinstance(key, ast.Constant)
    if isinstance(table, (ast.List, ast.Tuple)):
        if not fixed:
            return list(table.elts)
        at = key.value
        return [table.elts[at]] if type(at) is int \
            and at < len(table.elts) else []
    if isinstance(table, ast.Dict):
        return [value for k, value in zip(table.keys, table.values)
                if not fixed or isinstance(k, ast.Constant)
                and k.value == key.value]
    return []
