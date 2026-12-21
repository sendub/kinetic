"""A say statement that looks its lines up in a dictionary (docs/plan.md
Phase 68 item 15d; docs/extracting.md, "A say statement that looks lines
up in a dictionary").

Some games replace Ren'Py's say statement with their own
(`renpy.register_statement("", parse=P, execute=E)`) and, at run time,
look each line up in a JSON file of columns per language: the script is
written in one language and the game shows the column of the language
the player picked, English by default. Read as written, such a game
shows the script's language. This module reads the game's own code and
gives the converter the text the game shows:

- **Found** (``find``) when the say statement's execute function E calls,
  in turn, a function that subscripts a store the game loads from a JSON
  file (`D = json.loads(renpy.file("F.json").read())`, directly or
  through a variable holding the read), with a column taken from a
  literal dict of language names (`COLUMNS = {None: 2, "english": 3,
  ...}`, `D[key][COLUMNS[language]]`).
- **The language** is English when the columns name it (the game's
  language is the player's preference), else the game's own
  `config.language`, else the script's own column (`None`).
- **Each line** is read by running the game's parse function P and
  execute function E over it (kinetic_extract.py_reading.Interpreter:
  no game code runs) with that language as `_preferences.language`, the
  file's name as `renpy.get_filename_line` gives it and the game's own
  variables carried from line to line of a file (a speaker remembered
  for the next line's key). What E hands `renpy.say` is the line's text
  when the dictionary had its key; a line it does not have is kept as
  written and counted. A function that fills `[name]` fields from
  `globals()` is taken as giving its text back: the converter fills
  them (docs/extracting.md, "Variables in text").
- **Choices** follow the same lookup when the game's `choice` screen
  calls a looking-up function on a caption, **speakers' names** when its
  `say` screen calls one on the speaker's name, and **values** set from a
  looking-up function's call on a literal (`$ name = F("...")`) always.
- The scripts are rewritten with the text found, line for line, before
  anything reads them (as kinetic_extract.hook_engine rewrites them):
  the say statement's string, the choice's, the Character's name and the
  value's literal, so everything after reads the game's words.
- **Other columns** with a text in them and a known language name (or a
  name `--language-map` gives a tag, the script's own column as `None`)
  become the game's translations (``project_translations``): each walked
  line's text in that column, read again the same way from what
  ``apply`` kept of it (``Found.pending``), and the choices', names' and
  values' (``Found.pending_strings``) in the language's strings table.

What was read goes to the build ledger as ``textDictionary`` (``record``).
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable

from . import py_reading
from .py_reading import (UNKNOWN, Def, Interpreter, Lexer, Raised,
                         Unreadable)
from .renpy_lexer import (STATEMENT_WORDS, encode_say_string, item_text,
                          logical_lines, parse_say)

# The JSON file loaded: `renpy.file("F")`, `renpy.open_file("F")`,
# `renpy.loader.load("F")` or `open(...)` of a literal name.
_FILE_CALLS = frozenset({"renpy.file", "renpy.open_file",
                         "renpy.loader.load", "renpy.exports.file"})
_JSON_CALLS = frozenset({"json.loads", "json.load"})
# Blocks whose lines are no story statements.
_NON_STORY_RE = re.compile(
    r"(?:init\b.*\bpython\b|python\b|screen\b|style\b|transform\b|"
    r"translate\b|layeredimage\b|image\b|testcase\b).*:\s*$")
_MENU_RE = re.compile(r"menu(?:\s+[A-Za-z_]\w*)?\s*(?:\(.*\))?\s*:\s*$")
_CHOICE_RE = re.compile(r"""^(?P<lit>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')"""
                        r"""(?P<rest>\s*(?:\(.*\))?\s*(?:if\b.*)?:\s*)$""")
_ASSIGN_RE = re.compile(r"^(?P<head>(?:\$\s*|(?:define|default)\s+"
                        r"(?:[-+]?\d+\s+)?)(?:store\.|config\.)?"
                        r"[A-Za-z_]\w*\s*=\s*)"
                        r"(?P<call>[A-Za-z_][\w.]*\s*\(.*\))\s*$")
