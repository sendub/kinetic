"""Literal screen hubs unfolded into one story (docs/plan.md Phase 68
items 7, 7b and 7c; docs/extracting.md, "Screen hubs").

A hub is a label whose story stops at a screen (`call screen S`, or
`show screen S` then a pause) whose buttons carry literal actions:
`Jump("x")`, `Call("x")`, `Return(value)` read by the code after the
`call screen` (the chain on `_return`), and `SetVariable("v", expr)`
before one of them; each button shown under its `if`, `elif`, `else` and
`showif` blocks and its `sensitive` test. The scenes the buttons lead to
come back to the hub label, until one leads on. Read as label flow the
walk read every target once, in a row (Phase 68 item 6's finding).

unfold() reads each such hub before the walk, with the game's variables
as the script sets them: their `default` or `define` values, the
literal `$` lines on each way into the hub, the buttons'
`SetVariable`s and each scene's `$ x = ...`, `+=` and `-=` lines, every
`if` chain on them taking the arm the values give. A variable a menu
inside a scene sets is the reader's from there on: a chain on it stays
a decision that follows that menu. Each button the screen offers is
visited from the hub's state: a visit coming back to the hub having
changed a value something else reads moves the story on (productive);
one leading away from the hub is a way out; one changing nothing read
elsewhere is dropped and reported, by kind (coverage.DROPPED_KINDS): a
`refusal` when its button moves the story on later, a `repeat` when it
shows only what the button's earlier visit showed, else an `empty
visit`. A button that shows nothing and changes nothing ("Wait a
while") is passed over. The hub then becomes ordinary story:

- A closed visit-all set (every item offered from the start, no way
  out until every item's scenes are read, then one) becomes rounds of
  follow-first choices: round N offers each item's Nth scene, read in
  the reader's order (a pure choice, as a 'which path to follow first'
  menu's), a round of one read with no choice, and the way out's
  content after the last round.
- A set whose scenes' lines or effects depend on the order (an item
  played later reads otherwise than played first) is laid out in one
  order instead, screen order round by round, and the lines of the arms
  that order does not take are dropped as `other order`.
- Anything else (a pool of picks, a loop the reader drives on a
  counter, a chain of steps) is a tree: at each state the hub reaches,
  one decision of the visits that move the story on or lead away, its
  routes labelled by the buttons (a text button's text, else the
  scene's name, with the button's picture), a state with one such
  visit read with no choice, states that play the same thing joined.

Past the way out, the content is laid out per state while a chain on a
value the hub set lies ahead (the line a later scene says about a
pick), then the walk goes on at the game's own label.

A hub entered from several places (item 7b) is laid out once per state
its ways in carry, ways in carrying one state sharing a layout, each
value the hub reads that its scenes change taken from the `$` line that
sets it again just before the way in, else from the values the story
brings there (kinetic_extract.arrivals, item 9c); a way in where neither
tells it keeps the hub. A hub nothing in the script enters but
Ren'Py (`label start`) is entered with the script's defaults.

A screen the story shows and does not come back to, with two or more
literal `Jump` or `Call` actions, is a choice (item 7b): one decision
of its ways out in the screen statement's place, prompted by the line
said before it, each route going on at its button's own label. A value
the buttons set that a later line tests is followed as past a hub's way
out; when that cannot be laid out the choice is read without following
it. A `Call` of a label that jumps away before any `return` is a way out
as a `Jump` is (_never_returns), for a hub as for a choice. A gallery's
buttons, those that `Replay` a scene or jump to a copy of a scene only a
gallery replays (parser.gallery_labels, docs/plan.md Phase 68 item 12),
are passed over.
A choice shown inside an `if` arm or a menu choice (item 7c, _Site) is
laid out in its block, the same way, following a value only when every
button sets it (_nested_tries); a hub shown inside one is kept.

A hub played by story day (kinetic_extract.simulation, item 9) is read
from where the story comes to its world (item 9b, _entries and
_ways_in): a jump into any of its labels, the arm of an `if` chain the
walk does not convert, `label start` inside it, its screen shown
outside it, or a computed jump whose name the values the story brings
there make one of its labels (item 9c); and its world's other screens
(rooms, the map shown again at a scene's end or inside an `if` arm,
_Hub.add_sites) are places a visit may end at.

The scenes are copied into labels of their own (named `HUB~N`, which no
game label can be) at the end of the hub's file; each way into the hub
goes to the first of its layout; the game's own labels stay as written
and the walk no longer reaches them. A screen `timer` jumping to a
label is one more button, the time-out (flow.add_timeouts). Anything
the reading cannot follow (a computed jump, a button action other than
those above, a chain on a value it cannot tell, ways in that leave a
value it reads unknown, a loop that never ends, a menu whose pick a
later test reads laid out on two paths) leaves the hub as before, and
the ledger's `hubs` says why. A `show screen` the story does not wait
on, and a screen with no button that leads anywhere, are no hubs.
"""

from __future__ import annotations

import ast
import copy
import re
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from . import coverage, screen_choices, text_tags
from .parser import (CHAIN_SKIP, PROMPT_MAX, Event, FileParse, FlowStep,
                     MenuRecord, _prompt_line, say_key)

UNKNOWN = object()
# A test on a value drawn at random (`renpy.random.randint(1, 100) <= 13`,
# an encounter's chance): it can hold, and the hub takes it the first
# time it can (docs/plan.md Phase 68 item 11). Stored, such a value is
# UNKNOWN.
CHANCE = object()

# How much one hub may unfold before it is left as before.
_STEPS_MAX = 200000
# A hook engine's world reads every scene the game registers, each at
# every state the simulation meets (docs/plan.md Phase 68 item 15c), and
# notes the visits of so many states for its drops.
_HOOK_STEPS_MAX = 4000000
_HOOK_NOTED = 1500
_NODES_MAX = 200
_REPEATS_MAX = 12
_COPY_MAX = 4000
# What fails a hook engine's world as a whole, not the one scene whose
# reading meets it (_Hub._hook_options).
_WHOLE_WORLD = frozenset({"its reading runs too long",
                          "its simulation plays too long",
                          "its screen is reached inside a call"})
# How many labels a hook world's menu choice may call into and still be
# read as the walk reads it (_Hub._quiet_call).
_QUIET_CALL_MAX = 200
# How many menus one visit of a hook world's scene may pick through, and
# how many visits its picks may make (_Hub._hook_visits).
_PICKS_DEEP = 6
_PICKS_MAX = 24
# How many labels ahead of a way out the search for a chain on a value
# the hub set reads.
_AHEAD_MAX = 40

# Button actions that move nothing the story reads.
_QUIET_ACTIONS = frozenset({
    "NullAction", "Hide", "Play", "Queue", "Stop", "Notify", "With",
    "SetScreenVariable", "ToggleScreenVariable", "PauseAudio",
    "SetMute", "ToggleMute", "Preference", "HideInterface",
    # Ren'Py's actions that only change how a button looks, or that open
    # the game's own menus, save, load or leave the game (docs/plan.md
    # Phase 68 item 14): no way the story goes.
    "SelectedIf", "Rollback", "RollForward", "QuickSave", "QuickLoad",
    "FileSave", "FileLoad", "FileDelete", "FilePage", "FilePageNext",
    "FilePagePrevious", "FileTakeScreenshot", "OpenURL", "Help", "Skip",
    "MainMenu", "Quit", "Language", "Screenshot", "SetMixer",
    "ToggleMute", "CaptureFocus", "ClearFocus", "ToggleFocus",
    "ShowTransient", "HideInterface", "SetCharacterVolume", "Null",
    "PauseAudio", "DisableAllInputValues", "ScrollViewport",
    "Scroll", "ExecJS", "CopyToClipboard"})
# The screens of Ren'Py's own game menu: a `ShowMenu` of one (or of none)
# opens no story.
_GAME_MENUS = frozenset({
    "save", "load", "preferences", "history", "help", "about",
    "main_menu", "game_menu", "keyboard", "mouse", "gamepad",
    "file_slots", "confirm", "quick_menu"})
# Actions that change a container the converter does not follow: the
# value they change is unknown after them (docs/plan.md Phase 68 item 14).
_CONTAINER_ACTIONS = frozenset({
    "SetDict", "SetField", "AddToSet", "RemoveFromSet",
    "ToggleSetMembership", "ToggleDict", "ToggleField", "SetLocalVariable",
    "ToggleLocalVariable"})
# An action's value the converter cannot tell (evaluate gives UNKNOWN).
_UNREAD_VALUE = "?"
# How many ways one button's `If` actions may read as.
_VARIANTS_MAX = 8
_BUTTONS = ("textbutton", "imagebutton", "button", "hotspot")
_STORY = frozenset({"dialogue", "visual", "video", "pause"})


# The state's key naming where in a hub's world the story is, when the
# world has more than one screen (docs/plan.md Phase 68 item 9b; no
# variable can be so named), and how the other screens' buttons are
# numbered apart from the hub's own.
SITE = "~site"
_SITE_STRIDE = 10000
# How many labels _Hub._straight follows.
_STRAIGHT_MAX = 64
# How many values read in a world and changed only outside it
# _with_brought brings in.
_OUTSIDE_MAX = 16

# A line the simulation drops from several visits takes the mildest of
# their kinds: one empty in a state the clock alone moves on from is no
# refusal.
_MILDER = (coverage.EMPTY_VISIT, coverage.REPEAT, coverage.REFUSAL)


class HubFail(Exception):
    """The hub is left as the walk reads it; the message says why."""


class Unknown(HubFail):
    """A hub failing on a test or a name that reads values the state
    does not know (``names``): played once per value the story may bring
    them with (kinetic_extract.versions, docs/plan.md Phase 68 item 10),
    else kept with the message."""

    def __init__(self, message: str, names: set[str]) -> None:
        super().__init__(message)
        self.names = set(names)


# A parameter no call had bound before (_Hub._bind).
_UNBOUND = object()


class _Pick(Exception):
    """A hook engine's scene meeting a menu whose choices move the run on
    (a call, a return, a jump; docs/plan.md Phase 68 item 15c): the
    choices ``choices`` (indexes) the state allows, each read as a visit
    of its own (_Hub._hook_visits)."""

    def __init__(self, source: str, choices: list[int]) -> None:
        super().__init__(source)
        self.source = source
        self.choices = choices


class Choices(tuple):
    """The values a value may have where the story brings it one of
    several ways (the reader's pick; kinetic_extract.arrivals walked with
    ``choices``): distinct plain values in a fixed order."""

    @classmethod
    def of(cls, values: list[Any]) -> "Choices | None":
        """The distinct values, None when one is not plain."""
        out: list[Any] = []
        for v in values:
            if not _plain(v):
                return None
            if not any(type(v) is type(w) and v == w for w in out):
                out.append(v)
        return cls(sorted(out, key=lambda v: (type(v).__name__, repr(v))))


# How many values one name may be brought with, and how many versions of
# a world (one per combination) may be played.
CHOICES_MAX = 6
VERSIONS_MAX = 8
# The scene model's classes of the values the reader's own choices set
# (kinetic_extract.scenes: a route switch, a meter the menus move): a
# world is played once per value of these only.
READER_FED = ("switch", "disposition")


def _unknown_names(text: str, state: dict[str, Any]) -> set[str]:
    """The names ``text`` reads that ``state`` does not know."""
    return {n for n in names_in(text) if n not in _CONSTANTS
            and state.get(n, UNKNOWN) is UNKNOWN}


class _Before(HubFail):
    """A hub failing at its ways in or on the way to its screen, before
    any reading of its buttons: every reading of it fails so (unfold
    tries no other)."""


def _before(why: HubFail) -> _Before:
    if isinstance(why, _Before):
        return why
    out = _Before(str(why))
    out.names = set(getattr(why, "names", ()))
    out.by_day = getattr(why, "by_day", False)
    return out


def kept_reason(why: HubFail, classes: dict[str, str]) -> str:
    """Why a hub is kept, a test on values the converter cannot tell
    there naming each with its class (kinetic_extract.scenes; docs/plan.md
    Phase 68 item 10b): `(seen: setting)` belongs to item 12, `(roll:
    random)` to item 11, a `progress` or `unclassed` value the flow does
    not bring to item 14."""
    names = sorted(getattr(why, "names", ()) or ())
    if not names:
        return str(why)
    # The scene model's class for a name it does not class (scenes.
    # UNCLASSED, which imports this module).
    said = ", ".join(f"{n}: {classes.get(n, 'unclassed')}" for n in names)
    return f"{why} ({said})"


# --------------------------------------------------------------------------
# Values
# --------------------------------------------------------------------------

_PARSED: dict[str, Any] = {}


def _parse(text: str, mode: str = "eval") -> Any:
    key = mode + "\0" + text
    if key not in _PARSED:
        try:
            _PARSED[key] = ast.parse(text.strip(), mode=mode)
        except (SyntaxError, ValueError):
            _PARSED[key] = None
    return _PARSED[key]


def names_in(text: str) -> set[str]:
    """The plain names an expression reads (not a random draw's
    module or function: `renpy` of `renpy.random.randint`)."""
    tree = _parse(text)
    if tree is None:
        return set()
    if "rand" not in text:
        return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    drawing = {id(n) for call in ast.walk(tree) if _draw(call)
               for n in ast.walk(call.func)}
    return {n.id for n in ast.walk(tree)
            if isinstance(n, ast.Name) and id(n) not in drawing}


# The functions of Python's `random` a call draws by (RANDOM_CALL_RE).
_RANDOM_FUNCTIONS = frozenset({"randint", "choice", "choices", "random",
                               "randrange", "uniform", "sample",
                               "shuffle"})


def _draw(node: ast.AST) -> bool:
    """Whether ``node`` is a call drawing at random (RANDOM_CALL_RE):
    `renpy.random.f(...)`, `random.f(...)`, `randint(...)`."""
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Name):
        return func.id in ("randint", "randrange")
    if not isinstance(func, ast.Attribute):
        return False
    holder = func.value
    if isinstance(holder, ast.Attribute):
        return holder.attr == "random" and isinstance(holder.value,
                                                       ast.Name) \
            and holder.value.id == "renpy"
    return isinstance(holder, ast.Name) and holder.id == "random" \
        and func.attr in _RANDOM_FUNCTIONS


_CONSTANTS = {"True": True, "False": False, "None": None}


def evaluate(text: str, state: dict[str, Any]) -> Any:
    """``text``'s value with the state's values, UNKNOWN when it reads a
    value the state does not know or does what this does not read."""
    tree = _parse(text)
    if tree is None:
        return UNKNOWN
    return _value(tree.body, state)


def _value(node: ast.AST, state: dict[str, Any]) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in state:
            return state[node.id]
        return _CONSTANTS.get(node.id, UNKNOWN)
    if isinstance(node, ast.UnaryOp):
        got = _value(node.operand, state)
        if got is UNKNOWN or got is CHANCE:
            return got
        if isinstance(node.op, ast.Not):
            return not got
        if isinstance(node.op, ast.USub) and _number(got):
            return -got
        return UNKNOWN
    if isinstance(node, ast.BoolOp):
        values = [_value(v, state) for v in node.values]
        is_and = isinstance(node.op, ast.And)
        for got in values:
            if got is UNKNOWN:
                continue
            if is_and and not got:
                return got
            if not is_and and got:
                return got
        if any(v is UNKNOWN for v in values):
            return UNKNOWN
        if any(v is CHANCE for v in values):
            return CHANCE
        return values[-1]
    if isinstance(node, ast.BinOp):
        a, b = _value(node.left, state), _value(node.right, state)
        if a is UNKNOWN or b is UNKNOWN:
            return UNKNOWN
        if a is CHANCE or b is CHANCE:
            return CHANCE
        try:
            if isinstance(node.op, ast.Add):
                return a + b
            if isinstance(node.op, ast.Sub):
                return a - b
            if isinstance(node.op, ast.Mult):
                return a * b
            # A computed label name (`"day_%d" % day`) and a weekday
            # (`day % 7`, docs/plan.md Phase 68 item 9).
            if isinstance(node.op, ast.Mod):
                return a % b
            if isinstance(node.op, ast.FloorDiv) and _number(a) \
                    and _number(b):
                return a // b
        except (TypeError, ValueError, ZeroDivisionError):
            return UNKNOWN
        return UNKNOWN
    if _draw(node) or _list_call(node):
        return _drawn(node, state)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
            and node.func.id == "len" and len(node.args) == 1 \
            and not node.keywords:
        got = _value(node.args[0], state)
        return len(got) if isinstance(got, (tuple, str)) else UNKNOWN
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
            and node.func.id in ("str", "int") and len(node.args) == 1 \
            and not node.keywords:
        got = _value(node.args[0], state)
        if got is UNKNOWN or not _plain(got) or got is None:
            return UNKNOWN
        try:
            return str(got) if node.func.id == "str" else int(got)
        except (TypeError, ValueError, OverflowError):
            return UNKNOWN
    if isinstance(node, ast.Compare):
        left = _value(node.left, state)
        if left is UNKNOWN:
            return UNKNOWN
        drawn = False
        for op, right_node in zip(node.ops, node.comparators):
            right = _value(right_node, state)
            if right is UNKNOWN:
                return UNKNOWN
            if left is CHANCE or right is CHANCE:
                # A draw's test can hold.
                drawn, left = True, right
                continue
            try:
                held = _compare(op, left, right)
            except TypeError:
                return UNKNOWN
            if held is UNKNOWN:
                return UNKNOWN
            if not held:
                return False
            left = right
        return CHANCE if drawn else True
    if isinstance(node, (ast.Tuple, ast.List)):
        got = [_value(e, state) for e in node.elts]
        return UNKNOWN if any(v is UNKNOWN or v is CHANCE for v in got) \
            else tuple(got)
    return UNKNOWN


def _shows_lines(body: list[Event]) -> bool:
    """Whether a block of events shows a line, in a block of its own
    too."""
    for event in body:
        if event.kind == "dialogue":
            return True
        flow = getattr(event, "flow", None)
        if flow is not None and any(_shows_lines(b)
                                    for b in getattr(flow, "bodies", ())):
            return True
    return False


def _hides_lines(bodies: list[list[Event]], k: int) -> bool:
    """Whether arm ``k`` of a chain, a draw holding, would keep the
    story's lines from the reader: it shows no line, and it leaves (what
    follows the chain skipped) or another arm shows lines (as
    kinetic_extract.parser._hides reads a chain whose test draws)."""
    if k >= len(bodies) or _shows_lines(bodies[k]):
        return False
    if any(_shows_lines(b) for m, b in enumerate(bodies) if m != k):
        return True
    return bool(bodies[k]) and bodies[k][-1].kind in ("jump", "return")


def _list_call(node: ast.AST) -> bool:
    """A list's `pop()` (the value it takes)."""
    return isinstance(node, ast.Call) \
        and isinstance(node.func, ast.Attribute) \
        and isinstance(node.func.value, ast.Name) \
        and node.func.attr == "pop" and not node.args and not node.keywords


def _drawn(node: ast.Call, state: dict[str, Any]) -> Any:
    """What a random draw or a list's `pop()` gives: a pool's first
    member for `renpy.random.choice(pool)` (each member once, in the
    list's order, as its draws take them out), its last for `pop()`;
    CHANCE for a number drawn (`randint`, `random()`), UNKNOWN for what
    this does not read."""
    if _list_call(node):
        got = _value(node.func.value, state)
        return got[-1] if isinstance(got, tuple) and got else UNKNOWN
    func = node.func
    name = func.attr if isinstance(func, ast.Attribute) else func.id
    if name == "choice" and len(node.args) == 1 and not node.keywords:
        got = _value(node.args[0], state)
        return got[0] if isinstance(got, tuple) and got else UNKNOWN
    if name in ("randint", "randrange", "random", "uniform"):
        return CHANCE
    return UNKNOWN


def _plain_list(value: Any) -> bool:
    return isinstance(value, tuple) and all(_plain(v) for v in value)


# A `$` line changing a list in place: `pool.remove(x)`, `pool.append(x)`,
# `pool.pop()`, `renpy.random.shuffle(pool)`.
_LIST_METHODS = ("remove", "append", "pop")


def list_change(text: str) -> tuple[str, str, ast.AST | None] | None:
    """A `$` line or code changing one list in place: ``(name, method,
    argument)``, method one of _LIST_METHODS or ``shuffle``; else
    None."""
    code = text.strip()
    if code.startswith("$"):
        code = code[1:]
    if "." not in code or "(" not in code:
        return None
    tree = _parse(code, "exec")
    if tree is None or len(tree.body) != 1:
        return None
    stmt = tree.body[0]
    call = stmt.value if isinstance(stmt, (ast.Expr, ast.Assign)) else None
    if not isinstance(call, ast.Call) or call.keywords:
        return None
    if _draw(call) and isinstance(call.func, ast.Attribute) \
            and call.func.attr == "shuffle" \
            and len(call.args) == 1 and isinstance(call.args[0], ast.Name) \
            and isinstance(stmt, ast.Expr):
        return call.args[0].id, "shuffle", None
    func = call.func
    if not isinstance(func, ast.Attribute) \
            or not isinstance(func.value, ast.Name) \
            or func.attr not in _LIST_METHODS:
        return None
    if func.attr == "pop":
        return (func.value.id, "pop", None) if not call.args else None
    if isinstance(stmt, ast.Assign) or len(call.args) != 1:
        return None
    return func.value.id, func.attr, call.args[0]


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) \
        or isinstance(value, bool)


def _compare(op: ast.cmpop, a: Any, b: Any) -> Any:
    if isinstance(op, ast.Eq):
        return a == b
    if isinstance(op, ast.NotEq):
        return a != b
    if isinstance(op, ast.Lt):
        return a < b
    if isinstance(op, ast.LtE):
        return a <= b
    if isinstance(op, ast.Gt):
        return a > b
    if isinstance(op, ast.GtE):
        return a >= b
    if isinstance(op, ast.In):
        return a in b
    if isinstance(op, ast.NotIn):
        return a not in b
    if isinstance(op, ast.Is):
        return a is b
    if isinstance(op, ast.IsNot):
        return a is not b
    return UNKNOWN


def _plain(value: Any) -> bool:
    return value is None or isinstance(value, (bool, int, float, str))


