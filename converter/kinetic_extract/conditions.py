"""Conditions become decisions (docs/plan.md Phase 60 item 6;
docs/extracting.md, "Conditions").

An `if`/`elif`/`else` chain whose tests all read one variable the game's
script sets (`$ x = ...`, `+=`, `-=`, `default`, `define`) is read by the
parser as a fork whose arms carry their statements (read_chain decides at
the `if`, from every assignment of the project: scan in
kinetic_extract.parser), and the walk lays it out as it lays out a menu's
choices (kinetic_extract.flow). Before the walk, prepare() decides what
kind of decision each chain becomes and words its routes:

- **follows**: every assignment of the variable but its `default` or
  `define` is a literal in the choice blocks of one menu, or in label
  flow before it (item 6c: the walk's program proves one value as the
  menu opens, kinetic_extract.flow.Resets). Each choice gives the
  variable a value (its last assignment, else that value or the
  default);
  each arm's routes are the choices whose value takes it (the first arm
  whose test holds), labelled "If you chose: A or B", and the decision
  `follows` that menu's (kinetic_extract.timeline checks it became one;
  else the decision is ordinary with the same labels). The choice blocks
  may be those of one menu and of menus written in them (docs/plan.md
  Phase 61 item 11; ChoiceTree), or reached from one of them by `jump`
  (Phase 63 item 7; flow.Resets.jump_parent): each way through the
  menus gives a value, and a route's `when` names a way through a nested menu as a
  path (the CLI writes it once timeline checks each nested menu became a
  decision inside its route). An absent `else`
  that some choice takes is laid out as a line, its label in
  parentheses, and dropped when the decision follows, unless it is
  needed as the second route. A value set anywhere else, in a scene a
  choice jumps to or calls, ties the chain to the menu that decides it on
  every way of the story (docs/plan.md Phase 69 item 5;
  kinetic_extract.choice_values), as does one an arm of another chain
  sets, a counter or a part of a dictionary (item 5b; sets_of), which may
  also follow a chain the reader is asked at (_follow_asked).
- **ranges**: a counter (`+=`/`-=`, or whole numbers) tested against
  whole numbers. Each arm's whole numbers (an arm takes what earlier arms
  leave) are said as ranges: "love 3 or more", "love 1 or 2", "love
  under 1"; the rest of an `else` that takes more than two ranges is
  "Otherwise".
- **words**: any other test. An arm only menu choices' assignments can
  take is "If you chose: ..."; else the test in words: "met is set",
  "met is not set", "ending is good", "ending is not good", an `else`
  the opposite of the one test before it, else "Otherwise".

A chain whose tests are not all on one variable (tests joined by
`and`/`or`, an attribute, `len(...)`, arithmetic, two values compared,
what a collection includes, arms on different variables) is named whole
(item 9p: named_chain, word_test): a words decision, each arm labelled
by its test, no arm dropped; a value it reads itself must be one every
place that sets it the converter reads (Python setting a literal, or a
copy of such a value, counts: item 9p2), and a part of a collection by
literal keys one whose every change the converter reads
(_items_unread). Any other chain (a function called, run-time state, a
part by a computed key) is asked too (written_chain, written_test;
docs/plan.md Phase 69 item 7): each part of its tests in words where it
has them, else as the script writes it, the reader picking.

A chain on its own label's parameter that every call of the label gives
a literal is a ``pick`` (item 9k: call_picks): no decision, the walk
takes at each call the arm its value picks (kinetic_extract.flow). A
chain on a variable some place the converter does not read sets (a
label parameter some call gives an expression, a loop, a random roll or
another call's value, Python code, a screen action: Assignment.unread),
or on `_return`, is classified as above from what it does read and the
reader picks; ``unread`` says why (the ledger's `readerPicks`).

An arm no value takes (every place that sets the variable read; for a
``pick``, no call's value) or, for a counter, whose numbers earlier arms
take, or no value its lines give, is dropped, reported (`if arm never
taken`), as is one no value on a way to the test takes and one the
variable's `default` does not take where the story comes to the test
before any choice that sets it; a chain left with one arm is read in line.
So is the case a chain with no `else` leaves over, in a chain named whole
when each combination of its variables' values takes an arm (`if chain's
missing else never taken`; docs/plan.md Phase 69 item 5c: _uncovered). An
ordinary decision's absent `else` is a route whose one line is its label
in parentheses. The prompt
is "Which fits your story so far?". The words are the `converter.*`
phrases of the player's catalogue (player/src/i18n/en.ts), which `npm run
i18n` writes to converter/condition-words.json (WORDS_FILE) in every
language it has: the base text is in the game's base language, each
language file's in its tag's words (English where the catalogue lacks
the tag or the phrase: ``english_for``), a choice's text in a label that
language's `strings` translation. ``--condition-names`` maps a variable
to reader words (names_option).
"""

from __future__ import annotations

import ast
import json
import operator
import re
import warnings
from dataclasses import dataclass, field, replace
from functools import lru_cache
from itertools import product
from math import gcd, prod
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator

from . import paths, text_tags

WORDS_FILE = paths.CONDITION_WORDS_FILE
KEY = "converter.condition."
ENGLISH = "en"
# The content format's caps (parser.LABEL_MAX, PROMPT_MAX).
LABEL_MAX = 119
PROMPT_MAX = 199
KINDS = ("follows", "ranges", "words")


class _Unknown:
    def __repr__(self) -> str:
        return "UNKNOWN"


# A value the converter cannot read (Python, an expression, a counter's).
UNKNOWN: Any = _Unknown()


class _Never:
    def __repr__(self) -> str:
        return "NEVER"


# What a choice leaves for a test no way leads on to from it: the story
# ends there (ChoiceTree; kinetic_extract.choice_values).
NEVER: Any = _Never()


# --------------------------------------------------------------------------
# Assignments
# --------------------------------------------------------------------------

# The places a variable is set that the converter does not read (item 9k),
# each with what it says of the variable; ``value`` fills ``{value}``.
UNREAD_OPS = {
    "parameter": "is a parameter of label {value}",
    "argument": "is set by an argument of `call {value}`",
    "loop": "is a loop variable ({value})",
    "python": "is set in Python code",
    "screen": "is set by a screen action",
    "operator": "is changed with another operator than =, += or -=",
    "unpack": "is set by unpacking a tuple",
    # A dictionary's part (item_name; docs/plan.md Phase 69 item 5b).
    "item": "may be changed by a change of {value}",
    "held": "may be changed through what else is given {value}",
}
# Run-time state first when a variable has several (read_chain's reason).
_FIRST_UNREAD = ("parameter", "argument", "loop")


@dataclass(frozen=True)
class Assignment:
    """One place the script sets a variable: ``op`` is ``=``, ``+=`` or
    ``-=`` (a `$` line), ``default`` or ``define``, which the converter
    reads when ``value`` is a literal, or one of UNREAD_OPS: a label's
    ``parameter`` or a call's keyword ``argument`` (``value`` the label),
    a ``loop`` variable (Python's `for`, a `while` test), ``python`` (a
    Python block or function, `setattr(store, ...)`), a ``screen``
    action or input value, another ``operator``, ``unpack``; of a part
    of a dictionary (item_name) a change of the dictionary ``value`` that
    may be of any part (``item``), or a use of it whole (``held``)."""

    var: str
    op: str
    value: str
    source: str
    # The global label whose block the line is in, None outside labels.
    scope: str | None = None

    def literal(self) -> Any:
        """The value it sets when that is a literal, else UNKNOWN."""
        if self.op not in ("=", "default", "define"):
            return UNKNOWN
        try:
            value = ast.literal_eval(self.value.strip())
        except (ValueError, SyntaxError, TypeError, MemoryError,
                RecursionError):
            return UNKNOWN
        return value if _plain(value) else UNKNOWN

    def unread(self) -> str | None:
        """None when the converter reads what this sets (a literal `=`,
        `default` or `define`, `+=`/`-=` of a literal), else what it says
        of the variable: "is a parameter of label scene", "is set from a
        call to renpy.random.randint", "starts as a list"."""
        if self.op in UNREAD_OPS:
            return UNREAD_OPS[self.op].format(value=self.value)
        text = self.value.strip()
        try:
            value = ast.literal_eval(text)
        except (ValueError, SyntaxError, TypeError, MemoryError,
                RecursionError):
            value = UNKNOWN
        if value is not UNKNOWN and _plain(value):
            return None
        if self.op in ("+=", "-="):
            return "is changed by an expression, not a literal"
        if value is not UNKNOWN:
            kind = type(value).__name__
            return (f"starts as a {kind}" if self.op != "="
                    else f"is set to a {kind}") + ", not one value"
        try:
            node = ast.parse(text, mode="eval").body
        except (SyntaxError, ValueError):
            return "is set from an expression, not a literal"
        held = persistent_field(node)
        if held is not None:
            # Read as the field itself (Phase 68 item 3).
            return f"is set from another variable ({held})"
        if isinstance(node, ast.Call):
            return f"is set from a call to {_dotted(node.func) or 'a function'}"
        if isinstance(node, (ast.Name, ast.Attribute)) and _dotted(node):
            return f"is set from another variable ({_dotted(node)})"
        return "is set from an expression, not a literal"


def _plain(value: Any) -> bool:
    return value is None or isinstance(value, (bool, int, float, str))


def literal_node(node: ast.AST | None) -> Any:
    """The plain literal ``node`` is, else UNKNOWN (also for None)."""
    if node is None:
        return UNKNOWN
    try:
        value = ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError, MemoryError,
            RecursionError):
        return UNKNOWN
    return value if _plain(value) else UNKNOWN


@dataclass(frozen=True)
class Param:
    """A label's parameter: its ``default`` when that is a literal, else
    UNKNOWN (and UNKNOWN for none); ``positional`` when a positional
    argument binds it (not `*args`, `**kw` or keyword-only)."""

    name: str
    default: Any
    positional: bool


def call_values(args: str | None, params: list[Param]) -> dict[str, Any]:
    """Each parameter's value at a `call` (or `jump`: ``args`` None) of
    a label with ``params``: its literal positional or keyword argument,
    else its literal default; UNKNOWN for anything else (an expression,
    `*x` or `**x` in the call)."""
    out = {p.name: p.default for p in params}
    if not args or not args.strip():
        return out
    try:
        call = ast.parse(f"f({args})", mode="eval").body
    except (SyntaxError, ValueError):
        call = None
    if not isinstance(call, ast.Call) or any(
            isinstance(a, ast.Starred) for a in call.args) or any(
            k.arg is None for k in call.keywords):
        return {p.name: UNKNOWN for p in params}
    positional = [p.name for p in params if p.positional]
    for name, node in zip(positional, call.args):
        out[name] = literal_node(node)
    for keyword in call.keywords:
        if keyword.arg in out:
            out[keyword.arg] = literal_node(keyword.value)
    return out


# Where a persistent field with no `default` has its value from.
FIRST_PLAYTHROUGH = "a first playthrough"


def by_variable(assignments: list[Assignment]
                ) -> dict[str, list[Assignment]]:
    out: dict[str, list[Assignment]] = {}
    for a in assignments:
        out.setdefault(a.var, []).append(a)
    return out


def with_fields(variables: dict[str, list[Assignment]],
                dotted: Iterable[Assignment]
                ) -> dict[str, list[Assignment]]:
    """``variables`` with the persistent fields the story sets among the
    ``dotted`` names' sets, each None at first as a first playthrough has
    it unless a `default` gives it a value. What a screen (an options
    screen, a gallery) sets one to is no part of the story (docs/plan.md
    Phase 69 item 7)."""
    out = dict(variables)
    fields: dict[str, list[Assignment]] = {}
    for a in dotted:
        if a.var.startswith("persistent.") and a.op != "screen":
            fields.setdefault(a.var, []).append(a)
    for var, sets in fields.items():
        out[var] = (variables.get(var) or [Assignment(
            var, "default", "None", FIRST_PLAYTHROUGH)]) + sets
    return out


