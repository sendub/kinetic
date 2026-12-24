"""Movies a game's own Python registers as images (docs/plan.md Phase 68
item 16f; docs/extracting.md, "Movies registered in Python").

A game may name its movies in a loop over its files, not one by one::

    init python:
        for fn in renpy.list_files():
            if fn.startswith("videos/") and fn.endswith(".webm"):
                name = os.path.splitext(os.path.basename(fn))[0]
                renpy.image(name, Movie(play=fn, loop=False))

``find`` runs such code with kinetic_extract.py_reading's Interpreter
(no game code runs) over the project's own file list, and answers what
each `renpy.image(name, Movie(...))` call it makes defines, as the parser
stores an `image name = Movie(...)` statement. Read: the statements of
`python:` blocks (`init python`, `python early`, a label's) that make
such a call, or call a function of the game's that does, with the plain
values the block's own assignments give before them. A movie whose name
or file the reading does not work out is left out: the picture index
(kinetic_extract.images) still finds a file of the name.
"""

from __future__ import annotations

import ast
import posixpath
import re
import warnings
from typing import Any, Callable

from . import py_reading
from .py_reading import (UNKNOWN, Def, Interpreter, Raised, Unreadable,
                         dotted)

_BLOCK_RE = re.compile(
    r"^([ \t]*)(?:init(?:[ \t]+-?\d+)?[ \t]+)?python\b[^\"'#:]*:[ \t]*(?:#.*)?$")
_IMAGE = "renpy.image"
_MOVIE_RE = re.compile(r"(?:\w+\.)*Movie")
# AST nodes read per file a loop goes over.
_STEPS_PER_FILE = 500


class _Movie:
    """What a `Movie(...)` call gives: the call written with its values,
    an argument the reading does not know left out."""

    def __init__(self, args: tuple[Any, ...], kwargs: dict[str, Any]
                 ) -> None:
        self.play = kwargs.get("play")
        known = {k: v for k, v in kwargs.items() if _plain(v)}
        self.text = "Movie(" + ", ".join(
            [*(repr(a) for a in args if _plain(a)),
             *(f"{k}={v!r}" for k, v in known.items())]) + ")"


def _plain(value: Any) -> bool:
    if isinstance(value, (tuple, list)):
        return all(map(_plain, value))
    return value is None or isinstance(value, (str, int, float))


def find(texts: list[tuple[str, str]], files: Callable[[], list[str]]
         ) -> dict[str, tuple[str, str]]:
    """Image name -> ``("expr", "Movie(play='...', ...)")`` for each movie
    the scripts' Python registers under a name it works out. ``files``
    lists the game's files as `renpy.list_files()` does; called only when
    a script registers a movie so."""
    if not any("renpy.image" in text and "Movie" in text
               for _rel, text in texts):
        return {}
    functions = py_reading.defs(texts)
    registering = {name for name in functions if any(
        _registers(d.node) for d in py_reading.closure(functions, name))}
    blocks = [block for _rel, text in texts if "renpy.image" in text
              or any(name in text for name in registering)
              for block in _blocks(text)
              if any(_makes(stmt, registering) for stmt in block)]
    if not blocks:
        return {}
    listed = sorted(files())
    found: dict[str, tuple[str, str]] = {}
    for block in blocks:
        _run(block, registering, functions, listed, found)
    return found


def _registers(node: ast.AST) -> bool:
    """Whether ``node``'s own code registers an image and makes a Movie."""
    names = [dotted(n.func) or "" for n in ast.walk(node)
             if isinstance(n, ast.Call)]
    return _IMAGE in names and any(map(_MOVIE_RE.fullmatch, names))


def _makes(stmt: ast.stmt, registering: set[str]) -> bool:
    if isinstance(stmt, (ast.FunctionDef, ast.ClassDef)):
        return False
    return _registers(stmt) or any(
        isinstance(n, ast.Call) and dotted(n.func) in registering
        for n in ast.walk(stmt))


def _blocks(text: str) -> list[list[ast.stmt]]:
    """The statements of each `python:` block of a script, a block that
    is not Python left out."""
    lines = text.splitlines()
    out: list[list[ast.stmt]] = []
    k = 0
    while k < len(lines):
        m = _BLOCK_RE.match(lines[k])
        k += 1
        if m is None:
            continue
        start = k
        while k < len(lines) and (
                not lines[k].strip() or len(lines[k])
                - len(lines[k].lstrip(" \t")) > len(m.group(1))):
            k += 1
        body = lines[start:k]
        indents = [len(line) - len(line.lstrip(" \t")) for line in body
                   if line.strip() and not line.lstrip().startswith("#")]
        code = "\n".join(line[min(indents, default=0):] for line in body)
        for attempt in (code, py_reading._py3(code)):
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    out.append(ast.parse(attempt).body)
                break
            except (SyntaxError, ValueError, RecursionError):
                continue
    return out


def _run(block: list[ast.stmt], registering: set[str],
         functions: dict[str, Def], listed: list[str],
         found: dict[str, tuple[str, str]]) -> None:
    """Run ``block``'s assignments and the statements that register a
    movie, each on its own, adding what they register to ``found``."""
    have = set(listed)

    def image(name: Any = UNKNOWN, value: Any = UNKNOWN, *_a: Any,
              **_k: Any) -> None:
        words = name if isinstance(name, (tuple, list)) else (name,)
        if isinstance(value, _Movie) and isinstance(value.play, str) \
                and words and all(isinstance(w, str) for w in words):
            said = " ".join(" ".join(words).split())
            if said:
                found[said] = ("expr", value.text)

    def path(function: Callable[..., Any]) -> Callable[..., Any]:
        def call(*args: Any) -> Any:
            if not args or not all(isinstance(a, str) for a in args):
                return UNKNOWN
            return function(*args)
        return call

    def movie(*args: Any, **kwargs: Any) -> _Movie:
        return _Movie(args, kwargs)

    hooks: dict[str, Callable[..., Any]] = {
        _IMAGE: image,
        "renpy.list_files": lambda *_a, **_k: list(listed),
        "renpy.loadable": lambda name=None, *_a, **_k: name in have,
        "renpy.has_image": lambda name=None, *_a, **_k: (
            " ".join(name) if isinstance(name, tuple) else name) in found,
        **{f"{module}.{name}": path(getattr(posixpath, name))
           for module in ("os.path", "path", "posixpath")
           for name in ("basename", "dirname", "splitext", "join",
                        "normpath", "split")},
        **{(dotted(n.func) or ""): movie
           for d in [*block, *(f.node for f in functions.values()
                               if f.name in registering)]
           for n in ast.walk(d) if isinstance(n, ast.Call)
           and _MOVIE_RE.fullmatch(dotted(n.func) or "")},
    }
    values: dict[str, Any] = {}
    names = {n.id for stmt in block for n in ast.walk(stmt)
             if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    for stmt in block:
        if not (isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.AugAssign))
                or _makes(stmt, registering)):
            continue
        node = ast.FunctionDef(
            name="block", args=ast.arguments(
                posonlyargs=[], args=[], kwonlyargs=[], kw_defaults=[],
                defaults=[]),
            body=[stmt], decorator_list=[])
        one = Def("block", [], node, "", 0)
        # The block's names are the store's: seen by what runs after it.
        one.global_names = names
        reading = Interpreter(
            functions, values, hooks=hooks,
            limit=py_reading.STEPS + _STEPS_PER_FILE * len(listed))
        try:
            reading.run(one)
        except (Unreadable, Raised, RecursionError):
            continue