def assignment(text: str) -> tuple[str, str, str] | None | str:
    """A `$` line or code's one assignment to a plain name: ``(name, op,
    expression)``, op ``=``, ``+=`` or ``-=``; None for code that assigns
    no plain name; "other" for code that assigns one otherwise."""
    code = text.strip()
    if code.startswith("$"):
        code = code[1:]
    tree = _parse(code, "exec")
    if tree is None:
        return "other"
    body = tree.body
    if len(body) == 1 and isinstance(body[0], ast.If):
        # An `if` chain's code (the parser's reading of a chain the fork
        # after it holds): its fork is read in its place.
        return None
    if len(body) == 1:
        node = body[0]
        if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name):
            return node.targets[0].id, "=", ast.unparse(node.value)
        if isinstance(node, ast.AugAssign) \
                and isinstance(node.target, ast.Name) \
                and isinstance(node.op, (ast.Add, ast.Sub)):
            op = "+=" if isinstance(node.op, ast.Add) else "-="
            return node.target.id, op, ast.unparse(node.value)
        if isinstance(node, ast.Expr):
            return None
    stored = {n.id for n in ast.walk(tree)
              if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    return "other" if stored else None


def stored_names(text: str) -> set[str]:
    code = text.strip()
    if code.startswith("$"):
        code = code[1:]
    tree = _parse(code, "exec")
    if tree is None:
        return set()
    return {n.id for n in ast.walk(tree)
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}


# --------------------------------------------------------------------------
# Screens
# --------------------------------------------------------------------------

@dataclass
class Action:
    kind: str            # jump | call | return | set | replay
    target: str = ""     # a label, or the variable set
    value: Any = None    # a Return's literal; a set's expression text


@dataclass
class Button:
    index: int
    kind: str
    text: str | None
    picture: str | None
    source: str
    statement: str
    tests: list[str] = field(default_factory=list)
    sensitive: str | None = None
    actions: list[Action] = field(default_factory=list)
    # The world's screen it is on (_Hub.sites; 0 the hub's own).
    site: int = 0

    def offered(self, state: dict[str, Any]) -> bool:
        ok, unknown = self.gate(state)
        if ok and unknown:
            raise Unknown(f"button at {self.source}: its test "
                          f"({unknown[0]}) reads a value the converter "
                          "does not know",
                          _unknown_names(unknown[0], state))
        return ok

    def gate(self, state: dict[str, Any]) -> tuple[bool, list[str]]:
        """(False, []) when a test fails at ``state``, else True and the
        tests ``state`` cannot tell."""
        unknown: list[str] = []
        for test in self.tests + ([self.sensitive] if self.sensitive
                                  else []):
            got = evaluate(test, state)
            if got is UNKNOWN:
                unknown.append(test)
            elif not got:
                return False, []
        return True, unknown

    def reads(self) -> set[str]:
        out: set[str] = set()
        for test in self.tests + ([self.sensitive] if self.sensitive
                                  else []):
            out |= names_in(test)
        for act in self.actions:
            if act.kind == "set":
                out |= names_in(act.value)
        return out


def _call_name(node: ast.AST) -> str | None:
    """An action call's name: `Jump`, or `renpy.jump` for a dotted one."""
    func = node.func if isinstance(node, ast.Call) else node
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        return f"{func.value.id}.{func.attr}"
    return None


def _arg(one: ast.Call, k: int, key: str) -> ast.AST | None:
    """The call's argument ``k``, or its keyword ``key``."""
    if len(one.args) > k:
        return one.args[k]
    return next((w.value for w in one.keywords if w.arg == key), None)


def _text_arg(node: ast.AST | None) -> str | None:
    return node.value if isinstance(node, ast.Constant) \
        and isinstance(node.value, str) else None


def _unread(source: str, one: ast.AST) -> HubFail:
    return HubFail(f"button at {source}: an action the converter does "
                   f"not read ({ast.unparse(one)})")


def _action_list(text: str, source: str
                 ) -> list[tuple[list[str], list[Action]]]:
    """A button's action read as the ways it may go: each (the tests
    under which it goes so, its actions). One way, with no tests, but
    for an `If(test, a, b)` action, which goes two (docs/plan.md Phase
    68 item 14)."""
    tree = _parse(text)
    if tree is None:
        raise HubFail(f"button at {source}: an action the converter does "
                      f"not read ({text})")
    return _action_ways(tree.body, source)


def _action_ways(node: ast.AST, source: str
                 ) -> list[tuple[list[str], list[Action]]]:
    nodes = list(node.elts) if isinstance(node, (ast.List, ast.Tuple)) \
        else [node]
    ways: list[tuple[list[str], list[Action]]] = [([], [])]
    for one in nodes:
        got = _one_action(one, source)
        ways = [(t1 + t2, a1 + a2) for t1, a1 in ways for t2, a2 in got]
        if len(ways) > _VARIANTS_MAX:
            raise _unread(source, node)
    return ways


def _one_action(one: ast.AST, source: str
                ) -> list[tuple[list[str], list[Action]]]:
    if isinstance(one, ast.Constant) and one.value is None:
        return [([], [])]
    if isinstance(one, (ast.List, ast.Tuple)):
        # A list inside the list (`Show("a"), [SetVariable(...), ...]`).
        return _action_ways(one, source)
    name = _call_name(one)
    if name in _QUIET_ACTIONS:
        return [([], [])]
    if not isinstance(one, ast.Call) or name is None:
        raise _unread(source, one)
    args = list(one.args)
    if name == "Function" and args and (
            _quiet_function(args[0])
            or isinstance(args[0], ast.Name)
            and args[0].id in _QUIET_GAME and not any(
                _call_name(a) in _FLOWS for a in ast.walk(one)
                if isinstance(a, ast.Call))):
        # Ren'Py's own sound, music and display calls (`Function(
        # renpy.sound.stop, channel="x")`): no way the story goes
        # (docs/plan.md Phase 68 item 14b).
        return [([], [])]
    if name in ("Jump", "Call", "renpy.jump", "renpy.call") \
            or name == "Function" and args \
            and _call_name(args[0]) in ("renpy.jump", "renpy.call"):
        # `Function(renpy.jump, "x")` is the jump `Jump("x")` makes.
        if name == "Function":
            name, args = _call_name(args[0]) or "", args[1:]
        target = _text_arg(args[0]) if args else None
        if target is None or name.startswith("renpy.") \
                and _call_name(one) != "Function":
            raise _unread(source, one)
        return [([], [Action("jump" if name.endswith(("Jump", "jump"))
                             else "call", target)])]
    if name == "Replay":
        # Ren'Py's gallery replay: a gallery's button, passed over
        # (read_screen; docs/plan.md Phase 68 item 12).
        return [([], [Action("replay", _text_arg(args[0]) if args
                             else "")])]
    if name == "Return":
        value_node = _arg(one, 0, "value")
        value = None
        if value_node is not None:
            try:
                value = ast.literal_eval(value_node)
            except (ValueError, SyntaxError):
                raise HubFail(f"button at {source}: Return of a "
                              "computed value") from None
        return [([], [Action("return", value=value)])]
    var = _text_arg(args[0]) if args else None
    if name in ("SetVariable", "ToggleVariable") and var is not None:
        expr = (ast.unparse(args[1]) if name == "SetVariable"
                and len(args) > 1 else f"not {var}")
        return [([], [Action("set", var, expr)])]
    if name == "IncrementVariable" and var is not None:
        amount = _arg(one, 1, "amount")
        step = ast.unparse(amount) if amount is not None else "1"
        return [([], [Action("set", var, f"{var} + ({step})")])]
    if name in _CONTAINER_ACTIONS and args \
            and isinstance(args[0], ast.Name):
        # The dict, set or object changed: not followed, so unknown.
        return [([], [Action("set", args[0].id, _UNREAD_VALUE)])]
    if name == "SensitiveIf" and args:
        # Offered only while its test holds, as `sensitive` is.
        return [([ast.unparse(args[0])], [])]
    if name == "If" and args:
        test = ast.unparse(args[0])
        held = evaluate(test, {})
        yes, no = _arg(one, 1, "true"), _arg(one, 2, "false")
        out: list[tuple[list[str], list[Action]]] = []
        for branch, own, holds in ((yes, test, True),
                                   (no, f"not ({test})", False)):
            if held is not UNKNOWN and bool(held) != holds:
                continue
            ways = [([], [])] if branch is None \
                else _action_ways(branch, source)
            tests = [] if held is not UNKNOWN else [own]
            out += [(tests + t, a) for t, a in ways]
        return out
    if name in ("Show", "ShowMenu", "ToggleScreen", "ShowTransient"):
        screen = _text_arg(args[0]) if args else None
        if name == "ShowMenu" and (screen is None or screen in _GAME_MENUS):
            return [([], [])]
        if screen is None:
            raise _unread(source, one)
        # Another screen opened over this one: its buttons are offered
        # too (read_screen).
        rest = ", ".join([ast.unparse(a) for a in args[1:]]
                         + [ast.unparse(w) for w in one.keywords])
        return [([], [Action("show", screen, f"({rest})")])]
    raise _unread(source, one)


# Ren'Py's own functions a button's `Function` may run that move nothing
# the story reads: sound and music, a notice, a redraw, a screen hidden.
_QUIET_MODULES = ("renpy.sound.", "renpy.music.", "renpy.audio.",
                  "renpy.display.")
_QUIET_FUNCTIONS = frozenset({
    "renpy.play", "renpy.notify", "renpy.restart_interaction",
    "renpy.hide_screen", "renpy.transition", "renpy.with_statement",
    "renpy.vibrate", "renpy.take_screenshot", "renpy.save_persistent",
    "renpy.free_memory", "renpy.set_mouse_pos", "renpy.hide",
    "renpy.run_unhovered", "achievement.grant", "achievement.sync",
    "achievement.clear", "achievement.progress", "achievement.register",
    "achievement.clear_all", "achievement.has"})


# The functions of the game's own Python that move nothing the story
# reads (ScreenBlocks.quiet), as read_screen is reading them.
_QUIET_GAME: frozenset[str] = frozenset()
# Calls that move the story: a jump, a call, a screen or menu shown.
_FLOWS = frozenset({
    "renpy.jump", "renpy.call", "renpy.return_statement",
    "renpy.call_screen", "renpy.show_screen", "renpy.call_in_new_context",
    "renpy.invoke_in_new_context", "renpy.jump_out_of_context",
    "renpy.end_interaction", "renpy.rollback", "renpy.display_menu",
    "renpy.input", "renpy.pause", "renpy.say", "renpy.show",
    "renpy.scene", "ui.callsinnewcontext", "Jump", "Call", "Return",
    "Show", "ShowMenu", "eval", "exec", "setattr", "delattr", "globals",
    "vars", "__import__"})
# Builtins a quiet function may call.
_PURE_BUILTINS = frozenset({
    "len", "str", "int", "float", "bool", "range", "min", "max", "abs",
    "round", "list", "dict", "set", "tuple", "sorted", "reversed",
    "enumerate", "zip", "any", "all", "sum", "isinstance", "hasattr",
    "getattr", "print", "format", "repr", "_", "__"})
# Methods that change the object they are called on.
_CHANGERS = frozenset({
    "append", "extend", "insert", "remove", "pop", "clear", "add",
    "update", "discard", "setdefault", "sort", "reverse", "popitem"})


def _quiet_game(prog: _Prog, story: frozenset[str] | None
                ) -> frozenset[str]:
    """ScreenBlocks.quiet: the functions the game's `init python` blocks
    define whose body, and those of the functions it calls, sets or
    changes no value a test of the story reads (``story``), shows no
    screen and moves no flow: a `Function(chime, "bell")`
    button's action (docs/plan.md Phase 68 item 14b). A `persistent`
    field counts as read where a label's test names it."""
    if story is None:
        return frozenset()
    defs: dict[str, ast.AST] = {}
    for _rel, parsed in prog.parses:
        for d in parsed.py_defs:
            if d.kind != "def" or d.name in defs or d.decorated:
                continue
            tree = _parse(d.text, "exec")
            if tree is not None and tree.body \
                    and isinstance(tree.body[0], ast.FunctionDef):
                defs[d.name] = tree.body[0]
    if not defs:
        return frozenset()
    tested = _persistent_tested(prog.parses)
    memo: dict[str, bool] = {}

    def written(node: ast.AST, local: set[str], glob: set[str]) -> bool:
        """Whether a write to ``node`` touches a story value."""
        while isinstance(node, (ast.Attribute, ast.Subscript)):
            inner = node.value
            if isinstance(inner, ast.Name) and isinstance(
                    node, ast.Attribute):
                if inner.id == "persistent":
                    return node.attr in tested
                if inner.id == "store":
                    return node.attr in story
            node = inner
        if not isinstance(node, ast.Name):
            return True
        if node.id in local and node.id not in glob:
            return False
        return node.id in story

    def quiet(name: str) -> bool:
        if name in memo:
            return memo[name]
        # A function calling itself is judged by the rest of its body.
        memo[name] = True
        fn = defs[name]
        args = fn.args
        local = {a.arg for a in args.posonlyargs + args.args
                 + args.kwonlyargs}
        local |= {a.arg for a in (args.vararg, args.kwarg) if a}
        glob: set[str] = set()
        for node in ast.walk(fn):
            if isinstance(node, ast.Global):
                glob.update(node.names)
            elif isinstance(node, (ast.Assign, ast.AugAssign,
                                   ast.AnnAssign, ast.For, ast.With,
                                   ast.comprehension, ast.NamedExpr)):
                targets = node.targets if isinstance(node, ast.Assign) \
                    else [getattr(node, "target", None)] \
                    if not isinstance(node, ast.With) \
                    else [i.optional_vars for i in node.items]
                for t in targets:
                    for n in ast.walk(t) if t is not None else []:
                        if isinstance(n, ast.Name) \
                                and isinstance(n.ctx, ast.Store):
                            local.add(n.id)
        ok = True
        for node in ast.walk(fn):
            if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign,
                                 ast.Delete)):
                targets = node.targets if isinstance(
                    node, (ast.Assign, ast.Delete)) else [node.target]
                if any(written(t, local, glob) for t in targets
                       if not isinstance(t, ast.Name)
                       or t.id in glob or t.id not in local):
                    ok = False
            elif isinstance(node, (ast.FunctionDef, ast.Lambda,
                                   ast.ClassDef, ast.Yield,
                                   ast.YieldFrom)) and node is not fn:
                ok = False
            elif isinstance(node, ast.Call):
                called = _call_name(node)
                func = node.func
                if called in _FLOWS:
                    ok = False
                elif isinstance(func, ast.Name):
                    if func.id in defs:
                        ok = ok and quiet(func.id)
                    elif func.id not in _PURE_BUILTINS:
                        ok = False
                elif isinstance(func, ast.Attribute):
                    if _quiet_function(func):
                        continue
                    if isinstance(func.value, ast.Name) \
                            and func.value.id == "renpy":
                        ok = False
                    elif func.attr in _CHANGERS:
                        ok = ok and not written(func.value, local, glob)
                    else:
                        # A method of a value: quiet unless that value is
                        # the story's.
                        base = func.value
                        while isinstance(base, (ast.Attribute,
                                                ast.Subscript, ast.Call)):
                            base = base.func if isinstance(base, ast.Call) \
                                else base.value
                        if isinstance(base, ast.Name) \
                                and base.id not in local \
                                and base.id in story:
                            ok = False
            if not ok:
                break
        memo[name] = ok
        return ok

    return frozenset(name for name in defs if quiet(name))


def _persistent_tested(parses: list[tuple[str, FileParse]]) -> set[str]:
    """The `persistent` fields a test of the scripts' labels names."""
    out: set[str] = set()

    def walk(events: list[Event], parsed: FileParse) -> None:
        for event in events:
            texts: list[str] = []
            if event.kind == "assign":
                texts.append(event.text or "")
            flow = event.flow
            if flow is not None and event.kind == "fork":
                texts += _chain_heads(event, parsed) or []
                if flow.menu is not None:
                    texts += [t for t in parsed.menus[flow.menu]
                              .choice_tests if t]
            for text in texts:
                out.update(re.findall(r"\bpersistent\s*\.\s*(\w+)",
                                      text))
            if flow is not None:
                for body in flow.bodies:
                    walk(body, parsed)

    for _rel, parsed in parses:
        walk(parsed.events, parsed)
    return out


def _quiet_function(node: ast.AST) -> bool:
    """Whether a `Function` action's function is one of Ren'Py's own
    that moves nothing the story reads."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name) or node.id not in ("renpy",
                                                          "achievement") \
            or not parts:
        return False
    dotted = ".".join([node.id] + parts[::-1])
    return dotted in _QUIET_FUNCTIONS or dotted.startswith(_QUIET_MODULES)


def screen_args(statement: str) -> str | None:
    """The arguments a `call screen x(...)`, `show screen x(...)` or `use
    x(...)` statement passes, bracket and all; None for none."""
    m = re.match(r"\s*(?:(?:call|show)\s+screen|use)\s+[A-Za-z_]\w*\s*(\()",
                 statement)
    if m is None:
        return None
    start, depth, k = m.start(1), 0, m.start(1)
    while k < len(statement):
        ch = statement[k]
        if ch in "\"'":
            # A string: its brackets are no brackets.
            end = statement.find(ch, k + 1)
            while end > 0 and statement[end - 1] == "\\":
                end = statement.find(ch, end + 1)
            if end < 0:
                return None
            k = end + 1
            continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if depth == 0:
                return statement[start:k + 1]
        k += 1
    return None


class _Bind(ast.NodeTransformer):
    """A screen's parameters replaced by the values its statement passes."""

    def __init__(self, binds: dict[str, ast.AST]) -> None:
        self.binds = binds

    def visit_Name(self, node: ast.Name) -> ast.AST:
        got = self.binds.get(node.id)
        return copy.deepcopy(got) if got is not None \
            and isinstance(node.ctx, ast.Load) else node

    def visit_Call(self, node: ast.Call) -> ast.AST:
        """`eval(condition)` of a string a loop's item holds is the test
        the string writes (docs/plan.md Phase 68 item 14b)."""
        self.generic_visit(node)
        if isinstance(node.func, ast.Name) and node.func.id == "eval" \
                and len(node.args) == 1 and not node.keywords \
                and isinstance(node.args[0], ast.Constant) \
                and isinstance(node.args[0].value, str):
            tree = _parse(node.args[0].value)
            if tree is not None:
                return copy.deepcopy(tree.body)
        return node


def _binds(head: str, args: str | None) -> dict[str, ast.AST]:
    """A screen's parameters (its `screen name(a, b=1):` head) and the
    values the statement showing it passes (``args``, `("x", 2)`), else
    their defaults; a parameter given no value is left out."""
    m = re.match(r"\s*screen\s+[A-Za-z_]\w*\s*(\(.*\))\s*:?\s*$", head)
    if m is None:
        return {}
    try:
        params = ast.parse(f"def _s{m.group(1)}: pass").body[0].args
    except SyntaxError:
        return {}
    names = [a.arg for a in params.posonlyargs + params.args]
    out: dict[str, ast.AST] = {}
    for name, default in zip(names[len(names) - len(params.defaults):],
                             params.defaults):
        out[name] = default
    for a, d in zip(params.kwonlyargs, params.kw_defaults):
        if d is not None:
            out[a.arg] = d
    if args:
        try:
            call = ast.parse(f"_s{args}", mode="eval").body
        except SyntaxError:
            return out
        if isinstance(call, ast.Call):
            for name, value in zip(names, call.args):
                out[name] = value
            for w in call.keywords:
                if w.arg is not None:
                    out[w.arg] = w.value
    return out


def _bound(text: str | None, binds: dict[str, ast.AST]) -> str | None:
    """``text`` with the screen's parameters it reads replaced by their
    values (_binds)."""
    if not text or not binds:
        return text
    tree = _parse(text)
    if tree is None or not any(isinstance(n, ast.Name) and n.id in binds
                               for n in ast.walk(tree)):
        return text
    return ast.unparse(_Bind(binds).visit(copy.deepcopy(tree)))


class ScreenBlocks(dict):
    """The screens' blocks by name, (head, lines, file), with ``story``
    the names some test of the story reads (the scene model's variables
    but its cosmetic ones, and every name a screen's `if` tests), or
    None when the converter does not know them (docs/plan.md Phase 68
    item 14: a button setting only other names changes nothing the story
    plays)."""

    story: frozenset[str] | None = None
    # Values only screens' buttons set and only screens' tests read (a
    # panel folded or open, a page of a phone): every state of them is
    # the reader's to pick on the screen, so its tests offer each arm.
    panel: frozenset[str] = frozenset()
    # Lists the scripts write out and never change (a `define`, or a
    # `default` nothing changes), by name, as expressions: a screen's
    # `for` loop over one is read per item (docs/plan.md Phase 68 item
    # 14b).
    lists: dict[str, ast.AST] = {}
    # The game's own functions a `Function` action may run that move
    # nothing the story reads (_quiet_game).
    quiet: frozenset[str] = frozenset()
    # The labels only a gallery replays (parser.gallery_labels): a button
    # jumping to one is a gallery's, passed over (docs/plan.md Phase 68
    # item 12).
    gallery: frozenset[str] = frozenset()


def _on_panel(test: str, word: str, depth: int,
              chains: dict[int, list[str]], blocks: Any) -> bool:
    """Whether a screen's `if` arm tests only panel names
    (ScreenBlocks.panel), or is an `elif` or `else` of such a chain."""
    panel = getattr(blocks, "panel", frozenset())
    if not panel:
        return False
    if word in ("elif", "else"):
        return chains.get(depth, [None])[:1] == ["*panel"]
    names = {n.split(".", 1)[0] for n in names_in(test)} if test else set()
    return bool(names) and names <= panel


def _unread_sets(actions: list[Action], story: frozenset[str] | None
                 ) -> bool:
    """Whether every action sets a name no test of the story reads."""
    if story is None:
        return False
    return all(a.kind == "set" and a.target
               and a.target.split(".", 1)[0].split("[", 1)[0] not in story
               for a in actions)


def _story_names(prog: _Prog, classes: dict[str, str]
                 ) -> tuple[frozenset[str], frozenset[str]]:
    """ScreenBlocks.story and .panel: the classed variables, but cosmetic
    ones, and the names every screen's `if`, `elif` and `showif` tests
    read; but those of them only screens' buttons set and no test outside
    a screen reads, the panel names."""
    from .scenes import COSMETIC
    out = {name.split(".", 1)[0] for name, cls in classes.items()
           if cls != COSMETIC}
    in_screens: set[str] = set()
    by_buttons: set[str] = set()
    for _head, block, _rel in prog.blocks.values():
        for _n, text, _d in block:
            word = text.split(None, 1)[0] if text else ""
            if word in ("if", "elif", "showif") and text.endswith(":"):
                in_screens |= {n.split(".", 1)[0]
                               for n in names_in(text[len(word):-1].strip())}
            by_buttons.update(_BUTTON_SET_RE.findall(text))
    out |= in_screens
    outside = _label_reads(prog.parses)
    panel = set()
    for name in (in_screens & by_buttons) - outside:
        if all(a.op in ("default", "define", "screen")
               for a in prog.sets.get(name, [])):
            panel.add(name)
    return frozenset(out - panel), frozenset(panel)


# The name a screen's `SetVariable` or `ToggleVariable` sets.
_BUTTON_SET_RE = re.compile(
    r"\b(?:Set|Toggle)Variable\s*\(\s*[\"']([A-Za-z_]\w*)[\"']")


def _label_reads(parses: list[tuple[str, FileParse]]) -> set[str]:
    """The names the tests of the scripts' labels read: `if` and `while`
    heads, menu choices' tests and the tests of code the walk does not
    convert."""
    out: set[str] = set()

    def walk(events: list[Event], parsed: FileParse) -> None:
        for event in events:
            if event.kind == "assign":
                out.update(n.split(".", 1)[0]
                           for n in _code_test_names(event.text or ""))
            flow = event.flow
            if flow is None:
                continue
            if event.kind == "fork":
                for head in _chain_heads(event, parsed) or []:
                    test = head_test(head)
                    if test:
                        out.update(n.split(".", 1)[0]
                                   for n in names_in(test))
                if flow.menu is not None:
                    for test in parsed.menus[flow.menu].choice_tests:
                        if test:
                            out.update(n.split(".", 1)[0]
                                       for n in names_in(test))
            if flow.kind in ("jump", "call") and not flow.target:
                out.update(n.split(".", 1)[0]
                           for n in names_in(flow.statement.split(
                               "expression", 1)[-1]))
            for body in flow.bodies:
                walk(body, parsed)

    for _rel, parsed in parses:
        walk(parsed.events, parsed)
    return out


def read_screen(name: str, blocks: dict[str, tuple[str, list, str]],
                seen: set[str] | None = None,
                outer: list[str] | None = None,
                args: str | None = None) -> list[Button]:
    """The buttons of screen ``name`` (and the screens it `use`s, and
    those its buttons open with `Show`), in order, each with the tests it
    is shown under; ``args`` the arguments the statement showing it
    passes (screen_args), which its parameters take (docs/plan.md Phase
    68 item 14). A `for` loop over a list the screen or the script
    writes out is read once per item, its names taking the item's values
    (docs/plan.md Phase 68 item 14b)."""
    seen = set() if seen is None else seen
    if name in seen or name not in blocks:
        raise HubFail(f"screen {name} is not read")
    seen.add(name)
    head, block, relname = blocks[name]
    block = _joined(block)
    binds = _binds(head, args)
    global _QUIET_GAME
    _QUIET_GAME = getattr(blocks, "quiet", frozenset())
    buttons: list[Button] = []
    _read_lines(name, block, 0, len(block), binds, list(outer or []),
                relname, blocks, seen, buttons, {})
    # A button that replays a gallery's copy of a scene is passed over
    # (parser.gallery_labels, docs/plan.md Phase 68 item 12), and so is
    # one that does nothing (a button only opening another screen, whose
    # buttons follow it, or a test that fails).
    gallery = getattr(blocks, "gallery", frozenset())
    kept = [b for b in buttons if b.actions
            and "False" not in b.tests
            and not any(a.kind == "replay" or a.kind in ("jump", "call")
                        and a.target and a.target.split(".")[0] in gallery
                        for a in b.actions)]
    for index, button in enumerate(kept):
        button.index = index
    return kept


# A screen's lines with a statement written over several lines (an open
# bracket going on below, `default items = [` and its items) joined into
# its first line, by the block's identity.
_JOINED: dict[int, tuple[list, list]] = {}


def _joined(block: list[tuple[int, str, int]]
            ) -> list[tuple[int, str, int]]:
    got = _JOINED.get(id(block))
    if got is not None and got[0] is block:
        return got[1]
    out: list[tuple[int, str, int]] = []
    k = 0
    while k < len(block):
        n, text, depth = block[k]
        k += 1
        while _open_brackets(text) > 0 and k < len(block):
            text = f"{text} {block[k][1].strip()}"
            k += 1
        out.append((n, text, depth))
    _JOINED[id(block)] = (block, out)
    return out


def _open_brackets(text: str) -> int:
    """How many brackets ``text`` leaves open (strings and a trailing
    comment passed over)."""
    depth, quote, k = 0, "", 0
    while k < len(text):
        ch = text[k]
        if quote:
            if ch == "\\":
                k += 1
            elif ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            break
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        k += 1
    return depth


def _read_lines(name: str, block: list[tuple[int, str, int]], lo: int,
                hi: int, binds: dict[str, ast.AST], outer: list[str],
                relname: str, blocks: Any, seen: set[str],
                buttons: list[Button],
                local: dict[str, ast.AST]) -> None:
    """read_screen's reading of the lines ``block[lo:hi]``, the buttons
    to ``buttons``; ``outer`` the tests around them, ``local`` the
    screen's own `default` values a `for` loop may go over."""
    story = getattr(blocks, "story", None)
    # The tests of the blocks a line is inside: (depth, its test), and
    # per depth the tests of an `if` chain's earlier arms.
    stack: list[tuple[int, str | None]] = []
    chains: dict[int, list[str]] = {}
    # Tests a `continue` in a loop's body puts on the lines after it.
    skips: list[str] = []
    k = lo
    while k < hi:
        n, text, depth = block[k]
        while stack and stack[-1][0] >= depth:
            stack.pop()
        for d in [d for d in chains if d > depth]:
            del chains[d]
        words = text.split()
        word = words[0].rstrip(":") if words else ""
        if "(" in word and word.split("(", 1)[0] in _BUTTONS:
            # `hotspot(10, 20, 30, 40) action ...`, its area with no space.
            word = word.split("(", 1)[0]
        source = f"{relname}:{n}"
        if word == "default" and len(words) > 3 and words[2] == "=":
            # The screen's own value, for a loop over it.
            tree = _parse(text.split("=", 1)[1])
            if tree is not None and words[1].isidentifier():
                local[words[1]] = tree.body
            k += 1
            continue
        if word in ("if", "elif", "else", "showif") and text.endswith(":"):
            test = _bound(text[len(word):-1].strip(), binds) or ""
            if word == "if" and k + 1 < hi and block[k + 1][2] > depth \
                    and block[k + 1][1].strip() == "continue" and (
                        k + 2 >= hi or block[k + 2][2] <= depth):
                # `if not eval(condition): continue` in a loop's body:
                # the lines after it are shown under the test's opposite.
                skips.append(f"not ({test})")
                k += 2
                continue
            if _on_panel(test, word, depth, chains, blocks):
                # A test of a panel's state: every arm is offered.
                if word in ("if", "showif"):
                    chains[depth] = ["*panel"]
                stack.append((depth, "True"))
                k += 1
                continue
            held = evaluate(test, {}) if test and binds else UNKNOWN
            if word in ("if", "showif"):
                chains[depth] = [test]
                own = test
            else:
                earlier = chains.get(depth, [])
                negated = " and ".join(f"not ({t})" for t in earlier)
                own = negated if word == "else" else (
                    f"({negated}) and ({test})" if negated else test)
                if word == "elif":
                    chains.setdefault(depth, []).append(test)
            if held is not UNKNOWN and word in ("if", "showif") \
                    and _plain(held):
                # A test on the screen's parameters, settled by them.
                own = "True" if held else "False"
            stack.append((depth, own or "True"))
            k += 1
            continue
        tests = outer + skips + [t for _d, t in stack if t]
        if word == "for":
            end = k + 1
            while end < hi and block[end][2] > depth:
                end += 1
            if not any(_makes_buttons(block[j][1])
                       for j in range(k + 1, end)):
                # A loop that makes no button (a chat's lines, a row of
                # pictures): nothing to read.
                k = end
                continue
            items = _loop_items(text, binds, local, blocks)
            if items is None:
                # A list the converter does not know: passed over when the
                # loop's buttons do nothing the story reads whatever its
                # items (an animation's segments, a page of a gallery).
                idle: list[Button] = []
                try:
                    _read_lines(name, block, k + 1, end, binds, tests,
                                relname, blocks, seen, idle, dict(local))
                except HubFail:
                    idle = [None]  # type: ignore[list-item]
                if any(b is None or b.actions for b in idle):
                    raise HubFail(f"screen {name}: buttons made in a for "
                                  f"loop at {source}")
                k = end
                continue
            for one in items:
                _read_lines(name, block, k + 1, end, {**binds, **one},
                            tests, relname, blocks, seen, buttons,
                            dict(local))
            k = end
            continue
        if word == "add" and re.search(r"\baction\s*=", text):
            # A button the game's own displayable makes (`add
            # MapButton(action=...)`): its actions are not read.
            raise HubFail(f"screen {name}: a button the game's own code "
                          f"makes at {source}")
        if word == "use":
            used = words[1].split("(")[0].rstrip(":") if len(words) > 1 \
                else ""
            given = _bound(screen_args(text.rstrip(":")) or "", binds) \
                or None
            for got in read_screen(used, blocks, set(seen), tests, given):
                got.index = len(buttons)
                buttons.append(got)
            k += 1
            continue
        if word in _BUTTONS:
            kids = screen_choices._children(block, k)
            for one in _button(word, text, kids, source, len(buttons),
                               tests, binds, story):
                buttons.append(one)
                for act in [a for a in one.actions if a.kind == "show"]:
                    # A screen the button opens: its buttons are offered
                    # too, under the button's tests.
                    if act.target in seen:
                        continue
                    try:
                        opened = read_screen(act.target, blocks, set(seen),
                                             list(one.tests),
                                             _bound(act.value, binds))
                    except HubFail:
                        # A screen it opens that is not read (a cheat
                        # menu's own functions) is not offered.
                        opened = []
                    buttons += opened
                opens = len(one.actions)
                one.actions = [a for a in one.actions if a.kind != "show"]
                if one.actions and len(one.actions) < opens and all(
                        a.kind == "set" for a in one.actions):
                    if _unread_sets(one.actions, story):
                        one.actions = []
                        continue
                    raise HubFail(f"button at {source} only sets a value: "
                                  "the screen stays")
            k += 1 + len(kids)
            continue
        if text.endswith(":"):
            stack.append((depth, None))
        k += 1


def _makes_buttons(text: str) -> bool:
    """Whether a screen line makes a button, includes a screen or holds
    an action (a loop's body that does none makes no button)."""
    words = text.split()
    word = words[0].rstrip(":") if words else ""
    return word in _BUTTONS or word == "use" \
        or re.search(r"\baction\b", text) is not None


# How many items one screen loop may be read for.
_LOOP_MAX = 64


def _loop_items(text: str, binds: dict[str, ast.AST],
                local: dict[str, ast.AST], blocks: Any
                ) -> list[dict[str, ast.AST]] | None:
    """The names a screen's `for NAMES in LIST:` line binds, per item of
    a list written out in the screen (its `default`), in the scripts (a
    `define`, or a `default` nothing changes: ScreenBlocks.lists) or in
    the statement showing the screen; None when the list is not known
    (one the story fills, a function's result)."""
    line = text.rstrip(":").strip()
    tree = _parse(line + ":\n    pass", "exec")
    if tree is None or not tree.body \
            or not isinstance(tree.body[0], ast.For):
        return None
    loop = tree.body[0]
    node = loop.iter
    count = False
    if isinstance(node, ast.Call) and _call_name(node) == "enumerate" \
            and len(node.args) == 1 and not node.keywords:
        node, count = node.args[0], True
    node = _list_node(node, binds, local, blocks, 0)
    if node is None or len(node.elts) > _LOOP_MAX:
        return None
    out: list[dict[str, ast.AST]] = []
    for k, item in enumerate(node.elts):
        if count:
            item = ast.Tuple([ast.Constant(k), item], ast.Load())
        got: dict[str, ast.AST] = {}
        if not _unpack(loop.target, item, got):
            return None
        out.append(got)
    return out


def _list_node(node: ast.AST, binds: dict[str, ast.AST],
               local: dict[str, ast.AST], blocks: Any, depth: int
               ) -> ast.List | None:
    """The list ``node`` writes out, read through the screen's values,
    the scripts' lists, `+` of lists and `range` of numbers; None when
    it is not known."""
    if depth > 8:
        return None
    if isinstance(node, ast.Name):
        if node.id in binds:
            node = binds[node.id]
        else:
            found = local.get(node.id)
            if found is None:
                found = getattr(blocks, "lists", {}).get(node.id)
            if found is None:
                return None
            return _list_node(found, binds, local, blocks, depth + 1)
    if isinstance(node, (ast.List, ast.Tuple)):
        if binds:
            node = _Bind(binds).visit(copy.deepcopy(node))
        return ast.List(list(node.elts), ast.Load())
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _list_node(node.left, binds, local, blocks, depth + 1)
        right = _list_node(node.right, binds, local, blocks, depth + 1)
        if left is None or right is None:
            return None
        return ast.List(left.elts + right.elts, ast.Load())
    if isinstance(node, ast.Call) and _call_name(node) == "range" \
            and not node.keywords and 1 <= len(node.args) <= 2:
        ends = [evaluate(ast.unparse(_Bind(binds).visit(copy.deepcopy(a))),
                         {}) for a in node.args]
        if not all(isinstance(e, int) and not isinstance(e, bool)
                   for e in ends):
            return None
        low, high = (0, ends[0]) if len(ends) == 1 else ends
        if high - low > _LOOP_MAX:
            return None
        return ast.List([ast.Constant(v) for v in range(low, high)],
                        ast.Load())
    return None