_CHARACTER_RE = re.compile(r"^define\s+(?:[-+]?\d+\s+)?[A-Za-z_][\w.]*\s*="
                           r"\s*(?:Character|DynamicCharacter)\s*\(")
# A text with a letter in it (not only `...` or `?!`).
_WORDS_RE = re.compile(r"[^\W\d_]")
_CONFIG_LANGUAGE_RE = re.compile(
    r"""(?:define\s+|\$\s*|^\s*)config\.(?:default_)?language\s*=\s*"""
    r"""(["'])([^"']*)\1""", re.M)


@dataclass
class Found:
    """The dictionary a say statement looks its lines up in."""

    file: str                     # the JSON file, under game/
    store: str                    # the variable it is loaded into
    columns_var: str
    columns: dict[Any, int]       # language name -> column
    say_parse: str
    say_execute: str
    lookups: list[str]            # functions that subscript the store
    choice: str | None            # the choice screen's looking-up call
    names: str | None             # the say screen's, on a speaker's name
    identity: set[str]            # the game's `[name]` filling
    data: dict[str, Any] = field(repr=False, default_factory=dict)
    functions: dict[str, Def] = field(repr=False, default_factory=dict)
    globals: dict[str, Any] = field(repr=False, default_factory=dict)
    language: Any = None          # the column read as the game's text
    # Per rewritten say statement (`game/x.rpy:12`) what reads it again
    # in another language (apply; translate_lines): its line, where it
    # stands and the game's variables it started with.
    pending: dict[str, tuple[str, tuple[str, int], dict[str, Any]]] = \
        field(default_factory=dict, repr=False)
    # Per rewritten choice, speaker's name and value, by its text in the
    # game's language: the looking-up function, the text it was given,
    # where and the variables (translate_strings).
    pending_strings: dict[str, tuple[str, str, tuple[str, int],
                                     dict[str, Any]]] = \
        field(default_factory=dict, repr=False)
    record: dict[str, Any] = field(default_factory=dict)


def _subscripted(node: ast.AST, name: str) -> list[ast.Subscript]:
    return [n for n in ast.walk(node) if isinstance(n, ast.Subscript)
            and isinstance(n.value, ast.Name) and n.value.id == name]


def _json_file(expr: ast.AST, assigned: dict[str, tuple[str, int, ast.AST]],
               depth: int = 0) -> str | None:
    """The literal file a `json.loads(...)` expression reads, following
    a variable that holds the file's read text."""
    for call in ast.walk(expr):
        if not isinstance(call, ast.Call):
            continue
        name = py_reading.call_name(call)
        if name in _FILE_CALLS or name == "open":
            if call.args and isinstance(call.args[0], ast.Constant) \
                    and isinstance(call.args[0].value, str):
                return call.args[0].value
        if name in _JSON_CALLS and depth < 2:
            for arg in call.args:
                if isinstance(arg, ast.Name) and arg.id in assigned:
                    got = _json_file(assigned[arg.id][2], assigned,
                                     depth + 1)
                    if got is not None:
                        return got
    return None


def _columns(expr: ast.AST) -> dict[Any, int] | None:
    """A literal dict of language names (strings, or None) to column
    numbers, else None."""
    try:
        value = ast.literal_eval(expr)
    except (ValueError, SyntaxError, TypeError):
        return None
    if not isinstance(value, dict) or len(value) < 2:
        return None
    if all((k is None or isinstance(k, str)) and isinstance(v, int)
           and not isinstance(v, bool) for k, v in value.items()):
        return value
    return None


def _screen_text(texts: list[tuple[str, str]], name: str) -> str:
    """The lines of the last `screen NAME` the scripts define."""
    found = ""
    for _rel, text in texts:
        lines = text.replace("\r\n", "\n").split("\n")
        for i, line in enumerate(lines):
            if re.match(rf"\s*screen\s+{name}\s*[(:]", line):
                indent = len(line) - len(line.lstrip())
                body = [line]
                for more in lines[i + 1:]:
                    if more.strip() and not more.lstrip().startswith("#") \
                            and len(more) - len(more.lstrip()) <= indent:
                        break
                    body.append(more)
                found = "\n".join(body)
    return found