def _whole(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def raised(a: Assignment) -> int | None:
    """The whole number a counter's line adds (`x += 1`, `x -= 2`), else
    None."""
    if a.op not in ("+=", "-="):
        return None
    by = _literal_of(a.value.strip())
    if not _whole(by):
        return None
    return by if a.op == "+=" else -by


def _as_raise(value: ast.AST, own: Callable[[ast.AST], bool]
              ) -> tuple[str, str] | None:
    """`x + 1`, `1 + x` or `x - 1`, ``own`` saying which node is `x`, as
    the operator and value of `x += 1` or `x -= 1`; None for another."""
    if not isinstance(value, ast.BinOp) \
            or not isinstance(value.op, (ast.Add, ast.Sub)):
        return None
    plus = isinstance(value.op, ast.Add)
    x, by = value.left, value.right
    if plus and not own(x):
        x, by = by, x
    number = literal_node(by)
    if not own(x) or not _whole(number):
        return None
    return "+=" if plus else "-=", repr(number)


# --------------------------------------------------------------------------
# A dictionary's parts as variables (docs/plan.md Phase 69 item 5b)
# --------------------------------------------------------------------------

# The key the assignment scan files the uses of a dictionary whole under
# (`$ save(flags)`, `$ old = flags`; kinetic_extract.parser): its name and
# this.
HELD = "{}"
_NO_GET: Any = object()


@lru_cache(maxsize=None)
def _dict_of(text: str) -> dict[Any, str] | None:
    """The parts of a dictionary written out with literal keys (`{"met":
    False}`), each value as Python; None for anything else."""
    try:
        node = ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    if not isinstance(node, ast.Dict):
        return None
    out: dict[Any, str] = {}
    for key, value in zip(node.keys, node.values):
        got = literal_node(key)
        if got is UNKNOWN:
            return None
        out[got] = ast.unparse(value)
    return out


def dict_names(variables: dict[str, list[Assignment]]) -> set[str]:
    """The variables whose one `default` or `define` is a dictionary
    written out."""
    return {var for var in variables if is_dict(var, variables)}


def is_dict(var: str, variables: dict[str, list[Assignment]]) -> bool:
    return _dict_start(var, variables) is not None


def _dict_start(var: str, variables: dict[str, list[Assignment]]
                ) -> dict[Any, str] | None:
    starts = [a for a in variables.get(var, [])
              if a.op in ("default", "define")]
    return _dict_of(starts[0].value) if len(starts) == 1 else None


def _item_parts(node: ast.AST) -> tuple[str, Any, Any] | None:
    """`flags["met"]` or `flags.get("met", False)` as (the dictionary, the
    literal key, what `get` gives without it, _NO_GET for a subscript)."""
    if isinstance(node, ast.Subscript):
        holder, key, other = node.value, literal_node(node.slice), _NO_GET
    elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
            and node.func.attr == "get" and len(node.args) in (1, 2) \
            and not node.keywords:
        holder, key = node.func.value, literal_node(node.args[0])
        other = literal_node(node.args[1]) if len(node.args) == 2 else None
    else:
        return None
    if key is UNKNOWN or other is UNKNOWN \
            or not isinstance(holder, (ast.Name, ast.Attribute)):
        return None
    name = _variable(holder)[0]
    return None if name is None or name == "_return" else (name, key, other)


def item_name(node: ast.AST, variables: dict[str, list[Assignment]]
              ) -> str | None:
    """The variable a part of a dictionary is read as: `flags['met']` for
    `flags["met"]` with a literal key, and for `flags.get("met", x)` when
    every dictionary the script writes out for `flags` has the key, else
    `flags.get('met', x)`. None when it is no such part, or the `default`
    of `flags` is no dictionary written out."""
    parts = _item_parts(node)
    if parts is None:
        return None
    base, key, other = parts
    if _dict_start(base, variables) is None:
        return None
    if other is not _NO_GET and any(
            key not in made for a in variables[base]
            if (made := _dict_of(a.value)) is not None):
        return f"{base}.get({key!r}, {other!r})"
    return f"{base}[{key!r}]"


@lru_cache(maxsize=None)
def is_item(var: str) -> bool:
    """Whether ``var`` names a dictionary's part (item_name), and is not a
    test that names no variable (written_chain)."""
    if not var.endswith(("]", ")")) or var.endswith(ITEMS):
        return False
    try:
        node = ast.parse(var, mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return False
    return _item_parts(node) is not None


@dataclass
class NameSets:
    """Where Python or a screen sets variables by their names, which no
    Assignment holds (docs/plan.md Phase 69 item 5c)."""

    # A variable whose name is written there -> the place:
    # `globals()["x"] = ...`, `VariableValue("x", 5)`, `(x := 3)`.
    written: dict[str, str] = field(default_factory=dict)
    # The first place given the name in a variable (`setattr(store, name,
    # value)`), and the first that puts one together or runs code
    # (`setattr(store, who + "_met", True)`, `exec(line)`).
    handed: str | None = None
    built: str | None = None
    # Every name the script has in quotes, but where a line reads or sets
    # the variable by it there and then (`SetVariable("x", 5)`).
    quoted: set[str] = field(default_factory=set)
    # The first place that sets a persistent field by a name in a variable
    # (`setattr(persistent, name, value)`).
    fields: str | None = None
    # The functions that take any keyword (`def put(**values):`), and each
    # function called with keywords -> their names (`put(x=5)`).
    any_keyword: set[str] = field(default_factory=set)
    keywords: dict[str, set[str]] = field(default_factory=dict)

    def add(self, other: "NameSets") -> None:
        self.written = {**other.written, **self.written}
        self.handed = self.handed or other.handed
        self.built = self.built or other.built
        self.quoted |= other.quoted
        self.fields = self.fields or other.fields
        self.any_keyword |= other.any_keyword
        for function, names in other.keywords.items():
            self.keywords.setdefault(function, set()).update(names)

    def is_handed(self, name: str) -> bool:
        """Whether the script gives ``name`` to code that may set the
        variable of that name: in quotes, or as a keyword of a function
        that takes any."""
        return name in self.quoted or any(
            name in self.keywords.get(function, ())
            for function in self.any_keyword)

    def why(self, var: str, named: bool = False) -> str | None:
        """Why ``var`` may hold a value no Assignment gives it, else
        None; with ``named``, only where a line has its name."""
        name = re.split(r"[.\[]", var)[0]
        written, handed = self.written.get(name), self.handed
        if var.startswith("persistent."):
            name, handed = var.split(".")[1], self.fields
        at = written or (handed if self.is_handed(name) else None) or (
            None if named else self.built)
        return f"{var} may be set by its name at {at}" if at else None


def sets_of(var: str, variables: dict[str, list[Assignment]]
            ) -> list[Assignment]:
    """Every place that sets ``var``: the scan's, `x = x + 1` read as `x
    += 1`; for a dictionary's part (item_name), what each line that sets
    the dictionary or a part of it sets that part to."""
    if is_item(var):
        return _item_sets(var, variables)
    sets = variables.get(var, [])
    out = []
    for a in sets:
        if a.op == "=" and var in a.value:
            try:
                node = ast.parse(a.value.strip(), mode="eval").body
            except (SyntaxError, ValueError, RecursionError, MemoryError):
                node = None
            got = None if node is None else _as_raise(
                node, lambda n: isinstance(n, (ast.Name, ast.Attribute))
                and _variable(n)[0] == var)
            if got is not None:
                a = replace(a, op=got[0], value=got[1])
        out.append(a)
    return out


def _item_sets(var: str, variables: dict[str, list[Assignment]]
               ) -> list[Assignment]:
    parts = _item_parts(ast.parse(var, mode="eval").body)
    assert parts is not None, var
    base, key, other = parts

    def own(node: ast.AST) -> bool:
        """Whether ``node`` reads this part, a key missing read alike."""
        got = _item_parts(node)
        return got is not None and got[:2] == (base, key) and (
            other is _NO_GET or got[2] is _NO_GET
            or (type(got[2]) is type(other) and got[2] == other))

    out: list[Assignment] = []

    def add(a: Assignment, op: str, value: str) -> None:
        out.append(Assignment(var, op, value, a.source, a.scope))

    def change(a: Assignment, value: ast.AST) -> None:
        got = _as_raise(value, own)
        add(a, *(got or ("=", ast.unparse(value))))

    for a in variables.get(base, []):
        made = _dict_of(a.value) if a.op in ("default", "define", "=") \
            else None
        if made is None:
            add(a, a.op if a.op in UNREAD_OPS else "item",
                a.value if a.op in UNREAD_OPS else base)
        elif key in made:
            add(a, a.op, made[key])
        elif other is not _NO_GET:
            add(a, a.op, repr(other))
        elif a.op == "=":
            add(a, "item", base)
    for a in variables.get(base + ITEMS, []):
        if a.op == "screen":
            add(a, "screen", "")
            continue
        for change_of in _item_changes(a.value):
            if change_of is None:
                add(a, "item", base)
            elif change_of[0] == key:
                _key, op, node = change_of
                if op == "=":
                    change(a, node)
                else:
                    add(a, op, ast.unparse(node))
    for a in variables.get(base + HELD, []):
        add(a, "held", base)
    return out


@lru_cache(maxsize=None)
def _item_changes(text: str) -> list[tuple[Any, str, Any] | None]:
    """The parts a line that changes a dictionary in place sets, each
    (literal key, `=`, `+=` or `-=`, the value); None for one it may set
    any way: by a key that is no literal, a part of a part, a method other
    than `update` with its keys written out."""
    try:
        (stmt,) = ast.parse(text.strip()).body
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return [None]
    target: ast.AST | None = None
    op, value = "=", None
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
        target, value = stmt.targets[0], stmt.value
    elif isinstance(stmt, ast.AugAssign) \
            and isinstance(stmt.op, (ast.Add, ast.Sub)):
        target, value = stmt.target, stmt.value
        op = "+=" if isinstance(stmt.op, ast.Add) else "-="
    if isinstance(target, ast.Subscript) and value is not None \
            and isinstance(target.value, (ast.Name, ast.Attribute)):
        key = literal_node(target.slice)
        return [None if key is UNKNOWN else (key, op, value)]
    call = stmt.value if isinstance(stmt, ast.Expr) else None
    if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) \
            and call.func.attr == "update" and len(call.args) <= 1 \
            and isinstance(call.func.value, (ast.Name, ast.Attribute)) \
            and all(isinstance(a, ast.Dict) for a in call.args):
        pairs = [(literal_node(k), v) for a in call.args
                 for k, v in zip(a.keys, a.values)]
        pairs += [(UNKNOWN if k.arg is None else k.arg, k.value)
                  for k in call.keywords]
        if all(key is not UNKNOWN for key, _v in pairs):
            return [(key, "=", v) for key, v in dict(pairs).items()]
    return [None]


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------

_OPS: dict[type, str] = {
    ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=",
    ast.Gt: ">", ast.GtE: ">=", ast.Is: "is", ast.IsNot: "is not",
    ast.In: "in", ast.NotIn: "not in"}
_FLIPPED = {"==": "==", "!=": "!=", "<": ">", "<=": ">=", ">": "<",
            ">=": "<="}
_NEGATED = {"==": "!=", "!=": "==", "<": ">=", "<=": ">", ">": "<=",
            ">=": "<", "is": "is not", "is not": "is", "in": "not in",
            "not in": "in"}
_COMPARE: dict[str, Callable[[Any, Any], bool]] = {
    "==": operator.eq, "!=": operator.ne, "<": operator.lt,
    "<=": operator.le, ">": operator.gt, ">=": operator.ge}
ORDERING = frozenset({"<", "<=", ">", ">="})
# Roots of dotted names that are not the story's own variables.
_NOT_STORY = {
    "persistent": "persistent data, kept across playthroughs",
    "renpy": "Ren'Py's own state",
    "config": "Ren'Py's settings",
    "preferences": "the reader's preferences",
    "_preferences": "the reader's preferences",
    "achievement": "Ren'Py's achievements",
}
# Ren'Py's own run-time names a chain reads (item 9k): `_return` is a
# variable the reader picks the value of (RETURNED), the rest are tied to
# nothing (written_chain).
RETURNED = "is the value a call or `call screen` returned"
_RUN_TIME = {
    "_in_replay": "is whether a replay is playing (the label a gallery "
                  "replays)",
    "_args": "is the arguments of the call that reached the label",
    "_kwargs": "is the arguments of the call that reached the label",
}


@dataclass(frozen=True)
class Test:
    """One arm's test on ``var``: ``truth`` (``positive``: `x`, else
    `not x`), or ``op`` with ``values`` (one literal; `in` and `not in`
    a tuple of them)."""

    var: str
    op: str = ""
    values: tuple[Any, ...] = ()
    positive: bool = True

    def holds(self, value: Any) -> bool:
        if not self.op:
            return bool(value) == self.positive
        if self.op in ("in", "not in"):
            try:
                found = value in self.values
            except TypeError:
                found = False
            return found == (self.op == "in")
        other = self.values[0]
        if self.op == "is":
            return value is other
        if self.op == "is not":
            return value is not other
        try:
            return bool(_COMPARE[self.op](value, other))
        except TypeError:
            return False

    def negated(self) -> "Test":
        if not self.op:
            return Test(self.var, positive=not self.positive)
        return Test(self.var, _NEGATED[self.op], self.values)

    def whole_numbers(self) -> list[tuple[int | None, int | None]] | None:
        """The whole numbers it holds for, as ranges, or None when it
        tests anything but whole numbers."""
        if not self.op:
            zero = [(0, 0)]
            return complement(zero) if self.positive else zero
        if not all(_whole(v) for v in self.values) \
                or self.op in ("is", "is not"):
            return None
        if self.op in ("in", "not in"):
            got = normal([(v, v) for v in self.values])
            return got if self.op == "in" else complement(got)
        n = self.values[0]
        return {"==": [(n, n)], "!=": complement([(n, n)]),
                "<": [(None, n - 1)], "<=": [(None, n)],
                ">": [(n + 1, None)], ">=": [(n, None)]}[self.op]

    def truth(self) -> bool | None:
        """True for a test that the variable is set (truthy), False for
        one that it is not, None for another test."""
        if not self.op:
            return self.positive
        if self.op in ("==", "is") and self.values[0] is True:
            return True
        if self.op in ("==", "is") and self.values[0] in (False, None) \
                and not _whole(self.values[0]):
            return False
        if self.op in ("!=", "is not") and self.values[0] is True:
            return False
        if self.op in ("!=", "is not") and self.values[0] in (False, None) \
                and not _whole(self.values[0]):
            return True
        return None


def _dotted(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        head = _dotted(node.value)
        return None if head is None else f"{head}.{node.attr}"
    return None


def persistent_field(node: ast.AST | None) -> str | None:
    """The persistent field `getattr(persistent, 'NAME')` or
    `getattr(persistent, 'NAME', DEFAULT)` reads (`persistent.NAME`;
    docs/plan.md Phase 68 item 3), else None: a literal name that is an
    identifier, no keywords."""
    if not isinstance(node, ast.Call) or _dotted(node.func) != "getattr" \
            or len(node.args) not in (2, 3) or node.keywords \
            or any(isinstance(a, ast.Starred) for a in node.args):
        return None
    holder, name = node.args[0], node.args[1]
    if _dotted(holder) not in ("persistent", "store.persistent") \
            or not isinstance(name, ast.Constant) \
            or not isinstance(name.value, str) \
            or not name.value.isidentifier():
        return None
    return f"persistent.{name.value}"


def _field(node: ast.AST) -> str | None:
    """The persistent field ``node`` reads (`persistent.x`, or as
    persistent_field reads it), else None."""
    dotted = (_dotted(node) or "").removeprefix("store.")
    return dotted if re.fullmatch(r"persistent\.[A-Za-z_]\w*", dotted) \
        else persistent_field(node)


def _variable(node: ast.AST) -> tuple[str | None, str | None]:
    """(the variable ``node`` reads, None) or (None, why it is none)."""
    if isinstance(node, ast.Name):
        name = node.id
    elif isinstance(node, ast.Attribute):
        dotted = _dotted(node)
        if dotted is None:
            return None, "reads part of an expression, not a variable"
        head, _sep, rest = dotted.partition(".")
        if head == "store" and "." not in rest:
            name = rest
        else:
            why = _NOT_STORY.get(head, "not a variable the script sets")
            return None, f"reads {dotted}: {why}"
    elif isinstance(node, ast.Call):
        held = persistent_field(node)
        if held is not None:
            # Read as the field itself (Phase 68 item 3).
            return None, f"reads {held}: {_NOT_STORY['persistent']}"
        func = _dotted(node.func)
        return None, f"calls {func or 'a function'}"
    else:
        return None, "tests an expression, not one variable"
    if name == "_return":
        return name, None
    if name in _RUN_TIME:
        return None, f"{name} {_RUN_TIME[name]}: run-time state"
    if name.startswith("_"):
        return None, f"{name} starts with _ (Ren'Py's own or private state)"
    if name in _NOT_STORY:
        return None, f"reads {name}: {_NOT_STORY[name]}"
    return name, None


def _literals(node: ast.AST, many: bool) -> tuple[Any, ...] | None:
    try:
        value = ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError, MemoryError,
            RecursionError):
        return None
    if many:
        if not isinstance(value, (tuple, list, set, frozenset)):
            return None
        values = tuple(value)
        return values if all(_plain(v) for v in values) else None
    return (value,) if _plain(value) else None


def read_test(text: str,
              variables: dict[str, list[Assignment]] | None = None,
              fields: bool = False) -> tuple[Test | None, str | None]:
    """(the test, None) for an arm's condition text, or (None, why the
    converter does not read it). With ``variables`` a part of a dictionary
    among them is a variable of its own (item_name), and with ``fields`` a
    persistent field the story sets."""
    def subject(node: ast.AST) -> tuple[str | None, str | None]:
        if fields and variables is not None:
            held = _field(node)
            if held in variables:
                return held, None
        item = None if variables is None else item_name(node, variables)
        return (item, None) if item is not None else _variable(node)

    try:
        node = ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError):
        return None, "not a Python test the converter reads"
    negate = False
    while isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        negate, node = not negate, node.operand
    if isinstance(node, ast.BoolOp):
        return None, ("joins tests with and/or: not a condition on one "
                      "variable")
    if isinstance(node, ast.Compare):
        if len(node.ops) != 1:
            return None, "a chained comparison"
        op = _OPS.get(type(node.ops[0]))
        left, right = node.left, node.comparators[0]
        if op is None:
            return None, "not a test the converter reads"
        name, why = subject(left)
        if name is None and op in _FLIPPED and not isinstance(
                left, (ast.Name, ast.Attribute, ast.Call)):
            # `3 <= love`: the variable on the right.
            name, why = subject(right)
            left, right, op = right, left, _FLIPPED[op]
            if name is None:
                return None, why
        elif name is None:
            return None, why
        values = _literals(right, op in ("in", "not in"))
        if values is None:
            return None, (f"compares {name} with something that is not a "
                          "literal")
        if op in ("is", "is not") and not all(
                v is None or isinstance(v, bool) for v in values):
            return None, f"tests {name} with `is` against a value"
        test = Test(name, op, values)
    else:
        name, why = subject(node)
        if name is None:
            return None, why
        test = Test(name)
    return (test.negated() if negate else test), None


# --------------------------------------------------------------------------
# `_in_replay` is false (docs/plan.md Phase 68 item 2)
# --------------------------------------------------------------------------

REPLAY = "_in_replay"
_REPLAY_RE = re.compile(r"(?<![\w.])(?:store\.)?_in_replay\b")


def mentions_replay(text: str) -> bool:
    """Whether a test names Ren'Py's `_in_replay` (or `store._in_replay`)."""
    return _REPLAY_RE.search(text) is not None


def fold_replay(text: str) -> bool | str | None:
    """A test with Ren'Py's `_in_replay` read as it is in the story: None,
    which tests false (a gallery's replay sets it to the label it
    replays; values.RENPY_NEW_GAME): True or False when
    that decides it (`not _in_replay`, `_in_replay and met`), else the
    rest of the test, the part that still decides it (`_in_replay or met`
    is `met`), as Python. None when the test does not name `_in_replay`,
    is not Python, or names it where its truth alone does not decide the
    part (`f(_in_replay)`, `_in_replay == x`)."""
    if not mentions_replay(text):
        return None
    try:
        node = ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    got = _fold_truth(node)
    if got is None:
        return None
    if isinstance(got, bool):
        return got
    rest = _kept_text(got, text.strip())
    return None if mentions_replay(rest) else rest


def replay_only(test: ast.AST) -> bool:
    """Whether a block under ``test`` runs only in a gallery's replay."""
    return _fold_truth(test) is False \
        and any(_is_replay(n) for n in ast.walk(test))


def _kept_text(node: ast.AST, source: str) -> str:
    """``node`` as Python, each part of the test it keeps as written."""
    if hasattr(node, "lineno"):
        got = ast.get_source_segment(source, node)
        if got is not None:
            return got
    if isinstance(node, ast.BoolOp):
        word = " and " if isinstance(node.op, ast.And) else " or "
        return word.join(
            f"({_kept_text(v, source)})" if isinstance(v, ast.BoolOp)
            else _kept_text(v, source) for v in node.values)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        inner = _kept_text(node.operand, source)
        return (f"not ({inner})" if isinstance(node.operand, ast.BoolOp)
                else f"not {inner}")
    return ast.unparse(node)


def _is_replay(node: ast.AST) -> bool:
    return (isinstance(node, ast.Name) and node.id == REPLAY) or (
        isinstance(node, ast.Attribute) and node.attr == REPLAY
        and isinstance(node.value, ast.Name) and node.value.id == "store")


def _fold_truth(node: ast.AST) -> bool | ast.AST | None:
    """``node`` read for its truth with `_in_replay` False: a bool when
    that decides it, else the node that still does (``node`` itself when
    it does not name `_in_replay`), None when `_in_replay` stands where
    its truth alone does not decide."""
    if _is_replay(node):
        return False
    if isinstance(node, ast.Constant):
        return bool(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        inner = _fold_truth(node.operand)
        if inner is None or isinstance(inner, bool):
            return None if inner is None else not inner
        return ast.UnaryOp(ast.Not(), inner)
    if isinstance(node, ast.BoolOp):
        # In a test only the truth counts: an `and` is false with one
        # false part, an `or` true with one true part; a part that cannot
        # decide it the other way drops out.
        decides = isinstance(node.op, ast.Or)
        rest: list[ast.AST] = []
        for part in node.values:
            got = _fold_truth(part)
            if got is None:
                return None
            if got is decides:
                return decides
            if not isinstance(got, bool):
                rest.append(got)
        if not rest:
            return not decides
        return rest[0] if len(rest) == 1 else ast.BoolOp(node.op, rest)
    if isinstance(node, ast.Compare) and len(node.ops) == 1 \
            and isinstance(node.ops[0], (ast.Eq, ast.NotEq, ast.Is,
                                         ast.IsNot)):
        # `_in_replay == True`, `_in_replay is None` and the like.
        left, right = node.left, node.comparators[0]
        if _is_replay(right):
            left, right = right, left
        if _is_replay(left) and isinstance(right, ast.Constant) \
                and (right.value is None or isinstance(right.value, bool)):
            # Its value in the story is None (values.RENPY_NEW_GAME).
            same = right.value is None
            return same == isinstance(node.ops[0], (ast.Eq, ast.Is))
    if any(_is_replay(n) for n in ast.walk(node)):
        return None
    return node


# --------------------------------------------------------------------------
# Tests named whole (docs/plan.md Phase 60 item 9p)
# --------------------------------------------------------------------------

# Built-in functions a test may name a value by (`len(items)`): no side
# effects, their value read from the story's own state.
_PURE = frozenset({"len", "abs", "min", "max"})
_ARITHMETIC = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod)
# Two values compared, by operator: their phrase.
_THAN = {">": "more", "<": "less", ">=": "atLeastOf", "<=": "atMostOf",
         "==": "same", "!=": "notSame"}