def _unpack(target: ast.AST, item: ast.AST, out: dict[str, ast.AST]
            ) -> bool:
    """Bind a loop's ``target`` names to ``item``'s parts; False when
    they do not fit."""
    if isinstance(target, ast.Name):
        out[target.id] = item
        return True
    if isinstance(target, (ast.Tuple, ast.List)) \
            and isinstance(item, (ast.Tuple, ast.List)) \
            and len(target.elts) == len(item.elts):
        return all(_unpack(t, i, out) for t, i in zip(target.elts,
                                                      item.elts))
    return False


def _armed_action(kids: list[tuple[int, str, int]], own: int
                  ) -> str | None:
    """A button's action set in an `if` chain among its properties (`if
    open: action Jump("bar")`, `elif barred: action Jump("barred")`), as
    one `If(test, action, ...)` action; None when there is none."""
    arms: list[tuple[str, str | None]] = []
    for k, (_n, text, depth) in enumerate(kids):
        if depth != own or not text.endswith(":"):
            continue
        words = text.split(None, 1)
        word = words[0].rstrip(":") if words else ""
        if word not in ("if", "elif", "else"):
            continue
        if word == "if":
            arms = []
        act = None
        for _m, inner, d in kids[k + 1:]:
            if d <= own:
                break
            got = screen_choices._value_of(
                None, screen_choices._tokens(inner), "action")
            if got:
                act = got
                break
        test = text[len(word):-1].strip() if word != "else" else ""
        arms.append((test, act))
    if not arms or all(a is None for _t, a in arms):
        return None
    expr = "None"
    for test, act in reversed(arms):
        expr = (act or "None") if not test \
            else f"If({test}, {act or 'None'}, {expr})"
    return expr


def _button(kind: str, line: str, kids: list[tuple[int, str, int]],
            source: str, index: int, tests: list[str],
            binds: dict[str, ast.AST] | None = None,
            story: frozenset[str] | None = None) -> list[Button]:
    """The button at ``line``: one per way its action may go (an `If`
    action two), each with its tests; none for a way that only sets
    values no test reads (``story``, ScreenBlocks)."""
    binds = binds or {}
    head = line[:-1] if line.endswith(":") else line
    head = re.sub(r"^(\s*[A-Za-z_]\w*)\(", r"\1 (", head)
    tokens = screen_choices._tokens(head)[1:]
    own = min((d for _n, _t, d in kids), default=0)
    for _n, text, depth in kids:
        if depth == own and not text.endswith(":"):
            tokens += screen_choices._tokens(text)
    first = tokens[0] if tokens else None
    props = tokens[1:] if kind in ("textbutton", "hotspot") else tokens
    action = screen_choices._value_of(None, props, "action") \
        or _armed_action(kids, own)
    action = _bound(action, binds)
    sensitive = _bound(screen_choices._value_of(None, props, "sensitive"),
                       binds)
    text = picture = None
    if kind == "textbutton":
        text = screen_choices._string(_bound(first, binds))
    elif kind == "imagebutton":
        picture = screen_choices._string(_bound(
            screen_choices._value_of(None, props, "idle"), binds))
        auto = screen_choices._string(_bound(
            screen_choices._value_of(None, props, "auto"), binds))
        if picture is None and auto is not None and "%s" in auto:
            picture = auto.replace("%s", "idle")
        if picture is None:
            picture = screen_choices._string(_bound(first, binds))
    elif kind == "button":
        for _n, kid, _d in kids:
            words = screen_choices._tokens(kid.rstrip(":"))
            if len(words) >= 2 and words[0] == "text" and text is None:
                text = screen_choices._string(_bound(words[1], binds))
            if len(words) >= 2 and words[0] == "add" and picture is None:
                picture = screen_choices._string(_bound(words[1], binds))
    ways = _action_list(action, source) if action else [([], [])]
    out: list[Button] = []
    for more, actions in ways:
        flows = [a for a in actions if a.kind not in ("set", "show")]
        if actions and not flows \
                and not any(a.kind == "show" for a in actions):
            if _unread_sets(actions, story):
                # Sets only what no test of the story reads (an
                # animation's speed, a panel folded): changes nothing the
                # story plays (docs/plan.md Phase 68 item 14).
                continue
            raise HubFail(f"button at {source} only sets a value: the "
                          "screen stays")
        if len(flows) > 1:
            raise HubFail(f"button at {source} has more than one jump, "
                          "call or return")
        out.append(Button(index, kind, text, picture, source, line,
                          list(tests) + more, sensitive, actions))
    return out


# --------------------------------------------------------------------------
# The program: labels, what each reads, what reaches the hub
# --------------------------------------------------------------------------

@dataclass
class _Prog:
    parses: list[tuple[str, FileParse]]
    # label -> (file index, index of its event in that file's events)
    labels: dict[str, tuple[int, int]] = field(default_factory=dict)
    succ: dict[str, set[str]] = field(default_factory=dict)
    reads: dict[str, set[str]] = field(default_factory=dict)
    # Screen name -> its literal action steps, from any file.
    screens: dict[str, list[FlowStep]] = field(default_factory=dict)
    # Each plain variable's assignments, by the global label (None
    # outside labels) and op.
    sets: dict[str, list[Any]] = field(default_factory=dict)
    defaults: dict[str, Any] = field(default_factory=dict)
    blocks: ScreenBlocks = field(default_factory=ScreenBlocks)
    # Each jump or call statement into a label: (file, the list holding
    # it, its index, the label holding it, its kind).
    entries: dict[str, list[tuple[int, list[Event], int, str | None, str]]]\
        = field(default_factory=dict)
    # A computed jump's or call's labels, by its source (the scene
    # model's resolution, docs/plan.md Phase 68 item 8): its flow reaches
    # each (item 9).
    computed: dict[str, list[str]] = field(default_factory=dict)
    # A label written inside a block (an `if` arm, a menu choice): (file,
    # the block, its index there, where the story goes on as each block
    # around it ends, innermost last), so a jump to it reads on through
    # the rest of its block (docs/plan.md Phase 68 item 9, a lead of item
    # 8).
    inner: dict[str, tuple[int, list[Event], int,
                           list[tuple[int, list[Event], int]]]] = field(
        default_factory=dict)
    # Such a label -> the label whose body holds it.
    inner_of: dict[str, str] = field(default_factory=dict)
    # Each label's world (_Prog.world), and the screen statements the story
    # waits on (_candidates), read once per program (docs/plan.md Phase
    # 68 item 9b: the hub stage reads them for every hub and dispatcher).
    # The scene model's class of each variable (docs/plan.md Phase 68
    # item 8): a value the reader picked (``READER_FED``) is played once
    # per value where the story brings it one of several ways (item 10).
    classes: dict[str, str] = field(default_factory=dict)
    # The hints file's for the worlds (hints.WorldHints, docs/plan.md
    # Phase 68 item 13), None without one.
    hints: Any = None
    # The game's Python helpers that set story values from others by `if`
    # tests (_helpers): name -> the statements a call runs.
    helpers: dict[str, list[ast.stmt]] = field(default_factory=dict)
    _worlds: dict[str, frozenset[str]] | None = None
    _sites: list[Any] | None = None
    _preds: dict[str, set[str | None]] | None = None
    _back: dict[str, bool] | None = None
    _set_in: dict[Any, set[str]] | None = None
    _hub_worlds: frozenset[str] | None = None
    # _exit_local's and _entries' answers, per world and hub.
    locals_of: dict[frozenset[str], frozenset[str]] = field(
        default_factory=dict)
    # The labels each screen statement's read buttons lead to, by screen
    # and arguments (_screen_targets).
    screen_targets: dict[tuple[str, str | None], list[str]] = field(
        default_factory=dict)
    # The labels a computed jump the converter does not resolve may lead
    # to (_computed_may_reach), and each jump or call statement's label.
    computed_reach: set[str] | None = None
    doors: dict[tuple[str, str | None], str | None] = field(
        default_factory=dict)
    holders: dict[int, str | None] | None = None
    entries_of: dict[tuple[Any, ...], Any] = field(default_factory=dict)
    _chance: frozenset[str] | None = None
    # The values a hook engine's world takes at a way in where the story
    # brings no one value (_brought), for its record.
    entry_guesses: list[dict[str, Any]] = field(default_factory=list)
    called_from: dict[frozenset[str], set[str]] | None = None

    @property
    def chance_screens(self) -> frozenset[str]:
        """The screen statements whose roll or minigame result
        kinetic_extract.chance settled (FileParse.chance_screens)."""
        if self._chance is None:
            self._chance = frozenset().union(
                *(getattr(p, "chance_screens", ()) for _r, p in self.parses))
        return self._chance

    def world(self, label: str) -> set[str]:
        """The labels flow can reach from ``label`` and come back to it
        from: its strongly connected part of the label graph."""
        if self._worlds is None:
            self._worlds = _components(self.succ)
        return set(self._worlds.get(label, frozenset((label,))))

    def sites(self) -> list[Any]:
        if self._sites is None:
            self._sites = _candidates(self)
        return self._sites

    def back(self, site: Any) -> bool:
        """Whether the story comes back to the label showing a screen."""
        if self._back is None:
            self._back = {}
        got = self._back.get(site.label)
        if got is None:
            world = self.world(site.label)
            got = self._back[site.label] = any(
                site.label in self.succ.get(w, ()) for w in world)
        return got

    def hub_worlds(self) -> frozenset[str]:
        """The labels of every world holding a screen the story comes
        back to (a hub's)."""
        if self._hub_worlds is None:
            out: set[str] = set()
            for site in self.sites():
                if site.label not in out and self.back(site):
                    out |= self.world(site.label)
            self._hub_worlds = frozenset(out)
        return self._hub_worlds

    def set_in(self) -> dict[Any, set[str]]:
        """The values each label (each set's scope) sets."""
        if self._set_in is None:
            self._set_in = {}
            for var, sets in self.sets.items():
                for a in sets:
                    self._set_in.setdefault(a.scope, set()).add(var)
        return self._set_in

    def preds(self) -> dict[str, set[str | None]]:
        """Each label's predecessors: the labels holding a statement that
        leads to it (None outside labels)."""
        if self._preds is None:
            preds: dict[str, set[str | None]] = {}
            for label, sites in self.entries.items():
                for _f, _holder, _i, holder_label, _kind in sites:
                    preds.setdefault(label, set()).add(holder_label)
            for a, outs in self.succ.items():
                for b in outs:
                    preds.setdefault(b, set()).add(a)
            self._preds = preds
        return self._preds


def _components(succ: dict[str, set[str]]) -> dict[str, frozenset[str]]:
    """Each label's strongly connected component of ``succ`` (Tarjan's,
    without recursion)."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on: set[str] = set()
    stack: list[str] = []
    out: dict[str, frozenset[str]] = {}
    counter = 0
    nodes = list(succ)
    for outs in succ.values():
        nodes.extend(outs)
    for root in nodes:
        if root in index:
            continue
        work: list[tuple[str, Any]] = [(root, None)]
        while work:
            node, it = work[-1]
            if it is None:
                index[node] = low[node] = counter
                counter += 1
                stack.append(node)
                on.add(node)
                it = iter(sorted(succ.get(node, ())))
                work[-1] = (node, it)
            pushed = False
            for nxt in it:
                if nxt not in index:
                    work.append((nxt, None))
                    pushed = True
                    break
                if nxt in on:
                    low[node] = min(low[node], index[nxt])
            if pushed:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                part: list[str] = []
                while True:
                    one = stack.pop()
                    on.discard(one)
                    part.append(one)
                    if one == node:
                        break
                frozen = frozenset(part)
                for one in part:
                    out[one] = frozen
    return out


def _flow_of(event: Event) -> FlowStep | None:
    return event.flow if event.kind in ("jump", "call", "return", "fork",
                                        "screen") else None


def _code_chain(fork: Event, code: Event) -> bool:
    """Whether ``fork`` is an `if` chain the walk does not convert whose
    code (parser._chain_code) the `assign` event ``code`` before it
    holds."""
    flow = fork.flow
    return fork.kind == "fork" and code.kind == "assign" \
        and flow is not None and flow.menu is None and flow.pick is None \
        and bool(flow.alternatives) and code.source == fork.source \
        and (code.text or "").lstrip().startswith("if")


def _chain_heads(event: Event, parsed: FileParse) -> list[str] | None:
    """The heads of an `if` chain fork, as written, None for any other
    fork (a menu)."""
    flow = event.flow
    if flow is None or flow.kind != "fork":
        return None
    if flow.menu is not None:
        record = parsed.menus[flow.menu]
        cond = record.condition
        return list(cond.heads) if cond is not None else None
    if flow.pick is not None:
        return None
    return list(flow.heads) if flow.heads else None


def head_test(head: str) -> str | None:
    """An arm head's test (`if x:` -> `x`), "True" for `else`, None for
    the absent else the parser adds."""
    text = head.strip()
    if not text:
        return None
    if text.endswith(":"):
        text = text[:-1]
    for word in ("elif", "if"):
        if text.startswith(word) and (len(text) == len(word)
                                      or not text[len(word)].isalnum()
                                      and text[len(word)] != "_"):
            return text[len(word):].strip() or "True"
    return "True"


def _program(parses: list[tuple[str, FileParse]],
             computed: dict[str, list[str]] | None = None,
             classes: dict[str, str] | None = None) -> _Prog:
    """The hub stage's reading of the scripts; ``classes`` the scene
    model's classes of the variables tests read, when there is one."""
    prog = _Prog(parses)
    prog.computed = dict(computed or {})
    for f, (rel, parsed) in enumerate(parses):
        for name, (head, block) in parsed.screen_blocks.items():
            prog.blocks.setdefault(name, (head, block, rel))
    for f, (rel, parsed) in enumerate(parses):
        for name, (steps, _uses) in parsed.screens.items():
            prog.screens.setdefault(name, steps)
        if f == 0:
            for var, sets in parsed.known_variables.items():
                prog.sets[var] = list(sets)
                for a in sets:
                    if a.op in ("default", "define"):
                        value = a.literal()
                        if value is coverage_unknown():
                            value = _literal_list(a.value)
                        if value is not coverage_unknown():
                            prog.defaults[var] = value
    if classes is not None:
        prog.blocks.story, prog.blocks.panel = _story_names(prog, classes)
    prog.blocks.lists = _literal_lists(prog)
    prog.blocks.quiet = _quiet_cached(prog)
    prog.blocks.gallery = _gallery(prog.parses)
    for f, (_rel, parsed) in enumerate(parses):
        current: str | None = None
        for i, event in enumerate(parsed.events):
            if event.kind == "label" and event.name:
                prog.labels.setdefault(event.name, (f, i))
                if current is not None and not _ends(parsed.events, i):
                    prog.succ.setdefault(current, set()).add(event.name)
                current = event.name
                prog.succ.setdefault(current, set())
                prog.reads.setdefault(current, set())
                continue
            if event.kind == "assign" and current is not None \
                    and (event.text or "").lstrip().startswith("if ") \
                    and not (i + 1 < len(parsed.events)
                             and _code_chain(parsed.events[i + 1], event)):
                # An `if` chain kept as code alone, its arms only setting
                # values (_Hub._run_code): its tests are read.
                prog.reads[current] |= _code_test_names(event.text or "")
            _scan(event, parsed, f, parsed.events, i, current, prog)
            if event.kind == "fork" and event.flow is not None \
                    and event.flow.bodies and current is not None:
                _inner_labels(event, f, parsed.events, i, [], prog,
                              current)
    from . import hook_engine
    if hook_engine.WORLD in prog.labels:
        # A hook engine's world (docs/plan.md Phase 68 item 15c): its
        # clock's Python helpers are read.
        prog.helpers = _helpers(parses)
        _helper_calls(prog)
    # A jump to a label inside a block reads on in the label holding it.
    for label, outs in prog.succ.items():
        for target in list(outs):
            if target not in prog.labels and target in prog.inner_of:
                outs.add(prog.inner_of[target])
    return prog


def _helper_body(node: ast.FunctionDef) -> list[ast.stmt] | None:
    """The statements a call of ``node`` runs when it is a helper: no
    parameters, a `global` statement naming each value it sets, and a
    body of `if` tests whose arms only set those values to literals (a
    clock's part of the day set from its index, docs/plan.md Phase 68
    item 15c), a bare `return` only last; None otherwise."""
    args = node.args
    if args.args or args.vararg or args.kwarg or args.kwonlyargs \
            or args.posonlyargs:
        return None
    body = list(node.body)
    if body and isinstance(body[0], ast.Expr) \
            and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    if body and isinstance(body[-1], ast.Return) and body[-1].value is None:
        body = body[:-1]
    names = {n for st in body if isinstance(st, ast.Global)
             for n in st.names}
    body = [st for st in body if not isinstance(st, (ast.Global, ast.Pass))]

    def plain(stmts: list[ast.stmt]) -> bool:
        for st in stmts:
            if isinstance(st, ast.If):
                if not (plain(st.body) and plain(st.orelse)):
                    return False
            elif isinstance(st, ast.Assign):
                if len(st.targets) != 1 \
                        or not isinstance(st.targets[0], ast.Name) \
                        or st.targets[0].id not in names \
                        or not isinstance(st.value, ast.Constant):
                    return False
            elif not isinstance(st, ast.Pass):
                return False
        return True

    if not body or not names or not plain(body) \
            or not any(isinstance(st, ast.If) for st in body):
        return None
    return body


def _helpers(parses: list[tuple[str, FileParse]]
             ) -> dict[str, list[ast.stmt]]:
    """The game's Python helpers (_helper_body), by name."""
    out: dict[str, list[ast.stmt]] = {}
    seen: set[str] = set()
    for _rel, parsed in parses:
        for d in parsed.py_defs:
            if d.kind != "def" or d.decorated:
                continue
            if d.name in seen:
                # Defined twice: which one runs is not read.
                out.pop(d.name, None)
                continue
            seen.add(d.name)
            tree = _parse(d.text, "exec")
            if tree is not None and tree.body \
                    and isinstance(tree.body[0], ast.FunctionDef):
                body = _helper_body(tree.body[0])
                if body is not None:
                    out[d.name] = body
    return out


def _helper_called(text: str | None, helpers: dict[str, list[ast.stmt]]
                   ) -> str | None:
    """The helper a `$` line calls with nothing else, None for any other
    line."""
    tree = _parse((text or "").strip().lstrip("$").strip(), "exec")
    if tree is None or len(tree.body) != 1 \
            or not isinstance(tree.body[0], ast.Expr):
        return None
    call = tree.body[0].value
    if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) \
            and not call.args and not call.keywords \
            and call.func.id in helpers:
        return call.func.id
    return None


def _helper_calls(prog: _Prog) -> None:
    """Each call of a helper (_helpers) inside a label sets what the
    helper sets there and reads what its tests read, as the lines it
    holds would."""
    from . import conditions

    def walk(events: list[Event], f: int, label: str | None) -> str | None:
        for event in events:
            if event.kind == "label" and event.name and events is \
                    prog.parses[f][1].events:
                label = event.name
                continue
            if event.kind in ("set", "assign") and label is not None:
                name = _helper_called(event.text, prog.helpers)
                if name is not None:
                    body = prog.helpers[name]
                    for node in ast.walk(ast.Module(body=body,
                                                    type_ignores=[])):
                        if isinstance(node, ast.Assign):
                            var = node.targets[0].id
                            prog.sets.setdefault(var, []).append(
                                conditions.Assignment(
                                    var, "=", ast.unparse(node.value),
                                    event.source or "", label))
                        elif isinstance(node, ast.If):
                            prog.reads.setdefault(label, set()).update(
                                n.id for n in ast.walk(node.test)
                                if isinstance(n, ast.Name))
            if event.flow is not None:
                for body in event.flow.bodies:
                    walk(body, f, label)
        return label

    for f, (_rel, parsed) in enumerate(prog.parses):
        walk(parsed.events, f, None)
    # The lines a helper's own body holds set its values only where it is
    # called (above), not anywhere at all; those of a function no line
    # calls (a label of the same name is what `call` reaches) set none.
    uncalled = _uncalled_defs(prog)
    spans: list[tuple[str, int, int]] = []
    for _rel, parsed in prog.parses:
        for d in parsed.py_defs:
            if d.name in prog.helpers or d.name in uncalled:
                rel = d.source.rsplit(":", 1)[0]
                spans.append((rel, d.line, d.line + d.text.count("\n")))
    if not spans:
        return
    for var, sets in prog.sets.items():
        kept = []
        for a in sets:
            rel, _, line = a.source.rpartition(":")
            if a.op == "python" and line.isdigit() and any(
                    rel == r and first <= int(line) <= last
                    for r, first, last in spans):
                continue
            kept.append(a)
        if len(kept) != len(sets):
            prog.sets[var] = kept


def _uncalled_defs(prog: _Prog) -> set[str]:
    """The functions the game's Python defines that share a label's name
    and that no Python line, function or screen names: `call NAME`
    reaches the label, so the function never runs."""
    labels = {name for _rel, parsed in prog.parses for e in parsed.events
              if e.kind == "label" and e.name for name in [e.name]}
    labels |= set(prog.labels)
    defs = {d.name for _rel, parsed in prog.parses for d in parsed.py_defs
            if d.kind == "def" and d.name in labels}
    if not defs:
        return set()
    texts: list[str] = []

    def walk(events: list[Event]) -> None:
        for event in events:
            if event.kind in ("set", "assign") and event.text:
                texts.append(event.text)
            if event.flow is not None:
                for body in event.flow.bodies:
                    walk(body)

    for _rel, parsed in prog.parses:
        walk(parsed.events)
        texts += [d.text.split("\n", 1)[1] if "\n" in d.text else ""
                  for d in parsed.py_defs]
        texts += parsed.method_calls
        for _head, block in parsed.screen_blocks.values():
            texts += [t for _n, t, _d in block]
    code = "\n".join(texts)
    return {name for name in defs
            if not re.search(r"(?<![\w.])" + re.escape(name) + r"\b",
                             code)}


def screen_blocks(parses: list[tuple[str, FileParse]]) -> ScreenBlocks:
    """The screens' blocks of ``parses`` as read_screen reads them before
    the scene model knows the story's names: the lists the scripts write
    out and the game's quiet functions (ScreenBlocks), which the hub
    stage reads with the story's names again (_program)."""
    prog = _Prog(parses)
    for rel, parsed in parses:
        for name, (head, block) in parsed.screen_blocks.items():
            prog.blocks.setdefault(name, (head, block, rel))
    if parses:
        for var, sets in parses[0][1].known_variables.items():
            prog.sets[var] = list(sets)
    prog.blocks.lists = _literal_lists(prog)
    prog.blocks.quiet = _quiet_cached(prog)
    prog.blocks.gallery = _gallery(parses)
    return prog.blocks


def _gallery(parses: list[tuple[str, FileParse]]) -> frozenset[str]:
    """The project's labels only a gallery replays (parse_project shares
    one set among its files)."""
    return parses[0][1].gallery_labels if parses else frozenset()


# A list changed in place: a method that changes it, `+=`, an item set.
_CHANGES_LIST = (r"\b{name}\s*(?:\.\s*(?:append|extend|insert|remove|pop"
                 r"|clear|sort|reverse)\s*\(|\+=|\[[^\]]*\]\s*=(?!=))")
_LISTS: dict[int, tuple[Any, dict[str, ast.AST]]] = {}


def _literal_value(text: str | None) -> Any:
    """A plain literal written out (`0`, `"x"`), else _LITERAL_NONE."""
    try:
        return ast.literal_eval((text or "").strip())
    except (ValueError, SyntaxError, TypeError, MemoryError,
            RecursionError):
        return _LITERAL_NONE


_LITERAL_NONE = object()


def _literal_list(text: str) -> Any:
    """A list or tuple of plain literals written out, as a tuple (a pool
    the story draws from; docs/plan.md Phase 68 item 11), else
    coverage's unknown."""
    try:
        value = ast.literal_eval(text.strip())
    except (ValueError, SyntaxError, TypeError, MemoryError,
            RecursionError):
        return coverage_unknown()
    if isinstance(value, (list, tuple)) and _plain_list(tuple(value)):
        return tuple(value)
    return coverage_unknown()


def _literal_lists(prog: _Prog) -> dict[str, ast.AST]:
    """ScreenBlocks.lists: each variable set once, by a `define` or a
    `default` of a list or tuple written out, that no code of the
    scripts changes (no `$` line or Python sets it again or changes it in
    place, no screen action does); read once per project."""
    key = id(prog.parses[0][1]) if prog.parses else 0
    got = _LISTS.get(key)
    if got is not None and got[0] is prog.parses[0][1]:
        return got[1]
    out: dict[str, ast.AST] = {}
    for var, sets in prog.sets.items():
        if len(sets) != 1 or sets[0].op not in ("define", "default") \
                or "." in var:
            continue
        tree = _parse(sets[0].value)
        if tree is not None and isinstance(tree.body, (ast.List,
                                                       ast.Tuple)):
            out[var] = tree.body
    if out:
        texts: list[str] = []

        def walk(events: list[Event]) -> None:
            for event in events:
                if event.kind in ("set", "assign") and event.text:
                    texts.append(event.text)
                if event.flow is not None:
                    for body in event.flow.bodies:
                        walk(body)

        for _rel, parsed in prog.parses:
            walk(parsed.events)
            texts += [d.text for d in parsed.py_defs]
            texts += parsed.method_calls
            for _head, block in parsed.screen_blocks.values():
                texts += [t for _n, t, _d in block]
        code = "\n".join(texts)
        for var in list(out):
            if var not in code:
                continue
            if re.search(_CHANGES_LIST.format(name=re.escape(var)), code) \
                    or re.search(r"[\"']" + re.escape(var) + r"[\"']",
                                 code):
                # Changed in place, or named by a string (`SetVariable`,
                # `AddToSet`, `setattr`): the story fills it.
                del out[var]
    if prog.parses:
        _LISTS[key] = (prog.parses[0][1], out)
    return out


_QUIET_OF: dict[int, tuple[Any, frozenset[str]]] = {}


def _quiet_cached(prog: _Prog) -> frozenset[str]:
    """_quiet_game, once per project and story names."""
    if not prog.parses:
        return frozenset()
    first = prog.parses[0][1]
    got = _QUIET_OF.get(id(first))
    story = prog.blocks.story
    if got is not None and got[0][0] is first and got[0][1] == story:
        return got[1]
    out = _quiet_game(prog, story)
    _QUIET_OF[id(first)] = ((first, story), out)
    return out


def _inner_labels(event: Event, f: int, holder: list[Event], i: int,
                  nest: list[tuple[int, list[Event], int]],
                  prog: _Prog, label: str) -> None:
    """Record each label written inside the blocks of the fork at
    ``holder[i]``, in label ``label`` (_Prog.inner)."""
    inner = nest + [(f, holder, i + 1)]
    for body in event.flow.bodies:
        for k, one in enumerate(body):
            if one.kind == "label" and one.name:
                prog.inner.setdefault(one.name, (f, body, k, inner))
                prog.inner_of.setdefault(one.name, label)
            elif one.kind == "fork" and one.flow is not None \
                    and one.flow.bodies:
                _inner_labels(one, f, body, k, inner, prog, label)


def coverage_unknown() -> Any:
    from .conditions import UNKNOWN as unknown
    return unknown


def _ends(events: list[Event], i: int) -> bool:
    """Whether the event before index ``i`` leaves (a jump or return, or
    a menu or chain each of whose blocks ends leaving)."""
    k = i - 1
    while k >= 0 and events[k].kind in ("set", "assign"):
        k -= 1
    return k >= 0 and _leaves(events[k])


def _leaves(event: Event) -> bool:
    if event.kind in ("jump", "return"):
        return True
    flow = event.flow
    return event.kind == "fork" and flow is not None \
        and flow.menu is not None and bool(flow.bodies) \
        and all(body and _leaves(body[-1]) for body in flow.bodies)


def _scan(event: Event, parsed: FileParse, f: int, holder: list[Event],
          i: int, label: str | None, prog: _Prog) -> None:
    flow = _flow_of(event)
    if flow is None or label is None:
        if flow is not None and flow.target and flow.kind in ("jump",
                                                              "call"):
            prog.entries.setdefault(flow.target, []).append(
                (f, holder, i, label, flow.kind))
        return
    if flow.kind in ("jump", "call") and flow.target:
        prog.succ[label].add(flow.target)
        prog.entries.setdefault(flow.target, []).append(
            (f, holder, i, label, flow.kind))
    elif flow.kind in ("jump", "call") and flow.source in prog.computed:
        # A computed name reaches each label it resolves to; no way into
        # a hub the hub can send on (an `alt`).
        for target in prog.computed[flow.source]:
            prog.succ[label].add(target)
            prog.entries.setdefault(target, []).append(
                (f, holder, i, label, "alt"))
    elif flow.kind == "screen" and flow.target:
        # A screen's literal actions lead on (the screen blocks name them),
        # and those its buttons read with the statement's arguments make
        # (docs/plan.md Phase 68 item 14: `Jump(place)`, `If`, `Show`).
        for step in prog.screens.get(flow.target, []):
            if step.target:
                prog.succ[label].add(step.target)
        for target in _screen_targets(prog, flow):
            prog.succ[label].add(target)
        door = _door(prog, flow)
        if door is not None:
            prog.entries.setdefault(door, []).append(
                (f, holder, i, label, "door"))
    elif flow.kind == "fork":
        heads = _chain_heads(event, parsed)
        if heads is not None:
            for head in heads:
                test = head_test(head)
                if test:
                    prog.reads[label] |= names_in(test)
        if flow.menu is not None:
            record = parsed.menus[flow.menu]
            for test in record.choice_tests:
                if test:
                    prog.reads[label] |= names_in(test)
        for body in flow.bodies:
            for j, inner in enumerate(body):
                _scan(inner, parsed, f, body, j, label, prog)
        if flow.alternatives and i > 0 and holder[i - 1].kind == "assign" \
                and holder[i - 1].source == event.source:
            # An `if` chain the walk does not convert: the tests of its
            # code, nested chains' too (docs/plan.md Phase 68 item 9).
            prog.reads[label] |= _code_test_names(holder[i - 1].text or "")
        todo = list(flow.alternatives)
        while todo:
            for step in todo.pop():
                targets = [step.target] if step.target else \
                    prog.computed.get(step.source, []) \
                    if step.kind in ("jump", "call") else []
                if step.kind in ("jump", "call"):
                    for target in targets:
                        prog.succ[label].add(target)
                        prog.entries.setdefault(target, []).append(
                            (f, holder, i, label, "alt"))
                todo += step.alternatives