def _screen_call(screen: str, lookups: list[str], word: str) -> str | None:
    """The looking-up function a screen calls with ``word`` (`caption`,
    `who`) in its argument, else None."""
    for name in lookups:
        for m in re.finditer(rf"(?<![\w.]){re.escape(name)}\s*\(([^()]*)",
                             screen):
            if re.search(rf"\b{word}", m.group(1)):
                return name
    return None


def find(texts: list[tuple[str, str]],
         read_data: Callable[[str], bytes | None]) -> Found | None:
    """The dictionary the say statement looks lines up in, else None
    (no say statement of the game's own, or it looks nothing up in a
    JSON file). Raises ValueError, its message why, when the shape is
    there but the dictionary cannot be read."""
    regs = py_reading.registrations(texts)
    say = regs.get("")
    if say is None or say.execute is None or say.parse is None:
        return None
    functions = py_reading.defs(texts)
    if say.execute not in functions or say.parse not in functions:
        return None
    assigned = py_reading.module_assignments(texts)
    stores = {name: path for name, (_r, _l, expr) in assigned.items()
              if any(py_reading.call_name(c) in _JSON_CALLS
                     for c in ast.walk(expr))
              and (path := _json_file(expr, assigned)) is not None}
    if not stores:
        return None
    reach = {d.name for d in py_reading.closure(functions, say.execute,
                                                depth=4)}
    for store, path in stores.items():
        lookups = [d.name for d in functions.values()
                   if _subscripted(d.node, store)]
        if not set(lookups) & reach:
            continue
        columns_var = None
        for name in lookups:
            for sub in _subscripted(functions[name].node, store):
                for inner in ast.walk(sub):
                    if isinstance(inner, ast.Subscript) and isinstance(
                            inner.value, ast.Name) \
                            and inner.value.id in assigned \
                            and _columns(assigned[inner.value.id][2]):
                        columns_var = inner.value.id
        if columns_var is None:
            for parent in ast.walk(ast.Module(body=[
                    functions[n].node for n in lookups], type_ignores=[])):
                if isinstance(parent, ast.Subscript) and isinstance(
                        parent.slice, ast.Subscript) and isinstance(
                        parent.slice.value, ast.Name) \
                        and parent.slice.value.id in assigned \
                        and _columns(assigned[parent.slice.value.id][2]):
                    columns_var = parent.slice.value.id
        if columns_var is None:
            raise ValueError(f"its say statement looks lines up in {path}, "
                             "but no literal dict of languages names its "
                             "columns")
        raw = read_data(path)
        if raw is None:
            raise ValueError(f"its say statement looks lines up in {path}, "
                             "which the game does not hold")
        try:
            data = json.loads(raw.decode("utf-8-sig"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise ValueError(f"{path} is not JSON: {exc}") from None
        if not isinstance(data, dict):
            raise ValueError(f"{path} is no JSON object")
        # The game's `[name]` filling, among the functions the say
        # statement and the lookups call.
        near = {d.name for start in [say.execute, *lookups]
                for d in py_reading.closure(functions, start, depth=4)}
        identity = {name for name in near
                    if "globals" in py_reading.calls_in(
                        functions[name].node)}
        choice = _screen_call(_screen_text(texts, "choice"), lookups,
                              "caption")
        names = _screen_call(_screen_text(texts, "say"), lookups, "who")
        globals_: dict[str, Any] = {}
        for name, (_r, _l, expr) in assigned.items():
            try:
                globals_[name] = ast.literal_eval(expr)
            except (ValueError, SyntaxError, TypeError, MemoryError,
                    RecursionError):
                continue
        globals_[store] = data
        columns = _columns(assigned[columns_var][2]) or {}
        return Found(path, store, columns_var, columns, say.parse,
                     say.execute, lookups, choice, names, identity, data,
                     functions, globals_)
    return None


def pick_language(found: Found, texts: list[tuple[str, str]],
                  tag_of: Callable[[str], str | None]) -> Any:
    """The column read as the game's text: English when the columns
    name it, else the game's `config.language`, else the script's own
    (`None`)."""
    for name in found.columns:
        if isinstance(name, str) and tag_of(name) == "en":
            return name
    for _rel, text in texts:
        m = _CONFIG_LANGUAGE_RE.search(text)
        if m and m.group(2) in found.columns:
            return m.group(2)
    return None


class _Reader:
    """Runs the game's say statement and looking-up functions over the
    lines of one language."""

    def __init__(self, found: Found, language: Any) -> None:
        self.found = found
        self.language = language
        self.said: list[Any] = []
        self.where = ("", 0)
        self.interp = Interpreter(
            found.functions, dict(found.globals),
            attrs={"_preferences.language": language,
                   "renpy.store._preferences.language": language},
            hooks={"renpy.say": self._say,
                   "renpy.get_filename_line": lambda *a: self.where,
                   "renpy.file": lambda *a, **k: UNKNOWN,
                   "renpy.loadable": lambda *a, **k: UNKNOWN},
            identity=found.identity)
        self.initial = dict(self.interp.globals)

    def _say(self, who: Any = None, what: Any = None, *args: Any,
             **kwargs: Any) -> None:
        self.said.append(what)

    def new_file(self) -> None:
        self.interp.globals.clear()
        self.interp.globals.update(self.initial)
        self.interp.touched = set()

    def snapshot(self) -> dict[str, Any]:
        """The game's variables the reading has changed so far."""
        return {k: self.interp.globals.get(k) for k in self.interp.touched}

    def restore(self, snapshot: dict[str, Any]) -> None:
        self.new_file()
        self.interp.globals.update(snapshot)

    def _hit(self) -> bool:
        store = id(self.found.data)
        return any(d == store for d, _k in self.interp.hits)

    def say(self, line: str, where: tuple[str, int]) -> str | None:
        """The text the game shows for the say statement ``line``, None
        when the dictionary has no key for it (or the reading fails:
        Unreadable)."""
        self.where = where
        self.said = []
        self.interp.hits = []
        try:
            parsed = self.interp.call(self.found.say_parse, [Lexer(line)])
            self.interp.call(self.found.say_execute, [parsed])
        except Raised:
            return None
        if not self.said or not isinstance(self.said[-1], str) \
                or not self._hit():
            return None
        return self.said[-1]

    def look_up(self, function: str, text: str,
                where: tuple[str, int]) -> str | None:
        """What the game's looking-up ``function`` gives ``text``, None
        when the dictionary has no key for it."""
        self.where = where
        self.interp.hits = []
        try:
            got = self.interp.call(function, [text])
        except Raised:
            return None
        if not isinstance(got, str) or not self._hit():
            return None
        return got


def _game_name(rel: str) -> str:
    """The file name `renpy.get_filename_line` gives a script: under
    game/, an archive's member by its own path, `.rpy` for a compiled
    script."""
    if "!" in rel:
        rel = "game/" + rel.split("!", 1)[1]
    if rel.endswith(".rpyc"):
        rel = rel[:-1]
    return rel


def _python_literal(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def _block_kinds(lines: list[str]) -> list[str]:
    """Per physical line what it may hold: `story`, `menu` (a menu's
    choices), or `skip` (inside a Python, screen or other block whose
    lines are no story statements)."""
    out = ["story"] * len(lines)
    stack: list[tuple[int, str]] = []
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            out[i] = stack[-1][1] if stack else "story"
            continue
        indent = len(line) - len(line.lstrip())
        while stack and indent <= stack[-1][0]:
            stack.pop()
        kind = stack[-1][1] if stack else "story"
        out[i] = "skip" if kind == "skip" else (
            "menu" if kind == "menu" else "story")
        if kind == "skip":
            continue
        if _NON_STORY_RE.match(stripped) and not stripped.startswith(
                "init:"):
            stack.append((indent, "skip"))
        elif _MENU_RE.match(stripped):
            stack.append((indent, "menu"))
        elif stripped.endswith(":") and kind == "menu":
            # A choice's block: story statements again.
            stack.append((indent, "story"))
    return out


def apply(texts: list[tuple[str, str]], found: Found,
          creator: set[str]) -> list[tuple[str, str]]:
    """The scripts with the dictionary's text in the say statements,
    choices, speakers' names and values the game looks up, line for line
    (module docstring); ``found.record`` counts what was read, and
    ``found.pending`` and ``pending_strings`` what translate_lines and
    translate_strings read again in other languages."""
    base = _Reader(found, found.language)
    counts = {"sayLines": 0, "linesRead": 0, "linesNotInDictionary": 0,
              "linesNotInDictionaryWithWords": 0, "linesUnreadable": 0,
              "choices": 0, "choicesRead": 0, "names": 0, "namesRead": 0,
              "values": 0, "valuesRead": 0}
    unreadable: dict[str, int] = {}
    out: list[tuple[str, str]] = []
    for rel, text in texts:
        if rel.startswith("game/~"):
            out.append((rel, text))
            continue
        base.new_file()
        game_name = _game_name(rel)
        lines = text.lstrip("﻿").replace("\r\n", "\n").split("\n")
        kinds = _block_kinds(lines)
        logical = dict(logical_lines(text))
        changed = False
        for number, code in logical.items():
            i = number - 1
            if i >= len(lines) or kinds[i] == "skip":
                continue
            stripped = code.strip()
            where = (game_name, number)
            source = f"{rel}:{number}"
            if kinds[i] == "menu" and found.choice is not None:
                m = _CHOICE_RE.match(stripped)
                if m is not None:
                    counts["choices"] += 1
                    caption = item_text(m.group("lit"))
                    state = base.snapshot()
                    try:
                        new = base.look_up(found.choice, caption, where)
                    except Unreadable:
                        new = None
                    if new is not None:
                        counts["choicesRead"] += 1
                        found.pending_strings.setdefault(
                            new, (found.choice, caption, where, state))
                    if new is not None and new != caption:
                        lines[i] = _replace_literal(
                            lines[i], m.group("lit"), encode_say_string(new))
                        changed = True
                    continue
            if _CHARACTER_RE.match(stripped):
                if found.names is not None:
                    new_line = _name_line(base, found, lines[i], where,
                                          counts)
                    if new_line is not None:
                        lines[i] = new_line
                        changed = True
                continue
            m = _ASSIGN_RE.match(stripped)
            if m is not None:
                new_line = _value_line(base, found, lines[i], m, where,
                                       counts)
                if new_line is not None:
                    lines[i] = new_line
                    changed = True
                continue
            word = stripped.split(None, 1)[0] if stripped else ""
            word = word.rstrip(":")
            if word in STATEMENT_WORDS or word in creator \
                    or stripped.startswith("$") or stripped.endswith(":"):
                continue
            say = parse_say(stripped)
            if say is None or say.triple:
                continue
            counts["sayLines"] += 1
            state = base.snapshot()
            try:
                new = base.say(stripped, where)
            except Unreadable as exc:
                counts["linesUnreadable"] += 1
                unreadable[str(exc)] = unreadable.get(str(exc), 0) + 1
                continue
            if new is None:
                counts["linesNotInDictionary"] += 1
                if _WORDS_RE.search(item_text(say.literal)):
                    counts["linesNotInDictionaryWithWords"] += 1
                continue
            counts["linesRead"] += 1
            found.pending[source] = (stripped, where, state)
            encoded = encode_say_string(new)
            if encoded != say.literal \
                    and _replace_say(lines, i, say.literal, encoded):
                changed = True
        out.append((rel, "\n".join(lines) if changed else text))
    found.record.update(counts)
    if unreadable:
        found.record["unreadable"] = dict(sorted(
            unreadable.items(), key=lambda kv: -kv[1])[:5])
    return out


def translate_lines(found: Found, sources: list[str], name: Any
                    ) -> dict[str, str]:
    """Each rewritten say statement of ``sources`` (as apply keyed them)
    read again in the language ``name``: source -> its text there, for
    those the dictionary has."""
    reader = _Reader(found, name)
    out: dict[str, str] = {}
    for source in sources:
        pending = found.pending.get(source)
        if pending is None:
            continue
        line, where, state = pending
        reader.restore(state)
        try:
            got = reader.say(line, where)
        except Unreadable:
            got = None
        if got is not None:
            out[source] = got
    return out


def translate_strings(found: Found, texts: list[str], name: Any
                      ) -> dict[str, str]:
    """Each rewritten choice, speaker's name or value of ``texts`` (its
    text in the game's language) looked up again in the language
    ``name``: text -> its text there."""
    reader = _Reader(found, name)
    out: dict[str, str] = {}
    for text in texts:
        pending = found.pending_strings.get(text)
        if pending is None:
            continue
        function, given, where, state = pending
        reader.restore(state)
        try:
            got = reader.look_up(function, given, where)
        except Unreadable:
            got = None
        if got is not None:
            out[text] = got
    return out


def _replace_literal(line: str, old: str, new: str) -> str:
    at = line.find(old)
    if at < 0:
        return line
    return line[:at] + new + line[at + len(old):]


def _replace_say(lines: list[str], i: int, old: str, new: str) -> bool:
    """Put the say string ``new`` in place of ``old`` on line ``i``; a
    string that runs over several lines is put on the first, the lines
    it ran onto continued with backslashes, so every line keeps its
    number."""
    if old in lines[i]:
        lines[i] = _replace_literal(lines[i], old, new)
        return True
    quote = old[0]
    at = lines[i].find(quote)
    while at >= 0:
        j, body = i, lines[i][at:]
        while j + 1 < len(lines) and _closing(body, quote) < 0:
            j += 1
            body += "\n" + lines[j]
        if j > i and _closing(body, quote) >= 0:
            tail = body[_closing(body, quote):]
            lines[i] = lines[i][:at] + new + " \\"
            for k in range(i + 1, j):
                lines[k] = "\\"
            lines[j] = tail.rsplit("\n", 1)[-1]
            return True
        at = lines[i].find(quote, at + 1)
    return False


def _closing(body: str, quote: str) -> int:
    i = 1
    while i < len(body):
        if body[i] == "\\":
            i += 2
            continue
        if body[i] == quote:
            return i + 1
        i += 1
    return -1


def _value_line(base: _Reader, found: Found, line: str, m: re.Match[str],
                where: tuple[str, int], counts: dict[str, int]
                ) -> str | None:
    """A `$ name = F("...")` (or `define`, `default`) line with the value
    the looking-up function F gives the literal, else None."""
    try:
        call = ast.parse(m.group("call"), mode="eval").body
    except (SyntaxError, ValueError):
        return None
    if not isinstance(call, ast.Call) \
            or py_reading.call_name(call) not in found.lookups \
            or len(call.args) != 1 or call.keywords \
            or not isinstance(call.args[0], ast.Constant) \
            or not isinstance(call.args[0].value, str):
        return None
    counts["values"] += 1
    function = py_reading.call_name(call)
    assert function is not None
    state = base.snapshot()
    try:
        new = base.look_up(function, call.args[0].value, where)
    except Unreadable:
        new = None
    if new is None:
        return None
    counts["valuesRead"] += 1
    found.pending_strings.setdefault(
        new, (function, call.args[0].value, where, state))
    at = line.find(m.group("call"))
    if at < 0:
        return None
    # Ren'Py's own looking-up call, so the value is the text in each
    # language's file too (`__()`; docs/extracting.md, "Variables in
    # text").
    # A setting (`config.name`) as Ren'Py reads one, marked `_()`.
    wrap = "_(" if "config." in m.group("head") else "__("
    return line[:at] + wrap + _python_literal(new) + ")" + line[
        at + len(m.group("call")):]


def _name_line(base: _Reader, found: Found, line: str,
               where: tuple[str, int], counts: dict[str, int]
               ) -> str | None:
    """A `define x = Character("Name", ...)` line with the name the say
    screen's looking-up function gives it, else None. The name may be
    wrapped in a call (`t_("Name")`), which becomes `_("new name")` so
    the converter reads the name."""
    m = re.search(r"(?:Character|DynamicCharacter)\s*\(\s*"
                  r"(?P<call>[A-Za-z_][\w.]*\s*\(\s*)?"
                  r"""(?P<lit>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')"""
                  r"(?P<close>\s*\))?", line)
    if m is None:
        return None
    try:
        name = ast.literal_eval(m.group("lit"))
    except (ValueError, SyntaxError):
        return None
    if not isinstance(name, str) or not name or "[" in name:
        return None
    counts["names"] += 1
    assert found.names is not None
    state = base.snapshot()
    try:
        new = base.look_up(found.names, name, where)
    except Unreadable:
        new = None
    if new is None:
        return None
    counts["namesRead"] += 1
    found.pending_strings.setdefault(new, (found.names, name, where, state))
    if m.group("call") and m.group("close"):
        return (line[:m.start("call")] + "_(" + _python_literal(new) + ")"
                + line[m.end("close"):])
    if new == name:
        return None
    return line[:m.start("lit")] + _python_literal(new) + line[m.end("lit"):]


def ledger(found: Found) -> dict[str, Any]:
    """The build ledger's `textDictionary` record."""
    return {"file": found.file, "store": found.store,
            "columns": {("None" if k is None else k): v
                        for k, v in found.columns.items()},
            "sayStatement": found.say_execute,
            "lookups": sorted(found.lookups),
            "choiceLookup": found.choice, "nameLookup": found.names,
            "language": "None" if found.language is None else found.language,
            **found.record}


def other_languages(found: Found, overrides: dict[str, str] | None,
                    base_tag: str, tag_of: Callable[..., str | None]
                    ) -> tuple[dict[Any, str], list[str]]:
    """The columns read as translations: language name -> tag, for each
    column other than the game's with a text in it whose name has a tag
    (`--language-map` names the script's own column `None`); and the
    names skipped, with why."""
    filled: set[int] = set()
    for value in found.data.values():
        if isinstance(value, list):
            filled.update(k for k, v in enumerate(value)
                          if isinstance(v, str) and v.strip())
        if len(filled) >= len(found.columns) + 8:
            break
    out: dict[Any, str] = {}
    skipped: list[str] = []
    for name, column in found.columns.items():
        if name == found.language or column not in filled:
            continue
        shown = "None" if name is None else str(name)
        if name is None:
            tag = (overrides or {}).get("None")
        else:
            tag = tag_of(shown, overrides)
        if tag is None:
            if name is not None:
                skipped.append(f"{shown} (no language tag: give one with "
                               "--language-map)")
            continue
        if tag == base_tag or tag in out.values():
            skipped.append(f"{shown} (its tag {tag} is taken)")
            continue
        out[name] = tag
    return out, skipped


def project_translations(found: Found, records: list[Any],
                         others: dict[Any, str], skipped: list[str],
                         stats_type: Callable[..., Any],
                         project_type: Callable[[], Any],
                         join: Callable[[str, str], str],
                         key: Callable[[str], str]) -> Any:
    """The other columns as the game's translations (a translations.
    ProjectTranslations): each walked item record whose every text part
    is a line read from the dictionary gets its text in each language
    (``record.translations[tag]``, joined with ``join`` as the parts
    are), and the choices, speakers' names and values read from it their
    text there in the strings table (by ``key`` of the game's text)."""
    project = project_type()
    project.skipped += skipped
    wanted: dict[str, list[tuple[Any, int]]] = {}
    for record in records:
        for k, (source, _text) in enumerate(getattr(record, "text_parts",
                                                    [])):
            plain = source.split("#", 1)[0]
            if plain in found.pending:
                wanted.setdefault(plain, []).append((record, k))
    strings = list(found.pending_strings)
    for name, tag in others.items():
        stats = stats_type(str(name), tag, [found.file])
        project.stats[tag] = stats
        got = translate_lines(found, sorted(wanted), name)
        parts: dict[int, dict[int, str]] = {}
        for source, places in wanted.items():
            text = got.get(source)
            stats.blocks += 1
            if text is None or not text.strip():
                stats.unmatched += 1
                continue
            stats.matched += 1
            for record, k in places:
                parts.setdefault(id(record), {})[k] = text
        for record in records:
            have = parts.get(id(record))
            if not have:
                continue
            if len(have) < len(record.text_parts):
                stats.incomplete += 1
                continue
            text = have[0]
            for k in range(1, len(record.text_parts)):
                text = join(text, have[k])
            record.translations[tag] = text
            if text == record.item.get("text"):
                stats.same_as_base += 1
        table = translate_strings(found, strings, name)
        project.strings[tag] = {key(base): new for base, new in table.items()
                                if new.strip()}
        stats.string_pairs = len(project.strings[tag])
    found.record["translations"] = {("None" if k is None else str(k)): v
                                    for k, v in others.items()}
    if skipped:
        found.record["translationsSkipped"] = skipped
    return project