# The key the assignment scan files a collection's changes in place under
# (`flags["met"] = True`, `flags.update(...)`; kinetic_extract.parser):
# its name and this, no variable's name (item 9p2).
ITEMS = "[]"


class _Unnamed(Exception):
    """A part of a test the converter does not name (its message: why)."""


def _story_name(name: str, variables: dict[str, list[Assignment]],
                read: dict[str, bool], holder: bool = False) -> None:
    """``name`` is a variable the script sets (or `_return`): it joins
    ``read``, True when the test reads its value itself (not only as an
    object whose attribute it reads or a collection it looks in:
    ``holder``); else _Unnamed."""
    if name not in variables and name != "_return":
        raise _Unnamed(f"{name} is not set by the script ($, default or "
                       "define)")
    read[name] = read.get(name, False) or not holder


def _term(node: ast.AST, variables: dict[str, list[Assignment]],
          read: dict[str, bool], holder: bool = False) -> str:
    """The words a test names a value by, as written: a variable the
    script sets (`love`), an attribute of one (`p.love`), a pure built-in
    of such values (`len(items)`) or arithmetic on them and numbers (`x +
    y`), a part of one by literal keys (`flags["met"]`, item 9p2; its
    name and ITEMS join ``read`` too); ``read`` gains the variables.
    _Unnamed for anything else: run-time state (`persistent`, `renpy`,
    names starting with `_`), a call of another function (which may
    change the story or roll a die), a subscript by a computed key."""
    if isinstance(node, (ast.Name, ast.Attribute)):
        name, why = _variable(node)
        if name is not None:
            _story_name(name, variables, read, holder)
            return name
        dotted = _dotted(node) if isinstance(node, ast.Attribute) else None
        head, *rest = (dotted or "").split(".")
        if dotted is None or head in _NOT_STORY or head == "store" \
                or head.startswith("_") \
                or any(part.startswith("_") for part in rest):
            raise _Unnamed(why or "not a variable the script sets")
        _story_name(head, variables, read, holder=True)
        return dotted
    if isinstance(node, ast.Call):
        if persistent_field(node) is not None:
            raise _Unnamed(_variable(node)[1] or "")
        func = _dotted(node.func)
        if func not in _PURE or node.keywords or not node.args or any(
                isinstance(a, ast.Starred) for a in node.args):
            raise _Unnamed(f"calls {func or 'a function'}")
        for arg in node.args:
            _operand(arg, variables, read, holder=func == "len")
        return ast.unparse(node)
    if isinstance(node, ast.BinOp) and isinstance(node.op, _ARITHMETIC):
        terms = [_operand(side, variables, read)
                 for side in (node.left, node.right)]
        if not any(terms):
            raise _Unnamed("tests arithmetic on literals")
        return ast.unparse(node)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op,
                                                    (ast.USub, ast.UAdd)):
        _term(node.operand, variables, read)
        return ast.unparse(node)
    if isinstance(node, ast.Subscript):
        # Part of a collection by literal keys (`flags["met"]`, `order[0]`,
        # `d["a"]["b"]`): named as written when the collection is the
        # story's, changed only in ways the converter reads (item 9p2:
        # named_chain, _items_unread).
        base = node
        while isinstance(base, ast.Subscript) \
                and literal_node(base.slice) is not UNKNOWN:
            base = base.value
        name = (_variable(base)[0]
                if isinstance(base, (ast.Name, ast.Attribute)) else None)
        if isinstance(base, ast.Subscript) or name is None \
                or name == "_return":
            raise _Unnamed(f"reads part of {ast.unparse(node.value)} (a "
                           "subscript), not a value the converter names")
        _story_name(name, variables, read, holder=True)
        read[name + ITEMS] = True
        return ast.unparse(node)
    raise _Unnamed("tests an expression the converter does not name")


def _operand(node: ast.AST, variables: dict[str, list[Assignment]],
             read: dict[str, bool], holder: bool = False) -> bool:
    """A term (True) or a number (False) inside a term; else _Unnamed."""
    value = literal_node(node)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return False
    _term(node, variables, read, holder)
    return True


def _logic(node: ast.AST, negate: bool,
           variables: dict[str, list[Assignment]], read: dict[str, bool],
           ) -> tuple[Any, ...]:
    """A test as a tree: ``("test", Test)`` on one term, ``("than",
    kind, a, b)`` comparing two, ``("has" | "hasNot", a, value or
    ("term", b))``, ``("and" | "or", [trees])``; ``negate``
    pushed down to the leaves (`not (a and b)` is `not a or not b`)."""
    while isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        negate, node = not negate, node.operand
    if isinstance(node, ast.BoolOp):
        kind = "and" if isinstance(node.op, ast.And) != negate else "or"
        return (kind, [_logic(v, negate, variables, read)
                       for v in node.values])
    if isinstance(node, ast.Compare) and len(node.ops) > 1:
        # `1 <= x <= 3`: each comparison in turn, all of them holding.
        sides = [node.left, *node.comparators]
        pairs = [ast.Compare(sides[k], [op], [sides[k + 1]])
                 for k, op in enumerate(node.ops)]
        return ("or" if negate else "and",
                [_logic(p, negate, variables, read) for p in pairs])
    if not isinstance(node, ast.Compare):
        test = Test(_term(node, variables, read))
        return ("test", test.negated() if negate else test)
    op = _OPS.get(type(node.ops[0]))
    if op is None:
        raise _Unnamed("not a test the converter reads")
    left, right = node.left, node.comparators[0]
    many = op in ("in", "not in")
    on_left, on_right = _literals(left, False), _literals(right, many)
    if many and on_right is None:
        # `"key" in items`: what a value the story holds includes.
        has = (op == "in") != negate
        container = _term(right, variables, read, holder=True)
        item = (("value", on_left[0]) if on_left is not None
                else ("term", _term(left, variables, read)))
        return ("has" if has else "hasNot", container, item)
    if on_left is None and on_right is None:
        if op not in _THAN:
            raise _Unnamed(f"tests {ast.unparse(left)} {op} "
                           f"{ast.unparse(right)}: not a test the converter "
                           "names")
        a = _term(left, variables, read)
        b = _term(right, variables, read)
        return ("than", _THAN[_NEGATED[op] if negate else op], a, b)
    if on_right is None:
        if op not in _FLIPPED:
            raise _Unnamed(f"tests what {ast.unparse(right)} holds: not a "
                           "test the converter names")
        term = _term(right, variables, read)
        op, values = _FLIPPED[op], on_left
    elif on_left is None:
        term, values = _term(left, variables, read), on_right
    else:
        raise _Unnamed("compares two literals")
    if op in ("is", "is not") and not all(
            v is None or isinstance(v, bool) for v in values):
        raise _Unnamed(f"tests {term} with `is` against a value")
    if op in ORDERING and not _whole(values[0]):
        raise _Unnamed(f"compares {term} by size with {values[0]!r}, not "
                       "a whole number")
    test = Test(term, op, values)
    return ("test", test.negated() if negate else test)


def _merged(kind: str, parts: list[tuple[Any, ...]]) -> list[Any]:
    """``parts`` of an `and` (``kind``) or `or`, the whole-number tests
    on one term made one range (`x >= 1 and x <= 3` is "x 1 to 3")."""
    out: list[Any] = []
    ranges: dict[str, Ranges] = {}
    for part in parts:
        test = part[1] if part[0] == "test" else None
        got = (test.whole_numbers() if test is not None
               and test.op in ORDERING | {"==", "!=", "in", "not in"}
               else None)
        if got is None:
            out.append(part)
            continue
        if test.var not in ranges:
            out.append(test.var)
            ranges[test.var] = normal(got)
        elif kind == "and":
            ranges[test.var] = minus(ranges[test.var], complement(got))
        else:
            ranges[test.var] = union(ranges[test.var], got)
    return [("ranges", p, ranges[p]) if isinstance(p, str) else p
            for p in out]


def _tree_phrase(tree: tuple[Any, ...]) -> tuple[Any, ...]:
    kind = tree[0]
    if kind == "test":
        phrase = _test_phrase(tree[1])
        if phrase == SOMETIMES:
            raise _Unnamed(f"tests {tree[1].var} in a way the converter "
                           "does not name")
        return phrase
    if kind in ("than", "has", "hasNot"):
        return tree
    if kind == "ranges":
        if not tree[2]:
            raise _Unnamed(f"tests {tree[1]} for no whole number")
        return range_phrase(tree[1], tree[2], False)
    parts = [_tree_phrase(p) for p in _merged(kind, tree[1])]
    out = parts[0]
    for part in parts[1:]:
        out = (kind, out, part)
    return out


def phrase_names(phrase: Any) -> set[str]:
    """The names a phrase says (``{name}`` and ``{other}``), which
    `--condition-names` words: `love`, `p.love`, `love + trust`."""
    if not isinstance(phrase, tuple) or not phrase:
        return set()
    kind = phrase[0]
    if kind == "than":
        return {phrase[2], phrase[3]}
    if kind in ("has", "hasNot"):
        return {phrase[1]} | phrase_names(phrase[2])
    if kind in ("term", "code"):
        return {phrase[1]}
    if kind in ("atLeast", "under", "exactly", "between", "either", "set",
                "notSet", "is", "isNot"):
        return {phrase[1]}
    if kind in ("and", "or"):
        return phrase_names(phrase[1]) | phrase_names(phrase[2])
    return set()


def word_test(text: str, variables: dict[str, list[Assignment]],
              negate: bool = False,
              ) -> tuple[tuple[Any, ...] | None, dict[str, bool], str | None]:
    """A test the one-variable reader (read_test) refuses, named whole
    (docs/plan.md Phase 60 item 9p): tests joined by `and`/`or`, values
    named by an attribute, a pure built-in or arithmetic, two values
    compared, what a value includes (`"key" in items`). ``(phrase, the
    variables it reads, each True when the test reads its value itself,
    None)``, or ``(None, {}, why)`` when a part is not named (_term)."""
    try:
        node = ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError):
        return None, {}, "not a Python test the converter reads"
    read: dict[str, bool] = {}
    try:
        return _tree_phrase(_logic(node, negate, variables, read)), read, \
            None
    except _Unnamed as exc:
        return None, {}, str(exc)
    except RecursionError:
        return None, {}, "a test too deep to read"


@dataclass
class ChainCondition:
    """An `if` chain the parser reads as a fork (read_chain), and what
    prepare() made of it."""

    variable: str
    # Each arm's test, None for an `else` (the last, which the parser
    # adds as an empty arm when the chain has none: ``absent_else``).
    tests: list[Test | None]
    heads: list[str]       # each arm's head line, "" for an absent else
    sources: list[str]     # each arm's head line source
    absent_else: bool
    # The chain's heads as written, arms never taken included.
    written: list[str] = field(default_factory=list)
    # The parser's fork step and record (its ``bodies``, ``choices``).
    step: Any = field(default=None, compare=False, repr=False)
    record: Any = field(default=None, compare=False, repr=False)
    prepared: bool = False
    kind: str | None = None
    # follows: the menu record followed, and per arm the ways that take
    # the arm, each the choice indices from that menu inwards ((k,) a
    # choice of it, (k, j) choice j of the menu written in choice k's
    # block, and so on: ``tree``; docs/plan.md Phase 61 item 11); an
    # absent else dropped when the decision follows.
    follow: Any = field(default=None, compare=False, repr=False)
    when: list[list[tuple[int, ...]]] = field(default_factory=list)
    tree: Any = field(default=None, compare=False, repr=False)
    # follows, when label flow resets the variable before the menu and a
    # choice there sets nothing (item 6c): the value that choice keeps,
    # the resets last on a way to the menu and the `default` when a way
    # passes none (``{"value", "resets", "default"}``; docs/plan.md
    # Phase 60 item 9b).
    start: dict[str, Any] | None = None
    drop_when_following: list[bool] = field(default_factory=list)
    phrases: list[tuple[Any, ...]] = field(default_factory=list)
    asides: list[str] = field(default_factory=list)
    base: str = ENGLISH
    names: dict[str, Any] = field(default_factory=dict)
    # Whether a choice of the decision it follows takes no route and
    # passes it (the CLI sets it as it writes `follows`).
    passes: bool = False
    # Whether what the variable holds here was worked out along the
    # story's ways (kinetic_extract.choice_values; docs/plan.md Phase 69
    # item 5), and the `default` line it reads when no way to the test
    # sets it first.
    traced: bool = False
    at_default: str | None = None
    # What the story's ways say of a tie _followed finds (docs/plan.md
    # Phase 69 item 5d; tie_checks), why when they cannot tell (the
    # ledger's `notChecked`), and the arm that ways missing the menu take
    # and no choice of it does: a route with no `when`.
    tie_check: str | None = None
    not_checked: str | None = None
    open_arm: int | None = None
    # Which of the arms written are left once those no value takes are
    # dropped (prepare), and why an arm is, when not as its kind says
    # (never_taken); what the chain is when the `if` chain it follows
    # (docs/plan.md Phase 69 item 5b) became no decision.
    kept: list[int] | None = None
    no_value: dict[int, str] = field(default_factory=dict)
    else_kind: str | None = None
    # Whether it follows the answer to an earlier chain of the same value,
    # which decides it (docs/plan.md Phase 69 item 5e).
    answered: bool = False
    # Whether it is kept a decision though nothing is said between it and
    # the menu it follows (kinetic_extract.flow.settle_straight; docs/
    # plan.md Phase 69 item 6).
    apart: bool = False
    # The languages (base and language files) whose words for this
    # decision fell back to English for a phrase.
    english_for: set[str] = field(default_factory=set)
    # Why the reader picks the arm, when a place the converter does not
    # read sets the variable (unread_reason; item 9k), else None.
    unread: str | None = None
    # The global label the chain is in (the parser sets it): a chain on
    # its parameter that every call gives a literal is a ``pick``.
    label: str | None = None
    # A chain whose tests read_test does not read, named whole (item 9p:
    # word_test): each arm's phrase, None for an `else`; ``variable``
    # then names every variable it reads, ``reads`` lists them.
    named: list[Any] | None = None
    # Its `else` (or absent one) when one test comes before it: that
    # test negated ("met is not set or love under 3").
    named_else: Any = None
    reads: list[str] = field(default_factory=list)
    # Each arm's test as Python, None for an `else`.
    texts: list[str | None] = field(default_factory=list)
    # Why the case a chain with no `else` leaves over may come (prepare;
    # docs/plan.md Phase 69 item 5c), None when it may not.
    left_over: str | None = None
    # Whether it was not converted before docs/plan.md Phase 69 item 7: a
    # question then only where its arms' pictures and sounds stay (prepare),
    # its labels told apart (render).
    as_written: bool = False
    # Whether its arms differ only by the sound heard under the lines after
    # it: a decision though no arm shows anything (kinetic_extract.flow).
    heard: bool = False
    # Whether it is the chain that first reads a challenge's result
    # (kinetic_extract.challenges; docs/plan.md Phase 69 item 10); each
    # arm's words as an outcome (None: as its test says), the caption its
    # call gives, and the words used; and whether it was put where the
    # challenge is, its first test coming later.
    challenge: bool = False
    outcomes: list[Any] | None = None
    asked_as: str | None = None
    said: list[Any] = field(default_factory=list)
    placed: bool = False
    # The label it is the head of the loop of: no question; and, for a
    # chain on one variable, the label it is if the loop changes that.
    loop: str | None = None
    head: str | None = None

    def leftover(self) -> int | None:
        """The arm that is the case no arm written tests, None for a chain
        with an `else` or whose every case is covered."""
        return len(self.heads) - 1 if self.heads and not self.heads[-1] \
            else None

    def leaves_untaken(self, arms: list[int]) -> bool:
        """Whether some way through the followed menus takes none of
        ``arms`` (each the arm's place in ``when``): a choice there
        passes the decision."""
        named = [path for k in arms for path in self.when[k]]
        return any(not any(way[:len(path)] == path for path in named)
                   for way, _value in self.tree.leaves())

    def nested_menus(self) -> list[tuple[tuple[int, ...], Any]]:
        """The menus inside the followed one that its `when` paths go
        through, as (the choice indices leading to it, the menu), outer
        first."""
        out: dict[tuple[int, ...], Any] = {}
        for paths in self.when:
            for path in paths:
                for n in range(1, len(path)):
                    out.setdefault(path[:n], self.tree.menu_at(path[:n + 1]))
        return sorted(out.items(), key=lambda kv: (len(kv[0]), kv[0]))

    def arm_of(self, value: Any) -> int:
        """The arm a value takes: the first whose test holds."""
        for k, test in enumerate(self.tests):
            if test is None or test.holds(value):
                return k
        return len(self.tests) - 1

    def render(self, tag: str, choice: Callable[[str], str] | None = None,
               ) -> tuple[str, list[str], list[str], bool]:
        """(prompt, route labels, asides, fell back to English) in
        ``tag``'s words, each choice text through ``choice``."""
        from .challenges import played_first
        words = Words(tag)
        def name(var: str) -> str:
            said = name_for(self.names, var, tag, self.base)
            return words.say("challenge.result") if said == RETURN_NAME \
                and played_first(self) else said
        labels = [fit(render(p, words, name, choice or (lambda t: t)),
                      LABEL_MAX) for p in self.phrases]
        if self.as_written:
            for k, label in enumerate(labels):
                # No route worded as another (Phase 69 item 7).
                if label in labels[:k]:
                    mark = f" ({k + 1})"
                    labels[k] = fit(label, LABEL_MAX - len(mark)) + mark
        asides = [words.say("aside", label=label) for label in labels]
        if self.challenge and self.kind in ("words", "ranges"):
            prompt = text_tags.cut((choice or (lambda t: t))(self.asked_as),
                                   PROMPT_MAX) if self.asked_as \
                else fit(words.say(DEFAULT_PROMPT), PROMPT_MAX)
        else:
            prompt = fit(words.say("prompt"), PROMPT_MAX)
        return prompt, labels, asides, words.fell_back