def _door(prog: _Prog, flow: FlowStep) -> str | None:
    """The label a `call screen` statement goes to when every button of
    its screen, read with the statement's arguments, jumps there (a door,
    `call screen door("yard")`; docs/plan.md Phase 68 item 14): a way
    into that label's world, as a jump is. None for any other screen."""
    if not flow.statement.startswith("call screen"):
        return None
    key = (flow.target or "", screen_args(flow.statement))
    if key in prog.doors:
        return prog.doors[key]
    prog.doors[key] = None
    try:
        buttons = read_screen(key[0], prog.blocks, args=key[1])
    except HubFail:
        return None
    targets = {a.target if a.kind == "jump" else None
               for b in buttons for a in b.actions if a.kind != "set"}
    if len(targets) != 1 or None in targets or any(
            not any(a.kind == "jump" for a in b.actions) for b in buttons):
        return None
    prog.doors[key] = targets.pop()
    return prog.doors[key]


def _screen_targets(prog: _Prog, flow: FlowStep) -> list[str]:
    """The labels the buttons of the screen a statement shows jump to or
    call, read as a hub reads them with the statement's arguments; none
    when they cannot be read."""
    args = screen_args(flow.statement)
    key = (flow.target or "", args)
    got = prog.screen_targets.get(key)
    if got is None:
        try:
            buttons = read_screen(key[0], prog.blocks, args=args)
        except HubFail:
            buttons = []
        got = prog.screen_targets[key] = [
            a.target for b in buttons for a in b.actions
            if a.kind in ("jump", "call") and a.target]
    return got


def _code_tree(code: str) -> ast.Module | None:
    """An `if` chain's code (parser._chain_code), its line numbers kept."""
    from .parser import _dedent
    return _parse(_dedent(code.rstrip()), "exec")


def _code_test_names(code: str) -> set[str]:
    tree = _code_tree(code)
    if tree is None:
        return set()
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If):
            out |= {n.id for n in ast.walk(node.test)
                    if isinstance(n, ast.Name)}
    return out


def _exit_local(prog: _Prog, world: set[str]) -> set[str]:
    """The labels outside ``world`` that only the world (or another such
    label) leads to: where a way out of the hub goes before the story
    meets the rest of the game."""
    key = frozenset(world)
    if key in prog.locals_of:
        return set(prog.locals_of[key])
    preds = prog.preds()
    local: set[str] = set()
    todo = deque({t for w in world for t in prog.succ.get(w, ())} - world)
    while todo:
        label = todo.popleft()
        if label in world or label in local or label not in prog.succ:
            continue
        got = preds.get(label, set())
        if got and all(p is not None and (p in world or p in local)
                       for p in got):
            local.add(label)
            todo.extend(prog.succ.get(label, ()))
    prog.locals_of[key] = frozenset(local)
    return local


# --------------------------------------------------------------------------
# Reading a hub
# --------------------------------------------------------------------------

@dataclass
class Outcome:
    kind: str                  # hub | end | jump (a way out)
    state: dict[str, Any]
    target: str | None = None  # a `jump`'s label


@dataclass
class Run:
    """What one reading from a point shows, as references to copy
    (``refs``: ("event", e) a plain event, ("fork", e, parse) a menu or
    chain copied whole, ("jump", label), ("return", near)), where it
    ended, the hub's labels it passed and the say keys it shows."""

    refs: list[tuple[Any, ...]]
    outcome: Outcome
    labels: set[str] = field(default_factory=set)
    says: list[str] = field(default_factory=list)
    # The lines of an `if` chain the walk does not convert that the run
    # passed (in ``says`` too): no copy can show them, so a visit that
    # shows them is not laid out (_Hub.unshown).
    skipped: list[str] = field(default_factory=list)

    def key(self) -> tuple[Any, ...]:
        return _refs_key(self.refs)

    def shows(self) -> bool:
        return any(r[0] == "fork" or r[0] == "event"
                   and r[1].kind in _STORY for r in self.refs)


@dataclass
class Visit:
    button: Button
    run: Run
    after: dict[str, Any]
    kind: str        # productive | out | idle (changes nothing read)

    def key(self) -> tuple[Any, ...]:
        return (self.run.key(), self.run.outcome.kind)


def _refs_key(refs: list[tuple[Any, ...]]) -> tuple[Any, ...]:
    return tuple((r[0], r[1]) if r[0] in ("jump", "anchor")
                 else (r[0], None) if r[0] == "return"
                 else (r[0], id(r[1])) for r in refs)


def _frozen(state: Mapping[str, Any]) -> tuple[Any, ...]:
    base = _BASE[0]
    if base is not None:
        # A hook engine's world (_Delta): what differs from its base,
        # marked so as never to equal a whole state's form.
        items = state.diff.items() if isinstance(state, _Delta) \
            and state.base is base else (
                (k, v) for k, v in state.items()
                if k not in base or base[k] is not v and base[k] != v)
        gone = [k for k in base if k not in state] \
            if len(state) < len(base) else []
        return (_DIFF,) + tuple(sorted(
            [(k, "?" if v is UNKNOWN else repr(v)) for k, v in items
             if k != "_return"] + [(k, _GONE) for k in gone]))
    return tuple(sorted((k, "?" if v is UNKNOWN else repr(v))
                        for k, v in state.items() if k != "_return"))


_DIFF = "\x00diff"
_GONE = "\x00gone"
# The base a hook engine's world's states are kept against (_Delta), set
# once its simulation starts (docs/plan.md Phase 68 item 15c): its
# thousands of values make whole copies too large to keep per visit.
_BASE: list[dict[str, Any] | None] = [None]


class _Delta(Mapping):
    """A state as the values that differ from a shared base (_BASE): a
    hook engine's world keeps one per visit."""

    __slots__ = ("base", "diff", "gone")

    def __init__(self, base: dict[str, Any], diff: dict[str, Any],
                 gone: frozenset[str] = frozenset()) -> None:
        self.base = base
        self.diff = diff
        self.gone = gone

    @classmethod
    def of(cls, state: Mapping[str, Any]) -> Mapping[str, Any]:
        """``state`` against _BASE (as it is when there is none)."""
        base = _BASE[0]
        if base is None:
            return state
        if isinstance(state, _Delta) and state.base is base:
            return state
        diff = {k: v for k, v in state.items()
                if k not in base or base[k] is not v and base[k] != v}
        gone = frozenset(k for k in base if k not in state) \
            if len(state) - len(diff) < len(base) else frozenset()
        return cls(base, diff, gone)

    def __getitem__(self, key: str) -> Any:
        if key in self.diff:
            return self.diff[key]
        if key in self.gone:
            raise KeyError(key)
        return self.base[key]

    def __contains__(self, key: object) -> bool:
        return key in self.diff or key in self.base \
            and key not in self.gone

    def __iter__(self):
        for k in self.base:
            if k not in self.gone:
                yield k
        for k in self.diff:
            if k not in self.base:
                yield k

    def __len__(self) -> int:
        return len(self.base) - len(self.gone) + sum(
            1 for k in self.diff if k not in self.base)


@dataclass
class _Ahead:
    """A menu choice skipping ahead (_Hub._skip_ahead): the label the
    menu's ways meet at, the anchor the copy's choices jump to (a label
    the layout names where the run comes to it), what the ways bring
    there (None while only reading a way there), the lines the choices'
    own ways show and the menu's place."""

    label: str
    token: str
    merged: dict[str, Any] | None
    source: str
    says: list[str] = field(default_factory=list)


class _Hub:
    """One hub: its label, screen and the reading of its scenes."""

    def __init__(self, prog: _Prog, f: int, at: int, label: str,
                 screen_event: Event, buttons: list[Button],
                 tracked: set[str], world: set[str],
                 local: set[str]) -> None:
        self.prog = prog
        self.f = f
        self.at = at
        self.label = label
        self.screen_event = screen_event
        self.buttons = buttons
        self.tracked = tracked
        self.world = world
        self.local = local
        self.parsed = prog.parses[f][1]
        # Where the screen statement stands (its block when it is shown
        # inside one: docs/plan.md Phase 68 item 7c).
        self.site = _Site(f, self.parsed.events, at, label, screen_event)
        self.show = screen_event.flow is not None \
            and screen_event.flow.statement.startswith("show screen")
        # The screens of the hub's world the story waits on, the hub's own
        # first (docs/plan.md Phase 68 item 9b, add_sites): a visit
        # reaching any of them ends there. With more than one, the state
        # names the one the story is at (SITE).
        self.sites: list[_Site] = [self.site]
        self.site_of: dict[int, int] = {id(screen_event): 0}
        self.site_key: list[Any] = [0]
        self.site_buttons: dict[Any, list[Button]] = {0: buttons}
        self.site_labels: set[str] = {label}
        # The label a way into the hub's world goes to (None: the hub's),
        # and each layout's (a _Site for the world's screen shown outside
        # it), and those screens.
        self.entry: Any = None
        self.entered_at: list[Any] = []
        self.shown: list[_Site] = []
        # Scenes the simulation by story day played, over every way in.
        self.days_played = 0
        self.steps = 0
        self.reader_vars: set[str] = set()
        self.hub_reads = set(prog.reads.get(label, set()))
        for button in buttons:
            self.hub_reads |= button.reads()
        # Each way-out label read per state: the label the content goes
        # to (a segment of its own, or the game's own label).
        self.segment_of: dict[tuple[str, tuple[Any, ...]], str] = {}
        self.segments: dict[str, list[tuple[Any, ...]]] = {}
        # The way-out labels being read into copies just now.
        self.leaving: set[tuple[str, tuple[Any, ...]]] = set()
        self.cons: dict[tuple[Any, ...], str] = {}
        self.names = 0
        # Every label this hub copies into: name -> refs (its content and
        # its tail), in the order made.
        self.out: dict[str, list[tuple[Any, ...]]] = {}
        self.menu_events: list[Event] = []
        # The statements the hub reads for the reader (its screen, the
        # chains it settles): the parser's reports on them are answered.
        self.resolved: set[str] = {screen_event.source}
        # The screen's countdown (parser.ScreenTimer) and the language
        # its time-out's label is worded in.
        self.timer: Any = None
        self.base: str | None = None
        # The game's labels the layout read into its copies.
        self.read_labels: set[str] = {label}
        # A screen the story never comes back to: a choice of its
        # buttons' ways out, laid out as one decision (docs/plan.md
        # Phase 68 item 7b).
        self.choice = False
        # Which of the hub's layouts, one per state its ways in carry,
        # is being made (1 for the first).
        self.way = 1
        self.ways = 1
        # A choice's prompt: the say line just before its screen.
        self.said: Event | None = None
        # The states read and the hub's labels per state, kept across
        # its ways in, so ways in that carry one state share its layout.
        self.noted: dict[tuple[Any, ...], tuple[dict, list[Visit]]] = {}
        self.edges: dict[tuple[Any, ...], set[tuple[Any, ...]]] = {}
        self.nodes: dict[tuple[Any, ...], str] = {}
        self.entered = 0
        self.layout = "tree"
        self.rounds = 0
        # How the hub is read: "auto" (in rounds, else by state) or
        # "days", the simulation by story day (kinetic_extract.simulation,
        # docs/plan.md Phase 68 item 9), which sets ``key`` (its states
        # with each counter past its last test as one), the visits that
        # only move the clock (``wait_edges``) and its ledger record.
        self.mode = "auto"
        self.classes: dict[str, str] = {}
        self.key = _frozen
        self.wait_edges: dict[tuple[Any, ...], set[tuple[Any, ...]]] = {}
        self.sim: Any = None
        # Played once per value the story brings (kinetic_extract.versions,
        # docs/plan.md Phase 68 item 10): the ways in of the layout being
        # made, the names played per value and those of them the world
        # never changes (``pure``: past a way out the game's own labels
        # read them, ahead), each version's values, and the decisions the
        # merged layout makes.
        self.group_ways: list[tuple[str, Any]] = []
        self.versioned: set[str] = set()
        self.pure: set[str] = set()
        self.versions: list[dict[str, Any]] = []
        # A reader-fed number played once per range of numbers its tests
        # tell apart (versions._thresholds): name -> value -> (low, high).
        self.spans: dict[str, dict[Any, tuple[Any, Any]]] = {}
        self.chains = 0
        self.out_menus: dict[tuple[Any, ...], str] = {}
        # A choice's buttons offered on a test the converter cannot tell
        # there: button index -> the test, the choice's condition.
        self.choice_tests: dict[int, str] = {}
        # The copies of menus whose choices leave the world (_leaving_fork),
        # one per menu and ways out, so runs that pass one read one copy.
        self.left_forks: dict[tuple[Any, ...], Event] = {}
        # The copies of menus whose choice skips ahead (_skip_ahead), per
        # menu and state, and each copy's choices' ways (choice -> refs)
        # with the anchor they go on to.
        self.skips: dict[tuple[Any, ...], tuple[Event, _Ahead]] = {}
        self.skip_ways: dict[int, tuple[dict[int, list[Any]], str]] = {}
        self.skip_count = 0
        # The menus whose ways _skip_ahead reads just now.
        self.skipping: set[int] = set()
        # A hook engine's world (docs/plan.md Phase 68 item 15c), and the
        # scenes left out of it: button index -> (button, why).
        from . import hook_engine
        self.hooks = label == hook_engine.WORLD
        self.left_out: dict[int, tuple[Button, str]] = {}
        # The choices the visit being read picks, by menu, and the menus
        # it has met (_picked).
        self.pick_now: dict[str, int] = {}
        self.pick_met: set[str] = set()
        # The tests taken as failing (_untold).
        self.untold: set[str] = set()
        # Each label's parameters (_bind), read once.
        self._params: dict[str, Any] | None = None

    # -- the world's screens ------------------------------------------

    def set_site(self, site: _Site) -> None:
        """Where the hub's own screen statement stands."""
        self.site = self.sites[0] = site

    def add_sites(self, others: list[_Site], timers: dict[str, Any]
                  ) -> None:
        """The other screens of the hub's world the story waits on
        (docs/plan.md Phase 68 item 9b: rooms a map's buttons lead to,
        the map shown again at a scene's end or inside an `if` arm), read
        by story day only. A screen with no button that leads anywhere,
        or with a countdown, is none: a visit reaching it leaves the hub
        as before. Sites showing one screen whose buttons all jump are
        one place (the story does not go on after them)."""
        self.site_key[0] = _site_key(self.sites[0], self.buttons)
        self.site_buttons = {self.site_key[0]: self.buttons}
        for site in others:
            screen = site.event.flow.target or ""
            if timers.get(screen) is not None:
                continue
            try:
                buttons = read_screen(
                    screen, self.prog.blocks,
                    args=screen_args(site.event.flow.statement))
            except HubFail:
                continue
            if not buttons:
                continue
            key = _site_key(site, buttons)
            n = len(self.sites)
            self.sites.append(site)
            self.site_key.append(key)
            self.site_of[id(site.event)] = n
            self.site_labels.add(site.label)
            self.resolved.add(site.event.source)
            self.hub_reads |= self.prog.reads.get(site.label, set())
            if key in self.site_buttons:
                continue
            own = [replace(b, index=n * _SITE_STRIDE + b.index, site=n)
                   for b in buttons]
            for b in own:
                self.hub_reads |= b.reads()
            self.site_buttons[key] = own

    def at_sites(self) -> bool:
        """Whether the hub's world has more than one place to be."""
        return len(self.site_buttons) > 1

    def buttons_at(self, state: dict[str, Any]) -> list[Button]:
        return self.site_buttons.get(state.get(SITE, self.site_key[0]),
                                     self.buttons)

    def all_buttons(self) -> list[Button]:
        return [b for buttons in self.site_buttons.values()
                for b in buttons]

    # -- naming -------------------------------------------------------

    def new_label(self) -> str:
        self.names += 1
        return f"{self.label}~{self.names}"

    def consed(self, refs: list[tuple[Any, ...]]) -> str:
        """The label holding ``refs``, one per distinct content."""
        key = _refs_key(refs)
        if key not in self.cons:
            name = self.new_label()
            self.cons[key] = name
            self.out[name] = list(refs)
        return self.cons[key]

    # -- the reader ---------------------------------------------------

    def _tick(self) -> None:
        self.steps += 1
        if self.steps > (_HOOK_STEPS_MAX if self.hooks else _STEPS_MAX):
            raise HubFail("its reading runs too long")

    def label_pos(self, name: str) -> tuple[int, list[Event], int]:
        if name not in self.prog.labels:
            raise HubFail(f"it leads to label {name}, which the scripts do "
                          "not define")
        f, i = self.prog.labels[name]
        return f, self.prog.parses[f][1].events, i

    def goto(self, name: str) -> tuple[int, list[Event], int,
                                       list[tuple[int, list[Event], int]]]:
        """Where a jump to label ``name`` goes on: its `label` statement
        and the blocks around it (none at a file's top level)."""
        if name not in self.prog.labels and name in self.prog.inner:
            f, holder, k, nest = self.prog.inner[name]
            return f, holder, k, list(nest)
        f, events, i = self.label_pos(name)
        return f, events, i, []

    def computed(self, step: FlowStep, state: dict[str, Any]) -> str:
        """The label a computed jump or call names with ``state``."""
        from .computed_names import expression
        expr = expression(step.statement)
        got = evaluate(expr, state) if expr else UNKNOWN
        if not isinstance(got, str) or got is UNKNOWN:
            raise Unknown(f"a computed jump at {step.source}",
                          _unknown_names(expr or "", state))
        if got not in self.prog.labels and got not in self.prog.inner:
            raise HubFail(f"the computed jump at {step.source} names label "
                          f"{got}, which the scripts do not define")
        return got

    def ahead(self, name: str) -> bool:
        """Whether a chain on a value the hub sets lies within reach past
        label ``name``."""
        seen = {name}
        todo = [name]
        others = self.prog.hub_worlds() - self.world
        while todo and len(seen) <= _AHEAD_MAX:
            at = todo.pop(0)
            if at in others:
                # Another hub's world: it reads what the story brings it
                # (leave).
                continue
            if self.prog.reads.get(at, set()) & (self.tracked - self.pure):
                return True
            for nxt in sorted(self.prog.succ.get(at, ())):
                if nxt not in seen and nxt not in self.world:
                    seen.add(nxt)
                    todo.append(nxt)
        return False

    def leave(self, name: str, state: dict[str, Any]) -> str:
        """Where a way out reaching label ``name`` goes: the game's own
        label when nothing ahead reads a value the hub set, else a copy of
        it read with this state. A label of another hub's world is the
        game's own too: that world reads the values the story brings it
        (docs/plan.md Phase 68 item 14d: a second shift's room after the
        first's, testing what the first left), and a copy would read on
        into its screen."""
        if not self.ahead(name) or name in self.prog.hub_worlds() \
                and name not in self.world:
            return name
        key = (name, _frozen(state))
        if key in self.leaving:
            # A copy coming back to a label it is reading (a menu of the
            # story that asks again until a choice is allowed): that
            # label is the game's own.
            return name
        self.read_labels.add(name)
        if key not in self.segment_of:
            f, events, i = self.label_pos(name)
            self.leaving.add(key)
            try:
                got = self.run((f, events, i + 1), state)
            finally:
                self.leaving.discard(key)
            self.segment_of[key] = self.consed(got.refs)
        return self.segment_of[key]

    def run(self, start: tuple[int, list[Event], int],
            state: dict[str, Any], calls: list[Any] | None = None,
            nest: list[tuple[int, list[Event], int]] | None = None,
            pending: "_Ahead | None" = None) -> Run:
        """Read from ``start`` (file, events, index) with ``state`` until
        the hub's screen, the story's end or a way out; ``nest`` where
        the story goes on when the blocks ``start`` is in end (a screen
        shown inside a block, _Site); ``pending`` a label where the story
        goes on to a reading already made (_skip_ahead)."""
        state = dict(state)
        calls = list(calls or [])
        refs: list[tuple[Any, ...]] = []
        labels: set[str] = set()
        says: list[str] = []
        f, events, i = start
        nest = list(nest or [])

        skipped: list[str] = []
        # A hook engine's world: the parameters a call binds, restored as
        # it returns (_bind), by the depth of `calls` it made.
        bound: list[tuple[int, dict[str, Any]]] = []

        def call(target: str, statement: str | None) -> None:
            if self.hooks:
                saved = self._bind(target, statement, state)
                if saved:
                    bound.append((len(calls), saved))

        def left() -> None:
            if bound and bound[-1][0] > len(calls):
                for name, old in bound.pop()[1].items():
                    if old is _UNBOUND:
                        state.pop(name, None)
                    else:
                        state[name] = old

        def done(kind: str, target: str | None = None) -> Run:
            if pending is not None:
                raise HubFail(f"the menu at {pending.source} goes on "
                              "inside the world two ways: a loop the "
                              "reader drives")
            return Run(refs, Outcome(kind, state, target), labels,
                       says + skipped, skipped)

        while True:
            self._tick()
            if len(refs) > _COPY_MAX:
                raise HubFail("a scene copies too much")
            if i >= len(events):
                if nest:
                    f, events, i = nest.pop()
                    continue
                if calls:
                    f, events, i, saved = calls.pop()
                    left()
                    nest = list(saved)
                    continue
                # A file's end returns.
                refs.append(("return", self.screen_event))
                return done("end")
            event = events[i]
            kind = event.kind
            sid = self.site_of.get(id(event))
            if sid is not None:
                # One of the world's screens (add_sites), the hub's own
                # first: inside the blocks it stands in, never in a call.
                if calls or len(nest) != len(self.sites[sid].nest):
                    raise HubFail("its screen is reached inside a call")
                if self.at_sites():
                    state[SITE] = self.site_key[sid]
                return done("hub")
            if kind == "label" and pending is not None \
                    and event.name == pending.label and not calls \
                    and not nest:
                if pending.merged is None:
                    # Only the way there and what it brings (_skip_ahead).
                    return Run(refs, Outcome("meet", state, None), labels,
                               says, skipped)
                # Where the menu's skipping choices come in: the story
                # goes on with what every way brings.
                refs.append(("anchor", pending.token))
                state.clear()
                state.update(pending.merged)
                says.extend(pending.says)
                pending = None
            if kind == "label":
                name = event.name or ""
                if name not in self.world and not calls and not nest \
                        and name in self.prog.labels:
                    target = self.leave(name, state)
                    refs.append(("jump", target))
                    return done("jump", target)
                labels.add(name)
                self.read_labels.add(name)
                i += 1
                continue
            if kind == "assign" and i + 1 < len(events) \
                    and _code_chain(events[i + 1], event):
                # An `if` chain's code: the fork after it reads it.
                i += 1
                continue
            if kind in ("set", "assign"):
                self._assign(event, state)
                refs.append(("event", event))
                i += 1
                continue
            if kind in ("wait", "interact", "pause") \
                    and self._at_hub(events, i):
                i += 1
                continue
            if kind == "screen":
                if not self._passes(event, state):
                    raise HubFail(f"a scene shows screen "
                                  f"{event.flow.target} at {event.source}")
                # A screen that only shows something, or waits for a
                # click to go on (docs/plan.md Phase 68 item 14): read as
                # the walk reads it.
                refs.append(("event", event))
                i += 1
                continue
            if kind == "jump":
                target = event.flow.target or self.computed(event.flow,
                                                            state)
                f, events, i, nest = self.goto(target)
                continue
            if kind == "call":
                target = event.flow.target or self.computed(event.flow,
                                                            state)
                calls.append((f, events, i + 1, list(nest)))
                call(target, event.flow.statement)
                f, events, i, nest = self.goto(target)
                self.read_labels.add(target)
                i += 1
                continue
            if kind == "return":
                if calls:
                    f, events, i, saved = calls.pop()
                    left()
                    nest = list(saved)
                    continue
                refs.append(("event", event))
                return done("end")
            if kind == "fork" and i > 0 and _code_chain(event,
                                                         events[i - 1]):
                # An `if` chain the walk does not convert, run as the
                # Python it is (docs/plan.md Phase 68 item 9).
                step = self._code_chain(events[i - 1], event, f, state,
                                        skipped)
                if step is None:
                    i += 1
                    continue
                if step.kind == "return":
                    if calls:
                        f, events, i, saved = calls.pop()
                        left()
                        nest = list(saved)
                        continue
                    refs.append(("return", event))
                    return done("end")
                target = step.target or self.computed(step, state)
                if step.kind == "call":
                    calls.append((f, events, i + 1, list(nest)))
                    call(target, step.statement)
                    f, events, i, nest = self.goto(target)
                    self.read_labels.add(target)
                    i += 1
                    continue
                f, events, i, nest = self.goto(target)
                continue
            if kind == "fork":
                parsed = self.prog.parses[f][1]
                arm = self._arm(event, parsed, state)
                if arm is None and self.hooks:
                    arm = self._picked(event, parsed, state, bool(calls))
                if arm is None:
                    ahead = None if calls or nest else (f, events, i)
                    got = self._reader_fork(event, state, bool(calls),
                                            ahead)
                    after = None
                    if got is not None:
                        # A menu whose choices leave the world (docs/plan.md
                        # Phase 68 item 10b): its copy's ways out.
                        event, after = got
                    refs.append(("fork", event, parsed))
                    says.extend(_dialogue_keys([event]))
                    if after is _LEAVES:
                        return done("jump")
                    if isinstance(after, _Ahead):
                        # A choice that skips ahead to a label the others
                        # come to (item 14d): the story goes on there
                        # once, where the run comes to it.
                        pending = after
                        i += 1
                        continue
                    if after is not None:
                        f, events, i, nest = self.goto(after)
                        continue
                    i += 1
                    continue
                flow = event.flow
                if arm < 0:
                    i += 1
                    continue
                if flow.menu is not None:
                    nest.append((f, events, i + 1))
                    events, i = flow.bodies[arm], 0
                    continue
                steps = flow.alternatives[arm] \
                    if arm < len(flow.alternatives) else []
                moved = [s for s in steps
                         if s.kind in ("jump", "call", "return")]
                if not moved:
                    i += 1
                    continue
                step = moved[0]
                if step.kind != "jump":
                    raise HubFail(f"an if arm at {event.source} that calls "
                                  "or returns")
                f, events, i, nest = self.goto(
                    step.target or self.computed(step, state))
                continue
            if kind == "dialogue" and event.phrase is None:
                says.append(say_key(event.source, event.paragraph))
            refs.append(("event", event))
            i += 1

    def _passes(self, event: Event, state: dict[str, Any]) -> bool:
        """Whether a scene goes on past the screen it shows: no button of
        it jumps, calls or sets a value, and a `call screen` of it returns
        one value at most (a click to go on, its `_return` set in
        ``state``); a screen that leads anywhere else is a choice or a
        world of its own."""
        flow = event.flow
        if event.source in self.prog.chance_screens:
            # A minigame whose result kinetic_extract.chance settled: the
            # scene goes on with the outcome that moves the story on
            # (docs/plan.md Phase 68 item 11).
            return True
        try:
            buttons = read_screen(flow.target or "", self.prog.blocks,
                                  args=screen_args(flow.statement))
        except HubFail:
            return False
        acts = [a for b in buttons for a in b.actions]
        if any(a.kind != "return" for a in acts):
            return False
        values = {repr(a.value) for a in acts}
        if len(values) > 1:
            return False
        if flow.statement.startswith("call screen"):
            state["_return"] = acts[0].value if acts else None
        return True

    def _at_hub(self, events: list[Event], i: int) -> bool:
        """Whether a `wait` or pause belongs to the hub's own screen."""
        for j in (i - 1, i + 1):
            if 0 <= j < len(events) and id(events[j]) in self.site_of:
                return True
        return False

    def _code_chain(self, code: Event, fork: Event, f: int,
                    state: dict[str, Any], skipped: list[str]
                    ) -> FlowStep | None:
        """Run the `if` chain whose code (parser._chain_code) ``code``
        holds with ``state``: what its arms set, then the jump, call or
        return the arm taken reaches (its flow step), None when it falls
        through. The lines of the arm taken, which no event holds, go to
        ``skipped`` (Run.skipped). A menu, a loop or a statement it
        cannot stand for in the arm taken leaves the hub as before."""
        tree = _code_tree(code.text or "")
        if tree is None:
            raise HubFail(f"the if chain at {code.source} is not read")
        first = code.code_line or int(code.source.rsplit(":", 1)[1])
        rel = code.source.rsplit(":", 1)[0]
        steps: dict[int, FlowStep] = {}
        todo = list(fork.flow.alternatives)
        while todo:
            for step in todo.pop():
                steps.setdefault(int(step.source.rsplit(":", 1)[1]), step)
                todo += step.alternatives
        says = self._say_lines(f)
        lines = (code.text or "").split("\n")

        def block(body: list[ast.stmt]) -> FlowStep | None | bool:
            for st in body:
                line = first + st.lineno - 1
                if isinstance(st, ast.If):
                    head = lines[st.lineno - 1].strip() \
                        if st.lineno - 1 < len(lines) else ""
                    test = head_test(head) if head.startswith(
                        ("if ", "elif ", "if(", "elif(")) else None
                    if test is None or _parse(test) is None:
                        test = ast.unparse(st.test)
                    held = evaluate(test, state)
                    if held is UNKNOWN and self.hooks:
                        held = self._untold(f"{rel}:{line}")
                    if held is UNKNOWN:
                        raise Unknown(f"the if chain at {rel}:{line} reads "
                                      "a value the converter cannot tell "
                                      "there", _unknown_names(test, state))
                    got = block(st.body if held else st.orelse)
                    if got is not False:
                        return got
                    continue
                if isinstance(st, ast.Expr) and isinstance(st.value,
                                                           ast.Call) \
                        and isinstance(st.value.func, ast.Name) \
                        and st.value.func.id == CHAIN_SKIP:
                    step = steps.get(line)
                    if step is None or step.kind not in ("jump", "call",
                                                         "return"):
                        raise HubFail(f"the if chain at {code.source} holds "
                                      f"a statement at {rel}:{line} the "
                                      "converter does not read")
                    return step
                if isinstance(st, ast.Pass):
                    if line in says:
                        skipped.append(say_key(f"{rel}:{line}"))
                    continue
                if isinstance(st, (ast.While, ast.For, ast.With, ast.Try,
                                   ast.FunctionDef, ast.ClassDef)):
                    raise HubFail(f"the if chain at {code.source} holds a "
                                  f"block at {rel}:{line} the converter "
                                  "does not read")
                self._assign_text(ast.unparse(st), state)
            return False

        self.resolved.add(fork.source)
        got = block(tree.body)
        return None if got is False else got

    @staticmethod
    def unshown(run: Run) -> None:
        """Refuse to lay out a run whose lines sit in an `if` chain the
        walk does not convert (Run.skipped)."""
        if run.skipped:
            raise HubFail(f"a scene's line at {run.skipped[0]} sits in an if "
                          "chain the walk does not convert")

    def _say_lines(self, f: int) -> set[int]:
        if not hasattr(self, "_says"):
            self._says: dict[int, set[int]] = {}
        if f not in self._says:
            self._says[f] = {say.line for say in
                             self.prog.parses[f][1].say_lines}
        return self._says[f]

    def _assign(self, event: Event, state: dict[str, Any]) -> None:
        self._assign_text(event.text or "", state)

    def _assign_text(self, text: str, state: dict[str, Any]) -> None:
        change = list_change(text)
        if change is not None and change[0] in self.tracked:
            name, method, arg = change
            pool = state.get(name, UNKNOWN)
            if method == "shuffle" or pool is UNKNOWN:
                # A shuffle leaves the pool in its written order: its
                # members are drawn first to last.
                if method != "shuffle":
                    state[name] = UNKNOWN
            elif method == "pop":
                popped = assignment(text)
                if isinstance(popped, tuple) and popped[0] in self.tracked:
                    state[popped[0]] = pool[-1] if pool else UNKNOWN
                state[name] = pool[:-1] if pool else UNKNOWN
            else:
                value = _value(arg, state)
                if value is UNKNOWN or not _plain(value) \
                        or method == "remove" and value not in pool:
                    state[name] = UNKNOWN
                elif method == "remove":
                    at = pool.index(value)
                    state[name] = pool[:at] + pool[at + 1:]
                else:
                    state[name] = pool + (value,)
            return
        got = assignment(text)
        if got is None and self.prog.helpers:
            helper = _helper_called(text, self.prog.helpers)
            if helper is not None:
                # A helper setting values by its tests (_helpers): its
                # statements run here.
                self._run_code(self.prog.helpers[helper], state)
                return
        if got is None:
            tree = _code_tree(text.strip().lstrip("$"))
            if tree is not None and len(tree.body) == 1 \
                    and isinstance(tree.body[0], ast.If):
                self._run_code(tree.body, state)
            return
        if got == "other":
            for name in stored_names(text):
                if name in self.tracked:
                    state[name] = UNKNOWN
            return
        var, op, expr = got
        if var not in self.tracked:
            return
        value = evaluate(expr, state)
        if op != "=":
            old = state.get(var, UNKNOWN)
            if value is UNKNOWN or old is UNKNOWN:
                value = UNKNOWN
            else:
                try:
                    value = old + value if op == "+=" else old - value
                except TypeError:
                    value = UNKNOWN
        if value is not UNKNOWN and not _plain(value) \
                and not _plain_list(value):
            value = UNKNOWN
        state[var] = value

    def _run_code(self, body: list[ast.stmt], state: dict[str, Any]
                  ) -> None:
        """Python statements run on ``state``: an `if` chain whose arms
        only set values, which the parser keeps as code with no fork (a
        flag set once every place is done, tested as the map is shown
        again; docs/plan.md Phase 68 item 14d), each arm by its test, a
        test the state cannot tell making what any arm sets unknown."""
        for node in body:
            if isinstance(node, ast.If):
                got = _value(node.test, state)
                if got is UNKNOWN:
                    for name in {n.id for n in ast.walk(node)
                                 if isinstance(n, ast.Name)
                                 and isinstance(n.ctx, ast.Store)}:
                        if name in self.tracked:
                            state[name] = UNKNOWN
                    continue
                self._run_code(node.body if got else node.orelse, state)
            elif not isinstance(node, ast.Pass):
                self._assign_text(ast.unparse(node), state)

    def _arm(self, event: Event, parsed: FileParse,
             state: dict[str, Any]) -> int | None:
        """The arm of an `if` chain the state takes; None for a menu, or
        a chain on the reader's values or on values the hub does not set
        (copied as written)."""
        heads = _chain_heads(event, parsed)
        if heads is None:
            if event.flow.pick is not None:
                raise HubFail(f"a chain on a label's parameter at "
                              f"{event.source}")
            return None
        tests = [head_test(h) for h in heads]
        reads = set().union(*(names_in(t) for t in tests if t))
        mine = (reads & self.tracked) | (reads & {"_return"})
        if not mine:
            return None
        for k, test in enumerate(tests):
            if test is None:
                self.resolved.add(event.source)
                return k
            got = evaluate(test, state)
            if got is UNKNOWN:
                if "_return" not in reads and all(
                        state.get(v, UNKNOWN) is UNKNOWN
                        for v in reads & self.tracked):
                    # Only the reader's values (a menu set them): the
                    # chain follows that menu, copied as written.
                    return None
                if self.hooks:
                    if self._untold(event.source):
                        self.resolved.add(event.source)
                        return k
                    continue
                raise Unknown(f"the chain at {event.source} reads a value "
                              "the converter cannot tell there",
                              _unknown_names(test, state))
            if got is CHANCE and _hides_lines(event.flow.bodies, k):
                # A draw never keeps the story's lines from the reader
                # (docs/plan.md Phase 68 item 11): taken as failing.
                continue
            if got:
                self.resolved.add(event.source)
                return k
        # No arm taken: the chain is passed over.
        self.resolved.add(event.source)
        return -1

    def _reader_fork(self, event: Event, state: dict[str, Any],
                     called: bool = False,
                     at: tuple[int, list[Event], int] | None = None
                     ) -> tuple[Event, Any] | None:
        """A menu (or a chain on the reader's values) read as written:
        what its blocks set is the reader's from here on. Its blocks may
        not leave it, but in a world played by story day (_leaving_fork),
        or to skip ahead to a label the menu's other choices come to
        (_skip_ahead; ``at`` where the menu stands at a label's top
        level, outside any call): the copy of such a menu and where the
        run goes on after it, else None (go on after the menu)."""
        flow = event.flow
        if flow.menu is None:
            raise HubFail(f"a block the walk does not read at "
                          f"{event.source}")
        if self._holds_site(flow.bodies):
            raise HubFail(READER_BLOCK)
        if self._moving(flow.bodies):
            got = self._skip_ahead(event, state, at)
            if got is not None:
                return got
            return self._leaving_fork(event, state, called)
        self._reader_sets(flow.bodies, state, False)
        return None

    def _bind(self, target: str, statement: str | None,
              state: dict[str, Any]) -> dict[str, Any]:
        """In a hook engine's world (docs/plan.md Phase 68 item 15c), the
        parameters of label ``target`` that its own tests read, as a
        `call` statement binds them, set in ``state`` (a clock kept as a
        label, `call change_part("evening")`, testing the part it was
        asked for); what they held before, for the return (_UNBOUND for
        nothing)."""
        from . import conditions
        from .parser import call_arguments
        if self._params is None:
            self._params = {}
            for _rel, parsed in self.prog.parses:
                for name, params in parsed.label_params.items():
                    self._params.setdefault(name, params)
        params = self._params.get(target)
        if not params:
            return {}
        # Only those the label's own tests read.
        tested = self.prog.reads.get(target, set())
        args = call_arguments(statement or "")
        values = conditions.call_values(args, params)
        saved: dict[str, Any] = {}
        for name, value in values.items():
            if name in self.tracked or name not in tested:
                continue
            saved[name] = state.get(name, _UNBOUND)
            state[name] = UNKNOWN if value is coverage_unknown() \
                or value is UNKNOWN else value
        return saved

    def _untold(self, source: str) -> bool:
        """In a hook engine's world (docs/plan.md Phase 68 item 15c), a
        test that reads a value the converter cannot tell there (the
        engine's own bookkeeping: who is in the bar tonight, whether a
        dialogue is open) is taken as failing, as a draw is (CHANCE), so
        the scene plays on; the world's record counts the tests so taken
        (``testsTakenAsFailing``)."""
        self.untold.add(source)
        return False

    def _picked(self, event: Event, parsed: FileParse,
                state: dict[str, Any], called: bool) -> int | None:
        """In a hook engine's world (docs/plan.md Phase 68 item 15c), a
        menu whose choices move the run on (a call of the world's labels,
        a return, a jump) that no other reading takes (_reader_fork): the
        choice this visit picks (``pick_now``), read as the run goes on,
        its lines in a row; a visit not yet picking it raises _Pick with
        the choices its tests allow. None for any other fork."""
        flow = event.flow
        if flow.menu is None or not self._moving(flow.bodies) \
                or self._holds_site(flow.bodies):
            return None
        if event.source in self.pick_now:
            if event.source in self.pick_met:
                raise HubFail(f"the menu at {event.source} goes on inside "
                              "the world two ways: a loop the reader "
                              "drives")
            self.pick_met.add(event.source)
            return self.pick_now[event.source]
        if not called and all(_choice_jump(b) is not False
                              for b in flow.bodies):
            # Choices that jump or fall out of the menu read as a scene
            # cut short or a way out (_skip_ahead, _leaving_fork).
            return None
        record = parsed.menus[flow.menu]
        tests = record.choice_tests or [None] * len(flow.bodies)
        allowed = []
        for k, _body in enumerate(flow.bodies):
            test = tests[k] if k < len(tests) else None
            if test and evaluate(test, state) is False:
                continue
            allowed.append(k)
        if not allowed:
            return -1
        raise _Pick(event.source, allowed)

    def _hook_visits(self, button: Button, state: dict[str, Any]
                     ) -> list[Visit]:
        """A hook engine's scene's visits: one per run of picks through
        the menus whose choices move it on (_picked)."""
        out: list[Visit] = []
        todo: list[dict[str, int]] = [{}]
        tried = 0
        while todo:
            picks = todo.pop(0)
            tried += 1
            self.pick_now = picks
            self.pick_met = set()
            try:
                v = self.visit(button, state)
                v.picks = picks
                out.append(v)
            except _Pick as pick:
                if len(picks) >= _PICKS_DEEP \
                        or tried + len(todo) + len(pick.choices) \
                        > _PICKS_MAX:
                    raise HubFail(f"the menu at {pick.source} has too "
                                  "many ways through it") from None
                todo += [{**picks, pick.source: k} for k in pick.choices]
            finally:
                self.pick_now = {}
        return out

    def _again(self, v: Visit) -> Visit | None:
        """``v``'s button visited again from where it left the story, its
        menus picked as ``v`` picked them (_hook_visits); None when that
        visit meets a menu ``v`` did not pick through."""
        self.pick_now = getattr(v, "picks", {})
        self.pick_met = set()
        try:
            got = self.visit(v.button, v.after)
        except _Pick:
            return None
        except HubFail:
            if not self.hooks:
                raise
            # Its reading failing now (the world's reading run long): its
            # repeats go uncounted.
            return None
        finally:
            self.pick_now = {}
        got.picks = getattr(v, "picks", {})
        return got

    def _moving(self, bodies: list[list[Event]]) -> bool:
        """_moves, but in a hook engine's world (docs/plan.md Phase 68
        item 15c) a choice's call of a label that comes back having
        changed nothing the world follows (_quiet_call) is no move: the
        walk reads it in the menu's copy, as written."""
        from . import hook_engine
        if self.label != hook_engine.WORLD:
            return _moves(bodies)
        for body in bodies:
            for event in body:
                if event.kind == "call" and event.flow is not None \
                        and self._quiet_call(event.flow.target):
                    continue
                if event.kind in ("jump", "call", "return", "screen"):
                    return True
                if event.kind == "fork" and event.flow is not None and (
                        any(s.kind in ("jump", "return")
                            or s.kind == "call"
                            and not self._quiet_call(s.target)
                            for steps in event.flow.alternatives
                            for s in steps)
                        or self._moving(event.flow.bodies)):
                    return True
        return False

    def _quiet_call(self, target: str | None) -> bool:
        """Whether a call of ``target`` comes back to its caller having
        changed nothing the world follows: it does not leave by a jump,
        and neither it nor a label it leads to is one of the world's or
        sets a value the hub tracks."""
        if not target or target not in self.prog.labels:
            return False
        if not hasattr(self, "quiet_calls"):
            self.quiet_calls: dict[str, bool] = {}
        got = self.quiet_calls.get(target)
        if got is not None:
            return got
        got = not _never_returns(self.prog, target)
        set_in = self.prog.set_in()
        seen: set[str] = set()
        todo = [target]
        while got and todo:
            name = todo.pop()
            if name in seen:
                continue
            seen.add(name)
            if len(seen) > _QUIET_CALL_MAX or name == self.label \
                    or name in self.world \
                    or set_in.get(name, set()) & self.tracked:
                got = False
                break
            todo += self.prog.succ.get(name, ())
        self.quiet_calls[target] = got
        return got

    def _skip_ahead(self, event: Event, state: dict[str, Any],
                    at: tuple[int, list[Event], int] | None
                    ) -> tuple[Event, "_Ahead"] | None:
        """A menu (or a chain on the reader's pick) of a scene whose
        choices either fall out of it or jump to labels of the world, all
        of whose ways then come to one label before they move anywhere
        else (a choice cutting the scene short, `jump bar_end`, the
        scene's last part, where the other choice's way falls too; or
        skipping a part both ways then pass; docs/plan.md Phase 68 item
        14d). The menu is a decision whose routes meet at that label: the
        story from there is read once, with what the choices and the
        lines on the way set as the reader's, and each way goes on to it.
        The copy of the menu and the _Ahead; None for any other menu."""
        if at is None:
            return None
        flow = event.flow
        moves = [_choice_jump(body) for body in flow.bodies]
        if any(m is False for m in moves) or None not in moves:
            return None
        targets = list(dict.fromkeys(m[1] for m in moves if m is not None))
        if any(t not in self.world or t not in self.prog.labels
               for t in targets):
            return None
        f, events, i = at
        fall = self._straight(f, events, i + 1)
        paths: list[list[str]] = []
        for target in targets:
            tf, tevents, ti = self.label_pos(target)
            paths.append([target] + self._straight(tf, tevents, ti + 1))
        meet = next((name for name in fall
                     if all(name in path for path in paths)), None)
        if meet is None:
            return None
        key = (id(event), _frozen(state))
        if key not in self.skips:
            if id(event) in self.skipping:
                # A way of the menu that comes to the menu again before
                # the label: a loop the reader drives.
                return None
            # The values each choice's way brings to the label: those the
            # ways bring alike stay, the others are the reader's.
            capture = _Ahead(meet, "", None, event.source)
            brought: list[dict[str, Any]] = []
            ways: dict[int, Run] = {}
            self.skipping.add(id(event))
            try:
                for k, (body, move) in enumerate(zip(flow.bodies, moves)):
                    mine = dict(state)
                    for one in body[:move[0]] if move else body:
                        if one.kind in ("set", "assign"):
                            self._assign(one, mine)
                    if move is not None and move[1] == meet:
                        brought.append(mine)
                        continue
                    if move is None:
                        start = (f, events, i + 1)
                    else:
                        tf, tevents, ti = self.label_pos(move[1])
                        start = (tf, tevents, ti + 1)
                    way = self.run(start, mine, pending=capture)
                    if move is not None:
                        ways[k] = way
                    brought.append(way.outcome.state)
            except HubFail:
                return None
            finally:
                self.skipping.discard(id(event))
            merged = dict(brought[0])
            for one in brought[1:]:
                for name in set(merged) | set(one):
                    if merged.get(name, UNKNOWN) is UNKNOWN \
                            or one.get(name, UNKNOWN) is UNKNOWN \
                            or merged.get(name) != one.get(name):
                        merged[name] = UNKNOWN
                        if name in self.tracked:
                            self.reader_vars.add(name)
            self.skip_count += 1
            token = f"{self.label}~skip{self.skip_count}"
            bodies = [body if move is None
                      else body[:move[0]]
                      + ([] if k in ways
                         else [_jump_event(token, body[move[0]])])
                      for k, (body, move) in enumerate(zip(flow.bodies,
                                                           moves))]
            step = copy.copy(flow)
            step.bodies = bodies
            new = copy.copy(event)
            new.flow = step
            says = [k for way in ways.values() for k in way.says]
            # A choice jumping to another label on the way: that way's
            # reading in its block, then on to the anchor (_materialize).
            self.skip_ways[id(new)] = ({k: way.refs for k, way
                                        in ways.items()}, token)
            self.skips[key] = (new, _Ahead(meet, token, merged,
                                           event.source, says))
        self._reader_sets(flow.bodies, state, False)
        self.resolved.add(event.source)
        return self.skips[key]

    def _straight(self, f: int, events: list[Event], i: int
                  ) -> list[str]:
        """The labels the story from ``events[i]`` comes to, in order,
        falling into labels and taking literal jumps, until it could move
        some other way (a call, a return, a screen, a computed jump, a
        block that moves otherwise than by literal jumps out of a menu's
        choices)."""
        labels: list[str] = []
        seen: set[str] = set()
        while len(labels) < _STRAIGHT_MAX and i < len(events):
            one = events[i]
            if one.kind == "label":
                if one.name in seen:
                    break
                seen.add(one.name or "")
                labels.append(one.name or "")
            elif one.kind == "jump":
                target = one.flow.target if one.flow else None
                if not target or target not in self.prog.labels \
                        or target in seen:
                    break
                f, events, i = self.label_pos(target)
                continue
            elif one.kind in ("call", "return", "screen") \
                    or id(one) in self.site_of:
                break
            elif one.kind == "fork" and (one.flow is None
                                         or _moves([[one]])):
                if one.flow is None or one.flow.menu is None \
                        or any(_choice_jump(b) is False
                               for b in one.flow.bodies):
                    break
            i += 1
        return labels

    def _reader_sets(self, bodies: list[list[Event]],
                     state: dict[str, Any], one: bool = True) -> None:
        """What the blocks of a menu the reader picks from set: the
        reader's from here on; with ``one``, a block's own values when it
        is the only one the run goes on through (the others leave)."""
        if one and len(bodies) == 1:
            for event in bodies[0]:
                if event.kind in ("set", "assign"):
                    self._assign(event, state)
            return
        for name in _stored_in(bodies):
            if name in self.tracked:
                offered = self._offered(name, bodies, state)
                if offered is not None:
                    state[name] = offered
                    continue
                state[name] = UNKNOWN
                self.reader_vars.add(name)

    def _offered(self, name: str, bodies: list[list[Event]],
                 state: dict[str, Any]) -> Any:
        """A hook engine's scene flag (docs/plan.md Phase 68 item 15c)
        that some of a menu's choices set: registered whichever the
        reader picks, so no scene is kept from the reader, as a scene
        the story before the world may register is offered; None for
        any other value, or one set to a value not written out."""
        from . import hook_engine
        if self.label != hook_engine.WORLD \
                or not name.startswith((hook_engine.HOOK, hook_engine.AUTO)):
            return None
        values = [state.get(name, UNKNOWN)]

        def scan(events: list[Event]) -> bool:
            for event in events:
                if event.kind in ("set", "assign") \
                        and name in stored_names(event.text or ""):
                    got = assignment(event.text or "")
                    if not isinstance(got, tuple) or got[0] != name \
                            or got[1] != "=":
                        return False
                    values.append(evaluate(got[2], state))
                if event.kind == "fork" and event.flow is not None \
                        and not all(scan(b) for b in event.flow.bodies):
                    return False
            return True

        if not all(scan(body) for body in bodies) \
                or any(not isinstance(v, int) for v in values):
            return None
        return max(values)

    def _leaving_fork(self, event: Event, state: dict[str, Any],
                      called: bool) -> tuple[Event, Any]:
        """A menu inside a world played by story day whose choices jump
        away (docs/plan.md Phase 68 item 10b): the run forks on the
        reader's pick. A choice jumping out of the world is a way out, its
        route the choice's own lines and then where the story goes on from
        there, as a way out's is (leave); the other choices go on in the
        run, falling out of the menu, or all jumping to one label of the
        world, where the run goes on (their jumps left out of the copy).
        The copy of the menu with its choices so, and where the run goes
        on: None after the menu, a label of the world, or _LEAVES when
        every choice leaves. Choices that go on inside the world two ways
        (a menu the reader loops through: questions asked in turn, a fight
        punched again), or move otherwise (a call, a return, a jump inside
        a block), leave the world as before."""
        flow = event.flow
        old = HubFail(f"the menu at {event.source} jumps, calls or "
                      "returns from a choice")
        if called:
            raise old
        if self.mode != "days":
            # The reading by story day forks on it: unfold tries that
            # reading, even when this one fails on the way to the screen.
            old.by_day = True
            raise old
        moves: list[tuple[int, str] | None] = []
        for body in flow.bodies:
            move = _choice_jump(body)
            if move is False:
                raise old
            moves.append(move)
        inside = {m[1] for m in moves if m is not None
                  and m[1] in self.world}
        stays = [k for k, m in enumerate(moves)
                 if m is None or m[1] in self.world]
        if len(inside) > 1 or inside and None in moves:
            raise HubFail(f"the menu at {event.source} goes on inside the "
                          "world two ways: a loop the reader drives")
        bodies: list[list[Event]] = []
        for body, move in zip(flow.bodies, moves):
            if move is None:
                bodies.append(body)
                continue
            at, target = move
            if target in self.world:
                bodies.append(body[:at])
                continue
            mine = dict(state)
            for one in body[:at]:
                if one.kind in ("set", "assign"):
                    self._assign(one, mine)
            bodies.append(body[:at] + [_jump_event(self.leave(target, mine),
                                                   body[at])])
        self._reader_sets([bodies[k] for k in stays], state)
        key = (id(event), tuple(b[-1].flow.target if b and b[-1].kind
                                == "jump" else None for b in bodies))
        if key not in self.left_forks:
            step = copy.copy(flow)
            step.bodies = bodies
            new = copy.copy(event)
            new.flow = step
            self.left_forks[key] = new
        self.resolved.add(event.source)
        after = _LEAVES if not stays else next(iter(inside), None)
        return self.left_forks[key], after

    def _holds_site(self, bodies: list[list[Event]]) -> bool:
        """Whether one of the world's screens stands in these blocks."""
        for body in bodies:
            for event in body:
                if id(event) in self.site_of:
                    return True
                if event.kind == "fork" and event.flow is not None \
                        and self._holds_site(event.flow.bodies):
                    return True
        return False

    # -- visits -------------------------------------------------------

    def arrive_or_fail(self, state: dict[str, Any]) -> Run:
        """arrive(), the hub kept as before (_Before) when the way in does
        not come to its screen."""
        try:
            arrival = self.arrive(state)
        except HubFail as why:
            raise _before(why) from None
        if arrival.outcome.kind != "hub":
            raise _Before("its entry does not come to its screen")
        return arrival

    def arrive(self, state: dict[str, Any]) -> Run:
        """The hub label, or the label a way into its world goes to
        (``entry``), read from its start with ``state``."""
        if isinstance(self.entry, _Site):
            # The world's screen shown outside it: the story is there.
            at = dict(state)
            if self.at_sites():
                at[SITE] = f"screen {self.entry.event.flow.target}"
            return Run([], Outcome("hub", at))
        f, events, i = self.label_pos(self.entry or self.label)
        return self.run((f, events, i), state)

    def visit(self, button: Button, state: dict[str, Any]) -> Visit:
        st = dict(state)
        st["_return"] = None
        flow = None
        for act in button.actions:
            if act.kind == "set":
                if act.target in self.tracked:
                    st[act.target] = evaluate(act.value, st)
            else:
                flow = act
        site = self.sites[button.site]
        hub_f, hub_events, hub_at = site.f, site.holder, site.at
        if flow.kind == "jump" or flow.kind == "call" \
                and _never_returns(self.prog, flow.target):
            # A `Call` of a label that jumps away before any `return`
            # never comes back to the screen: a way out as a `Jump` is
            # (docs/plan.md Phase 68 item 7b).
            got = self.run(self.label_pos(flow.target), st)
        elif flow.kind == "call":
            f, events, i = self.label_pos(flow.target)
            self.read_labels.add(flow.target)
            got = self.run((f, events, i + 1), st,
                           [(hub_f, hub_events, hub_at + 1,
                             list(site.nest))])
        else:
            if site.event.flow.statement.startswith("show screen"):
                raise HubFail(f"button at {button.source} returns from a "
                              "shown screen")
            st["_return"] = flow.value
            got = self.run((hub_f, hub_events, hub_at + 1), st,
                           nest=site.nest)
        after = dict(got.outcome.state)
        after.pop("_return", None)
        if self.hooks:
            # A scene a test the converter cannot tell may register is
            # offered (as _with_brought offers one the story before the
            # world may register).
            from . import hook_engine
            for k, v in after.items():
                if v is UNKNOWN and k.startswith((hook_engine.HOOK,
                                                  hook_engine.AUTO)):
                    after[k] = 1
            # Kept against the world's base (_Delta), the run's own copy
            # let go.
            after = _Delta.of(after)
            got.outcome.state = after
        if got.outcome.kind != "hub":
            kind = "out"
        else:
            own = got.labels - self.site_labels
            changed = [v for v in set(after) | set(state)
                       if v != SITE
                       and after.get(v, UNKNOWN) is not state.get(v, UNKNOWN)
                       and after.get(v) != state.get(v)]
            kind = "productive" if any(
                self._read_elsewhere(v, own) for v in changed) else \
                "move" if after.get(SITE) != state.get(SITE) else "idle"
        return Visit(button, got, after, kind)

    def _hook_options(self, state: dict[str, Any]) -> list[Visit]:
        """options() in a hook engine's world (docs/plan.md Phase 68 item
        15c): a scene whose reading fails (a menu the reader loops
        through) is left out of the world, its reason in the hub's record
        (``left_out``), and the world plays its other scenes; the world
        itself is kept only for what fails it as a whole (its reading or
        its simulation running too long)."""
        out: list[Visit] = []
        for b in self.buttons_at(state):
            # A test the converter cannot tell there offers the scene, as
            # a flag it cannot tell does (visit).
            if b.index in self.left_out or not b.gate(state)[0]:
                continue
            try:
                out += self._hook_visits(b, state)
            except HubFail as why:
                if str(why) in _WHOLE_WORLD:
                    raise
                self.left_out[b.index] = (b, str(why))
        return out

    def _read_elsewhere(self, var: str, own: set[str]) -> bool:
        if var in self.hub_reads:
            return True
        return any(var in reads and label not in own
                   for label, reads in self.prog.reads.items())

    def options(self, state: dict[str, Any]) -> list[Visit]:
        if not self.choice and self.hooks:
            return self._hook_options(state)
        if not self.choice:
            return [self.visit(b, state) for b in self.buttons_at(state)
                    if b.offered(state)]
        out: list[Visit] = []
        for b in self.buttons_at(state):
            ok, unknown = b.gate(state)
            if not ok:
                continue
            if unknown:
                # A gate on the reader's pick (a value the reader's own
                # choices set, READER_FED): a conditional choice, worded by
                # its condition (docs/plan.md Phase 68 item 10). One on a
                # value the story sets (a progress flag, a counter), which
                # may hold at no point the story reaches here, or on a
                # random draw stays as before: offered at every place the
                # screen stands, its route would bring a later scene's
                # lines forward.
                names = set().union(*(_unknown_names(t, state)
                                      for t in unknown))
                if not names or any(self.classes.get(n) not in READER_FED
                                    for n in names):
                    b.offered(state)
                self.choice_tests[b.index] = " and ".join(
                    f"({t})" if len(unknown) > 1 else t for t in unknown)
            out.append(self.visit(b, state))
        return out

    # -- layout -------------------------------------------------------

    def note(self, state: dict[str, Any], opts: list[Visit]) -> None:
        key = self.key(state)
        if key not in self.noted and not (
                self.hooks and len(self.noted) >= _HOOK_NOTED):
            self.noted[key] = (_Delta.of(state), opts)
        for v in opts:
            if v.kind in ("productive", "move"):
                self.edges.setdefault(key, set()).add(self.key(v.after))

    def lay_out(self, s0: dict[str, Any]) -> str:
        """The hub laid out from ``s0``: the label the entry goes to."""
        if self.mode == "days":
            from . import simulation
            return simulation.lay_out(self, s0)
        picked = sorted(k for k, v in s0.items() if isinstance(v, Choices))
        if picked:
            # Played once per value by story day only (docs/plan.md Phase
            # 68 item 10).
            raise HubFail(f"it reads {picked[0]}, which the story brings "
                          "to it as the reader picked it")
        arrival = self.arrive_or_fail(s0)
        state = arrival.outcome.state
        self.said = _said(arrival.refs) if self.choice else None
        body = None if self.choice else self.closed_set(state)
        if body is None and self.mode == "rounds":
            raise HubFail(NOT_ROUNDS)
        if body is None:
            body = self.node(state, frozenset())
        return self.consed(arrival.refs + [("jump", body)])

    def closed_set(self, s0: dict[str, Any]) -> str | None:
        """A closed visit-all set laid out in rounds (or in one order when
        its scenes depend on the order); None for no such set."""
        opts = self.options(s0)
        self.note(s0, opts)
        firsts = [v for v in opts if v.kind == "productive"]
        if not firsts or any(v.kind == "out" for v in opts):
            return None
        items = [v.button for v in firsts]
        seqs: dict[int, list[Visit]] = {}
        for button in items:
            seq: list[Visit] = []
            s = s0
            while len(seq) < _REPEATS_MAX and button.offered(s):
                v = self.visit(button, s)
                if v.kind != "productive":
                    break
                seq.append(v)
                s = v.after
            seqs[button.index] = seq

        wh = getattr(self.prog, "hints", None)
        keep = wh.keep_keys() if wh is not None else frozenset()
        dropped = wh.drop_keys() if wh is not None else frozenset()
        # The scenes the hints file keeps (a refusal), each played after
        # the round in which its gate first holds (docs/plan.md Phase 68
        # item 13): round -> its visits.
        kept: dict[int, list[Visit]] = {}

        def keep_after(r: int, s: dict[str, Any], shown: set[str]
                       ) -> dict[str, Any]:
            while keep:
                opts = self.options(s)
                self.note(s, opts)
                v = next((o for o in opts if o.kind == "idle"
                          and set(o.run.says) & keep - shown), None)
                if v is None:
                    return s
                kept.setdefault(r, []).append(v)
                shown |= set(v.run.says)
                # The story goes on through it: what follows is later.
                self.edges.setdefault(self.key(s), set()).add(
                    self.key(v.after))
                s = v.after
            return s

        def rounds(order: list[Button]) -> tuple[dict, dict] | None:
            s = s0
            got: dict[tuple[int, int], Visit] = {}
            done = {b.index: 0 for b in items}
            shown: set[str] = set()
            kept.clear()
            for r in range(max(len(q) for q in seqs.values())):
                if r:
                    s = keep_after(r - 1, s, shown)
                for button in order:
                    if r >= len(seqs[button.index]):
                        continue
                    opts = self.options(s)
                    self.note(s, opts)
                    if any(o.kind == "out" for o in opts):
                        return None
                    for o in opts:
                        if o.kind == "productive" and (
                                o.button.index not in done
                                or done[o.button.index]
                                >= len(seqs[o.button.index])):
                            return None
                    v = next((o for o in opts if o.button is button), None)
                    if v is None or v.kind != "productive":
                        return None
                    got[(button.index, r)] = v
                    done[button.index] += 1
                    s = v.after
            s = keep_after(max(len(q) for q in seqs.values()) - 1, s, shown)
            return got, s

        backward = rounds(list(reversed(items)))
        forward = rounds(items)
        if forward is None:
            return None
        got, end = forward
        last = self.options(end)
        self.note(end, last)
        if any(v.kind == "productive" for v in last) \
                or not any(v.kind == "out" for v in last):
            return None
        same = backward is not None \
            and _frozen(backward[1]) == _frozen(end) \
            and all(backward[0][k].key() == v.key() for k, v in got.items()) \
            and all(got[(b.index, r)].key() == seqs[b.index][r].key()
                    for b in items for r in range(len(seqs[b.index])))
        tail = self.node(end, frozenset())
        count = max(len(q) for q in seqs.values())

        def shown(v: Visit) -> bool:
            # A scene the hints file drops: its round passes it.
            return not set(v.run.says) & dropped

        def after_round(r: int, tail: str) -> str:
            for v in reversed(kept.get(r, [])):
                self.unshown(v.run)
                tail = self.consed(v.run.refs + [("jump", tail)])
            return tail

        if same and wh is not None and wh.by == "chain":
            # One chain at a time (the hints file): each item's scenes in
            # turn, in screen order.
            self.layout = "order"
            wh.note("interleave", {"hub": self.label, "by": "chain"})
            for r in reversed(range(count)):
                tail = after_round(r, tail)
            for button in reversed(items):
                for v in reversed(seqs[button.index]):
                    if shown(v):
                        tail = self.consed(v.run.refs + [("jump", tail)])
            return tail
        if not same:
            # The order shows in the lines or what the scenes set: one
            # order, screen order round by round.
            self.layout = "order"
            for r in reversed(range(count)):
                tail = after_round(r, tail)
                for button in reversed(items):
                    if (button.index, r) in got \
                            and shown(got[(button.index, r)]):
                        tail = self.consed(got[(button.index, r)].run.refs
                                           + [("jump", tail)])
            return tail
        self.layout = "rounds"
        for r in reversed(range(count)):
            tail = after_round(r, tail)
            members = [got[(b.index, r)] for b in items
                       if (b.index, r) in got
                       and shown(got[(b.index, r)])]
            if not members:
                continue
            entries = [(v, self.consed(v.run.refs + [("jump", tail)]))
                       for v in members]
            if len(entries) == 1:
                tail = entries[0][1]
                continue
            self.rounds += 1
            tail = self.menu(entries, r + 1, tail)
        return tail

    def node(self, state: dict[str, Any], path: frozenset) -> str:
        """The hub at ``state``: a decision of the visits that move the
        story on or lead away, one read with no choice."""
        key = _frozen(state)
        if key in self.nodes:
            return self.nodes[key]
        if key in path:
            raise HubFail("its states go round in a loop the reader never "
                          "leaves")
        self.entered += 1
        if self.entered > _NODES_MAX or len(path) > _NODES_MAX // 2:
            raise HubFail("it has too many states to lay out")
        opts = self.options(state)
        self.note(state, opts)
        keep = [v for v in opts if v.kind != "idle"]
        if not keep:
            raise HubFail("at a state it reaches, no button moves the "
                          "story on")
        for v in keep:
            self.unshown(v.run)
        entries: list[tuple[Visit, str]] = []
        for v in keep:
            refs = list(v.run.refs)
            if v.kind == "productive":
                refs.append(("jump", self.node(v.after, path | {key})))
            entries.append((v, self.consed(refs)))
        label = entries[0][1] if len(entries) == 1 \
            else self.menu(entries, None, None)
        self.nodes[key] = label
        return label

    def menu(self, entries: list[tuple[Visit, str]], round_no: int | None,
             join: str | None) -> str:
        """A label holding a decision of ``entries`` (each a visit and the
        label its route goes to): a round's pure choice when
        ``round_no``, else an ordinary decision."""
        event = self.screen_event
        line = event.source.rsplit(":", 1)[1]
        n = len(self.menu_events) + 1
        buttons = []
        for v, _label in entries:
            b = v.button
            flow = next(a for a in b.actions if a.kind != "set")
            value = flow.target if flow.kind != "return" else flow.value
            buttons.append(screen_choices.Button(
                value if value is not None else b.text or "", b.kind,
                b.text, b.picture, b.source))
        said = self.said if self.choice else None
        record = MenuRecord(
            source=event.source, statement=event.flow.statement,
            decision_id=(f"hub-{slug(self.label, 'hub')}-{line}-{n}"
                         )[:ID_MAX],
            # A choice's prompt is the say line just before its screen,
            # as a choice made on a screen's (screen_choices); a hub's
            # the converter's words.
            prompt=(text_tags.cut(said.text, PROMPT_MAX) if said is not None
                    else ""),
            prompt_defaulted=said is None,
            choices=[screen_choices.value_key(b.value) for b in buttons],
            whole_choices=[screen_choices.value_key(b.value)
                           for b in buttons],
            choice_sources=[b.source for b in buttons],
            choice_tests=[self.choice_tests.get(v.button.index)
                          for v, _label in entries],
            assignments=[[] for _ in buttons],
            assignment_sources=[[] for _ in buttons],
            caption_strings=said is None,
            caption_source=said.source if said is not None else event.source,
            screen=screen_choices.ScreenRecord(
                screen_choices.Screen(event.flow.target or "", event.source),
                event.source, [[b] for b in buttons],
                ["" for _ in buttons],
                said.text if said is not None else None,
                said.source if said is not None else None),
            hub={"hub": self.label, "layout": self.layout,
                 "round": round_no, "way": self.way})
        if round_no is not None:
            record.follow_first = {"chains": [], "join": join,
                                   "hub": self.label}
        index = len(self.parsed.menus)
        self.parsed.menus.append(record)
        bodies = [[_jump_event(label, event)] for _v, label in entries]
        step = FlowStep("fork", event.source, event.flow.statement,
                        menu=index, bodies=bodies)
        for k, (v, _label) in enumerate(entries):
            if v.button.kind == "timer":
                # The screen's countdown: a time-out route, labelled in
                # the converter's words (flow.add_timeouts).
                from . import conditions
                timer = self.timer
                word = conditions.timeout_label(self.base
                                                or conditions.ENGLISH)
                record.choices[k] = record.whole_choices[k] = word
                record.screen.routes[k] = []
                record.timeout = {
                    "choice": k, "screen": timer.screen,
                    "shown": event.source, "timer": timer.source,
                    "timerStatement": timer.statement,
                    "goesTo": v.button.actions[0].target,
                    "variable": timer.variable,
                    "notConverted": [{"source": src, "statement": text}
                                     for src, text in timer.unconverted]}
                record.timeout_step = step
        fork = Event("fork", event.source, text=event.flow.statement,
                     flow=step)
        self.menu_events.append(fork)
        name = self.new_label()
        self.out[name] = [("menu", fork)]
        return name

    # -- what the layout drops ----------------------------------------

    def drops(self, placed: set[str]) -> dict[str, tuple[str, Visit]]:
        """Each say key a visit the layout leaves out shows, not placed
        elsewhere: (its kind, the visit)."""
        reach: dict[tuple[Any, ...], set[tuple[Any, ...]]] = {}

        def reachable(key: tuple[Any, ...]) -> set[tuple[Any, ...]]:
            if key not in reach:
                seen: set[tuple[Any, ...]] = set()
                todo = [key]
                while todo:
                    at = todo.pop()
                    for nxt in self.edges.get(at, ()):
                        if nxt not in seen:
                            seen.add(nxt)
                            todo.append(nxt)
                reach[key] = seen
            return reach[key]

        waits: dict[tuple[Any, ...], set[int]] = {}

        def by_waits(key: tuple[Any, ...]) -> set[int]:
            """The buttons that move the story on in a state the clock
            alone reaches from ``key`` (the simulation's waits)."""
            if key not in waits:
                seen: set[tuple[Any, ...]] = set()
                todo = [key]
                while todo:
                    at = todo.pop()
                    for nxt in self.wait_edges.get(at, ()):
                        if nxt not in seen:
                            seen.add(nxt)
                            todo.append(nxt)
                waits[key] = set().union(*(moving.get(k, set())
                                           for k in seen))
            return waits[key]

        moving: dict[tuple[Any, ...], set[int]] = {}
        shown: dict[int, set[str]] = {}
        for key, (_state, opts) in self.noted.items():
            moving[key] = {v.button.index for v in opts
                           if v.kind in ("productive", "out")}
            for v in opts:
                if v.kind != "idle":
                    shown.setdefault(v.button.index, set()).update(
                        v.run.says)
        out: dict[str, tuple[str, Visit]] = {}
        for key, (state, opts) in self.noted.items():
            later = set().union(*(moving.get(k, set())
                                  for k in reachable(key)))
            for v in opts:
                if v.kind != "idle":
                    continue
                says: list[str] = []
                seen_runs: set[tuple[Any, ...]] = set()
                w = v
                for _ in range(_REPEATS_MAX):
                    if w.kind != "idle" or w.key() in seen_runs:
                        break
                    seen_runs.add(w.key())
                    says += w.run.says
                    if not (w.button.gate(w.after)[0] if self.hooks
                            else w.button.offered(w.after)):
                        break
                    w = self._again(w)
                    if w is None:
                        break
                if not says:
                    continue
                if self.mode == "days":
                    # The simulation's kinds (simulation.KINDS): a visit
                    # that moves a counter no test tells apart repeats
                    # its step; one waiting alone opens is an empty
                    # visit; one the story must move on for a refusal.
                    if getattr(v, "moved", False):
                        kind = coverage.REPEAT
                    elif v.button.index in later \
                            and v.button.index not in by_waits(key):
                        kind = coverage.REFUSAL
                    elif set(says) <= shown.get(v.button.index, set()):
                        kind = coverage.REPEAT
                    else:
                        kind = coverage.EMPTY_VISIT
                elif v.button.index in later:
                    kind = coverage.REFUSAL
                elif set(says) <= shown.get(v.button.index, set()):
                    kind = coverage.REPEAT
                else:
                    kind = coverage.EMPTY_VISIT
                for said in says:
                    if said in placed:
                        continue
                    if said not in out or self.mode == "days" and \
                            _MILDER.index(kind) < _MILDER.index(
                                out[said][0]):
                        out[said] = (kind, v)
        return out