def read_chain(conditions: list[str | None],
               variables: dict[str, list[Assignment]],
               fields: bool = False) -> ChainCondition | str:
    """The chain whose arms' conditions are ``conditions`` (None for an
    `else`), or why it stays as before: a test the converter does not
    read, more than one variable, a variable the script does not set, a
    test by size on what is not a whole number. A chain on a variable
    some place the converter does not read sets, or on `_return`, has
    ``unread`` (unread_reason; item 9k). ``fields``: as for read_test."""
    tests: list[Test | None] = []
    for text in conditions:
        if text is None:
            tests.append(None)
            continue
        test, why = read_test(text, variables, fields)
        if test is None:
            return named_chain(conditions, variables) or why \
                or "not a test the converter reads"
        tests.append(test)
    names = list(dict.fromkeys(t.var for t in tests if t is not None))
    if len(names) != 1:
        return named_chain(conditions, variables) or (
            f"reads more than one variable ({', '.join(names)}): not "
            "a condition on one variable")
    var = names[0]
    sets = sets_of(var, variables)
    reason = unread_reason(var, sets)
    if not sets and reason is None:
        return f"{var} is not set by the script ($, default or define)"
    for test in tests:
        if test is None or test.op not in ORDERING:
            continue
        if not _whole(test.values[0]):
            return (f"compares {var} by size with {test.values[0]!r}, not "
                    "a whole number")
        other = next((v for v in (a.literal() for a in sets)
                      if v is not UNKNOWN and not _whole(v)), UNKNOWN)
        if other is not UNKNOWN:
            return (f"compares {var} by size, but the script also sets it "
                    f"to {other!r}")
    return ChainCondition(var, tests, [], [], False, unread=reason,
                          texts=list(conditions))


def named_chain(conditions: list[str | None],
                variables: dict[str, list[Assignment]],
                ) -> ChainCondition | str | None:
    """A chain read_test does not read, its tests named whole (item 9p:
    word_test): a words decision the reader picks, every arm a route,
    each labelled by its test, an `else` by the one test before it
    negated, else "Otherwise". Why not (the first test a part of which
    is not named), or None for a chain with no test."""
    phrases: list[Any] = []
    reads: dict[str, bool] = {}
    for text in conditions:
        if text is None:
            phrases.append(None)
            continue
        phrase, read, why = word_test(text, variables)
        if phrase is None:
            return why
        phrases.append(phrase)
        for var, plain in read.items():
            reads[var] = reads.get(var, False) or plain
    if not reads:
        return None
    for var, plain in reads.items():
        # A value the test reads itself is named only when every place
        # that sets it is one the converter reads: a parameter, a loop
        # variable, `_return`, a value set in Python or by a screen is the
        # state of one call, turn or screen, not words a reader can match
        # to the story (item 9k: one variable alone is still read as the
        # reader picks). An object whose attribute the test reads, or a
        # collection it looks in, may be made any way.
        sets = sets_of(var, variables) if plain else variables.get(var, [])
        why = (_items_unread(var[:-len(ITEMS)], variables)
               if var.endswith(ITEMS)
               else unread_reason(var, [a for a in sets
                                        if not _python_literal(a)
                                        and not _story_copy(a, variables)])
               if plain else _held_unread(var, sets))
        if why is not None:
            return f"{why}: run-time state, in a test named whole"
    reads = {var: plain for var, plain in reads.items()
             if not var.endswith(ITEMS)}
    tested = [text for text in conditions if text is not None]
    otherwise = (word_test(tested[0], variables, negate=True)[0]
                 if len(tested) == 1 else None)
    unread = next((why for v in reads
                   if (why := unread_reason(v, sets_of(v, variables)))
                   is not None), None)
    return ChainCondition(", ".join(reads), [None] * len(conditions), [],
                          [], False, unread=unread, named=phrases,
                          named_else=otherwise, reads=list(reads),
                          texts=list(conditions))


def written_chain(conditions: list[str | None],
                  variables: dict[str, list[Assignment]], why: str
                  ) -> ChainCondition:
    """A chain neither reader reads, for the reason ``why``: the reader
    picks, each arm's test said as far as the converter names it and else
    as the script writes it (docs/plan.md Phase 69 item 7)."""
    reads: list[str] = []
    for text in conditions:
        reads += _reads(text) if text is not None else []
    tested = [text for text in conditions if text is not None]
    return ChainCondition(
        ", ".join(dict.fromkeys(reads)) or tested[0],
        [None] * len(conditions), [], [], False, unread=why,
        named=[None if text is None else written_test(text, variables)
               for text in conditions],
        named_else=written_test(tested[0], variables, negate=True)
        if len(tested) == 1 else None,
        reads=list(dict.fromkeys(reads)), texts=list(conditions),
        as_written=True)


def _reads(text: str) -> list[str]:
    """The names a test reads, not the functions it calls."""
    try:
        tree = ast.parse(text.strip(), mode="eval")
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return []
    called = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    held = {id(n.value) for n in ast.walk(tree)
            if isinstance(n, ast.Attribute)}
    return [dotted for n in ast.walk(tree) if id(n) not in called | held
            and (dotted := _dotted(n)) is not None]


def written_test(text: str, variables: dict[str, list[Assignment]],
                 negate: bool = False) -> tuple[Any, ...]:
    """A test's phrase, its parts the converter does not name said as the
    script writes them (written_chain)."""
    try:
        node = ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        code = " ".join(text.split())
        return ("code", f"not ({code})" if negate else code)
    try:
        return _said(node, negate, variables)
    except RecursionError:
        return ("code", " ".join(text.split()))


def _said(node: ast.AST, negate: bool,
          variables: dict[str, list[Assignment]]) -> tuple[Any, ...]:
    while isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        negate, node = not negate, node.operand
    try:
        return _tree_phrase(_logic(node, negate, variables, {}))
    except _Unnamed:
        pass
    parts: list[ast.AST] = []
    every = not negate
    if isinstance(node, ast.BoolOp):
        parts, every = node.values, isinstance(node.op, ast.And) != negate
    elif isinstance(node, ast.Compare) and len(node.ops) > 1:
        sides = [node.left, *node.comparators]
        parts = [ast.Compare(sides[k], [op], [sides[k + 1]])
                 for k, op in enumerate(node.ops)]
    if parts:
        out = _said(parts[0], negate, variables)
        for part in parts[1:]:
            out = ("and" if every else "or", out,
                   _said(part, negate, variables))
        return out
    pair = _said_pair(node, negate) if isinstance(node, ast.Compare) \
        else None
    if pair is not None:
        return pair
    code = _code(node)
    if isinstance(node, (ast.Name, ast.Attribute, ast.Subscript)) \
            or persistent_field(node) is not None:
        return ("notSet" if negate else "set", code)
    if negate:
        code = f"not {code}" if isinstance(node, ast.Call) \
            else f"not ({code})"
    return ("code", code)


def _code(node: ast.AST) -> str:
    """A value as the script writes it, a persistent field by its name."""
    return persistent_field(node) or ast.unparse(node)


def _said_pair(node: ast.Compare, negate: bool
               ) -> tuple[Any, ...] | None:
    """Two values compared, None for a comparison the converter has no
    words for."""
    op = _OPS.get(type(node.ops[0]))
    left, right = node.left, node.comparators[0]
    if op is None:
        return None
    if op in _FLIPPED and _literals(left, False) is not None:
        left, right, op = right, left, _FLIPPED[op]
    values = _literals(right, op in ("in", "not in"))
    a = _code(left)
    if values is not None and _literals(left, False) is None and not (
            op in ORDERING and not _whole(values[0])):
        test = Test(a, op, values)
        said = _test_phrase(test.negated() if negate else test)
        return None if said == SOMETIMES else said
    if op in ("in", "not in"):
        value = _literals(left, False)
        return ("has" if (op == "in") != negate else "hasNot", _code(right),
                ("value", value[0]) if value is not None else ("term", a))
    if op in ("is", "is not"):
        return ("is" if (op == "is") != negate else "isNot", a,
                ("term", _code(right)))
    return ("than", _THAN[_NEGATED[op] if negate else op], a, _code(right))


def _held_unread(var: str, sets: list[Assignment]) -> str | None:
    """Why an object or collection a test reads into (an attribute, `in`,
    `len`) is run-time state, else None. One the script makes as a
    `default` or `define`, sets to a list, tuple, set or dict written out
    or builds from a class (`Stats()`, a capitalised name), in label flow
    or Python, is the story's; one set from another call (such as
    `random.sample(...)`), from another variable or any other way holds
    what one run happened to put there."""
    for a in sets:
        if a.unread() is None or a.op in ("default", "define"):
            continue
        text = a.value.strip()
        if a.op == "python":
            # The Python line as written: `name = value`.
            head, eq, rest = text.partition("=")
            text = rest.strip() if eq and not rest.startswith("=") else ""
        try:
            node = ast.parse(text, mode="eval").body if text else None
        except (SyntaxError, ValueError):
            node = None
        if a.op in ("=", "python") and (
                isinstance(node, (ast.List, ast.Tuple, ast.Set, ast.Dict))
                or (isinstance(node, ast.Call)
                    and (_dotted(node.func) or "_").rpartition(".")[2][:1]
                    .isupper())):
            continue
        return f"{var} {a.unread()} at {a.source}"
    return None


def _python_literal(a: Assignment) -> bool:
    """Whether Python code sets the variable to a literal, or adds or
    takes a number from it (`won = True` in a `python:` block or a
    function declaring it `global`): words a test names it by stay true
    (item 9p2), where a roll or a function's result would not."""
    if a.op != "python":
        return False
    m = re.match(r"(?:store\.)?[A-Za-z_]\w*\s*(\+=|-=|=)(?!=)\s*(.*)$",
                 a.value.strip())
    if m is None:
        return False
    value = _literal_of(m.group(2).strip())
    if m.group(1) == "=":
        return value is not UNKNOWN and _plain(value)
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _story_copy(a: Assignment, variables: dict[str, list[Assignment]],
                seen: frozenset[str] = frozenset()) -> bool:
    """Whether ``a`` sets the variable to another one (`$ mood = start_mood`)
    that the script sets only where the converter reads it, or by such
    copies in turn (item 9p2): its value is still the story's."""
    if a.op not in ("=", "python"):
        return False
    text = a.value.strip()
    if a.op == "python":
        # The Python line as written: `name = value` (not `+=`).
        m = re.match(r"(?:store\.)?[A-Za-z_]\w*\s*=(?!=)\s*(.*)$", text)
        text = m.group(1).strip() if m else ""
    try:
        node = ast.parse(text, mode="eval").body if text else None
    except (SyntaxError, ValueError, RecursionError):
        return False
    name = _variable(node)[0] if isinstance(node, (ast.Name, ast.Attribute)) \
        else None
    if name is None or name == "_return" or name == a.var \
            or name in seen or len(seen) > 8 or name not in variables:
        return False
    inner = seen | {a.var}
    return all(b.unread() is None or _python_literal(b)
               or _story_copy(b, variables, inner)
               for b in variables[name])


def _items_unread(var: str, variables: dict[str, list[Assignment]],
                  ) -> str | None:
    """Why a part of the collection ``var`` a test reads (`flags["met"]`)
    is run-time state, else None (docs/plan.md Phase 60 item 9p2): every
    place that sets the collection writes it out as a literal (a
    `default`, `define`, `$` line or Python), and every change in place
    sets a part by literal keys to a literal (`flags["met"] = True`), or
    adds or takes a number from one (`flags["visits"] += 2`). A change by
    a computed key or value, a method changing it (`flags.update(...)`)
    or `del` could put anything there."""
    for a in variables.get(var, []):
        text = a.value.strip()
        if a.op == "python":
            _head, eq, rest = text.partition("=")
            text = rest.strip() if eq and not rest.startswith("=") else ""
        if a.op in ("default", "define", "=", "python") \
                and isinstance(_literal_of(text), (list, tuple, set, dict)):
            continue
        return f"{var} {a.unread() or 'is set otherwise'} at {a.source}"
    for a in variables.get(var + ITEMS, []):
        if not _literal_item_set(var, a):
            return (f"{var} is changed at {a.source} in a way the converter "
                    "does not read")
    return None


def _literal_of(text: str) -> Any:
    try:
        return ast.literal_eval(text) if text else UNKNOWN
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        return UNKNOWN


def _literal_item_set(var: str, a: Assignment) -> bool:
    """Whether the change ``a`` sets a part of ``var`` by literal keys to a
    literal, or adds or takes a number from one."""
    if a.op not in ("=", "+=", "-="):
        return False
    try:
        (stmt,) = ast.parse(a.value.strip()).body
    except (SyntaxError, ValueError, RecursionError):
        return False
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
        target, value = stmt.targets[0], literal_node(stmt.value)
        if value is UNKNOWN:
            return False
    elif isinstance(stmt, ast.AugAssign) \
            and isinstance(stmt.op, (ast.Add, ast.Sub)):
        target, value = stmt.target, literal_node(stmt.value)
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return False
    else:
        return False
    if not isinstance(target, ast.Subscript):
        return False
    while isinstance(target, ast.Subscript):
        if literal_node(target.slice) is UNKNOWN:
            return False
        target = target.value
    return _variable(target)[0] == var


def unread_reason(var: str, sets: list[Assignment]) -> str | None:
    """Why the reader, not the script as the converter reads it, picks
    ``var``'s arm (item 9k): `_return`, or the first place that sets it
    the converter does not read (Assignment.unread; a label parameter, an
    argument or a loop first), with its source and how many more; None
    when every place is read."""
    if var == "_return":
        return f"_return {RETURNED}"
    unread = [(a, why) for a in sets if (why := a.unread()) is not None]
    if not unread:
        return None
    unread.sort(key=lambda pair: pair[0].op not in _FIRST_UNREAD)
    first, why = unread[0]
    more = len(unread) - 1
    return (f"{var} {why} at {first.source}"
            + (f", and {more} more place{'s' if more > 1 else ''} the "
               "converter does not read set it" if more else ""))


# --------------------------------------------------------------------------
# Whole-number ranges: sorted, disjoint inclusive (low, high), None open
# --------------------------------------------------------------------------

Ranges = list[tuple[int | None, int | None]]


def normal(ranges: Ranges) -> Ranges:
    def low(r: tuple[int | None, int | None]) -> float:
        return float("-inf") if r[0] is None else r[0]
    out: Ranges = []
    for lo, hi in sorted(ranges, key=low):
        if lo is not None and hi is not None and lo > hi:
            continue
        if out:
            plo, phi = out[-1]
            if phi is None or (lo is not None and lo <= phi + 1) \
                    or lo is None:
                out[-1] = (plo, None if phi is None or hi is None
                           else max(phi, hi))
                continue
        out.append((lo, hi))
    return out


def complement(ranges: Ranges) -> Ranges:
    out: Ranges = []
    at: int | None = None   # the lowest number not yet covered; None: -inf
    open_low = True
    for lo, hi in normal(ranges):
        if lo is not None and (open_low or at is None or at <= lo - 1):
            out.append((None if open_low else at, lo - 1))
        if hi is None:
            return out
        at, open_low = hi + 1, False
    out.append((None if open_low else at, None))
    return out


def union(a: Ranges, b: Ranges) -> Ranges:
    return normal(a + b)


def minus(a: Ranges, b: Ranges) -> Ranges:
    return complement(union(complement(a), b))


# --------------------------------------------------------------------------
# Phrases and words
# --------------------------------------------------------------------------

def or_join(parts: list[tuple[Any, ...]]) -> tuple[Any, ...]:
    out = parts[0]
    for part in parts[1:]:
        out = ("or", out, part)
    return out


def range_phrase(var: str, ranges: Ranges, rest: bool) -> tuple[Any, ...]:
    if rest and len(ranges) > 2:
        return ("otherwise",)
    parts: list[tuple[Any, ...]] = []
    for lo, hi in ranges:
        if lo is None and hi is None:
            return ("otherwise",)
        if lo is None:
            parts.append(("under", var, hi + 1))
        elif hi is None:
            parts.append(("atLeast", var, lo))
        elif lo == hi:
            parts.append(("exactly", var, lo))
        elif hi == lo + 1:
            parts.append(("either", var, lo, hi))
        else:
            parts.append(("between", var, lo, hi))
    return or_join(parts)


def words_phrase(var: str, test: Test) -> tuple[Any, ...] | None:
    truth = test.truth()
    if truth is not None:
        return ("set", var) if truth else ("notSet", var)
    if test.op in ("==", "in"):
        return ("is", var, or_join([("value", v) for v in test.values]))
    if test.op in ("!=", "not in") and len(test.values) == 1:
        return ("isNot", var, ("value", test.values[0]))
    return None