def summary(parses: list[tuple[str, FileParse]]) -> list[str]:
    """The extract summary's line counting the screen hubs: laid out by
    layout, and kept; none when the scripts have none."""
    every = [r for _rel, parsed in parses for r in parsed.hubs]
    records = [r for r in every if not r.get("dispatcher")]
    lines = []
    if records:
        lines.append(_hub_line(records))
    sims = [r for r in every if "simulation" in r]
    if sims:
        lines.append(_simulation_line(sims))
    return lines


def _simulation_line(records: list[dict[str, Any]]) -> str:
    """The summary line of the simulation by story day (docs/plan.md
    Phase 68 item 9)."""
    hubs = sum(not r.get("dispatcher") for r in records)
    dispatchers = len(records) - hubs
    sims = [r["simulation"] for r in records]
    passed: dict[str, int] = {}
    for sim in sims:
        for kind, buttons in sim.get("passed", {}).items():
            passed[kind] = passed.get(kind, 0) + sum(b["count"]
                                                     for b in buttons)
    met = sum(bool(sim.get("resourcesMet")) for sim in sims)
    text = (f"story days: {hubs} hubs and {dispatchers} dispatchers played; "
            f"scenes {sum(s['played'] for s in sims)}, clock moves "
            f"{sum(s['clockMoves'] for s in sims)}")
    if passed:
        text += "; passed " + ", ".join(f"{kind} {n}" for kind, n
                                        in sorted(passed.items()))
    if met:
        text += f"; resources taken as met in {met}"
    return text


def _hub_line(records: list[dict[str, Any]]) -> str:
    laid = [r for r in records if "layout" in r]
    kinds = {"rounds": "in rounds", "order": "in one order",
             "tree": "by state", "choice": "as choices",
             "days": "by story day"}
    counts = ", ".join(
        f"{sum(r['layout'] == k for r in laid)} {words}"
        for k, words in kinds.items() if any(r["layout"] == k for r in laid))
    return (f"screen hubs: {len(records)}: laid out {len(laid)}"
            + (f" ({counts})" if counts else "")
            + f", kept as before {len(records) - len(laid)}")


def note(record: MenuRecord) -> str:
    """The `branchDetection` note's part for a decision a hub became."""
    hub = record.hub
    if hub.get("layout") == "choice":
        return (f"a choice of the ways out of screen "
                f"{record.screen.screen.name} ({record.source}), which the "
                "story does not come back to: each route a button's way "
                "out (docs/extracting.md, \"Screen hubs\")")
    what = (f"round {hub['round']} of its closed set, a pure choice"
            if hub.get("round") else
            "the ways out, played by story day,"
            if hub.get("layout") == "days" else "one state's decision")
    return (f"{what} of screen hub {hub['hub']} ({record.source}, screen "
            f"{record.screen.screen.name}): each route a button's visit "
            "(docs/extracting.md, \"Screen hubs\")")


def slug(text: str, fallback: str) -> str:
    from .parser import slug as parser_slug
    return parser_slug(text, fallback, lead=True)


ID_MAX = 64


# --------------------------------------------------------------------------
# Finding hubs and writing them out
# --------------------------------------------------------------------------

@dataclass
class _Site:
    """Where a screen statement stands: its file, the list holding it
    (the file's events, or a block's), its index there, its label and
    the event. A screen inside an `if` arm or a menu choice (docs/plan.md
    Phase 68 item 7c) has ``nest``, where the story goes on when each
    block around it ends (innermost last, as _Hub.run keeps it), and
    ``before``, what is read just before it that a prompt may come from:
    its block's statements before it, and the statements before an `if`
    chain around it."""

    f: int
    holder: list[Event]
    at: int
    label: str
    event: Event
    nest: list[tuple[int, list[Event], int]] = field(default_factory=list)
    before: list[Event] = field(default_factory=list)


def _site_key(site: _Site, buttons: list[Button]) -> Any:
    """Where a screen of a hub's world puts the story (_Hub.add_sites):
    its screen, when every button jumps away (the story never goes on
    after the statement, so every place showing it is one), else the
    statement itself."""
    flows = [a for b in buttons for a in b.actions if a.kind != "set"]
    if all(a.kind == "jump" for a in flows):
        return f"screen {site.event.flow.target}"
    return site.event.source


def _waits(events: list[Event], i: int) -> bool:
    """Whether the story waits on the screen statement at ``i``: a `call
    screen`, or a `show screen` that a pause or interaction follows."""
    statement = events[i].flow.statement
    if statement.startswith("show screen"):
        k = i + 1
        while k < len(events) and events[k].kind in ("set", "assign"):
            k += 1
        return k < len(events) and events[k].kind in ("wait", "interact",
                                                       "pause")
    return statement.startswith("call screen")


def _candidates(prog: _Prog) -> list[_Site]:
    """Each screen statement the story waits on (_waits) at a label's top
    level, then each one inside an `if` arm or a menu choice of label
    flow (docs/plan.md Phase 68 item 7c), at any depth."""
    out: list[_Site] = []
    nested: list[_Site] = []

    def fork(f: int, parsed: FileParse, holder: list[Event], i: int,
             label: str, nest: list[tuple[int, list[Event], int]],
             before: list[Event]) -> None:
        """The screens in the blocks of the fork at ``holder[i]``,
        ``before`` what is read before the fork."""
        flow = holder[i].flow
        # A prompt may come from before an `if` chain, not from before a
        # menu, whose own choice was just picked.
        menu = flow.menu is not None \
            and parsed.menus[flow.menu].condition is None
        inner = nest + [(f, holder, i + 1)]
        for body in flow.bodies:
            for k, event in enumerate(body):
                prefix = ([] if menu else before) + body[:k]
                if event.kind == "screen" and event.flow is not None \
                        and _waits(body, k):
                    nested.append(_Site(f, body, k, label, event, inner,
                                        prefix))
                elif event.kind == "fork" and event.flow is not None \
                        and event.flow.bodies:
                    fork(f, parsed, body, k, label, inner, prefix)

    for f, (_rel, parsed) in enumerate(prog.parses):
        label: str | None = None
        top = 0
        events = parsed.events
        for i, event in enumerate(events):
            if event.kind == "label":
                label, top = event.name, i + 1
                continue
            if event.flow is None or label is None or "~" in label \
                    or label.split(".")[0] in prog.blocks.gallery:
                # A gallery's copy of a scene holds no hub of the story
                # (parser.gallery_labels, docs/plan.md Phase 68 item 12).
                continue
            if event.kind == "screen" and _waits(events, i):
                out.append(_Site(f, events, i, label, event))
            elif event.kind == "fork" and event.flow.bodies:
                fork(f, parsed, events, i, label, [], events[top:i])
    # A minigame's screen whose result kinetic_extract.chance settled is
    # read in line, no hub (docs/plan.md Phase 68 item 11).
    settled = prog.chance_screens
    return [site for site in out + nested
            if site.event.source not in settled]


def _entries(prog: _Prog, hub: str, world: set[str],
             ends: frozenset[int] = frozenset()
             ) -> tuple[list[tuple[str, Any]], list[str]]:
    """The ways into the hub's world from outside it, those into the hub's
    label first: ("jump", (file, holder, index)) for a `jump` or `call`
    statement into the hub's label or a `jump` into another label of its
    world (docs/plan.md Phase 68 item 9b: a `call` of one of its scenes
    is that scene's own use), ("fall", (file, index of the label)) for
    falling into one of its labels, ("alt", (file, holder, index, label))
    for an arm of an `if` chain the walk does not convert jumping to one,
    ("comp", (file, holder, index, label)) for a computed jump whose
    name the values the story brings there make one of them (docs/plan.md
    Phase 68 item 9c), ("door", (file, holder, index, label)) for a
    `call screen` whose every button jumps to one of them (_door); and
    where a computed jump or call, or such an
    arm's call, leads into it with no name the converter can tell (no
    statement the hub can send on)."""
    key = (hub, frozenset(world), ends)
    if key not in prog.entries_of:
        prog.entries_of[key] = _entries_read(prog, hub, world, ends)
    found, alts = prog.entries_of[key]
    return list(found), list(alts)


def _entries_read(prog: _Prog, hub: str, world: set[str],
                  ends: frozenset[int]
                  ) -> tuple[list[tuple[str, Any]], list[str]]:
    found: list[tuple[str, Any]] = []
    alts: list[str] = []
    wkey = frozenset(world)
    order = prog.entries_of.get(("order", wkey))
    if order is None:
        order = sorted((l for l in world if l in prog.labels),
                       key=lambda l: prog.labels[l])
        prog.entries_of[("order", wkey)] = order
    for target in [hub] + [l for l in order if l != hub]:
        key = (target, target == hub, wkey, ends)
        got = prog.entries_of.get(key)
        if got is None:
            got = prog.entries_of[key] = _target_entries(
                prog, target, target == hub, world, ends)
        found += got[0]
        alts += got[1]
    return found, alts


def _target_entries(prog: _Prog, target: str, is_hub: bool,
                    world: set[str], ends: frozenset[int]
                    ) -> tuple[list[tuple[str, Any]], list[str]]:
    """_entries' ways into one label of the world."""
    found: list[tuple[str, Any]] = []
    alts: list[str] = []
    for f, holder, i, label, kind in prog.entries.get(target, []):
        if label in world:
            continue
        if kind == "alt" and holder[i].kind == "jump":
            # A computed jump the scene model resolves into the world
            # (docs/plan.md Phase 68 item 9c): a way in where the values
            # the story brings there name this label; none where they
            # name another.
            got = _computed_target(prog, holder[i])
            if got == target:
                found.append(("comp", (f, holder, i, target)))
                continue
            if got is not None:
                continue
        if kind == "alt":
            if _arm_jumps(holder[i], target):
                found.append(("alt", (f, holder, i, target)))
            elif is_hub or not (holder[i].kind == "call"
                                or _arm_calls(holder[i], target)):
                alts.append(holder[i].source)
            continue
        if kind == "door":
            found.append(("door", (f, holder, i, target)))
            continue
        if kind == "call" and not is_hub:
            continue
        found.append(("jump", (f, holder, i)))
    if target not in prog.labels:
        return found, alts
    f, i = prog.labels[target]
    events = prog.parses[f][1].events
    if i > 0 and not _ends(events, i) and not _after_screen(events, i,
                                                             ends):
        k = i - 1
        while k >= 0 and events[k].kind != "label":
            k -= 1
        before = events[k].name if k >= 0 else None
        if before not in world and (is_hub or before is not None):
            found.append(("fall", (f, i)))
    return found, alts


def _computed_target(prog: _Prog, event: Event) -> str | None:
    """The label a computed jump names with the values the story brings
    to it (kinetic_extract.arrivals), None when they do not tell it."""
    from .arrivals import arrivals
    from .computed_names import expression
    expr = expression(event.flow.statement)
    if not expr:
        return None
    names = names_in(expr)
    env = arrivals(prog, names).at_event(event) if names else {}
    if env is None:
        return None
    got = evaluate(expr, env)
    if not isinstance(got, str) or got is UNKNOWN:
        return None
    return got if got in prog.labels or got in prog.inner else None


def _after_screen(events: list[Event], i: int, ends: frozenset[int]
                  ) -> bool:
    """Whether the label at ``i`` follows one of the statements ``ends``
    (a screen whose buttons all jump away, which the story never goes on
    after)."""
    k = i - 1
    while k >= 0 and events[k].kind in ("set", "assign", "wait",
                                        "interact", "pause"):
        k -= 1
    return k >= 0 and id(events[k]) in ends


def _arm_steps(event: Event, target: str, kind: str) -> list[list[Any]]:
    """The lists of an `if` chain's arms (FlowStep alternatives, nested
    ones too) holding a ``kind`` step to label ``target``."""
    out: list[list[Any]] = []
    flow = event.flow
    if event.kind != "fork" or flow is None:
        return out
    todo = list(flow.alternatives)
    while todo:
        steps = todo.pop()
        if any(s.kind == kind and s.target == target for s in steps):
            out.append(steps)
        for s in steps:
            todo += s.alternatives
    return out


def _arm_jumps(event: Event, target: str) -> bool:
    return bool(_arm_steps(event, target, "jump"))


def _arm_calls(event: Event, target: str) -> bool:
    return bool(_arm_steps(event, target, "call"))


def _entry_label(entry: tuple[str, Any], prog: _Prog) -> Any:
    """The label a way in goes to; for the world's screen shown outside
    it, that screen statement's _Site."""
    if entry[0] == "at":
        return entry[1]
    if entry[0] in ("alt", "comp", "door"):
        return entry[1][3]
    if entry[0] == "jump":
        _f, holder, i = entry[1]
        return holder[i].flow.target
    f, i = entry[1]
    return prog.parses[f][1].events[i].name


def _ways_in(prog: _Prog, hub: str, world: set[str],
             shown: list[_Site] | None = None) -> list[tuple[str, Any]]:
    """Where the hub's layout is sent from: each way in (_entries), each
    of the world's screens ``shown`` outside it, ("at", its _Site: a jump
    in its place, docs/plan.md Phase 68 item 9b), or ("top", (file, index
    of `label start`)), a jump put first in that label, when Ren'Py itself
    enters the world (its `label start`, which nothing in the script
    leads into)."""
    found, alts = _entries(prog, hub, world,
                           frozenset(id(s.event) for s in shown or []))
    found += [("at", site) for site in shown or []]
    if not found and not alts and "start" in world \
            and "start" in prog.labels:
        return [("top", prog.labels["start"])]
    if alts:
        raise HubFail(f"a computed jump, or an if arm's call, leads into it "
                      f"at {alts[0]}")
    if not found:
        raise HubFail("nothing outside it leads into it")
    return _reached_ways(prog, found)


def _reached_ways(prog: _Prog, found: list[tuple[str, Any]]
                  ) -> list[tuple[str, Any]]:
    """The ways in the story's flow reaches as the converter reads it,
    when it reaches any (docs/plan.md Phase 68 item 14): one it never
    reaches (a scene only the game's own Python, an inventory or a hook
    leads to) is no way the converted story comes to the world, so it
    neither brings values nor keeps the world; its jump stays as
    written. All of them when the flow reaches none."""
    if len(found) < 2:
        return found
    from .arrivals import reaches
    reached = [entry for entry in found if reaches(prog, entry)
               or _computed_may_reach(prog, entry)]
    return reached or found


def _computed_may_reach(prog: _Prog, entry: tuple[str, Any]) -> bool:
    """Whether a computed jump or call the converter does not resolve
    may lead, through the labels, to the label a way in stands in: the
    story's own flow may then take it (a way only the game's Python, or
    a screen the converter does not read, leads to is not)."""
    if prog.computed_reach is None:
        from .flow import computed_pattern
        patterns = []
        for statement in dict.fromkeys(_unresolved(prog)):
            got = computed_pattern(statement)
            if got is not None:
                patterns.append(got)
        todo = [name for name in prog.labels
                if any(p.fullmatch(name) for p in patterns)]
        seen: set[str] = set()
        while todo:
            name = todo.pop()
            if name in seen:
                continue
            seen.add(name)
            todo += prog.succ.get(name, ())
        prog.computed_reach = seen
    if not prog.computed_reach:
        return False
    return _entry_holder(prog, entry) in prog.computed_reach


def _unresolved(prog: _Prog) -> list[str]:
    """The statements of every computed jump or call the scene model does
    not resolve."""
    out: list[str] = []

    def walk(events: list[Event]) -> None:
        for event in events:
            flow = event.flow
            if flow is None:
                continue
            if flow.kind in ("jump", "call") and not flow.target \
                    and flow.source not in prog.computed:
                out.append(flow.statement)
            for body in flow.bodies:
                walk(body)
            todo = list(flow.alternatives)
            while todo:
                for step in todo.pop():
                    if step.kind in ("jump", "call") and not step.target \
                            and step.source not in prog.computed:
                        out.append(step.statement)
                    todo += step.alternatives

    for _rel, parsed in prog.parses:
        walk(parsed.events)
    return out


def _entry_holder(prog: _Prog, entry: tuple[str, Any]) -> str | None:
    """The label a way in stands in (for one falling into a label, the
    label before it)."""
    kind, where = entry
    if kind == "top":
        return None
    if kind == "fall":
        f, i = where
        events = prog.parses[f][1].events
        for k in range(i - 1, -1, -1):
            if events[k].kind == "label":
                return events[k].name
        return None
    if kind == "at":
        return where.label
    if prog.holders is None:
        prog.holders = {}
        for sites in prog.entries.values():
            for _f, holder, i, label, _kind in sites:
                prog.holders[id(holder[i])] = label
    _f, holder, i = where[:3]
    return prog.holders.get(id(holder[i]))


def _merged_resets(prog: _Prog, entries: list[tuple[str, Any]]
                   ) -> dict[str, Any]:
    """The values set just before any way in, the first way's first."""
    merged: dict[str, Any] = {}
    for entry in entries:
        for k, v in _resets(entry, prog).items():
            merged.setdefault(k, v)
    return merged


def _entry_states(prog: _Prog, entries: list[tuple[str, Any]],
                  tracked: set[str], checked: set[str],
                  state: dict[str, Any], region: set[str],
                  buttons: list[Button]
                  ) -> list[tuple[dict[str, Any], list[tuple[str, Any]],
                                  str]]:
    """The state each way in carries and the label it goes to, the ways
    in carrying one state to one label together (docs/plan.md Phase 68
    item 7b: a hub with several ways in laid out once per distinct state,
    joined where they agree). With more than one way in, each value the
    hub's scenes or buttons change takes, at each way in, the value a
    literal `$ x = ...` just before it sets, else the value the story
    brings there (kinetic_extract.arrivals, docs/plan.md Phase 68 item
    9c); a way in where neither tells it keeps the hub as before."""
    from . import hook_engine
    hooks = hook_engine.WORLD in region
    if hooks and len(entries) > 1:
        # A hook engine's world (docs/plan.md Phase 68 item 15c): a way in
        # the story's flow does not reach brings nothing to lay out.
        from .arrivals import reaches
        entries = [e for e in entries if reaches(prog, e)] or entries
    resets = [_resets(entry, prog) for entry in entries]
    if len(entries) > 1:
        button_sets = {a.target for b in buttons for a in b.actions
                       if a.kind == "set"}
        needed = []
        for var in sorted(checked):
            changed = var in button_sets or any(
                a.scope in region and a.op not in ("default", "define")
                for a in prog.sets.get(var, []))
            if (changed or any(var in r for r in resets)) \
                    and not all(var in r for r in resets):
                needed.append(var)
        if needed:
            gone = _brought(prog, entries, resets, needed, hooks)
            if gone and len(gone) < len(entries):
                entries = [e for k, e in enumerate(entries)
                           if k not in gone]
                resets = [r for k, r in enumerate(resets) if k not in gone]
    groups: dict[tuple[Any, ...], tuple[dict[str, Any], list, str]] = {}
    for entry, reset in zip(entries, resets):
        one = dict(state)
        one.update({k: v for k, v in reset.items()
                    if k in tracked or k in checked})
        at = _entry_label(entry, prog)
        where = at if isinstance(at, str) else at.event.source
        groups.setdefault((where, _frozen(one)), (one, [], at))[1].append(
            entry)
    return list(groups.values())


def _entry_source(entry: tuple[str, Any], prog: _Prog) -> str:
    """Where a way in stands: its statement, or the label fallen into."""
    kind, where = entry
    if kind in ("jump", "alt", "comp", "door"):
        return where[1][where[2]].source
    if kind == "at":
        return where.event.source
    f, i = where
    return prog.parses[f][1].events[i].source


def _brought(prog: _Prog, entries: list[tuple[str, Any]],
             resets: list[dict[str, Any]], needed: list[str],
             hooks: bool = False) -> set[int]:
    """Fill in ``resets`` with the value each of ``needed`` has as the
    story comes to each way in that does not set it again (docs/plan.md
    Phase 68 item 9c): the values the earlier story leaves, worked out
    along it (kinetic_extract.arrivals). A way in where a value is not
    known keeps the hub as before; so does one the story's flow never
    reaches as the converter reads it when a computed jump it does not
    resolve may still take it (_reached_ways leaves out the others). In a
    hook engine's world, such a way in is left out instead: the indices
    of those left out."""
    from . import versions
    from .arrivals import arrivals, reaches
    unreached: set[int] = set()
    lacking = [(entry, reset) for entry, reset in zip(entries, resets)
               if not all(var in reset for var in needed)]
    for entry, _reset in lacking:
        if not reaches(prog, entry) and hooks and len(entries) > 1:
            unreached.add(next(k for k, e in enumerate(entries)
                               if e is entry))
            continue
        if not reaches(prog, entry) and not (
                hooks and all(v in prog.defaults
                              and _plain(prog.defaults[v])
                              for v in needed if v not in _reset)):
            var = next(v for v in needed if v not in _reset)
            raise HubFail(f"it is entered from {len(entries)} places, and "
                          f"{var}, which it reads, is not known at the way "
                          f"in at {_entry_source(entry, prog)}, which the "
                          f"story's flow does not reach")
    values = arrivals(prog, set(needed))
    for entry, reset in lacking:
        if any(e is entry for e in (entries[k] for k in unreached)):
            continue
        got = values.at_entry(entry)
        if got is None and hooks and len(entries) > 1:
            unreached.add(next(k for k, e in enumerate(entries)
                               if e is entry))
            continue
        for var in needed:
            if var in reset:
                continue
            value = UNKNOWN if got is None else got.get(var, UNKNOWN)
            if value is UNKNOWN and got is not None and (
                    prog.classes.get(var) in READER_FED
                    or versions.counter(prog, var)):
                some = arrivals(prog, set(needed), choices=True
                                ).at_entry(entry)
                value = UNKNOWN if some is None \
                    else some.get(var, UNKNOWN)
                if prog.classes.get(var) in READER_FED:
                    # The reader's pick: the values the ways bring, the
                    # world played once per value (docs/plan.md Phase 68
                    # item 10).
                    pass
                elif isinstance(value, Choices) and versions.alike(
                        prog, var, value):
                    # A counter the ways bring with several values that no
                    # test tells apart (a loop's count past its last test;
                    # item 10b): any of them.
                    value = value[0]
                else:
                    value = UNKNOWN
            if value is UNKNOWN and hooks and var in prog.defaults \
                    and _plain(prog.defaults[var]):
                # A hook engine's world (docs/plan.md Phase 68 item 15c)
                # entered where the story brings several values: the
                # value it starts the game with, noted in the hub's
                # record (``entryGuesses``).
                value = prog.defaults[var]
                prog.entry_guesses.append({
                    "variable": var, "value": value,
                    "at": _entry_source(entry, prog)})
            if value is UNKNOWN:
                why = ("which the story's flow does not reach"
                       if got is None else "where the story brings no one "
                       "value of it")
                raise HubFail(f"it is entered from {len(entries)} places, "
                              f"and {var}, which it reads, is not known at "
                              f"the way in at {_entry_source(entry, prog)},"
                              f" {why}")
            reset[var] = value
    return unreached


def _resets(entry: tuple[str, Any], prog: _Prog) -> dict[str, Any]:
    """The literal `$ x = ...` lines just before the entry, in its label
    (none for a jump put first in the hub's own label)."""
    out: dict[str, Any] = {}
    if entry[0] == "top":
        return out
    if entry[0] in ("jump", "alt", "comp", "door"):
        _f, holder, i = entry[1][:3]
    elif entry[0] == "at":
        holder, i = entry[1].holder, entry[1].at
    else:
        f, i = entry[1]
        holder = prog.parses[f][1].events
    lines: list[Event] = []
    k = i - 1
    while k >= 0 and holder[k].kind != "label":
        if holder[k].kind in ("jump", "return", "call", "fork"):
            break
        if holder[k].kind in ("set", "assign"):
            lines.append(holder[k])
        k -= 1
    for event in reversed(lines):
        got = assignment(event.text or "")
        if isinstance(got, tuple) and got[1] == "=":
            try:
                value = ast.literal_eval(got[2])
            except (ValueError, SyntaxError):
                continue
            if _plain(value):
                out[got[0]] = value
    return out


def _tracked(prog: _Prog, hub_label: str, buttons: list[Button],
             world: set[str], local: set[str], resets: dict[str, Any]
             ) -> tuple[set[str], dict[str, Any]]:
    """The values the hub reads and sets that the converter follows, and
    the state at its entry (constants included)."""
    region = world | local
    names = _region_names(prog, buttons, region)
    button_sets = {a.target for b in buttons for a in b.actions
                   if a.kind == "set"}
    from . import hook_engine
    hooks = hook_engine.WORLD in region
    if hooks:
        # A hook engine's world is left only by its ways out: what the
        # labels its scenes call change (a clock kept as a label the story
        # before it calls too) changes there, from the values the ways in
        # bring (_brought); what they read is read in the world.
        called = _called_from(prog, region)
        for label in called:
            names |= prog.reads.get(label, set())
        region = region | called
    tracked: set[str] = set()
    state: dict[str, Any] = {}
    unknown = coverage_unknown()
    for var in names:
        sets = prog.sets.get(var, [])
        changes = [a for a in sets if a.op not in ("default", "define")]
        in_place = prog.sets.get(var + "[]", [])
        if in_place and isinstance(prog.defaults.get(var), tuple):
            # A pool changed in place: followed when this reads its
            # changes (docs/plan.md Phase 68 item 11).
            if any(list_change(a.value) is None for a in in_place):
                continue
            changes = changes + [replace(a, op="=") for a in in_place]
        if var in prog.defaults and not changes:
            state[var] = prog.defaults[var]
            continue
        if hooks and var in prog.defaults and all(
                a.op == "=" and _literal_value(a.value)
                == prog.defaults[var] for a in changes):
            # Only ever set back to its default (a scene's flag no
            # registration the converter reads sets): a constant.
            state[var] = prog.defaults[var]
            continue
        if var not in resets and var not in prog.defaults:
            continue
        outside = [a for a in changes
                   if not (a.scope in region
                           or a.op == "screen" and var in button_sets)]
        if outside and var not in resets:
            continue
        if any(a.op not in ("=", "+=", "-=", "screen") for a in changes
               if a.scope in region):
            continue
        tracked.add(var)
        value = resets.get(var, prog.defaults.get(var, unknown))
        state[var] = UNKNOWN if value is unknown else value
    return tracked, state


def _called_from(prog: _Prog, region: set[str]) -> set[str]:
    """The labels ``region``'s labels lead to, and those they go on to."""
    if prog.called_from is None:
        prog.called_from = {}
    key = frozenset(region)
    got = prog.called_from.get(key)
    if got is not None:
        return got
    out: set[str] = set()
    todo = [c for name in region for c in prog.succ.get(name, ())]
    while todo:
        name = todo.pop()
        if name in out or name in region or name not in prog.succ:
            continue
        out.add(name)
        todo += list(prog.succ.get(name, ()))
    prog.called_from[key] = out
    return out


def _region_names(prog: _Prog, buttons: list[Button], region: set[str]
                  ) -> set[str]:
    """The values a hub's buttons and labels read or set."""
    names: set[str] = set()
    for button in buttons:
        names |= button.reads()
        names |= {a.target for a in button.actions if a.kind == "set"}
    for label in region:
        names |= prog.reads.get(label, set())
    names |= _hook_flags(prog, region)
    set_in = prog.set_in()
    for label in region:
        names |= set_in.get(label, set())
    # A pool a value is drawn from there (`tale =
    # renpy.random.choice(tales_left)`; docs/plan.md Phase 68 item 11),
    # and a list changed in place there.
    for var in list(names):
        for a in prog.sets.get(var, []):
            if a.scope in region and a.op in ("=", "+=", "-="):
                names |= names_in(a.value)
        if var.endswith("[]"):
            names.add(var[:-2])
    return names


def _hook_flags(prog: _Prog, region: set[str]) -> set[str]:
    """In a hook engine's world (docs/plan.md Phase 68 items 15 and
    15c), every scene's flag: the scenes the engine's runner fires
    inside other scenes (a generated `if flag: call` label) are no
    button, but their flags are the world's state as its buttons' are."""
    from . import hook_engine
    if hook_engine.WORLD not in region:
        return set()
    flags = getattr(prog, "_hook_flags", None)
    if flags is None:
        read = set().union(*prog.reads.values()) if prog.reads else set()
        flags = prog._hook_flags = frozenset(
            name for name in prog.defaults if name in read
            and name.startswith((hook_engine.HOOK, hook_engine.AUTO)))
    return set(flags)


def _with_brought(prog: _Prog, buttons: list[Button], world: set[str],
                  local: set[str], found: list[tuple[str, Any]],
                  merged: dict[str, Any]) -> dict[str, Any]:
    """``merged`` (the values set just before the ways in ``found``) with
    each value the hub's world changes that the story also sets before it
    comes there, or that has no `default`, as the story brings it to
    every way in (docs/plan.md Phase 68 item 9c): _tracked follows such a
    value only when a way in sets it again. One the story does not bring
    to every way in as one known value is left as before."""
    region = world | local
    from . import hook_engine
    if hook_engine.WORLD in world:
        # As _tracked reads it: what the labels it leads to change.
        region = region | _called_from(prog, region)
    button_sets = {a.target for b in buttons for a in b.actions
                   if a.kind == "set"}
    wanted: list[str] = []
    outside: list[str] = []
    reads: set[str] = set()
    for label in region:
        reads |= prog.reads.get(label, set())
    # A hook engine's world (docs/plan.md Phase 68 item 15): its scenes'
    # flags, which its buttons read, set by the story before it and by
    # the world, as the story brings them, worked out along the story
    # short of the world.
    stop = frozenset(world) if hook_engine.WORLD in world else frozenset()
    if stop:
        for button in buttons:
            reads |= button.reads()
        reads |= _hook_flags(prog, region)
    for var in sorted(_region_names(prog, buttons, region)):
        if var in merged:
            continue
        changes = [a for a in prog.sets.get(var, [])
                   if a.op not in ("default", "define")]
        inside = [a.scope in region
                  or a.op == "screen" and var in button_sets
                  for a in changes]
        if changes and not any(inside) and var in reads:
            # Read in the world and changed only outside it (a flag a
            # later chapter sets, tested where the map is shown again; a
            # gallery's replay flag): what the story brings it stays as
            # it is all through the world (docs/plan.md Phase 68 item
            # 14d).
            outside.append(var)
            continue
        if not any(inside) or any(a.op not in ("=", "+=", "-=", "screen")
                                  for a in changes if a.scope in region):
            continue
        if not all(inside) or var not in prog.defaults:
            wanted.append(var)
    if len(outside) <= _OUTSIDE_MAX or stop:
        # Not a world reading many such values (an open world testing
        # hundreds of flags the story sets elsewhere), whose walk of the
        # story would carry them all at great cost.
        wanted += outside
    from .arrivals import arrivals, reaches
    found = _reached_ways(prog, found)
    if stop:
        # A hook engine's world: the ways in the story's flow reaches
        # (one it does not reach brings what the others bring).
        found = [entry for entry in found if reaches(prog, entry)]
    if not wanted or not found \
            or not all(reaches(prog, entry) for entry in found):
        return merged
    values = arrivals(prog, set(wanted), stop=stop)
    out = dict(merged)
    got = [values.at_entry(entry) for entry in found]
    if stop and any(g is not None for g in got):
        # A hook engine's world: a way in the walk of the story does not
        # come to brings nothing.
        got = [g for g in got if g is not None]
    if any(g is None for g in got):
        return merged
    some = None
    for var in wanted:
        known = [g.get(var, UNKNOWN) for g in got]
        if all(v is not UNKNOWN for v in known):
            out[var] = known[0]
            continue
        if stop and var.startswith((hook_engine.HOOK, hook_engine.AUTO)):
            # A scene the story before the world may or may not register
            # (an `if` on a value it does not settle): offered, so no
            # scene is kept from the reader.
            out[var] = 1
            continue
        if stop and var in prog.defaults and _plain(prog.defaults[var]):
            # A hook engine's world (docs/plan.md Phase 68 item 15c): a
            # value the story brings several ways takes its `default`
            # (``entryGuesses``), as _brought takes it.
            out[var] = prog.defaults[var]
            prog.entry_guesses.append({
                "variable": var, "value": prog.defaults[var],
                "at": _entry_source(found[0], prog)})
            continue
        # A counter the ways bring with several values no test of the
        # scripts tells apart (docs/plan.md Phase 68 item 10b): any of them.
        from . import versions
        if not versions.counter(prog, var):
            continue
        if some is None:
            some = [arrivals(prog, set(wanted), choices=True,
                              stop=stop).at_entry(e)
                    for e in found]
        brought: list[Any] = []
        for g in some:
            value = UNKNOWN if g is None else g.get(var, UNKNOWN)
            if value is UNKNOWN:
                break
            brought += list(value) if isinstance(value, Choices) \
                else [value]
        else:
            if versions.alike(prog, var, brought):
                out[var] = brought[0]
    return out


def _materialize(hub: _Hub, refs: list[tuple[Any, ...]],
                 anchors: dict[str, str] | None = None) -> list[Event]:
    """``refs`` as events; ``anchors`` names each skip anchor
    (_Hub._skip_ahead) a label of its own wherever the refs holding it
    are written (a label shared by two routes is copied into each)."""
    out: list[Event] = []
    anchors = {} if anchors is None else anchors
    for ref in refs:
        kind = ref[0]
        if kind == "event":
            out.append(copy.copy(ref[1]))
        elif kind == "anchor":
            name = anchors.setdefault(ref[1], hub.new_label())
            out.append(Event("label", hub.screen_event.source, name=name))
        elif kind == "fork":
            fork = copy_fork(ref[1], ref[2], hub.parsed)
            skip = hub.skip_ways.get(id(ref[1]))
            if skip is not None:
                ways, token = skip
                name = anchors.setdefault(token, hub.new_label())
                for k, body in enumerate(fork.flow.bodies):
                    if k in ways:
                        body += _materialize(hub, ways[k], anchors)
                        body.append(_jump_event(name, fork))
                    elif body and body[-1].kind == "jump" \
                            and body[-1].flow.target == token:
                        body[-1] = _jump_event(name, body[-1])
            out.append(fork)
        elif kind == "jump":
            out.append(_jump_event(ref[1], hub.screen_event))
        elif kind == "return":
            out.append(_flow_event("return", ref[1]))
        elif kind == "menu":
            out.append(ref[1])
        elif kind == "chain":
            # The parts only some versions of a world play (docs/plan.md
            # Phase 68 item 10).
            from .versions import chain_event
            out.append(chain_event(hub, ref[1],
                                   lambda refs: _materialize(hub, refs)))
    return out


def _targets(refs: list[tuple[Any, ...]]) -> list[str]:
    from .versions import arm_refs
    out: list[str] = []
    for ref in refs:
        if ref[0] == "jump":
            out.append(ref[1])
        elif ref[0] == "fork":
            # A copy of a menu whose choices leave the world (_leaving_fork):
            # its choices' jumps go to the hub's labels too (docs/plan.md
            # Phase 68 item 14b: missed, a label only they reached was
            # read into another and lost).
            out += _fork_jumps(ref[1])
        elif ref[0] == "menu":
            out += [body[0].flow.target for body in ref[1].flow.bodies]
        elif ref[0] == "chain":
            for arm in arm_refs(ref):
                out += _targets(arm)
    return out


def _fork_jumps(event: Event) -> list[str]:
    """The labels the jumps inside a fork's blocks go to, nested ones
    too."""
    out: list[str] = []
    for body in event.flow.bodies if event.flow is not None else []:
        for one in body:
            if one.kind == "jump" and one.flow is not None \
                    and one.flow.target:
                out.append(one.flow.target)
            elif one.kind == "fork" and one.flow is not None:
                out += _fork_jumps(one)
    return out


def _settle(hub: _Hub, firsts: list[str]) -> None:
    """Copy a shared label into each shared label that ends going on to
    it, so no scene two routes share goes on into another such scene (a
    chain of shared spans, which a reader's Play all routes does not walk
    back out of); then number the hub's decisions in reading order."""
    while True:
        count: dict[str, int] = {}
        for first in firsts:
            count[first] = count.get(first, 0) + 1
        for refs in hub.out.values():
            for target in _targets(refs):
                count[target] = count.get(target, 0) + 1
        changed = False
        for name, refs in hub.out.items():
            if not refs or refs[-1][0] != "jump":
                continue
            nxt = refs[-1][1]
            if nxt not in hub.out or nxt == name \
                    or any(r[0] == "menu" for r in hub.out[nxt]):
                continue
            # A label only this one goes on to is read on in it; a shared
            # one is copied into a shared one.
            if count.get(nxt, 0) == 1 or count.get(name, 0) >= 2 \
                    and count.get(nxt, 0) >= 2:
                hub.out[name] = refs[:-1] + list(hub.out[nxt])
                if count.get(nxt, 0) == 1:
                    del hub.out[nxt]
                changed = True
                break
        if not changed:
            break
    live: set[str] = set()
    todo = list(firsts)
    while todo:
        name = todo.pop()
        if name in live or name not in hub.out:
            continue
        live.add(name)
        todo += _targets(hub.out[name])
    for name in [n for n in hub.out if n not in live]:
        del hub.out[name]
    order: list[Event] = []
    seen: set[str] = set()
    todo = list(reversed(firsts))
    while todo:
        name = todo.pop()
        if name in seen or name not in hub.out:
            continue
        seen.add(name)
        refs = hub.out[name]
        for ref in refs:
            if ref[0] == "menu":
                order.append(ref[1])
        todo += list(reversed(_targets(refs)))
    line = hub.screen_event.source.rsplit(":", 1)[1]
    base = f"hub-{slug(hub.label, 'hub')}-{line}"
    for n, fork in enumerate(order, 1):
        record = hub.parsed.menus[fork.flow.menu]
        # A hub laid out once per state its ways in carry numbers its
        # rounds per layout: `-w2-r1` is the second layout's first.
        way = (f"-w{record.hub['way']}" if hub.ways > 1 and
               record.hub.get("round") else "")
        record.decision_id = (f"{base}{way}-r{record.hub['round']}"
                              if record.hub.get("round") else
                              f"{base}-{n}" if len(order) > 1 else base)


def _check_copies(hub: _Hub) -> None:
    """Refuse a layout that reads a menu whose pick a later test reads in
    more than one copy: a later line follows one menu, so the converter
    cannot say which copy it follows."""
    read = set().union(*hub.prog.reads.values()) if hub.prog.reads \
        else set()
    if hub.hooks:
        # A hook engine's world never ends but by its ways out: the tests
        # that read a pick are those of the labels its layout reads (the
        # engine's own code of transitions and the like left aside).
        read = set().union(*(hub.prog.reads.get(name, set())
                             for name in hub.read_labels | set(hub.out)))
    seen: dict[int, int] = {}

    def count(events: list[Event]) -> None:
        for event in events:
            if event.kind == "fork" and event.flow is not None \
                    and event.flow.menu is not None:
                if _stored_in(event.flow.bodies) & read:
                    seen[id(event)] = seen.get(id(event), 0) + 1
                    if seen[id(event)] > 1:
                        raise HubFail(
                            f"the menu at {event.source}, whose pick a "
                            "later test reads, would be read on more than "
                            "one path")
                for body in event.flow.bodies:
                    count(body)

    from .versions import arm_refs

    def forks(refs: list[tuple[Any, ...]]) -> list[Event]:
        out = [ref[1] for ref in refs if ref[0] == "fork"]
        for ref in refs:
            for arm in arm_refs(ref):
                out += forks(arm)
        return out

    for refs in hub.out.values():
        count(forks(refs))


def _bodies(hub: _Hub) -> tuple[list[tuple[str, list[Event]]], set[str]]:
    """The hub's labels as events, and the say keys they show; made
    before _write changes the script, as the drops' visits read it."""
    bodies = [(name, _materialize(hub, refs))
              for name, refs in hub.out.items()]
    placed: set[str] = set()
    for _name, body in bodies:
        placed.update(_dialogue_keys(body))
    return bodies, placed


def _dangling(hub: _Hub, bodies: list[tuple[str, list[Event]]]
              ) -> str | None:
    """A label of the hub's layout (`HUB~N`) that a jump or call of its
    labels or of the scripts names but the layout does not write, if
    any (docs/plan.md Phase 68 item 14: the walk would not follow it,
    and what lies behind it would be lost)."""
    written = {name for name, _body in bodies}
    written |= {e.name for _name, body in bodies for e in body
                if e.kind == "label" and e.name}
    prefix = f"{hub.label}~"

    def walk(events: list[Event]) -> str | None:
        for event in events:
            flow = event.flow
            if flow is None:
                continue
            todo = [[flow]]
            while todo:
                for step in todo.pop():
                    target = step.target or ""
                    if step.kind in ("jump", "call") \
                            and target.startswith(prefix) \
                            and target not in written:
                        return target
                    todo += step.alternatives
            for body in flow.bodies:
                got = walk(body)
                if got:
                    return got
        return None

    for _name, body in bodies:
        got = walk(body)
        if got:
            return got
    for _rel, parsed in hub.prog.parses:
        got = walk(parsed.events)
        if got:
            return got
    return None


def _write(hub: _Hub, sends: list[tuple[tuple[str, Any], str]],
           bodies: list[tuple[str, list[Event]]]) -> None:
    """Put the hub's labels at the end of its file and send each way in
    to its state's first label."""
    prog = hub.prog
    falls: list[tuple[int, int, str]] = []
    for entry, first in sends:
        if entry[0] == "at":
            # The screen statement itself, a choice's: a jump in its
            # place, in its block when it is shown inside one.
            site = entry[1]
            site.holder[site.at] = _jump_event(first,
                                               site.holder[site.at])
        elif entry[0] == "door":
            # A screen whose every button goes into the world: a jump in
            # its place (docs/plan.md Phase 68 item 14).
            _f, holder, i, _target = entry[1]
            holder[i] = _jump_event(first, holder[i])
        elif entry[0] == "top":
            f, i = entry[1]
            falls.append((f, i + 1, first))
        elif entry[0] in ("jump", "comp"):
            # A computed jump the values name a label of the world with
            # becomes a jump to the layout (docs/plan.md Phase 68 item 9c).
            _f, holder, i = entry[1][:3]
            old = holder[i]
            step = copy.copy(old.flow)
            step.target = first
            new = copy.copy(old)
            new.flow = step
            holder[i] = new
        elif entry[0] == "alt":
            # An arm of an `if` chain the walk does not convert: its jump
            # (docs/plan.md Phase 68 item 9b).
            _f, holder, i, target = entry[1]
            for steps in _arm_steps(holder[i], target, "jump"):
                for k, step in enumerate(steps):
                    if step.kind == "jump" and step.target == target:
                        steps[k] = replace(step, target=first)
        else:
            f, i = entry[1]
            falls.append((f, i, first))
    # A jump put before the hub's label moves what follows it: last.
    for f, i, first in sorted(falls, reverse=True):
        events = prog.parses[f][1].events
        events.insert(i, _jump_event(first, events[i]))
    events = hub.parsed.events
    # Nothing falls into the labels from the file's last statement.
    events.append(_flow_event("return", hub.screen_event))
    for name, body in bodies:
        events.append(Event("label", hub.screen_event.source, name=name))
        events.extend(body)


def _other_order(hub: _Hub, placed: set[str], dropped: set[str]
                 ) -> list[str]:
    """The lines of the arms of chains on the hub's values that the
    layout does not take, in the labels it read; none for a choice,
    whose labels before it stay the game's own and whose every pick is
    a route."""
    out: list[str] = []
    if hub.choice:
        return out
    region = hub.world | hub.local

    def scan(events: list[Event], parsed: FileParse,
             inside: bool) -> None:
        for event in events:
            if event.kind == "label":
                return
            if event.kind == "dialogue" and inside \
                    and event.phrase is None:
                key = say_key(event.source, event.paragraph)
                if key not in placed and key not in dropped:
                    out.append(key)
            if event.kind == "fork" and event.flow is not None:
                heads = _chain_heads(event, parsed)
                reads = set().union(*(names_in(t) for t in
                                      (head_test(h) for h in heads or [])
                                      if t)) if heads else set()
                mine = inside or bool(reads & hub.tracked)
                for body in event.flow.bodies:
                    scan(body, parsed, mine)

    for label in sorted(region):
        if label not in hub.prog.labels:
            continue
        f, i = hub.prog.labels[label]
        parsed = hub.prog.parses[f][1]
        scan(parsed.events[i + 1:], parsed, False)
    return out