def value_text(value: Any) -> str:
    return value if isinstance(value, str) else repr(value)


def _as_text(words: str) -> str:
    """A name or value said in the converter's words, its `[` written
    `[[`, so the fill of Ren'Py's `[name]` fields (kinetic_extract.fill;
    docs/plan.md Phase 60 item 9q) shows it as written."""
    return words.replace("[", "[[")


def fit(text: str, limit: int) -> str:
    """The converter's words cut to ``limit`` with an ellipsis, a tag a
    choice's text brings never split or left open (text_tags.cut;
    docs/plan.md Phase 60 item 9o3g)."""
    return text_tags.cut(text, limit, "…")


def render(phrase: tuple[Any, ...], words: "Words",
           name: Callable[[str], str], choice: Callable[[str], str]) -> str:
    kind = phrase[0]
    if kind == "text":
        # A choice's text as written, which `strings` translate, cut as
        # its route label is (docs/plan.md Phase 60 item 9o3h).
        return text_tags.cut(choice(phrase[1]), LABEL_MAX)
    if kind == "value":
        return _as_text(value_text(phrase[1]))
    if kind == "term":
        return _as_text(name(phrase[1]))
    if kind == "code":
        # A test the converter has no words for (Phase 69 item 7).
        said = name(phrase[1])
        return _as_text(said if said != phrase[1]
                        else said.replace("{", "{{"))
    if kind == "or":
        return words.say("or", first=render(phrase[1], words, name, choice),
                         second=render(phrase[2], words, name, choice))
    if kind == "chose":
        return words.say("chose",
                         choice=render(phrase[1], words, name, choice))
    if kind in ("atLeast", "under", "exactly"):
        return words.say(kind, name=_as_text(name(phrase[1])),
                         n=str(phrase[2]))
    if kind in ("between", "either"):
        return words.say(kind, name=_as_text(name(phrase[1])),
                         low=str(phrase[2]), high=str(phrase[3]))
    if kind in ("set", "notSet"):
        return words.say(kind, name=_as_text(name(phrase[1])))
    if kind in ("is", "isNot", "has", "hasNot"):
        return words.say(kind, name=_as_text(name(phrase[1])),
                         value=render(phrase[2], words, name, choice))
    if kind == "and":
        return words.say("and", first=render(phrase[1], words, name, choice),
                         second=render(phrase[2], words, name, choice))
    if kind == "than":
        # Two values compared (item 9p): "love more than trust".
        return words.say(phrase[1], name=_as_text(name(phrase[2])),
                         other=_as_text(name(phrase[3])))
    if kind == "challenge":
        return words.say(f"challenge.{phrase[1]}")
    return words.say("otherwise")


@lru_cache(maxsize=None)
def load_words() -> dict[str, dict[str, str]]:
    """converter/condition-words.json's languages: tag -> key -> text
    (SystemExit when it cannot be read)."""
    try:
        table = json.loads(Path(WORDS_FILE).read_text(encoding="utf-8"))
        languages = table["languages"]
        if not isinstance(languages.get(ENGLISH), dict):
            raise KeyError(ENGLISH)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise SystemExit(
            f"kinetic-extract: cannot read the condition words "
            f"{WORDS_FILE} ({exc}); run `npm run i18n` in player/ to write "
            "it") from None
    return {tag: words for tag, words in languages.items()
            if isinstance(words, dict)}


# Spanish of Latin America and the Caribbean (player/src/i18n/
# languages.ts, REGION_GROUPS).
_ES_419 = frozenset("AR BO BR BZ CL CO CR CU DO EC GT HN MX NI PA PE PR "
                    "PY SV US UY VE".split())


def match_tag(tag: str, available: list[str]) -> str | None:
    """The catalogue language for a game's ``tag``, as the player matches
    a reader's language (player/src/i18n/languages.ts, in short): the
    same tag; else the same language, Chinese by script (a Taiwan, Hong
    Kong or Macau region is Traditional), `es` of a Latin American region
    `es-419`, `pt` `pt-BR` unless another region is named, else the plain
    language, else its first regional form. None when none."""
    lower = {t.lower(): t for t in available}
    if tag.lower() in lower:
        return lower[tag.lower()]
    parts = tag.replace("_", "-").split("-")
    lang = parts[0].lower()
    script = next((p.title() for p in parts[1:]
                   if len(p) == 4 and p.isalpha()), "")
    region = next((p.upper() for p in parts[1:]
                   if (len(p) == 2 and p.isalpha())
                   or (len(p) == 3 and p.isdigit())), "")
    same = sorted(t for t in available if t.split("-")[0].lower() == lang)
    if not same:
        return None
    def find(name: str) -> str | None:
        return lower.get(name.lower())
    if lang == "zh":
        want = script or ("Hant" if region in ("TW", "HK", "MO") else "Hans")
        return find(f"zh-{want}")
    if lang == "es" and region in _ES_419 and find("es-419"):
        return find("es-419")
    if lang == "pt":
        return find("pt-BR" if region in ("", "BR") else "pt-PT") or same[0]
    return find(lang) or same[0]


class Words:
    """The converter's phrases in one language, English for one it lacks
    (``fell_back`` then True)."""

    def __init__(self, tag: str) -> None:
        table = load_words()
        self.english = table[ENGLISH]
        found = match_tag(tag, list(table))
        self.own = table.get(found, {}) if found else {}
        self.is_english = found == ENGLISH
        self.fell_back = False

    def say(self, key: str, **params: str) -> str:
        # A key of another group of the converter's words (`menu.next`).
        full = ("converter." + key) if "." in key else KEY + key
        text = self.own.get(full)
        if text is None:
            text = self.english.get(full, "")
            self.fell_back = self.fell_back or not self.is_english
        for param, value in params.items():
            text = text.replace("{" + param + "}", value)
        return text


def name_for(names: dict[str, Any], var: str, tag: str, base: str) -> str:
    """The reader's words for ``var`` in ``tag``: the names file's one
    string, or its entry for the language (matched as match_tag does),
    else for the base language, else the variable's name."""
    entry = names.get(var)
    if isinstance(entry, str):
        return entry
    if isinstance(entry, dict) and var != RETURN_NAME:
        # (`_return`'s object names the values a screen returns,
        # kinetic_extract.screen_choices.)
        for want in (tag, base):
            found = match_tag(want, list(entry))
            if found is not None:
                return entry[found]
    return var


# The names file's key whose object names values, not languages: the
# values a screen's buttons return (docs/plan.md Phase 61 item 8).
RETURN_NAME = "_return"


def _words_entry(entry: Any) -> bool:
    """Whether a names file entry is words: a string, or an object of
    language tag to string."""
    if isinstance(entry, str) and entry.strip():
        return True
    return isinstance(entry, dict) and bool(entry) and all(
        isinstance(k, str) and isinstance(v, str) and v.strip()
        for k, v in entry.items())


def names_option(text: str) -> dict[str, Any]:
    """`--condition-names FILE`: a JSON object mapping a variable to its
    reader words, a string for every language or an object of language
    tag to string; `_return` may map instead an object of returned value
    to such words (docs/plan.md Phase 61 item 8). ValueError (argparse's
    message) when it is not."""
    try:
        data = json.loads(Path(text).read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"cannot read {text}: {exc.strerror or exc}") \
            from None
    except ValueError as exc:
        raise ValueError(f"{text} is not JSON: {exc}") from None
    if not isinstance(data, dict):
        raise ValueError(f"{text} is not a JSON object of variable names")
    for var, entry in data.items():
        if var == RETURN_NAME and isinstance(entry, dict) and entry:
            bad = [value for value, words in entry.items()
                   if not _words_entry(words)]
            if not bad:
                continue
            raise ValueError(
                f"{text}: {var!r} value {bad[0]!r} must be named in words: "
                "a string, or an object of language tag to string")
        if _words_entry(entry):
            continue
        raise ValueError(
            f"{text}: {var!r} must name the variable in words: a string, "
            "or an object of language tag to string")
    return data


# --------------------------------------------------------------------------
# prepare: kinds, dead arms, labels
# --------------------------------------------------------------------------

Before = Callable[[Any, dict[str, Any], Any],
                  list[tuple[Any, str | None]] | None]


@dataclass
class ChoiceTree:
    """What each choice of a menu leaves a variable as when a chain after
    it reads it (_followed): per choice, its value (``values[k]``, with
    ``nested[k]`` None), or the tree of the one menu nested in that
    choice whose choices set it (docs/plan.md Phase 61 item 11: a variable
    set at nested menus; written in its block, or since Phase 63 item 7
    reached from it by `jump`), the value then that menu's choices
    leave."""

    record: Any
    values: list[Any]
    nested: list["ChoiceTree | None"]

    def leaves(self, prefix: tuple[int, ...] = ()
               ) -> list[tuple[tuple[int, ...], Any]]:
        """Every way through the menus, as (the choice indices from this
        menu inwards, the value it leaves), in choice order."""
        out: list[tuple[tuple[int, ...], Any]] = []
        for k, value in enumerate(self.values):
            inner = self.nested[k]
            if inner is None:
                out.append((prefix + (k,), value))
            else:
                out += inner.leaves(prefix + (k,))
        return out

    def menu_at(self, path: tuple[int, ...]) -> Any:
        """The menu the choices of ``path`` (from this menu inwards) end
        in: this one for (k,), the nested one for (k, j), and so on."""
        tree = self
        for k in path[:-1]:
            inner = tree.nested[k]
            assert inner is not None, path
            tree = inner
        return tree.record

    def ways(self, arm_of: Callable[[Any], int]
             ) -> list[tuple[tuple[int, ...], int]]:
        """Each choice, or path through nested menus, with the arm its
        value takes, as few as say it: a choice whose nested menu's ways
        all take one arm is that choice alone."""
        out: list[tuple[tuple[int, ...], int]] = []
        for k, value in enumerate(self.values):
            inner = self.nested[k]
            if inner is None:
                if value is not NEVER:
                    out.append(((k,), arm_of(value)))
                continue
            arms = {arm_of(v) for _path, v in inner.leaves()
                    if v is not NEVER}
            if len(arms) == 1:
                out.append(((k,), arms.pop()))
            else:
                out += [((k,) + path, arm)
                        for path, arm in inner.ways(arm_of)]
        return out


# The menu and choice a menu is nested in (None: none).
Parent = Callable[[Any], tuple[Any, int] | None]


def _written(record: Any) -> tuple[Any, int] | None:
    """The menu whose choice block the record is written in, and that
    choice's index (the parser's ``parent_menu``, ``parent_choice``)."""
    menu = getattr(record, "parent_menu", None)
    return None if menu is None else (menu, record.parent_choice)


def _ancestors(record: Any, parent: Parent = _written) -> list[Any]:
    """The record, then each menu ``parent`` nests the one before in,
    outwards."""
    chain = [record]
    while len(chain) < 1000:
        up = parent(chain[-1])
        if up is None or any(up[0] is menu for menu in chain):
            break
        chain.append(up[0])
    return chain


def _choice_tree(record: Any, chosen: list[Assignment],
                 choice_of: dict[str, tuple[Any, int]],
                 holding: list[Any], initial: Any,
                 parent: Parent = _written) -> ChoiceTree | None:
    """``record``'s ChoiceTree: a choice's value is its last assignment in
    its block, else the tree of the one menu of ``holding`` (the menus
    that set the variable and those holding them) ``parent`` nests in
    that choice, else ``initial``. None when a choice both sets it and
    holds such a menu, or holds two, or a menu on the way is a chain."""
    if getattr(record, "condition", None) is not None:
        return None
    count = len(record.choices)
    values: list[Any] = [initial] * count
    nested: list[ChoiceTree | None] = [None] * count
    direct = [False] * count
    for a in chosen:
        holder, k = choice_of[a.source]
        if holder is record and k < count:
            values[k], direct[k] = a.literal(), True
    for k in range(count):
        inside = [menu for menu in holding
                  if (up := parent(menu)) is not None
                  and up[0] is record and up[1] == k]
        if not inside:
            continue
        if direct[k] or len(inside) > 1:
            return None
        inner = _choice_tree(inside[0], chosen, choice_of, holding, initial,
                             parent)
        if inner is None:
            return None
        nested[k] = inner
    return ChoiceTree(record, values, nested)


def _followed(var: str, sets: list[Assignment],
              choice_of: dict[str, tuple[Any, int]],
              before: Before | None = None,
              jumped: Parent | None = None,
              ) -> tuple[ChoiceTree, dict[str, Any] | None] | None:
    """(the followed menu's ChoiceTree, where the value of the choices
    that set nothing came from when label flow reset it, as
    ChainCondition.start) when every assignment of ``var`` but one
    `default`/`define` is a literal, in the choice blocks of one menu
    and of menus written in its choice blocks (docs/plan.md Phase 61 item
    11: one menu per choice, at any depth), or in label flow before the
    menu (item 6c: ``before``, the walk's Resets.values_before, gives the
    one value those leave as the menu opens, which the choices that set
    nothing keep); else None. The menu followed is the innermost one
    whose blocks hold every choice that sets it, so a variable one menu's
    choices set follows that menu, as before; two menus not nested in one
    another's choices (siblings) follow none. When no menu holds every
    setting one as written, a menu ``jumped`` (the walk's program,
    flow.Resets.jump_parent) says a choice reaches by `jump` counts as
    nested in that choice too (docs/plan.md Phase 63 item 7; the walk's
    layout confirms it, timeline.nested_for)."""
    defaults = [a for a in sets if a.op in ("default", "define")]
    others = [a for a in sets if a.op not in ("default", "define")]
    if len(defaults) > 1 or not others:
        return None
    default = defaults[0].literal() if defaults else None
    if default is UNKNOWN:
        return None
    chosen = [a for a in others if a.source in choice_of]
    resets = [a for a in others if a.source not in choice_of]
    if not chosen:
        return None
    if any(a.op != "=" or a.literal() is UNKNOWN for a in others):
        return None
    setters = list({id(choice_of[a.source][0]): choice_of[a.source][0]
                    for a in chosen}.values())

    def nesting(parent: Parent) -> tuple[list[list[Any]], list[Any]]:
        chains = [_ancestors(menu, parent) for menu in setters]
        return chains, [menu for menu in chains[0] if all(
            any(menu is m for m in chain) for chain in chains[1:])]

    parent: Parent = _written
    chains, common = nesting(parent)
    if not common and jumped is not None:
        def parent(record: Any) -> tuple[Any, int] | None:
            return _written(record) or jumped(record)
        chains, common = nesting(parent)
    if not common:
        return None
    record = common[0]
    holding: list[Any] = []
    for chain in chains:
        for menu in chain:
            if menu is record:
                break
            if all(menu is not m for m in holding):
                holding.append(menu)
    if getattr(record, "condition", None) is not None:
        return None
    initial = default
    start = None
    if resets:
        got = None if before is None else before(
            record, {a.source: a.literal() for a in resets}, default)
        if not got:
            return None
        initial = got[0][0]
        if any(type(v) is not type(initial) or v != initial
               for v, _source in got):
            return None
        start = {"value": initial,
                 "resets": [s for _v, s in got if s is not None],
                 "default": defaults[0].source
                 if defaults and any(s is None for _v, s in got) else None}
    tree = _choice_tree(record, chosen, choice_of, holding, initial, parent)
    if tree is None:
        return None
    if _every_way_sets(tree, chosen, choice_of):
        start = None   # every choice sets it: no choice keeps the start
    return tree, start


def _every_way_sets(tree: ChoiceTree, chosen: list[Assignment],
                    choice_of: dict[str, tuple[Any, int]]) -> bool:
    """Whether every way through ``tree``'s menus passes a choice that
    sets the variable, so no way keeps the value it had before."""
    setting = {(id(choice_of[a.source][0]), choice_of[a.source][1])
               for a in chosen}
    return all((id(tree.record), k) in setting
               or (inner is not None
                   and _every_way_sets(inner, chosen, choice_of))
               for k, inner in enumerate(tree.nested))


def start_sources(start: dict[str, Any]) -> str:
    """Where a ChainCondition.start (or the ledger's `startingValue`)
    came from, in words: "the reset at A", "the resets at A and B" (each
    last on a way to the menu), then "and the default at C" when a way
    passes none."""
    resets = [str(r) for r in start.get("resets") or []]
    said = (f"the reset{'s' if len(resets) != 1 else ''} at "
            + (", ".join(resets[:-1]) + " and " + resets[-1]
               if len(resets) > 1 else "".join(resets)))
    if start.get("default"):
        said += f" and the default at {start['default']}"
    return said


def _within(cond: ChainCondition, tree: ChoiceTree, sets: list[Assignment],
            ties: Callable[[], Any]) -> ChoiceTree | None:
    """The menu, of ``tree`` and those nested in it, whose choice the
    reader comes to the chain ``cond`` with still to be told: ``tree``,
    unless the story comes to it from one choice of its menu alone, then the
    tree nested there; None when that choice leaves one value."""
    inner: ChoiceTree | None = tree
    while inner is not None:
        only = ties().only_by(cond.record, cond.variable, sets, inner.record)
        if only is None:
            return inner
        inner = inner.nested[only]
    return None