def _timer_button(timer: Any, prog: _Prog, state: dict[str, Any],
                  tracked: set[str], index: int) -> Button:
    """The hub screen's countdown as one more button: a `Jump` to its
    label, or to the label a value set before the hub names."""
    target = timer.target
    if timer.variable is not None:
        value = state.get(timer.variable, prog.defaults.get(timer.variable))
        if timer.variable in tracked or not isinstance(value, str):
            raise HubFail(f"its timer at {timer.source} jumps to the label "
                          f"{timer.variable} names, which the converter "
                          "cannot tell there")
        target = value
    if target not in prog.labels:
        raise HubFail(f"its timer at {timer.source} jumps to label "
                      f"{target}, which the scripts do not define")
    return Button(index, "timer", None, None, timer.source, timer.statement,
                  actions=[Action("jump", target)])


# A hub whose screen the story reaches only inside a menu choice, or an
# `if` arm on a value the converter does not follow (the reader's pick).
READER_BLOCK = ("its screen is shown inside a menu choice, or an if arm on "
                "a value the converter does not follow")

# A hub tried for rounds that is no closed set.
NOT_ROUNDS = "it is no closed set"
# Why a hub is not played by story day: no visit shows anything new (its
# scenes change nothing the story reads: a notice board's adverts; or the
# story leaves a dispatcher's loop at its first pass; item 9b).
PLAYS_NOTHING = "by story day it plays no scene"
# Why the simulation gives a hub back to the reading by state: its picks
# exclude each other (a pool), so the order is the reader's choice; or it
# plays nothing.
_AUTO_RETRY = ("a pick leaves another's scenes unplayed: a choice, not an "
               "order", PLAYS_NOTHING)


def unfold(parses: list[tuple[str, FileParse]],
           base: str | None = None, model: Any = None,
           hints: Any = None) -> list[dict[str, Any]]:
    """_unfold, with no state base (_BASE) before or after it."""
    _BASE[0] = None
    try:
        return _unfold(parses, base, model, hints)
    finally:
        _BASE[0] = None


def _unfold(parses: list[tuple[str, FileParse]],
            base: str | None = None, model: Any = None,
            hints: Any = None) -> list[dict[str, Any]]:
    """Lay out every literal screen hub of the project, and every screen
    choice of ways out the story never comes back to (the module's
    docstring); each one's ledger record, laid out or kept and why.
    ``model`` the scene model (kinetic_extract.scenes, Phase 68 item 8):
    its computed names' labels and variables' classes; a hub whose
    values hold the clock, or whose states run on with no end, and a
    dispatcher looping with no screen, are played by story day
    (kinetic_extract.simulation, item 9). ``hints`` the hints file's for
    the worlds (hints.WorldHints, item 13): chains one at a time, pins,
    scenes kept and dropped, versions dropped."""
    records: list[dict[str, Any]] = []
    tried: set[str] = set()
    by_file = {parsed.relname: parsed for _rel, parsed in parses}
    from .flow import screen_timers
    timers = screen_timers(parses)
    prog: _Prog | None = None
    candidates: list[tuple[int, int, str, Event]] = []
    computed: dict[str, list[str]] = {}
    classes: dict[str, str] = {}
    gates: dict[str, list[tuple[int, str, str | None]]] = {}
    dispatchers: list[str] = []
    if model is not None:
        for one in getattr(model, "computed", []):
            if one.resolved:
                computed[one.source] = list(one.resolved)
        classes = {name: v.cls for name, v in
                   getattr(model, "variables", {}).items()}
        for scene in getattr(model, "scenes", {}).values():
            line = int(scene.source.rsplit(":", 1)[1])
            gate = scene.ways[0].gate() if scene.ways else None
            gates.setdefault(scene.label, []).append(
                (line, scene.source, gate))
        dispatchers = [d.label for d in getattr(model, "dispatchers", [])]
    laid_regions: set[str] = set()
    # Why a world's run by story day failed: its other screens fail it
    # the same way (docs/plan.md Phase 68 item 9b).
    days_failed: dict[frozenset[str], str] = {}
    # Worlds read ahead of a screen they may be entered at and kept.
    in_order: set[frozenset[str]] = set()
    while True:
        if prog is None:
            # Read again only once a layout has changed the scripts.
            prog = _program(parses, computed,
                            classes if model is not None else None)
            prog.classes = classes
            prog.hints = hints
            candidates = prog.sites()
        todo = [c for c in candidates if c.event.source not in tried]
        if not todo:
            break
        # A screen the story does not come back to that a hub's world not
        # yet read shows too may be where the story comes to that world
        # (docs/plan.md Phase 68 item 9b): read after it, unless that world
        # is kept, which then reads in the scripts' order.
        pending = {c.event.flow.target for c in todo if prog.back(c)
                   and frozenset(prog.world(c.label)) not in in_order}
        site = next((c for c in todo if prog.back(c)
                     or c.event.flow.target not in pending), todo[0])
        # A world read ahead of such a screen (which stays in ``todo``),
        # once.
        ahead = site is not todo[0] and prog.back(site) \
            and frozenset(prog.world(site.label)) not in in_order
        f, at, label, event = site.f, site.at, site.label, site.event
        tried.add(event.source)
        world = prog.world(label)
        back = prog.back(site)
        screen = event.flow.target or ""
        if not back and len(_literal_targets(prog, screen)) < 2:
            # Neither a hub nor a choice of two ways out: as before.
            continue
        record: dict[str, Any] = {"hub": label, "source": event.source,
                                  "screen": screen}
        if not back:
            record["choice"] = True
        menus_before = len(parses[f][1].menus)
        # The other screens of a hub's world the story waits on, read by
        # story day with its own (docs/plan.md Phase 68 item 9b).
        world_sites = [s for s in candidates if s is not site
                       and s.label in world] if back else []
        screens = {s.event.flow.target for s in [site] + world_sites}
        outside = [s for s in candidates if s.label not in world
                   and s.event.flow.target in screens
                   and s.event.source not in tried] if back else []
        try:
            buttons = read_screen(screen, prog.blocks,
                                  args=screen_args(event.flow.statement))
            if not buttons:
                # A screen that only shows something: no hub.
                continue
            # A choice's ways out go on at the game's own labels: no
            # label past them is the hub's.
            local = _exit_local(prog, world) if back else set()
            found, _alts = _entries(prog, label, world)
            found = _reached_ways(prog, found)
            merged = _merged_resets(prog, found)
            if back:
                merged = _with_brought(prog, buttons, world, local, found,
                                       merged)
            tracked, state = _tracked(prog, label, buttons, world, local,
                                      merged)
            item7 = set(tracked)
            checked = set(tracked)
            reads = set().union(*(b.reads() for b in buttons))
            tries = [(tracked, checked)]
            if not back:
                # A choice follows only what its buttons set, and needs
                # at its screen only what its buttons read. When the
                # lines past it cannot be read per pick, it is still a
                # choice: a later test on a pick then asks the reader, as
                # any test on a value the converter does not follow.
                sets = {a.target for b in buttons for a in b.actions
                        if a.kind == "set"}
                tries = [(tracked & sets, checked & (sets | reads))]
                if tracked & sets:
                    tries.append((set(), item7 & reads))
            timer = timers.get(screen)
            if site.nest and not back:
                tries = _nested_tries(site, buttons, tracked, item7, reads,
                                      timer)
            hub = None
            # A closed set reads in rounds; else the hub is played by
            # story day, unless its picks exclude each other (a pool, a
            # loop the reader drives), which read by state; a hub whose
            # values hold the clock never offers a choice of the time
            # (docs/plan.md Phase 68 item 9).
            modes = ["auto"]
            clock = any(classes.get(v) == "clock" for v in tracked)
            if back:
                modes = ["rounds", "days", "auto"]
            from . import hook_engine
            if label == hook_engine.WORLD:
                # A hook engine's world plays by story day only: its
                # scenes wait on the clock and on each other (docs/plan.md
                # Phase 68 item 15c).
                modes = ["days"]
            wkey = frozenset(world)
            # A reading in rounds that fails on the way to the screen fails
            # every reading so; one that fails in the set's rounds fails
            # the reading by state so too (it reads the rounds first).
            rounds_why: HubFail | None = None
            for m, mode in enumerate(modes):
                try:
                    if mode == "auto" and rounds_why is not None:
                        raise rounds_why
                    if mode == "days" and wkey in days_failed:
                        raise HubFail(days_failed[wkey])
                    for n, (follow, need) in enumerate(tries):
                        try:
                            hub, sends, firsts = _attempt(
                                prog, site, list(buttons), follow, need,
                                state, world, local, back, base, timer,
                                mode, classes, world_sites, timers,
                                merged, outside)
                            break
                        except HubFail:
                            del parses[f][1].menus[menus_before:]
                            if n == len(tries) - 1:
                                raise
                    break
                except HubFail as why:
                    del parses[f][1].menus[menus_before:]
                    if mode == "days" and world_sites:
                        days_failed.setdefault(wkey, str(why))
                    if mode == "rounds" and isinstance(why, _Before) \
                            and not (world_sites or outside
                                     or getattr(why, "by_day", False)):
                        raise
                    if mode == "rounds" and str(why) != NOT_ROUNDS:
                        rounds_why = why
                    if m == len(modes) - 1 or mode == "days" and clock \
                            and str(why) not in _AUTO_RETRY \
                            or getattr(why, "stuck", False):
                        # A run stuck with most of its world unplayed
                        # (simulation) is read no other way.
                        raise
            if hub is None:
                # One way out only: nothing to choose.
                del parses[f][1].menus[menus_before:]
                continue
            tracked = hub.tracked
        except HubFail as why:
            del parses[f][1].menus[menus_before:]
            if ahead:
                # Read ahead of a screen it may be entered at, and kept:
                # read again in the scripts' order.
                tried.discard(event.source)
                in_order.add(frozenset(world))
                continue
            record["kept"] = kept_reason(why, classes)
            parses[f][1].hubs.append(record)
            records.append(record)
            continue
        bodies, placed = _bodies(hub)
        missing = _dangling(hub, bodies)
        if missing:
            del parses[f][1].menus[menus_before:]
            record["kept"] = f"its layout leads to label {missing}, " \
                "which it does not write"
            parses[f][1].hubs.append(record)
            records.append(record)
            continue
        drops = hub.drops(placed)
        others = [] if hub.layout == "days" \
            else _other_order(hub, placed, set(drops))
        if hub.layout == "days":
            _unreached(hub, parses, placed, drops, gates)
            laid_regions |= world | local
            # The world's other screens are laid out with it.
            tried |= {s.event.source for s in world_sites + hub.shown}
        _write(hub, sends, bodies)
        prog_labels = prog.labels
        prog = None
        for name in hub.read_labels:
            if name in prog_labels:
                parsed = parses[prog_labels[name][0]][1]
                parsed.hub_labels.add(name)
                if hub.layout == "days":
                    parsed.world_labels.add(name)
        for _rel, other in parses:
            other.reports[:] = [r for r in other.reports
                                if r.source not in hub.resolved]
        dropped: list[dict[str, Any]] = []
        for key, (kind, visit) in drops.items():
            _rel = key.rsplit(":", 1)[0]
            target = by_file.get(_rel)
            if target is not None:
                target.hub_drops.setdefault(key, kind)
            dropped.append({"kind": kind, "button": visit.button.source,
                            "line": key})
        for key in others:
            target = by_file.get(key.rsplit(":", 1)[0])
            if target is not None:
                target.hub_drops.setdefault(key, coverage.OTHER_ORDER)
            dropped.append({"kind": coverage.OTHER_ORDER, "line": key})
        record.update({
            "layout": hub.layout,
            "rounds": hub.rounds,
            "decisions": len(hub.menu_events),
            "entries": len(sends),
            "labels": sorted(l for l in world | local if "~" not in l),
            "tracked": sorted(tracked),
            "dropped": dropped,
        })
        if len(hub.sites) > 1:
            record["sites"] = [s.event.source for s in hub.sites[1:]]
        entered = sorted({e if isinstance(e, str) else e.event.source
                          for e in hub.entered_at if e != label})
        if entered:
            record["entersAt"] = entered
        if hub.sim is not None:
            record["simulation"] = hub.sim.ledger()
        if hub.hooks and hub.untold:
            record["testsTakenAsFailing"] = len(hub.untold)
        if hub.hooks and hub.prog.entry_guesses:
            record["entryGuesses"] = list({
                (g["variable"], g["at"]): g
                for g in hub.prog.entry_guesses}.values())
        if hub.left_out:
            # A hook engine's scenes left out (_Hub._hook_options).
            record["leftOut"] = [
                {"scene": b.text, "button": b.source, "why": why}
                for _i, (b, why) in sorted(hub.left_out.items())]
        if hub.versions:
            record["versions"] = _versions_record(hub)
        parses[f][1].hubs.append(record)
        records.append(record)
    records += _dispatchers(parses, dispatchers, laid_regions, computed,
                            classes, gates, by_file, hints)
    return records


def _versions_record(hub: _Hub) -> dict[str, Any]:
    """The ledger's account of a world played once per value the reader
    picked (docs/plan.md Phase 68 item 10): the names, each version's
    values, and the decisions the merged layout makes of what only some
    versions play."""
    return {"names": sorted(hub.versioned),
            "values": [{k: v[k] for k in sorted(v)} for v in hub.versions],
            "decisions": hub.chains}


def _unreached(hub: _Hub, parses: list[tuple[str, FileParse]],
               placed: set[str], drops: dict[str, Any],
               gates: dict[str, list[tuple[int, str, str | None]]]) -> None:
    """Each line of the hub's labels its simulation never played nor
    dropped: unreached, its scene's gate never held (parser.FileParse.
    hub_unreached; docs/plan.md Phase 68 item 9)."""
    for _rel, parsed in parses:
        for say in parsed.say_lines:
            if say.label not in hub.world or say.key in placed \
                    or say.key in drops:
                continue
            scene = max((g for g in gates.get(say.label, [])
                         if g[0] <= say.line), default=None,
                        key=lambda g: g[0])
            parsed.hub_unreached.setdefault(
                say.key, (say.label, scene[1] if scene else None,
                          scene[2] if scene else None))


def _dispatchers(parses: list[tuple[str, FileParse]], labels: list[str],
                 laid: set[str], computed: dict[str, list[str]],
                 classes: dict[str, str],
                 gates: dict[str, list[tuple[int, str, str | None]]],
                 by_file: dict[str, FileParse], hints: Any = None
                 ) -> list[dict[str, Any]]:
    """Each dispatcher label the story loops through with no screen (the
    scene model's, docs/plan.md Phase 68 item 8), played by story day
    (kinetic_extract.simulation.run_dispatcher, item 9); its ledger
    record."""
    from . import simulation
    records: list[dict[str, Any]] = []
    done: set[str] = set(laid)
    prog: _Prog | None = None
    waits: set[str] = set()
    for label in labels:
        if label in done:
            continue
        if prog is None:
            # Read again only once a layout has changed the scripts.
            prog = _program(parses, computed, classes)
            prog.classes = classes
            prog.hints = hints
            waits = {site.label for site in prog.sites()}
        if label not in prog.labels:
            continue
        world = prog.world(label)
        if not any(label in prog.succ.get(w, ()) for w in world):
            continue
        if world & waits:
            # A screen in its loop: a hub's, read there.
            continue
        f, i = prog.labels[label]
        parsed = prog.parses[f][1]
        event = parsed.events[i]
        record: dict[str, Any] = {"hub": label, "source": event.source,
                                  "dispatcher": True}
        menus_before = len(parsed.menus)
        try:
            local = _exit_local(prog, world)
            found, _alts = _entries(prog, label, world)
            found = _reached_ways(prog, found)
            merged = _with_brought(prog, [], world, local, found,
                                   _merged_resets(prog, found))
            tracked, state = _tracked(prog, label, [], world, local, merged)
            hub = _Hub(prog, f, i, label, event, [], tracked, world, local)
            hub.mode = "days"
            hub.classes = classes
            entries = _ways_in(prog, label, world)
            if entries[0][0] == "top":
                own, state = _tracked(prog, label, [], world, local, {})
                hub.tracked = tracked = tracked & own
            groups = _entry_states(prog, entries, tracked, set(tracked),
                                   state, world | local, [])
            hub.ways = len(groups)
            sends: list[tuple[tuple[str, Any], str]] = []
            firsts: list[str] = []
            for way, (one, ways, at_label) in enumerate(groups, 1):
                hub.way = way
                hub.entry = at_label
                hub.entered_at.append(at_label)
                hub.group_ways = ways
                first = simulation.run_dispatcher(hub, one)
                firsts.append(first)
                sends += [(w, first) for w in ways]
            if not hub.days_played:
                # The story leaves the loop at its first pass (item 9b).
                raise HubFail(PLAYS_NOTHING)
            _settle(hub, list(dict.fromkeys(firsts)))
            _check_copies(hub)
        except HubFail as why:
            del parsed.menus[menus_before:]
            record["kept"] = kept_reason(why, classes)
            parsed.hubs.append(record)
            records.append(record)
            done.add(label)
            continue
        bodies, placed = _bodies(hub)
        missing = _dangling(hub, bodies)
        if missing:
            del parsed.menus[menus_before:]
            record["kept"] = f"its layout leads to label {missing}, " \
                "which it does not write"
            parsed.hubs.append(record)
            records.append(record)
            done.add(label)
            continue
        _unreached(hub, parses, placed, {}, gates)
        _write(hub, sends, bodies)
        done |= world
        for name in hub.read_labels:
            if name in prog.labels:
                parsed = parses[prog.labels[name][0]][1]
                parsed.hub_labels.add(name)
                parsed.world_labels.add(name)
        prog = None
        for _rel, other in parses:
            other.reports[:] = [r for r in other.reports
                                if r.source not in hub.resolved]
        record.update({
            "layout": hub.layout,
            "rounds": 0,
            "decisions": len(hub.menu_events),
            "entries": len(sends),
            "labels": sorted(l for l in world | local if "~" not in l),
            "tracked": sorted(tracked),
            "dropped": [],
            "simulation": hub.sim.ledger(),
        })
        if hub.versions:
            record["versions"] = _versions_record(hub)
        entered = sorted({e for e in hub.entered_at if e != label})
        if entered:
            record["entersAt"] = entered
        parsed.hubs.append(record)
        records.append(record)
    return records


def _nested_tries(site: _Site, buttons: list[Button], tracked: set[str],
                  item7: set[str], reads: set[str], timer: Any
                  ) -> list[tuple[set[str], set[str]]]:
    """What a choice shown inside a block (docs/plan.md Phase 68 item 7c)
    follows, each try in turn, all laid out in the screen's place: the
    values every button sets, which no value before the screen decides,
    then none. Its buttons may not test a value the label or a button
    changes: the converter cannot tell it at the screen."""
    shown = sorted(item7 & reads)
    if shown:
        raise HubFail(f"it is shown inside an if arm or a menu choice, and "
                      f"its buttons test {shown[0]}, which the converter "
                      "cannot tell there")
    every = set() if timer is not None else {
        var for var in tracked
        if all(any(a.kind == "set" and a.target == var for a in b.actions)
               for b in buttons)}
    return [(every, set())] + ([(set(), set())] if every else [])


def _attempt(prog: _Prog, site: _Site, buttons: list[Button],
             tracked: set[str], checked: set[str],
             state: dict[str, Any], world: set[str], local: set[str],
             back: bool, base: str | None, timer: Any,
             mode: str = "auto", classes: dict[str, str] | None = None,
             others: list[_Site] | None = None,
             timers: dict[str, Any] | None = None,
             merged: dict[str, Any] | None = None,
             outside: list[_Site] | None = None
             ) -> tuple[Any, list[tuple[tuple[str, Any], str]], list[str]]:
    """One reading of a hub or choice following ``tracked`` and needing
    ``checked`` at its ways in: (the hub, where each way in is sent, the
    first labels); (None, [], []) for a choice with one way out. Played
    by story day, a hub's world holds its ``others`` screens too
    (docs/plan.md Phase 68 item 9b), their buttons' values followed
    (``merged`` the values set before its ways in)."""
    f, at, label, event = site.f, site.at, site.label, site.event
    screen = event.flow.target or ""
    hub = _Hub(prog, f, at, label, event, buttons, tracked, world, local)
    hub.set_site(site)
    shown: list[_Site] = []
    if mode == "days" and (others or outside):
        hub.add_sites(others or [], timers or {})
        # The world's screen shown where the story first comes to it,
        # outside the loop (the map at the prologue's end): a way in
        # (docs/plan.md Phase 68 item 9b).
        shown = [s for s in outside or []
                 if f"screen {s.event.flow.target}" in hub.site_buttons]
        if hub.at_sites():
            tracked, state = _tracked(prog, label, hub.all_buttons(), world,
                                      local, merged or {})
            hub.tracked = tracked
            checked = set(tracked)
    hub.base = base
    hub.mode = mode
    hub.classes = classes or {}
    hub.choice = not back
    if hub.choice:
        hub.layout = "choice"
    if timer is not None:
        hub.timer = replace(timer, screen=screen)
    sends: list[tuple[tuple[str, Any], str]] = []
    firsts: list[str] = []
    if hub.choice and not checked:
        # One state wherever the story comes from: the decision takes the
        # screen's place in its label, which stays the game's own.
        if timer is not None:
            buttons.append(_timer_button(timer, prog, state, tracked,
                                         len(buttons)))
        if site.nest:
            # Inside a block: what is read just before it there (_Site).
            before = site.before
        else:
            events = prog.parses[f][1].events
            top = prog.labels[label][1] if prog.labels[label][0] == f \
                else 0
            before = events[top + 1:at]
        hub.said = _prompt_line([e for e in before if e.kind != "wait"])
        first = hub.node(state, frozenset())
        firsts.append(first)
        sends.append((("at", site), first))
    else:
        try:
            entries = _ways_in(prog, label, world, shown)
            hub.shown = shown
            if entries[0][0] == "top":
                # Ren'Py enters it: the values as the script defaults
                # them.
                own, state = _tracked(prog, label, hub.all_buttons(), world,
                                      local, {})
                hub.tracked = tracked = tracked & own
                checked = checked & own
            groups = _entry_states(prog, entries, tracked, checked, state,
                                   world | local, hub.all_buttons())
            if timer is not None:
                buttons.append(_timer_button(timer, prog, groups[0][0],
                                             tracked, len(buttons)))
        except HubFail as why:
            raise _before(why) from None
        hub.ways = len(groups)
        for way, (one, ways, at_label) in enumerate(groups, 1):
            hub.way = way
            hub.entry = at_label
            hub.entered_at.append(at_label)
            hub.group_ways = ways
            first = hub.lay_out(one)
            firsts.append(first)
            sends += [(way, first) for way in ways]
        if hub.layout == "days" and not hub.days_played:
            raise HubFail(PLAYS_NOTHING)
    if hub.choice and not hub.menu_events:
        return None, [], []
    _settle(hub, list(dict.fromkeys(firsts)))
    _check_copies(hub)
    return hub, sends, firsts


def _never_returns(prog: _Prog, label: str | None) -> bool:
    """Whether label ``label`` leaves by a jump before any `return`:
    its statements, and those of the labels it falls into, reach a
    literal `jump` with no `return` (in any block) on the way. Such a
    `call` never comes back to its caller (docs/plan.md Phase 68 item
    7b)."""
    seen: set[str] = set()
    while label is not None and label in prog.labels and label not in seen:
        seen.add(label)
        f, i = prog.labels[label]
        events = prog.parses[f][1].events
        label = None
        for event in events[i + 1:]:
            if event.kind == "label":
                label = event.name
                break
            if _may_return(event):
                return False
            if event.kind == "jump":
                return bool(event.flow and event.flow.target)
        else:
            return False
    return False


def _may_return(event: Event) -> bool:
    """Whether a statement returns, or holds a block that may."""
    if event.kind == "return":
        return True
    flow = event.flow
    if event.kind != "fork" or flow is None:
        return False
    if any(any(_may_return(e) for e in body) for body in flow.bodies):
        return True

    def steps(alternatives: list[list[FlowStep]]) -> bool:
        return any(step.kind == "return" or steps(step.alternatives)
                   for alt in alternatives for step in alt)
    return steps(flow.alternatives)


def _literal_targets(prog: _Prog, screen: str) -> list[str]:
    """The labels a screen's literal `Jump` and `Call` actions name (the
    screens it `use`s too), each action once: what the walk reads one
    after another."""
    seen: set[str] = set()
    todo = [screen]
    out: list[str] = []
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        for step in prog.screens.get(name, []):
            if step.target:
                out.append(step.target)
        for _rel, parsed in prog.parses:
            if name in parsed.screens:
                todo += parsed.screens[name][1]
                break
    return out


# --------------------------------------------------------------------------
# Copies
# --------------------------------------------------------------------------

def _said(refs: list[tuple[Any, ...]]) -> Event | None:
    """The say line a hub's arrival shows just before its screen (only
    pictures, sound, `with`, pauses and `$` lines after it), a choice's
    prompt (parser._prompt_line); None when there is none."""
    tail: list[Event] = []
    for ref in refs:
        tail = tail + [ref[1]] if ref[0] == "event" else []
    return _prompt_line([e for e in tail if e.kind != "wait"])


def _stored_in(bodies: list[list[Event]]) -> set[str]:
    out: set[str] = set()
    for body in bodies:
        for event in body:
            if event.kind in ("set", "assign"):
                out |= stored_names(event.text or "")
            if event.kind == "fork" and event.flow is not None:
                out |= _stored_in(event.flow.bodies)
    return out


# Where a run goes on after a menu every choice of which leaves the world
# (_Hub._leaving_fork): nowhere, the run ends there.
_LEAVES = object()


def _choice_jump(body: list[Event]) -> tuple[int, str] | None | bool:
    """How a menu choice's block moves (_Hub._leaving_fork): (its index,
    the label) for a block that ends in a literal `jump`, None for one
    that does not move, False for any other move (a call, a return, a
    screen, a computed jump, a move inside a block of its own)."""
    for k, event in enumerate(body):
        if event.kind == "jump":
            target = event.flow.target if event.flow else None
            return (k, target) if target else False
        if event.kind in ("call", "return", "screen"):
            return False
        if event.kind == "fork" and _moves([[event]]):
            return False
    return None


def _moves(bodies: list[list[Event]]) -> bool:
    for body in bodies:
        for event in body:
            if event.kind in ("jump", "call", "return", "screen"):
                return True
            if event.kind == "fork" and event.flow is not None and (
                    any(s.kind in ("jump", "call", "return")
                        for steps in event.flow.alternatives
                        for s in steps)
                    or _moves(event.flow.bodies)):
                return True
    return False


def _dialogue_keys(events: list[Event]) -> list[str]:
    out: list[str] = []
    for event in events:
        if event.kind == "dialogue" and event.phrase is None:
            out.append(say_key(event.source, event.paragraph))
        if event.kind == "fork" and event.flow is not None:
            for body in event.flow.bodies:
                out += _dialogue_keys(body)
    return out


def copy_fork(event: Event, source: FileParse, into: FileParse,
              parent: MenuRecord | None = None, parent_choice: int = -1
              ) -> Event:
    """A menu or chain fork copied into ``into``'s menus, with its blocks;
    the original record's assignments now name the copy (the walk does
    not reach the original)."""
    flow = event.flow
    record = source.menus[flow.menu]
    new = copy.copy(record)
    for name in ("choices", "whole_choices", "choice_sources",
                 "choice_tests", "choice_arguments", "choice_phrases",
                 "route_labels", "passed"):
        setattr(new, name, list(getattr(record, name)))
    new.assignments = [list(a) for a in record.assignments]
    new.assignment_sources = [list(a) for a in record.assignment_sources]
    record.assignment_sources = [[] for _ in record.assignment_sources]
    new.parent_menu = parent
    new.parent_choice = parent_choice
    index = len(into.menus)
    into.menus.append(new)
    bodies = [[_copy_event(e, source, into, new, k) for e in body]
              for k, body in enumerate(flow.bodies)]
    step = FlowStep("fork", flow.source, flow.statement, menu=index,
                    bodies=bodies, heads=list(flow.heads), bare=flow.bare)
    if record.condition is not None:
        cond = copy.copy(record.condition)
        for name in ("tests", "heads", "sources", "written"):
            setattr(cond, name, list(getattr(record.condition, name)))
        cond.step, cond.record = step, new
        new.condition = cond
    out = copy.copy(event)
    out.flow = step
    return out


def _copy_event(event: Event, source: FileParse, into: FileParse,
                parent: MenuRecord, k: int) -> Event:
    if event.kind == "fork" and event.flow is not None \
            and event.flow.menu is not None:
        return copy_fork(event, source, into, parent, k)
    return copy.copy(event)


def _flow_event(kind: str, near: Event, target: str | None = None) -> Event:
    step = FlowStep(kind, near.source, f"{kind} {target or ''}".strip(),
                    target)
    return Event(kind, near.source, text=step.statement, flow=step)


def _jump_event(target: str, near: Event) -> Event:
    return _flow_event("jump", near, target)