def classify(cond: ChainCondition, sets: list[Assignment],
             choice_of: dict[str, tuple[Any, int]],
             before: Before | None = None,
             jumped: Parent | None = None,
             ties: Callable[[], Any] | None = None,
             name_sets: NameSets | None = None) -> list[int]:
    """Set ``cond``'s kind and phrases (and for `follows` its record and
    `when`); the arms no value takes, which the caller drops. ``before``
    and ``jumped`` as for _followed; ``ties`` gives the story's ways
    (kinetic_extract.choice_values.Ties), read for a chain _followed does
    not tie and for one the story comes to before the choice. A variable
    code sets by its name (``name_sets``) is the reader's to say."""
    var = cond.variable
    if name_sets is not None and not cond.unread:
        cond.unread = name_sets.why(var, True)
        if cond.unread is not None:
            ties = None
    if ties is not None and not cond.unread:
        # A call before it whose label is not read may have set it
        # (docs/plan.md Phase 69 item 9b).
        cond.unread = ties().unseen_before(cond.record, var, sets)
        if cond.unread is not None:
            ties = None
    count = len(cond.tests)
    cond.drop_when_following = [False] * count
    cond.phrases = [("otherwise",)] * count
    followed = None if cond.unread else _followed(var, sets, choice_of,
                                                  before, jumped)
    if ties is not None:
        if ties().reads_default(cond.record, var, sets):
            default = next(a for a in sets if a.op in ("default", "define"))
            cond.kind, cond.unread = "words", None
            cond.traced, cond.at_default = True, default.source
            arm = cond.arm_of(default.literal())
            return [k for k in range(count) if k != arm]
        lost: set[int] = set()
        if followed is not None and (
                followed[1] is None or followed[1]["default"] is not None) \
                and ties().set_before(var, sets) and not _every_way_sets(
                    followed[0], [a for a in sets if a.source in choice_of],
                    choice_of):
            followed = None   # a choice keeps what is not known
        kept = followed
        if followed is not None:
            cond.tie_check, missed, cond.not_checked = ties().check(
                cond.record, var, sets, followed[0])
            lost = missed - {arm for _p, arm in followed[0].ways(cond.arm_of)}
            if missed or cond.tie_check == "disproved":
                followed = None
        if followed is None:
            followed = ties().tie(cond.record, var, sets, cond.arm_of)
            if followed is not None:
                cond.traced, cond.unread, cond.not_checked = True, None, None
            elif len(lost) == 1 and cond.tie_check != "disproved":
                # Right after every choice; the ways that miss the menu
                # are asked, their arm among the routes.
                followed, (cond.open_arm,) = kept, lost
            elif kept is not None and not lost \
                    and cond.tie_check != "disproved":
                followed = kept   # a reader who made no pick is asked
        if followed is not None and len(
                {arm for _p, arm in followed[0].ways(cond.arm_of)}) > 1:
            # In one choice of the menu (docs/plan.md Phase 69 item 8): the
            # menu inside it whose choices decide it, or its one arm.
            inner = _within(cond, followed[0], sets, ties)
            if inner is followed[0]:
                pass
            elif inner is not None:
                followed = inner, followed[1]
            elif len(ties().arms(cond.record, var, sets, cond.arm_of)
                     or ()) == 1:
                followed = None
        if followed is None and cond.tie_check != "disproved":
            taken_there = ties().arms(cond.record, var, sets, cond.arm_of)
            if taken_there is not None:
                cond.unread = None
                cond.no_value = {
                    k: f"no value {var} has on a way to the test takes it"
                    for k in range(count) if k not in taken_there}
                if len(taken_there) == 1:
                    cond.kind, cond.traced = "words", True
                    return list(cond.no_value)
    if followed is not None:
        tree, cond.start = followed
        taken: list[list[tuple[int, ...]]] = [[] for _ in range(count)]
        for path, arm in tree.ways(cond.arm_of):
            taken[arm].append(path)
        cond.kind, cond.follow, cond.when = "follows", tree.record, taken
        cond.tree = tree
        for k in range(count):
            if taken[k]:
                # Each choice whole, cut where it is said (render): the
                # last choice of a path through nested menus.
                cond.phrases[k] = ("chose", or_join(
                    [("text", tree.menu_at(path).whole_choice(path[-1]))
                     for path in taken[k]]))
        never = [path for path, value in tree.leaves() if value is NEVER]
        if never:
            # A choice no way leads on from to the test takes no arm; the
            # first takes it in ``when`` alone, so no reader passes the
            # decision by it.
            next(paths for paths in taken if paths).extend(never)
        explicit = sum(1 for k in range(count - 1) if taken[k])
        if cond.absent_else and taken[-1] and explicit >= 2:
            cond.drop_when_following[-1] = True
        if cond.open_arm is not None:
            cond.phrases[cond.open_arm] = _arm_words(cond, cond.open_arm)
        return [k for k in range(count)
                if not taken[k] and k != cond.open_arm]
    if var == RETURN_NAME:
        cond.unread = unread_reason(var, sets)
    if cond.unread:
        # The reader picks: no value is known, so every arm is one some
        # value takes.
        sets = sets + [Assignment(var, "python", "", "")]
    known = [a.literal() for a in sets]
    given = _given_numbers(sets) if ties is not None else None
    ranges = [t.whole_numbers() if t is not None else [] for t in cond.tests]
    numeric = all(r is not None for r in ranges) and all(
        v is UNKNOWN or _whole(v) for v in known) and (
        any(a.op in ("+=", "-=") for a in sets)
        or any(_whole(v) for v in known)
        or any(t is not None and t.op in ORDERING for t in cond.tests))
    if numeric:
        cond.kind = "ranges"
        before: Ranges = []
        dead = []
        for k, test in enumerate(cond.tests):
            own = complement(before) if test is None \
                else minus(ranges[k] or [], before)
            before = union(before, own)
            if own and given is not None and k not in cond.no_value \
                    and not given(own):
                cond.no_value[k] = f"no value the game gives {var} takes it"
            if k in cond.no_value or not own and not (
                    test is None and cond.unread and any(cond.heads[k:])):
                dead.append(k)
            elif not own:
                # Its `else` takes a value that is no whole number.
                cond.phrases[k] = ("otherwise",)
            else:
                cond.phrases[k] = range_phrase(var, own, test is None)
        return dead
    cond.kind = "words"
    taking: list[list[Assignment]] = [[] for _ in range(count)]
    for a, value in zip(sets, known):
        if value is UNKNOWN:
            for arm in taking:
                arm.append(a)
        else:
            taking[cond.arm_of(value)].append(a)
    dead = []
    for k, test in enumerate(cond.tests):
        arm = taking[k]
        if not arm or k in cond.no_value:
            dead.append(k)
            continue
        if all(a.source in choice_of for a in arm):
            choices = list(dict.fromkeys(
                choice_of[a.source][0].whole_choice(choice_of[a.source][1])
                for a in arm))
            cond.phrases[k] = ("chose", or_join([("text", c)
                                                 for c in choices]))
            continue
        cond.phrases[k] = _arm_words(cond, k)
    return dead


def _given_numbers(sets: list[Assignment]
                   ) -> Callable[[Ranges], bool] | None:
    """Whether some value the game gives a counter lies in the ranges
    asked: a whole number a line sets, with any of the numbers its lines
    add to it, each as often as may be; None when a line gives it
    another."""
    starts = [a.literal() for a in sets if a.op in ("=", "default",
                                                    "define")]
    steps = [raised(a) for a in sets if a.op not in ("=", "default",
                                                     "define")]
    if not starts or not all(map(_whole, starts)) or None in steps:
        return None
    step = gcd(*steps)
    up, down = any(s > 0 for s in steps), any(s < 0 for s in steps)

    def given(ranges: Ranges) -> bool:
        for start in starts:
            for lo, hi in ranges:
                low = start if not down and (lo is None or lo < start) \
                    else lo
                high = start if not up and (hi is None or hi > start) else hi
                if low is None or high is None:
                    if step or low is None and high is None \
                            or low is None and start <= high \
                            or high is None and start >= low:
                        return True
                elif low <= high and (
                        low + (start - low) % step <= high if step
                        else low <= start <= high):
                    return True
        return False

    return given


def _arm_words(cond: ChainCondition, k: int) -> tuple[Any, ...]:
    """Arm ``k``'s test said by itself, an `else` after one test as that
    test negated, else "Otherwise"."""
    test = cond.tests[k]
    if test is None:
        earlier = [t for t in cond.tests[:k] if t is not None]
        test = earlier[0].negated() if len(earlier) == 1 else None
    phrase = words_phrase(cond.variable, test) if test is not None else None
    return phrase or ("otherwise",)


def _follow_asked(cond: ChainCondition, sets: list[Assignment], ties: Any
                  ) -> None:
    """Have a chain the reader would be asked at follow the chain asked
    before it whose arms set its variable (docs/plan.md Phase 69 item 5b;
    choice_values.Ties.asked): its routes keep their words, each with the
    routes there whose value takes it."""
    if cond.kind not in ("ranges", "words") or cond.named is not None \
            or cond.unread and not ties.taken_back(
                cond.record, cond.variable) \
            or cond.record.skip_reason is not None:
        return
    got = ties.asked(cond.record, cond.variable, sets, cond.arm_of)
    if got is None:
        return
    record, values = got
    when: list[list[tuple[int, ...]]] = [[] for _ in cond.tests]
    for k, value in enumerate(values):
        if value is not NEVER:
            when[cond.arm_of(value)].append((k,))
    if not all(when):
        return
    when[0] += [(k,) for k, value in enumerate(values) if value is NEVER]
    cond.else_kind, cond.kind, cond.traced = cond.kind, "follows", True
    cond.unread = None
    cond.follow, cond.when = record, when
    cond.tree = ChoiceTree(record, values, [None] * len(values))


def asks(cond: ChainCondition) -> bool:
    """Whether the reader is asked at a chain."""
    return cond.prepared and cond.kind in ("ranges", "words") \
        and cond.record.skip_reason is None \
        and cond.record.parse_reason is None \
        and len(cond.kept or ()) > 1


def _no_answer(first: ChainCondition) -> str:
    """Why an arm is never taken that no answer to an earlier test leaves
    possible."""
    return (f"no answer to the test of {first.variable} at "
            f"{first.record.source}, which every way to it passes, leaves it "
            "a value that takes it")


def _follow_answer(cond: ChainCondition, first: ChainCondition,
                   arms: list[int | None]) -> None:
    """Have ``cond`` follow the chain ``first`` asked before it, whose
    routes leave it the arms ``arms`` (None: no way leads on from it):
    its routes keep their words."""
    when: list[list[tuple[int, ...]]] = [[] for _ in cond.tests]
    for k, arm in enumerate(arms):
        when[0 if arm is None else cond.kept.index(arm)].append((k,))
    if not cond.answered:
        cond.else_kind, cond.kind, cond.answered = cond.kind, "follows", True
    cond.follow, cond.when = first.record, when
    cond.tree = ChoiceTree(first.record, [
        NEVER if arm is None else arm for arm in arms], [None] * len(arms))


def call_picks(cond: ChainCondition, sets: list[Assignment],
               params_of: dict[str, list[Param]],
               sites_of: dict[str, list[tuple[str | None, str]]]
               ) -> list[Any] | str | None:
    """The values every call (or jump) of the chain's label gives its
    variable, when it is that label's parameter, each is a literal (an
    argument or the parameter's default) and nothing else in the label's
    block sets it (item 9k): the walk then takes, at each call, the arm
    its value picks. Why not, for a call that gives no literal (the
    reader picks: a words decision); None for a chain on anything but
    its label's parameter."""
    var, label = cond.variable, cond.label or ""
    params = params_of.get(label)
    if params is None or not any(p.name == var for p in params):
        return None
    if any(a.scope == cond.label and a.op not in ("parameter", "argument")
           for a in sets):
        return None
    values = []
    for args, source in sites_of.get(label) or [(None, "")]:
        value = call_values(args, params)[var]
        if value is UNKNOWN:
            text = _argument_text(args, params, var)
            why = (Assignment(var, "=", text, source).unread() if text
                   else f"is a parameter of label {label} that the call "
                        "gives no literal")
            return f"{var} {why} at {source or 'a call of ' + label}"
        values.append(value)
    return values


def _argument_text(args: str | None, params: list[Param], var: str
                   ) -> str | None:
    """The expression a call's argument list ``args`` gives parameter
    ``var``, as written, None when it gives none."""
    try:
        call = ast.parse(f"f({args or ''})", mode="eval").body
    except (SyntaxError, ValueError):
        return None
    if not isinstance(call, ast.Call):
        return None
    for keyword in call.keywords:
        if keyword.arg == var:
            return ast.unparse(keyword.value)
    positional = [p.name for p in params if p.positional]
    if var in positional and positional.index(var) < len(call.args):
        node = call.args[positional.index(var)]
        if not isinstance(node, ast.Starred):
            return ast.unparse(node)
    return None


def pick(cond: ChainCondition, values: list[Any]) -> list[int]:
    """Make ``cond`` a ``pick`` (call_picks gave ``values``); the arms no
    call's value takes, which the caller drops."""
    count = len(cond.tests)
    cond.kind = "pick"
    cond.unread = None
    cond.drop_when_following = [False] * count
    cond.phrases = [("otherwise",)] * count
    taken = {cond.arm_of(value) for value in values}
    return [k for k in range(count) if k not in taken]


def named(cond: ChainCondition, variables: dict[str, list[Assignment]],
          name_sets: NameSets, ties: Callable[[], Any] | None = None
          ) -> list[int]:
    """Word a chain named whole (named_chain): kind ``words``, each arm
    its test, an `else` its phrase there or "Otherwise"; no arm written is
    dropped, as the converter does not weigh such tests (item 9p), but the
    case none tests is when no values take it (_uncovered)."""
    cond.kind = "words"
    cond.drop_when_following = [False] * len(cond.tests)
    count = len(cond.tests)
    given = (cond.named or []) + [None] * count
    cond.phrases = [p if p is not None else
                    cond.named_else or ("otherwise",)
                    for p in given[:count]]
    last = cond.leftover()
    if last is None:
        return []
    cond.left_over, tried = _uncovered(cond.texts, variables)
    if cond.left_over is None:
        cond.left_over = next(filter(None, map(name_sets.why, cond.reads)),
                              None)
    if cond.left_over is None and ties is not None:
        cond.left_over = next(filter(None, (
            ties().unseen_before(cond.record, var, sets_of(var, variables))
            for var in cond.reads)), None)
    if cond.left_over is not None:
        return []
    names = " and ".join(cond.reads)
    cond.no_value[last] = (
        f"each of the {tried} {'combinations of ' * (len(cond.reads) > 1)}"
        f"values the script gives {names} takes an arm")
    return [last]


# How many combinations of values a chain named whole is tried with.
COMBINATIONS_MAX = 20_000


def _uncovered(texts: list[str | None],
               variables: dict[str, list[Assignment]]
               ) -> tuple[str | None, int]:
    """Why the tests ``texts`` may all be false, or (None, how many
    combinations of values were tried) when each combination of values the
    script gives their variables, a `default` among them, takes one
    (docs/plan.md Phase 69 item 5c). A counter counts as one value for each
    stretch of whole numbers no test tells apart, where it is only compared
    with whole numbers."""
    try:
        tests = [ast.parse(text.strip(), mode="eval").body
                 for text in texts if text is not None]
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return "a test there is not Python 3's", 0
    names: dict[str, str] = {}   # a variable -> the name it is tried as
    against: dict[str, set[int] | None] = {}   # the numbers it is tested by

    def number(node: ast.AST) -> set[int] | None:
        value = literal_node(node)
        return {value} if _whole(value) else None

    def read(node: ast.AST, by: set[int] | None) -> ast.AST:
        """``node`` with each variable as the name it is tried as."""
        var = item_name(node, variables)
        if var is None and isinstance(node, (ast.Name, ast.Attribute)):
            var, why = _variable(node)
            if var is None:
                raise _Unnamed(f"it {why}")
        if var is not None:
            seen = against.setdefault(var, set())
            against[var] = None if seen is None or by is None else seen | by
            return ast.Name(names.setdefault(var, f"v{len(names)}"),
                            ast.Load())
        if isinstance(node, ast.Constant):
            return node
        if isinstance(node, ast.BoolOp):
            return ast.BoolOp(node.op, [read(v, {0}) for v in node.values])
        if isinstance(node, ast.UnaryOp):
            return ast.UnaryOp(node.op, read(
                node.operand, {0} if isinstance(node.op, ast.Not) else None))
        if isinstance(node, ast.BinOp) and isinstance(node.op, _ARITHMETIC):
            return ast.BinOp(read(node.left, None), node.op,
                             read(node.right, None))
        if isinstance(node, ast.Compare):
            sides = [node.left, *node.comparators]
            beside = [[*sides[max(k - 1, 0):k], *sides[k + 1:k + 2]]
                      for k in range(len(sides))]
            plain = all(type(op) in _OPS and _OPS[type(op)] in _FLIPPED
                        for op in node.ops)
            got = [read(side, set().union(*found) if plain and None not in (
                found := [number(n) for n in near]) else None)
                for side, near in zip(sides, beside)]
            return ast.Compare(got[0], node.ops, got[1:])
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            return type(node)(**{
                name: [read(e, None) for e in value]
                if name == "elts" else value
                for name, value in ast.iter_fields(node)})
        if isinstance(node, ast.Call) and _dotted(node.func) in _PURE:
            return ast.Call(node.func, [read(a, None) for a in node.args],
                            [])
        raise _Unnamed("its tests read a part of a value")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")   # `x is "red"`
            tried = [compile(ast.fix_missing_locations(
                ast.Expression(read(test, {0}))), "<test>", "eval")
                for test in tests]
        values = [_values_of(var, sets_of(var, variables), against[var])
                  for var in names]
    except _Unnamed as exc:
        return str(exc), 0
    except (RecursionError, SyntaxError, ValueError):
        return "its tests are too deep to weigh", 0
    count = prod(map(len, values))
    if count > COMBINATIONS_MAX:
        return "the values its tests read have too many combinations", 0
    pure = {"__builtins__": {}, "len": len, "abs": abs, "min": min,
            "max": max}
    for given in product(*values):
        state = dict(zip(names.values(), given))
        said = " and ".join(f"{var} {value!r}"
                            for var, value in zip(names, given))
        try:
            if not any(eval(test, pure, state) for test in tried):
                return f"{said} would take no arm", 0
        except (TypeError, ValueError, ArithmeticError):
            return f"its tests cannot be weighed for {said}", 0
    return None, count


def _values_of(var: str, sets: list[Assignment], numbers: set[int] | None
               ) -> list[Any]:
    """The values the script gives ``var``, one for each stretch of whole
    numbers between ``numbers`` for a counter; _Unnamed (why) when they are
    not all seen, or a counter is tested by more than such ``numbers``
    (None)."""
    why = unread_reason(var, sets)
    if why is not None or not sets:
        raise _Unnamed(why or f"{var} is not set by the script")
    if all(a.op in ("=", "default", "define") for a in sets):
        return list({(type(v), v): v for v in (a.literal() for a in sets)}
                    .values())
    given = _given_numbers(sets)
    if given is None or numbers is None:
        raise _Unnamed(f"{var} is a counter whose values the tests do not "
                       "show")
    cuts: Ranges = [(n, n) for n in sorted(numbers)]
    return [lo if lo is not None else hi if hi is not None else 0
            for lo, hi in [*cuts, *complement(cuts)] if given([(lo, hi)])]


def _by_values(cond: ChainCondition, last: int) -> bool:
    """Whether the case no arm of a chain on one variable tests, arm
    ``last``, is dropped for the values the script gives the variable, not
    for its tests, which leave none over, or the choices it follows."""
    return cond.named is None and not cond.when and (
        cond.kind == "words" or cond.kind == "ranges"
        and last in cond.no_value)


def _why_left_over(cond: ChainCondition, sets: list[Assignment]) -> str:
    """Why the case no arm of a chain on one variable tests may come."""
    var, last = cond.variable, len(cond.tests) - 1
    if cond.unread:
        return cond.unread
    if cond.kind == "follows" and cond.when[last]:
        choices = [repr(cond.tree.menu_at(path).whole_choice(path[-1]))
                   for path in cond.when[last]]
        return (f"the choice{'s' if len(choices) > 1 else ''} "
                f"{', '.join(choices)} give{'s' * (len(choices) == 1)} {var} "
                "a value no arm tests")
    for a in sets:
        value = a.literal()
        if value is not UNKNOWN and cond.arm_of(value) == last:
            return f"{var} is {value!r} from {a.source}, which no arm tests"
    return f"the lines that add to {var} may give it a number no arm tests"


# How the ledger's `report` starts for the case a chain with no `else`
# leaves over that no value takes (docs/plan.md Phase 69 item 5c). Its
# source is the chain's first line, which is an arm of its own.
NO_LEFTOVER = "if chain's missing else never taken"
# How the reports of the arms no value takes start.
NEVER_TAKEN = ("if arm never taken", NO_LEFTOVER)
# Why a menu or a chain inside such an arm is no decision.
DEAD_ARM = "inside an if arm never taken"


def never_taken(cond: ChainCondition, places: int, k: int) -> str:
    """Why the arm ``k`` classify found dead never runs: one no value on a
    way to it or in the game takes (docs/plan.md Phase 69 item 5b), a
    counter's arm whose numbers the arms before it took, else one no value
    takes, which read_chain allows only when it read every place that sets
    the variable (item 9k)."""
    if k in cond.no_value:
        return cond.no_value[k]
    if cond.kind == "follows" and not cond.traced and k == cond.leftover():
        return (f"every choice it follows gives {cond.variable} a value an "
                "arm takes")
    if cond.kind == "ranges":
        return "the arms before it take every whole number it tests"
    if cond.kind == "pick":
        return (f"no call of label {cond.label} gives {cond.variable} a "
                "value it takes")
    if cond.at_default is not None:
        return (f"the story comes to the test before any choice that sets "
                f"{cond.variable}, which has its default at "
                f"{cond.at_default}")
    if cond.traced:
        return (f"no value {cond.variable} has on a way to the test takes "
                "it")
    every = f"all {places}" if places > 1 else "the one"
    plural = "s" if places > 1 else ""
    return (f"{every} place{plural} that set{'' if plural else 's'} "
            f"{cond.variable} {'are' if plural else 'is'} read, and none "
            "gives a value it takes")


def _dead_records(events: list[Any], parsed: Any, reason: str) -> None:
    for event in events:
        flow = getattr(event, "flow", None)
        if event.kind == "fork" and flow is not None \
                and flow.menu is not None:
            parsed.menus[flow.menu].skip_reason = reason
            for body in flow.bodies:
                _dead_records(body, parsed, reason)


def _persistent_copies(parses: list[tuple[str, Any]],
                       every: dict[str, list[Assignment]],
                       start_label: str | None
                       ) -> tuple[dict[str, list[Assignment]], set[str]]:
    """``every`` with each `$ x = getattr(persistent, 'NAME', DEFAULT)`
    line read as the literal it sets where the values' walk knows it
    (docs/plan.md Phase 68 item 3; kinetic_extract.values): the field's
    value there, else DEFAULT where nothing has set the field yet on any
    way (a first playthrough). A value the walk does not know, or one
    that is no plain literal (what the reader types, a `__()` text), keeps
    the line as written, read as `x = persistent.NAME`
    (Assignment.unread). With it, the variables whose lines changed."""
    found: list[tuple[str, int, ast.AST]] = []
    for var, sets in every.items():
        for k, a in enumerate(sets):
            if a.op != "=" or "getattr" not in a.value:
                continue
            try:
                node = ast.parse(a.value.strip(), mode="eval").body
            except (SyntaxError, ValueError, RecursionError, MemoryError):
                continue
            if persistent_field(node) is not None:
                found.append((var, k, node))
    if not found:
        return every, set()
    from .values import Translated, Values, names_read
    wanted: set[str] = set()
    for _var, _k, node in found:
        wanted |= names_read(node)
    values = Values(parses, {}, None, start_label, names=wanted)
    out = {var: list(sets) for var, sets in every.items()}
    copied: set[str] = set()
    for var, k, _node in found:
        a = every[var][k]
        got = values.at_set(a.source).resolve(a.value)
        if isinstance(got, Translated):
            # `_("...")` (Phase 68 item 4): conditions test the text as
            # written.
            got = str(got)
        plain = got is None or type(got) in (str, int, bool) or (
            type(got) is float and abs(got) != float("inf") and got == got)
        if not plain:
            continue
        out[var][k] = Assignment(a.var, a.op, repr(got), a.source, a.scope)
        copied.add(var)
    return out, copied


# A place in the story's events: a block's, the index there and the place
# the block goes on to.
After = Any

# Events of an arm that only shows or plays something (_one_arm).
_SILENT = frozenset({"set", "assign", "pause", "interact", "wait", "with"})
_SHOWN = _SILENT | {"visual", "hide", "stop-movie", "video", "audio"}


def _one_arm(bodies: list[list[Any]], rest: Iterator[Any], parsed: Any
             ) -> int | str | None:
    """Whether a chain's arms, which only show pictures or play sounds,
    leave no difference while a line is said (docs/plan.md Phase 69 item 7):
    the first arm that shows or plays something, to read alone; None for a
    question, "heard" for one whose arms differ only by a sound that goes
    on. ``rest``: the events after the chain (prepare's following)."""
    left: list[dict[str, list[str]]] = []
    for body in bodies:
        marks: dict[str, list[str]] = {}
        todo = list(body)
        while todo:
            event = todo.pop(0)
            flow = event.flow
            if event.kind == "fork" and flow.menu is not None \
                    and parsed.menus[flow.menu].condition is not None:
                # A chain in the arm: every arm of it may be the reader's.
                todo[:0] = [one for inner in flow.bodies for one in inner]
                continue
            if event.kind not in _SHOWN:
                return None
            if event.kind == "audio":
                marks.setdefault(event.cue.channel, []).append(
                    event.cue.statement)
            elif event.kind not in _SILENT:
                if event.scene:
                    marks[""] = []
                marks.setdefault("", []).append(
                    f"{event.kind} {event.text or event.name} {event.at}")
        left.append(marks)
    # A sound effect is over by the time the next line is read.
    differ = {key for marks in left for key in marks
              if key not in ("sound", "audio")
              and any(marks.get(key) != other.get(key) for other in left)}
    for event in rest:
        if not differ or event.kind in ("return", "back"):
            break
        if event.scene:
            differ.discard("")
        elif event.kind == "audio" and event.cue.action != "queue":
            differ.discard(event.cue.channel)
        elif event.kind not in _SHOWN and event.kind != "label" \
                and not (event.kind == "screen"
                         and event.text.startswith("show")):
            # A screen shown over the story does not wait for the reader.
            return None if "" in differ else "heard"
    return next((k for k, marks in enumerate(left) if marks), 0)


def _leads_off(body: list[Any]) -> bool:
    """Whether an arm never runs on past the chain: it ends in a jump or
    return, or in a menu or chain each arm of which does."""
    last = body[-1] if body else None
    if last is None or last.kind != "fork" or last.flow.menu is None:
        return last is not None and last.kind in ("jump", "return")
    return bool(last.flow.bodies) and all(
        _leads_off(arm) for arm in last.flow.bodies)


def _first_time(cond: ChainCondition, variables: dict[str, list[Assignment]]
                ) -> int:
    """The arm a chain's tests take with the values the game starts with,
    those not known taken as unset."""
    from .values import evaluate, parse_expr

    def get(name: str) -> Any:
        return next((a.literal() for a in variables.get(name, ())
                     if a.op in ("default", "define")
                     and a.literal() is not UNKNOWN), False)

    for k, text in enumerate(cond.texts):
        if text is None or evaluate(parse_expr(text), get) is True:
            return k
    return len(cond.texts) - 1


def prepare(parses: list[tuple[str, Any]], base: str | None = None,
            names: dict[str, Any] | None = None,
            start_label: str | None = None) -> None:
    """Classify every chain the parser read (classify), drop the arms no
    value takes (reported) and read a chain left with one arm in line;
    word the rest in the ``base`` language (default English) with the
    ``names`` file's words. Label flow's resets before a menu are placed
    by the walk's program from ``start_label`` (default `start`;
    kinetic_extract.flow.Resets, built once, when a chain needs it).
    Runs once per chain."""
    from .flow import Resets
    from .parser import Report

    base = base or ENGLISH
    names = names or {}
    scanned = with_fields(
        by_variable([a for _rel, parsed in parses
                     for a in getattr(parsed, "assignment_scan", [])]),
        [a for _rel, parsed in parses
         for a in getattr(parsed, "attribute_sets", [])])
    # A persistent field's copy read as its value (Phase 68 item 3),
    # worked out once, when a chain or menu still to prepare needs it.
    read_copies: list[tuple[dict[str, list[Assignment]], set[str]]] = []

    def copies() -> tuple[dict[str, list[Assignment]], set[str]]:
        if not read_copies:
            read_copies.append(_persistent_copies(parses, scanned,
                                                  start_label))
        return read_copies[0]

    def sets_for(cond: ChainCondition) -> list[Assignment]:
        """What sets the variable a chain is on, none for one named whole."""
        return [] if cond.named is not None else sets_of(
            cond.variable, copies()[0])

    choice_of: dict[str, tuple[Any, int]] = {}
    for _rel, parsed in parses:
        for record in parsed.menus:
            for k, sources in enumerate(
                    getattr(record, "assignment_sources", [])):
                for source in sources:
                    choice_of[source] = (record, k)

    # Item 9k: each label's parameters, and each label's `call`/`jump`
    # sites' argument lists (None: none).
    params_of: dict[str, list[Param]] = {}
    sites_of: dict[str, list[tuple[str | None, str]]] = {}
    for _rel, parsed in parses:
        for label, params in getattr(parsed, "label_params", {}).items():
            params_of.setdefault(label, params)
        for label, args, source in getattr(parsed, "call_sites", []):
            sites_of.setdefault(label, []).append((args, source))

    resets: list[Resets] = []

    def before(record: Any, sets: dict[str, Any],
               initial: Any) -> list[tuple[Any, str | None]] | None:
        if not resets:
            resets.append(Resets(parses, start_label))
        return resets[0].values_before(record, sets, initial)

    def jumped(record: Any) -> tuple[Any, int] | None:
        if not resets:
            resets.append(Resets(parses, start_label))
        return resets[0].jump_parent(record)

    made: list[Any] = []

    def ties() -> Any:
        if not made:
            from .choice_values import Ties
            made.append(Ties(parses, start_label, name_sets))
        return made[0]

    name_sets = NameSets()
    for _rel, parsed in parses:
        name_sets.add(getattr(parsed, "name_sets", None) or NameSets())

    def leave_out(cond: ChainCondition, parsed: Any, dead: list[int],
                  places: int) -> None:
        """Take the arms ``dead`` (never_taken) out of the chain."""
        over, record, bodies = cond.leftover(), cond.record, cond.step.bodies
        if over in dead:
            parsed.reports.append(Report(
                cond.sources[over], cond.written[0],
                f"{NO_LEFTOVER}: {never_taken(cond, places, over)}"
                "; it is no route"))
        for k in reversed(dead):
            if cond.heads[k]:
                parsed.reports.append(Report(
                    cond.sources[k], cond.heads[k],
                    "if arm never taken: " + never_taken(cond, places, k)
                    + "; its lines left out"))
            _dead_records(bodies[k], parsed, DEAD_ARM)
            for column in (bodies, record.choices, record.choice_sources,
                           cond.tests, cond.heads, cond.sources,
                           cond.phrases, cond.drop_when_following):
                del column[k]
            if cond.when:
                del cond.when[k]

    def word(cond: ChainCondition) -> None:
        cond.record.prompt, cond.record.choices, cond.asides, fell = \
            cond.render(base)
        if fell:
            cond.english_for.add(base)

    def answer() -> None:
        """Have the chains still asked go by the chains asked before them
        (docs/plan.md Phase 69 item 5e): leave out the arms no answer there
        leaves possible, and follow the one whose answers decide the rest."""
        asked = [c for c in chains(parses) if asks(c)]
        terms = [{term for text in c.texts if text
                  for term in re.findall(r"[A-Za-z_]\w*", text)}
                 - {"and", "or", "not", "in", "is", "True", "False", "None",
                    "store", "len"} for c in asked]
        if len(set().union(*terms)) == sum(map(len, terms)):
            return   # no two of the same value
        from .answered_tests import Answers
        answers = Answers(ties(), copies()[0], name_sets, asked)
        parsed_of = {id(record): parsed for _rel, parsed in parses
                     for record in parsed.menus}
        in_line: set[int] = set()
        gone: set[int] = set()       # the arms left out (Ties.arm_node)
        reduced: set[int] = set()    # the chains they are of

        def drop(cond: ChainCondition, why: dict[int, str]) -> None:
            """Leave the arms ``why`` tells of (as written) out, and what
            they alone decide in the chains that follow its answers."""
            after = [(c, [arm for own, arm in zip(cond.kept, c.tree.values)
                          if own not in why])
                     for c in answers.chains if c.answered
                     and c.follow is cond.record and not c.record.skip_reason]
            gone.update(ties().arm_node(cond.record, arm) for arm in why)
            reduced.add(id(cond.record))
            cond.no_value = {cond.kept.index(arm): text
                             for arm, text in why.items()}
            leave_out(cond, parsed_of[id(cond.record)],
                      sorted(cond.no_value),
                      len(sets_for(cond)))
            cond.kept = [arm for arm in cond.kept if arm not in why]
            word(cond)
            for c, arms in after:
                if c.record.skip_reason:
                    continue   # it stood in one of them
                unmet = set(c.kept).difference(arms)
                if unmet:
                    drop(c, dict.fromkeys(unmet, _no_answer(cond)))
                if len(c.kept) == 1:
                    settled_by(c, cond)
                else:
                    _follow_answer(c, cond, [None if arm is NEVER else arm
                                             for arm in arms])

        def settled_by(cond: ChainCondition, first: ChainCondition) -> None:
            """Read in line the one arm an earlier chain's answers leave."""
            head = cond.heads[0] or "the absent else"
            cond.record.skip_reason = (
                f"every answer to the test of {first.variable} at "
                f"{first.record.source} that leads on to it takes one "
                f"arm ({head}), read in line")
            in_line.add(id(cond.step))

        def broken(cond: ChainCondition) -> bool:
            """Whether a chain follows one that lost arms, or a menu or
            chain the story comes to only by one of them, or asks for a
            value a line there sets."""
            if asks(cond):
                return cond.named is None and not cond.unread \
                    and ties().cut_off(sets_for(cond),
                                       (), frozenset(gone))
            if cond.kind != "follows" or cond.answered \
                    or cond.record.skip_reason is not None:
                return False
            followed = [cond.follow, *(
                menu for _path, menu in cond.nested_menus())]
            return any(id(record) in reduced for record in followed) \
                or ties().cut_off([], followed, frozenset(gone))

        def settle(cond: ChainCondition) -> None:
            """Read a ``broken`` chain by the ways that are left."""
            sets = sets_for(cond)
            left = ties().arms(
                cond.record, cond.variable, sets,
                lambda value: next((k for k, test in enumerate(cond.tests)
                                    if test is None or test.holds(value)),
                                   -1), frozenset(gone))
            if left is not None and len(left) == 1 and -1 not in left:
                drop(cond, {arm: f"no value {cond.variable} has on a way to "
                            "the test takes it"
                            for k, arm in enumerate(cond.kept)
                            if k not in left})
                cond.record.skip_reason = (
                    f"every value {cond.variable} has on a way to it takes "
                    f"one arm ({cond.heads[0] or 'the absent else'}), read "
                    "in line")
                in_line.add(id(cond.step))
            elif cond.traced and cond.else_kind is not None:
                cond.kind, cond.else_kind, cond.traced = \
                    cond.else_kind, None, False
                cond.follow, cond.when, cond.tree = None, [], None
                got = ties().asked(cond.record, cond.variable, sets,
                                   cond.arm_of)
                if got is not None:
                    given = {cond.arm_of(value) for value in got[1]
                             if value is not NEVER}
                    unmet = {arm: "no arm left of the test at "
                             f"{got[0].source} that leads on to it gives "
                             f"{cond.variable} a value it takes"
                             for k, arm in enumerate(cond.kept)
                             if k not in given}
                    if unmet:
                        drop(cond, unmet)
                    _follow_asked(cond, sets, ties())

        for cond in answers.chains:
            if not asks(cond):
                continue
            got = answers.of(cond)
            if got.dead:
                drop(cond, {arm: _no_answer(first)
                            for arm, first in got.dead.items()})
            if len(cond.kept) == 1:
                settled_by(cond, next(iter(got.dead.values())))
            elif got.follow is not None:
                _follow_answer(cond, got.follow, got.arms)
        # Each again when more arms went after it was read.
        settled: dict[int, int] = {}
        while gone and (todo := [
                c for c in chains(parses)
                if settled.get(id(c)) != len(gone) and broken(c)]):
            for cond in todo:
                if broken(cond):
                    settled[id(cond)] = len(gone)
                    settle(cond)
        if in_line:
            for _rel, parsed in parses:
                parsed.events[:] = opened(parsed.events, in_line)

    # Where each label's lines are, built when a chain needs them.
    label_at: dict[str, After] = {}

    def following(events: list[Any], k: int, after: After
                  ) -> Iterator[tuple[Any, Any]]:
        """The events the story goes on to from ``events[k]``, out of the
        blocks they are in and by literal jumps, up to one that parts."""
        at: After = (events, k, after)
        been: set[str] = set()
        while at is not None:
            events, k, after = at
            if k == len(events):
                at = after
                continue
            at = (events, k + 1, after)
            event = events[k]
            if event.kind == "jump":
                if not label_at:
                    label_at.update(
                        (one.name, (parsed.events, n + 1, None))
                        for _rel, parsed in reversed(parses)
                        for n, one in enumerate(parsed.events)
                        if one.kind == "label")
                target = event.flow.target or ""
                if target in been or target not in label_at:
                    return
                been.add(target)
                at = label_at[target]
                continue
            yield event

    def loop_head(cond: ChainCondition, event: Any, parsed: Any,
                  after: After, first: int | None = None) -> Any:
        """A chain at the head of a loop as the walk reads it (docs/plan.md
        Phase 69 item 7): the arm a reader comes to the first time round
        (``first``, known for a chain on one variable: item 8), then those
        that leave the loop, and where none so far runs on to what follows
        the chain, one that does; no decision."""
        flow, record = event.flow, cond.record
        leaving = [k for k, body in enumerate(flow.bodies) if _leads_off(body)]
        stays = [k for k in range(len(flow.bodies)) if k not in leaving]
        if first is None:
            first = _first_time(cond, copies()[0])
        order = [first, *(k for k in leaving if k != first)]
        if first in leaving:
            order += stays[-1:]
        cond.kind = "loop"
        cond.kept = order
        heads = [cond.heads[k] or "the absent else" for k in order]
        said = (f"the head of a loop: label {cond.loop} is come back to "
                "after it, so Ren'Py reads the test again each time round. "
                f"The arm taken the first time ({heads[0]}) is read"
                + ("" if len(heads) < 2 else
                   f", then, as the loop ends, {', '.join(heads[1:])}")
                + "; no question")
        record.skip_reason = said
        parsed.reports.append(Report(event.source, cond.written[0],
                                     "if chain at " + said))
        for k, body in enumerate(flow.bodies):
            if k not in order:
                parsed.reports.append(Report(
                    cond.sources[k], cond.heads[k] or cond.written[0],
                    "if arm not read: not the one taken the first time "
                    "round the loop; its lines left out"))
                _dead_records(body, parsed, "inside an if arm not read")
        bodies = [process(flow.bodies[k], parsed, after) for k in order]
        for column in (record.choices, record.choice_sources, cond.tests,
                       cond.heads, cond.sources):
            column[:] = [column[k] for k in order]
        return type(event)("fork", event.source, text=event.text, flow=type(
            flow)("fork", flow.source, flow.statement, bodies=bodies,
                  pick=cond))

    def opened(events: list[Any], in_line: set[int]) -> list[Any]:
        """``events`` with the one arm left of each fork ``in_line`` read
        in its place."""
        out: list[Any] = []
        for event in events:
            flow = getattr(event, "flow", None)
            if event.kind == "fork" and flow is not None:
                flow.bodies[:] = [opened(body, in_line)
                                  for body in flow.bodies]
                if id(flow) in in_line:
                    out += flow.bodies[0]
                    continue
            out.append(event)
        return out

    def process(events: list[Any], parsed: Any, after: After = None
                ) -> list[Any]:
        """``events`` with their chains prepared; ``after``: the events the
        block they are goes on to."""
        out: list[Any] = []
        for k, event in enumerate(events):
            rest: After = (events, k + 1, after)
            flow = getattr(event, "flow", None)
            if event.kind != "fork" or flow is None or flow.menu is None:
                out.append(event)
                continue
            record = parsed.menus[flow.menu]
            cond = record.condition
            if cond is not None and not cond.prepared:
                cond.prepared = True
                cond.base, cond.names = base, names
                if cond.loop is not None:
                    out.append(loop_head(cond, event, parsed, after))
                    continue
                every, copied = copies()
                sets = sets_for(cond)
                if cond.head is not None and cond.variable not in copied \
                        and name_sets.why(cond.variable, True) is None:
                    # Read again each time round, what it tests changed in
                    # between (docs/plan.md Phase 69 item 8).
                    first = ties().first_arm(cond.record, cond.variable,
                                             sets, cond.arm_of)
                    if first is not None:
                        cond.loop = cond.head
                        out.append(loop_head(cond, event, parsed, after,
                                             first))
                        continue
                if cond.variable == RETURN_NAME and cond.named is None \
                        and ties().return_known(cond.record):
                    # What a `return` gives is known (docs/plan.md Phase 69
                    # item 10); classify says it where it is not.
                    cond.unread = None
                if cond.variable in copied and cond.named is None:
                    # A persistent field's copy read as its value (Phase
                    # 68 item 3): what the reader picks is read again.
                    cond.unread = unread_reason(cond.variable, sets)
                values = (None if cond.named is not None else
                          call_picks(cond, sets, params_of, sites_of))
                if isinstance(values, str):
                    cond.unread, values = values, None
                if cond.named is not None:
                    dead = named(cond, every, name_sets, ties)
                elif values is not None:
                    dead = pick(cond, values)
                else:
                    dead = classify(
                        cond, sets, choice_of, before, jumped,
                        None if cond.variable in copied else ties,
                        name_sets)
                over = cond.leftover()
                if dead == [over] and _by_values(cond, over):
                    # Every value seen takes an arm, but not every value
                    # may be seen. A name put together might be any
                    # variable's: too little to go by here.
                    cond.left_over = name_sets.why(cond.variable, True)
                    if cond.left_over is not None:
                        dead = []
                        cond.no_value.pop(over, None)
                        cond.phrases[over] = _arm_words(cond, over)
                cond.kept = [k for k in range(len(cond.tests))
                             if k not in dead]
                if over is not None and over not in dead \
                        and cond.left_over is None:
                    cond.left_over = _why_left_over(cond, sets)
                leave_out(cond, parsed, dead, len(sets))
                if len(flow.bodies) == 1:
                    head = cond.heads[0] or "the absent else"
                    giver = (f"call of label {cond.label} gives"
                             if cond.kind == "pick" else
                             "value the script gives")
                    record.skip_reason = (
                        f"every {giver} {cond.variable} takes one arm "
                        f"({head}): read in line")
                    if cond.at_default is not None:
                        record.skip_reason = (
                            "the story comes to it before any choice that "
                            f"sets {cond.variable}: its default at "
                            f"{cond.at_default} takes one arm ({head}), "
                            "read in line")
                    elif cond.no_value and cond.traced:
                        record.skip_reason = (
                            f"every value {cond.variable} has on a way to it "
                            f"takes one arm ({head}), read in line")
                    out += process(flow.bodies[0], parsed, rest)
                    continue
                if cond.kind == "pick":
                    record.skip_reason = (
                        f"each call of label {cond.label} takes the arm "
                        f"its {cond.variable} picks: no decision")
                    out.append(type(event)(
                        "fork", event.source, text=event.text,
                        flow=type(flow)(
                            "fork", flow.source, flow.statement,
                            bodies=[process(body, parsed, rest)
                                    for body in flow.bodies],
                            pick=cond)))
                    continue
                if cond.as_written and cond.kind in ("ranges", "words"):
                    one = _one_arm(flow.bodies, following(
                        events, k + 1, after), parsed)
                    if isinstance(one, int):
                        head = cond.heads[one] or "the absent else"
                        said = ("no line is said while what its arms show "
                                "or play differs, so there is nothing to "
                                f"choose: its first arm that shows or plays "
                                f"something ({head}) is read in line")
                        record.skip_reason = said
                        parsed.reports.append(Report(
                            event.source, cond.written[0],
                            "if chain read in line: " + said))
                        for j, body in enumerate(flow.bodies):
                            if j != one:
                                _dead_records(body, parsed,
                                              "inside an if arm not read")
                        out += process(flow.bodies[one], parsed, rest)
                        continue
                    cond.heard = one == "heard"
                challenges.say(cond)
                word(cond)
            flow.bodies[:] = [process(body, parsed, rest)
                              for body in flow.bodies]
            out.append(event)
        return out

    from . import challenges
    if any(not cond.prepared for cond in chains(parses)):
        challenges.mark(parses)
    for _rel, parsed in parses:
        parsed.events[:] = process(parsed.events, parsed)
    for tested in chains(parses) if made else []:
        _follow_asked(tested, sets_for(tested),
                      made[0])
    answer()
    for cond in chains(parses):
        if challenges.say_after(cond):
            word(cond)
    challenges.keep_placed(parses)
    for _rel, parsed in parses:
        for record in parsed.menus:
            if getattr(record, "screen", None) is not None \
                    and not record.worded:
                # A choice made on a screen (Phase 61 item 8), its buttons
                # offered on a test the converter cannot tell worded as a
                # menu's conditional choices (Phase 68 item 10).
                from .screen_choices import word
                if any(record.choice_tests):
                    for k, why in word_menu(record, copies()[0], choice_of,
                                            before, base, names):
                        parsed.reports.append(Report(
                            record.choice_sources[k],
                            record.choice_tests[k],
                            f"screen button condition not worded ({why}): "
                            "its route says it is not always offered"))
                word(record, base, names)
                continue
            if getattr(record, "condition", None) is not None \
                    or record.worded:
                continue
            for k, why in word_menu(record, copies()[0], choice_of, before,
                                    base, names):
                parsed.reports.append(Report(
                    record.choice_sources[k], record.choice_tests[k],
                    f"menu choice condition not worded ({why}): its "
                    "route says it is not always offered"))


# --------------------------------------------------------------------------
# Menus: conditional choices and the line before a menu (item 9o)
# --------------------------------------------------------------------------

# A conditional choice whose test the converter does not word.
SOMETIMES = ("sometimes",)
# The line before a menu that follows another decision's join with no
# line between, when the menu has no caption.
NEXT_MENU = "menu.next"
# That line before a chain that follows an earlier decision (kind
# ``follows``), whose route the player takes by the pick there, showing
# no choice (docs/plan.md Phase 60 item 9o3).
FOLLOWS_MENU = "menu.follows"
# The prompt of a menu with no caption (item 9o3).
DEFAULT_PROMPT = "menu.prompt"
# A timed choice's time-out route, the route a reader who lets the
# countdown run out takes (docs/plan.md Phase 68 item 1b).
TIMEOUT = "menu.timeout"


def timeout_label(tag: str) -> str:
    """A time-out route's label in ``tag``'s words."""
    return fit(Words(tag).say(TIMEOUT), LABEL_MAX)


def default_prompt(tag: str) -> str:
    """The prompt of a menu with no caption in ``tag``'s words."""
    return fit(Words(tag).say(DEFAULT_PROMPT), PROMPT_MAX)


def default_prompt_english(tag: str) -> bool:
    """Whether that prompt in ``tag`` is English because the catalogue
    lacks the language (docs/plan.md Phase 60 item 9o3b)."""
    words = Words(tag)
    words.say(DEFAULT_PROMPT)
    return words.fell_back


def _test_phrase(test: Test) -> tuple[Any, ...]:
    """``test`` in words on its own: a whole-number test as ranges, else
    `set`, `is` and the like, else SOMETIMES."""
    ranges = test.whole_numbers()
    if ranges is not None and test.op in ORDERING | {"==", "!=", "in",
                                                      "not in"}:
        return range_phrase(test.var, normal(ranges), False)
    return words_phrase(test.var, test) or SOMETIMES


def choice_phrase(test: str, variables: dict[str, list[Assignment]],
                  choice_of: dict[str, tuple[Any, int]],
                  before: Before | None = None, own: Any = None,
                  ) -> tuple[tuple[Any, ...], str | None]:
    """A conditional choice's test (`"x" if test:`) in words, as the first
    arm of a chain `if test:` with no `else` would be worded (classify):
    "love 3 or more", "met is set", "If you chose: A" when only an
    earlier menu's choices set it. A variable the choices of its own menu
    (``own``) set is worded by the test alone ("asked is not set"): which
    choice was taken before is the reader's own path back to the menu.
    ``(phrase, None)``, or ``(SOMETIMES, why)`` when the converter does
    not read the test."""
    read = read_chain([test, None], variables)
    if isinstance(read, str):
        return SOMETIMES, read
    if read.named is not None:
        # A test named whole (item 9p): "love 3 or more and met is set".
        return read.named[0], None
    sets = sets_of(read.variable, variables)
    if read.unread:
        sets = sets + [Assignment(read.variable, "python", "", "")]
    read.absent_else = True
    first = read.tests[0]
    if own is not None and any(choice_of.get(a.source, (None, 0))[0]
                               is own for a in sets):
        return (_test_phrase(first) if first is not None else SOMETIMES,
                None)
    dead = classify(read, sets, choice_of, before)
    if 0 in dead or read.phrases[0] == ("otherwise",):
        return (_test_phrase(first) if first is not None else SOMETIMES,
                None)
    return read.phrases[0], None


def _render_choice(phrase: tuple[Any, ...], text: str, words: Words,
                   name: Callable[[str], str],
                   choice: Callable[[str], str]) -> str:
    condition = (words.say("sometimes") if phrase == SOMETIMES
                 else render(phrase, words, name, choice))
    return fit(words.say("when", choice=text, condition=condition),
               LABEL_MAX)


def choice_label(record: Any, k: int, tag: str, text: str,
                 choice: Callable[[str], str] | None = None,
                 ) -> tuple[str | None, bool]:
    """Choice ``k``'s route label in ``tag``'s words, its text ``text``
    and another menu's choice texts through ``choice`` ("If you chose:
    ..."), None for a plain choice; and whether a phrase fell back to
    English."""
    phrase = (record.choice_phrases[k]
              if k < len(record.choice_phrases) else None)
    if phrase is None:
        return None, False
    words = Words(tag)

    def name(var: str) -> str:
        return name_for(record.words_names, var, tag, record.words_base)

    return (_render_choice(phrase, text, words, name,
                           choice or (lambda t: t)), words.fell_back)


def word_menu(record: Any, variables: dict[str, list[Assignment]],
              choice_of: dict[str, tuple[Any, int]],
              before: Before | None, base: str,
              names: dict[str, Any]) -> list[tuple[int, str]]:
    """Word a menu (docs/plan.md Phase 60 item 9o): each conditional
    choice's route label, "Kiss her (love 3 or more)", in the ``base``
    language with the ``names`` file's words, and the line it gets when
    it follows another decision's join with no line between (its
    caption, else the converter's words), and a menu with no caption
    its prompt in those words (item 9o3). The choices whose test is not
    worded, ``(index, why)``."""
    record.worded = True
    record.words_base, record.words_names = base, names
    unworded: list[tuple[int, str]] = []
    phrases: list[tuple[Any, ...] | None] = []
    for k, test in enumerate(record.choice_tests):
        if not test:
            phrases.append(None)
            continue
        phrase, why = choice_phrase(test, variables, choice_of, before,
                                    record)
        phrases.append(phrase)
        if why is not None:
            unworded.append((k, why))
    record.choice_phrases = phrases
    if any(p is not None for p in phrases):
        record.route_labels = [
            choice_label(record, k, base, text)[0] or text
            for k, text in enumerate(record.choices)]
    if record.prompt_defaulted:
        record.prompt = default_prompt(base)
        record.lead_text = Words(base).say(NEXT_MENU)
        record.lead_phrase = NEXT_MENU
    else:
        # The caption whole: the prompt alone is cut (item 9o3d).
        record.lead_text = (record.caption if record.caption is not None
                            else record.prompt)
    return unworded


def chains(parses: list[tuple[str, Any]]) -> list[ChainCondition]:
    """Every chain the parser read, in file order."""
    return [record.condition for _rel, parsed in parses
            for record in parsed.menus
            if getattr(record, "condition", None) is not None]
