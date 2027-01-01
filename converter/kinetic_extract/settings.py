"""Settings settled before the walk (docs/plan.md Phase 68 item 12;
docs/extracting.md, "Settings, galleries and save migration").

A game's settings look like story state to a static walk: content
toggles (blood, sharing, rougher options), persistent data kept across
playthroughs, and the platform a build runs on. They are no decisions of
the reader's story, so the converter settles each to one value before
the walk, and an `if` chain of label flow that tests one is read as the
story runs it with that value (parser._fold_runtime): the arm taken is
read in line, the others are left out and their lines classed `setting`
in the coverage report (kinetic_extract.coverage).

- **Persistent fields** (`persistent.NAME`) a test of label flow reads:
  - the hints file's `settings` value, when it gives one;
  - a **toggle**, a field a screen sets (an options screen's
    `ToggleField`, `SetField` or `ToggleVariable`) to literal values,
    which the story writes, if at all, only in a menu's choices (its own
    "show everything?" question): all content on, the value with which
    the chains testing it show the most say lines, theirs and those
    their jumps lead to (ties: the value the story writes first, else
    the default); the default is no value when the story's menu sets it;
  - a field nothing sets but its `default` (or nothing at all): that
    value, a first playthrough's (None without a `default`, as Ren'Py's
    persistent fields are), unless with it a chain always takes an arm
    that leaves and with the other truth value none does (an
    **edition** flag a patron build or a code sets: the fullest
    edition); none when Python sets persistent fields by a
    computed name somewhere (`setattr(persistent, name, ...)`);
  - a field the story sets otherwise (`renpy.input`, `+= 1`, a copy of
    another value, an unlock outside a menu), or that only the story's
    menus set (a choice kept in persistent data), is not settled unless
    every value it takes is one.
  Writes in Ren'Py's `after_load` label (save migration) and in labels
  only a gallery replays do not count.
- **The platform**: `renpy.variant(...)` is true for the variants a
  desktop build has ("pc", "large"), false for any other.
- **Ren'Py's own state, in an `if` chain** (ENGINE; docs/plan.md Phase 69
  item 7): the developer's tools are off, the platform is a Windows
  desktop's, the version the newest, what the reader keeps in Ren'Py's
  preferences (language, text size, sound) as a new install has it. A part
  of a test that names no value at all (`if False:`, `x == 1 or 2`) is
  what Python makes of it.

``mentions`` tells whether a test names a settled value and ``fold``
reads one with them (as conditions.fold_replay reads `_in_replay`).
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Callable, Iterable

from . import challenges, conditions

# Ren'Py's variants a desktop build reports (renpy.variant).
DESKTOP_VARIANTS = frozenset({"pc", "large"})
# Labels Ren'Py runs after a load: what they set repairs old saves
# (scenes and coverage read them here).
MIGRATION_LABELS = frozenset({"after_load"})

# A persistent field read whole (not `persistent.lore.read`, a field of
# an object the walk cannot know, nor a call or an item of it).
_PERSISTENT_RE = re.compile(
    r"(?<![\w.])(?:store\.)?persistent\.([A-Za-z_]\w*)(?!\w)(?!\s*[.\[(])")
_VARIANT_RE = re.compile(r"(?<![\w.])renpy\.variant\s*\(")
# A screen action setting a persistent field: `ToggleField(persistent,
# "name")`, `SetField(persistent, "name", value)`, and the variable
# forms on "persistent.name".
_FIELD_ACTION_RE = re.compile(
    r"""\b(Toggle|Set)Field\s*\(\s*(?:store\.)?persistent\s*,\s*"""
    r"""["']([A-Za-z_]\w*)["']\s*(?:,\s*([^,()]+?))?\s*[,)]""")
_VARIABLE_ACTION_RE = re.compile(
    r"""\b(Toggle|Set)Variable\s*\(\s*["'](?:store\.)?persistent\."""
    r"""([A-Za-z_]\w*)["']\s*(?:,\s*([^,()]+?))?\s*[,)]""")

_DYNAMIC_RE = re.compile(
    r"""\bsetattr\s*\(\s*(?:store\.)?persistent\s*,\s*[^\s"']|"""
    r"""\bpersistent\.__dict__|\bvars\s*\(\s*(?:store\.)?persistent\s*\)""")

# The attributes of `renpy.version_tuple` a test reads: a Ren'Py newer than
# any the game asks for.
_VERSION = (8, 999, 0)

TOGGLE = "toggle"
CONSTANT = "constant"
EDITION = "edition"
HINTS = "hints"
MENU = "menu"


@dataclass(frozen=True)
class Setting:
    """One settled value: the dotted name a test reads, its value, the
    kind of setting (TOGGLE, CONSTANT, HINTS, MENU) and why, in words."""

    name: str
    value: Any
    kind: str
    why: str


def _engine() -> dict[str, Setting]:
    """Ren'Py's own state as a reader of the folder has it, by the name an
    `if` chain reads it by (module docstring)."""
    out: dict[str, Setting] = {}
    for names, value, why in (
            (("config.developer", "config.debug", "config.console"), False,
             "the developer's tools, off in a game's release"),
            (("main_menu", "config.skipping"), False,
             "false while the story is read"),
            (("_in_replay",), None,
             "no replay is playing while the story is read"),
            (("renpy.windows", "renpy.pc"), True,
             "the platform a Windows desktop's"),
            (("renpy.macintosh", "renpy.linux", "renpy.android",
              "renpy.ios", "renpy.mobile", "renpy.emscripten"), False,
             "the platform a Windows desktop's"),
            (("renpy.version_tuple",), _VERSION,
             "the newest Ren'Py's version"),
            (("preferences.language",), None,
             "the game's own language"),
            (("preferences.text_cps",), 0,
             "the reader's preferences as a new install has them"),
            (("preferences.font_size",), 1.0,
             "the reader's preferences as a new install has them"),
            (("preferences.afm_enable", "preferences.self_voicing",
              "preferences.fullscreen", "preferences.skip_unseen"), False,
             "the reader's preferences as a new install has them")):
        for name in names:
            out[name] = Setting(name, value, CONSTANT, why)
            if name.startswith("preferences."):
                out["_" + name] = Setting("_" + name, value, CONSTANT, why)
    return out


ENGINE = _engine()
_ENGINE_RE = re.compile(
    r"(?<![\w.])(?:store\.)?(?:renpy\.(?=config\.))?("
    + "|".join(map(re.escape, sorted(ENGINE, key=len, reverse=True)))
    + r")(?![\w.(])")
# What a call of the reader's preferences for sound answers.
_SOUND = {"get_volume": 1.0, "get_mute": False}
_SOUND_RE = re.compile(r"(?<![\w.])_?preferences\.(get_volume|get_mute)\s*\(")


def for_chains(settled: dict[str, Setting]) -> dict[str, Setting]:
    """``settled`` with Ren'Py's own state (ENGINE), as an `if` chain is
    read by."""
    return {**ENGINE, **settled}


class _Unsettled:
    def __repr__(self) -> str:
        return "UNSETTLED"


UNSETTLED: Any = _Unsettled()


def literal_text(text: str) -> Any:
    """The plain value a written value is (`True`, `"daughter"`), with
    `_("x")`, `__("x")` and `renpy.translate_string("x", ...)` read as
    their text; UNSETTLED for anything else."""
    try:
        node = ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return UNSETTLED
    return _literal(node)


def _literal(node: ast.AST) -> Any:
    if isinstance(node, ast.Call):
        func = _dotted(node.func)
        if func in ("_", "__", "renpy.translate_string") and node.args:
            return _literal(node.args[0])
        return UNSETTLED
    try:
        value = ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        return UNSETTLED
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return UNSETTLED


def _dotted(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        head = _dotted(node.value)
        return None if head is None else f"{head}.{node.attr}"
    return None


def _persistent_name(node: ast.AST) -> str | None:
    """`persistent.NAME` (or `store.persistent.NAME`) as that dotted
    name, else None."""
    dotted = _dotted(node)
    if dotted is None:
        return None
    if dotted.startswith("store."):
        dotted = dotted[len("store."):]
    parts = dotted.split(".")
    if len(parts) == 2 and parts[0] == "persistent":
        return dotted
    return None


def _setting_name(node: ast.AST) -> str | None:
    """The dotted name ``node`` reads a setting by (a persistent field, or
    one of ENGINE), else None."""
    dotted = _dotted(node)
    if dotted is None:
        return None
    m = _ENGINE_RE.fullmatch(dotted)
    return m[1] if m else _persistent_name(node)


def tested_names(text: str) -> set[str]:
    """The persistent fields a test names (`persistent.NAME`)."""
    return {f"persistent.{m.group(1)}" for m in _PERSISTENT_RE.finditer(text)}


def engine_names(text: str) -> list[str]:
    """What a test reads of Ren'Py's own state (ENGINE), in order."""
    return list(dict.fromkeys(m[1] for m in _ENGINE_RE.finditer(text)))


@lru_cache(maxsize=None)
def _fixed(text: str) -> bool:
    """Whether a part of a test an `and`, `or` or `not` weighs names no
    value (`False`, `1 == 2`, the `2` of `x == 1 or 2`)."""
    if not _MAY_BE_FIXED_RE.search(text):
        return False
    try:
        node = ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return False
    todo = [node]
    while todo:
        node = todo.pop()
        if isinstance(node, ast.BoolOp):
            todo += node.values
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            todo.append(node.operand)
        elif _constant(node):
            return True
    return False


# A test that may hold a part naming no value: one with a literal.
_MAY_BE_FIXED_RE = re.compile(r"\b(?:True|False|None|\d)|[\"']")


_FIXED_NODES = (ast.Constant, ast.Compare, ast.BoolOp, ast.UnaryOp, ast.Tuple,
                ast.List, ast.cmpop, ast.boolop, ast.unaryop, ast.Load)


def _constant(node: ast.AST) -> bool:
    """Whether ``node`` is made of literals and tests of them alone."""
    return all(isinstance(n, _FIXED_NODES) for n in ast.walk(node))


def mentions(text: str, settled: dict[str, Setting]) -> bool:
    """Whether a test names a settled value or the platform; with
    Ren'Py's own state among them (for_chains), any of it, or a part that
    names no value."""
    if _VARIANT_RE.search(text):
        return True
    if "config.developer" in settled and (
            _ENGINE_RE.search(text) or _SOUND_RE.search(text)
            or _fixed(text)):
        return True
    return any(name in settled for name in tested_names(text))


def fold(text: str, settled: dict[str, Setting]) -> bool | str | None:
    """A test read with the settled values: True or False when they
    decide it, else the rest of the test, the part that still decides
    it, as Python (`persistent.gore and met` with gore True is `met`).
    None when the test does not name one, is not Python, or names one
    where its value alone does not decide the part (`f(persistent.x)`,
    a field compared with a value the story sets)."""
    if not mentions(text, settled):
        return None
    try:
        node = ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    got = _truth(node, settled)
    if got is None:
        return None
    if isinstance(got, bool):
        return got
    rest = conditions._kept_text(got, text.strip())
    return None if mentions(rest, settled) else rest


def _value(node: ast.AST, settled: dict[str, Setting]) -> Any:
    """``node``'s value when the settled values give it (a settled field,
    a literal, `renpy.variant(...)`, a translated text), else
    UNSETTLED."""
    name = _setting_name(node)
    if name is not None:
        one = settled.get(name)
        return one.value if one is not None else UNSETTLED
    if isinstance(node, ast.Subscript) \
            and _setting_name(node.value) == "renpy.version_tuple":
        at = _literal(node.slice)
        return _VERSION[at] if at in (0, 1, 2) else UNSETTLED
    if isinstance(node, ast.Tuple):
        parts = tuple(map(_literal, node.elts))
        return UNSETTLED if UNSETTLED in parts else parts
    if isinstance(node, ast.Call) and (
            called := (_dotted(node.func) or "").lstrip("_")
            .partition("."))[0] == "preferences" and called[2] in _SOUND:
        return _SOUND[called[2]]
    if isinstance(node, ast.Call) and _dotted(node.func) == "renpy.variant" \
            and len(node.args) == 1 and not node.keywords:
        arg = node.args[0]
        names = _literal(arg) if not isinstance(arg, (ast.List, ast.Tuple)) \
            else [_literal(e) for e in arg.elts]
        names = names if isinstance(names, list) else [names]
        if any(not isinstance(n, str) for n in names):
            return UNSETTLED
        return any(n in DESKTOP_VARIANTS for n in names)
    return _literal(node)


def _names_settled(node: ast.AST, settled: dict[str, Setting]) -> bool:
    for n in ast.walk(node):
        if _setting_name(n) in settled:
            return True
        if isinstance(n, ast.Call) and _dotted(n.func) in _SETTING_CALLS:
            return True
    return False


_SETTING_CALLS = frozenset(
    {"renpy.variant"} | {f"{held}.{name}" for name in _SOUND
                         for held in ("preferences", "_preferences")})


_COMPARE: dict[type, Callable[[Any, Any], bool]] = {
    ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b,
    ast.Is: lambda a, b: a is b, ast.IsNot: lambda a, b: a is not b,
    ast.Lt: lambda a, b: a < b, ast.LtE: lambda a, b: a <= b,
    ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
    ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b}


def _truth(node: ast.AST, settled: dict[str, Setting]
           ) -> bool | ast.AST | None:
    """``node`` read for its truth with the settled values: a bool when
    they decide it, else the node that still does (``node`` itself when
    it names none), None when one stands where its value alone does not
    decide (conditions._fold_truth's rule)."""
    if not _names_settled(node, settled):
        if "config.developer" not in settled:
            return node
        if _constant(node):
            try:
                return bool(eval(compile(  # literals alone
                    ast.Expression(node), "<test>", "eval"),
                    {"__builtins__": {}}))
            except Exception:  # noqa: BLE001 - `1 < "a"` and the like
                return node
        if not isinstance(node, ast.BoolOp) and not (
                isinstance(node, ast.UnaryOp)
                and isinstance(node.op, ast.Not)):
            return node
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        inner = _truth(node.operand, settled)
        if inner is None or isinstance(inner, bool):
            return None if inner is None else not inner
        return ast.UnaryOp(ast.Not(), inner)
    if isinstance(node, ast.BoolOp):
        decides = isinstance(node.op, ast.Or)
        rest: list[ast.AST] = []
        for part in node.values:
            got = _truth(part, settled)
            if got is None:
                return None
            if got is decides:
                return decides
            if not isinstance(got, bool):
                rest.append(got)
        if not rest:
            return not decides
        return rest[0] if len(rest) == 1 else ast.BoolOp(node.op, rest)
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        left = _value(node.left, settled)
        right = node.comparators[0]
        if isinstance(right, (ast.Tuple, ast.List, ast.Set)) \
                and isinstance(node.ops[0], (ast.In, ast.NotIn)):
            items = [_value(e, settled) for e in right.elts]
            right_value: Any = (UNSETTLED if any(i is UNSETTLED
                                                 for i in items)
                                else tuple(items))
        else:
            right_value = _value(right, settled)
        compare = _COMPARE.get(type(node.ops[0]))
        if left is UNSETTLED or right_value is UNSETTLED or compare is None:
            return None
        try:
            return bool(compare(left, right_value))
        except TypeError:
            # Ren'Py's Python 2 compared None and numbers; a test that
            # cannot run in Python 3 is not settled here.
            return None
    value = _value(node, settled)
    if value is UNSETTLED:
        return None
    return bool(value)


# --------------------------------------------------------------------------
# Settling the project's settings
# --------------------------------------------------------------------------


def _screen_writes(lines: Iterable[str]) -> dict[str, list[Any]]:
    """Each persistent field a screen action sets, with the values it may
    take (a toggle both truths, a `SetField` its literal value)."""
    out: dict[str, list[Any]] = {}
    for line in lines:
        if "persistent" not in line:
            continue
        for m in list(_FIELD_ACTION_RE.finditer(line)) \
                + list(_VARIABLE_ACTION_RE.finditer(line)):
            kind, name, value = m.groups()
            values = out.setdefault(f"persistent.{name}", [])
            if kind == "Toggle":
                values += [True, False]
            else:
                values.append(literal_text(value) if value else UNSETTLED)
    return out


def settle(lines_of: list[tuple[str, list[str]]],
           variables: dict[str, list[conditions.Assignment]],
           attribute_sets: list[conditions.Assignment],
           chains: list[tuple[str, Any]],
           hints: dict[str, Any] | None = None,
           gallery: frozenset[str] = frozenset(),
           picked: frozenset[str] = frozenset(),
           graph: Callable[[], dict[str, tuple[int, set[str]]]] | None
           = None) -> dict[str, Setting]:
    """The settled value of each persistent field the chains of label
    flow test (module docstring): ``lines_of`` the project's lines by
    file, ``variables`` its assignments by variable (the `default`s),
    ``attribute_sets`` every dotted name set (parser.
    _scan_attribute_sets), ``chains`` each chain of label flow with its
    file (parser.flow_chains), ``hints`` the hints file's `settings` and
    ``gallery`` the labels only a gallery replays, whose writes do not
    count, ``picked`` the sources of the lines a menu's choice runs
    directly (parser.choice_lines). A content toggle is a field a screen
    sets (an options screen) that the story writes, if at all, only in
    a menu's choices (its own "show everything?" question); a field the
    story writes elsewhere (an unlock, a seen mark) changes as the story
    goes, and one only the story's menus set is a choice the story keeps
    in persistent data: neither is settled unless every value it takes
    is one; ``graph`` makes the project's label graph (parser.label_graph),
    by which a toggle's arms are weighed with the lines their jumps lead
    to."""
    hints = hints or {}
    tested: set[str] = set()
    for _rel, chain in chains:
        for test, _says, _leaves, _to in chain.arms:
            if test is not None:
                tested |= tested_names(test)
    tested |= {name for name in hints if name.startswith("persistent.")}
    if not tested:
        return {}
    screen = _screen_writes(line for _rel, lines in lines_of
                            for line in lines)
    # A field Python may set by a computed name holds what the scripts do
    # not say: one nothing sets by name is not settled then.
    dynamic = any(_DYNAMIC_RE.search(line) for _rel, lines in lines_of
                  for line in lines if "persistent" in line)
    story: dict[str, list[Any]] = {}
    # A field the story also writes outside a menu's choices.
    flowing: set[str] = set()
    for a in attribute_sets:
        if a.var not in tested or a.op == "screen":
            continue
        if a.scope in MIGRATION_LABELS or a.scope in gallery:
            continue
        value = literal_text(a.value) if a.op == "=" else UNSETTLED
        story.setdefault(a.var, []).append(value)
        if a.source not in picked:
            flowing.add(a.var)
    out: dict[str, Setting] = {}
    reach = _Reach(graph)
    menus = challenges.menu_settings(
        lines_of, lambda test, name, value: _truth_with(test, name, value),
        tested_names)
    for name in sorted(tested):
        if name in hints:
            out[name] = Setting(name, hints[name], HINTS,
                                "the hints file's setting")
            continue
        if name in menus:
            out[name] = Setting(
                name, menus[name], MENU,
                "with it the game shows a menu of a challenge's outcomes "
                "instead of the challenge")
            continue
        defaults = [a for a in variables.get(name, [])
                    if a.op in ("default", "define")]
        default = (literal_text(defaults[-1].value) if defaults else None)
        written = story.get(name, []) + screen.get(name, [])
        if any(v is UNSETTLED for v in written) or default is UNSETTLED \
                and written:
            continue  # persistent data the story computes
        if not written:
            if default is UNSETTLED or dynamic:
                continue
            # Nothing in the scripts sets it: a first playthrough's
            # value, unless with it a chain leaves past content another
            # value goes on to (an edition flag a patron build or a
            # code sets: the fullest edition). Counting what each arm
            # reaches would not do: the notice's `jump` goes back to
            # a hub that reaches the whole story.
            fullest = Setting(name, default, CONSTANT, "")
            if _gated(name, default, chains, out):
                fullest = next(
                    (Setting(name, v, EDITION, "") for v in (True, False)
                     if v != default and not _gated(name, v, chains, out)),
                    fullest)
            out[name] = Setting(
                name, default, CONSTANT,
                "persistent data nothing sets: a first playthrough's "
                "value" if defaults else "persistent data nothing sets: "
                "None, a first playthrough's value") \
                if fullest.value == default else Setting(
                name, fullest.value, EDITION,
                f"an edition flag nothing in the scripts sets: the "
                f"fullest edition, {fullest.value!r}, with which no "
                f"chain on it leaves as with {default!r}")
            continue
        # A toggle the story's own menu sets is read after that menu:
        # its values are the menu's (the default only before it).
        candidates = list(dict.fromkeys(
            written if story.get(name) or default is UNSETTLED
            else [default, *written]))
        if name in flowing or name not in screen:
            # Moved as the story goes, or a choice the story keeps in
            # persistent data (no options screen sets it): no setting.
            every = list(dict.fromkeys(
                written if default is UNSETTLED else [default, *written]))
            if len(every) == 1:
                out[name] = Setting(
                    name, every[0], CONSTANT,
                    "persistent data the story sets only to the value "
                    "it starts with")
            continue  # persistent data the story moves as it goes
        firsts = story.get(name, [])
        tie = firsts[0] if firsts else (default if default is not UNSETTLED
                                        else candidates[0])
        out[name] = _content_on(name, candidates, tie, chains, out, reach)
    return out


def _truth_with(test: str, name: str, value: Any) -> bool | None:
    """What ``test`` is with the setting ``name`` of ``value``, None when
    that alone does not say."""
    got = fold(test, {name: Setting(name, value, MENU, "")})
    return got if isinstance(got, bool) else None


def _gated(name: str, value: Any, chains: list[tuple[str, Any]],
           settled: dict[str, Setting]) -> bool:
    """Whether with ``value`` a chain testing ``name`` always takes an arm
    that leaves (a `jump` or `return`): content held back, as a public
    build holds back a patron's scenes."""
    trial = {**settled, name: Setting(name, value, CONSTANT, "")}
    for _rel, chain in chains:
        if not any(t is not None and name in tested_names(t)
                   for t, _n, _l, _to in chain.arms):
            continue
        for test, _says, leaves, _to in chain.arms:
            got = True if test is None else (
                fold(test, trial) if mentions(test, trial) else None)
            if got is True:
                if leaves:
                    return True
                break
            if got is not False:
                break
    return False


class _Reach:
    """The say lines a jump to a label leads to: the label's and those of
    every label its flow may go to (parser.label_graph), each label
    once; none when that flow comes back to the label the chain is in
    (a gate the reader passes again once it is set, a hub that reaches
    the whole story); memoised."""

    def __init__(self, graph: Callable[[], dict[str, tuple[int, set[str]]]]
                 | None) -> None:
        self._make = graph
        self._graph: dict[str, tuple[int, set[str]]] | None = None
        self._memo: dict[tuple[str, str | None], int] = {}

    def __call__(self, target: str | None, banned: str | None) -> int:
        if target is None or self._make is None or target == banned:
            return 0
        key = (target, banned)
        if key not in self._memo:
            if self._graph is None:
                self._graph = self._make()
            seen = {target}
            todo = [target]
            total = 0
            back = False
            while todo:
                says, nexts = self._graph.get(todo.pop(), (0, set()))
                total += says
                back = back or banned in nexts
                for n in nexts:
                    if n not in seen and n != banned:
                        seen.add(n)
                        todo.append(n)
            self._memo[key] = 0 if back else total
        return self._memo[key]


def _content_on(name: str, candidates: list[Any], tie: Any,
                chains: list[tuple[str, Any]],
                settled: dict[str, Setting],
                reach: Callable[[str | None, str | None], int]
                = lambda _t, _b: 0) -> Setting:
    """A toggle settled with all content on: the candidate value with
    which the chains testing it show the most say lines, theirs and those
    their jumps lead to (shown_lines; the other settled values as they
    are), ``tie`` among equals."""
    scores: dict[int, int] = {}
    for k, value in enumerate(candidates):
        trial = {**settled, name: Setting(name, value, TOGGLE, "")}
        total = 0
        for _rel, chain in chains:
            if not any(t is not None and name in tested_names(t)
                       for t, _n, _l, _to in chain.arms):
                continue
            total += shown_lines(chain, trial, reach)
        scores[k] = total
    best = max(scores.values()) if scores else 0
    tops = [candidates[k] for k, s in scores.items() if s == best]
    value = tie if tie in tops else tops[0]
    shown = ", ".join(repr(c) for c in candidates)
    return Setting(name, value, TOGGLE,
                   f"a content toggle ({shown}): all content on, the "
                   f"value whose arms show the most lines")


def shown_lines(chain: Any, settled: dict[str, Setting],
                reach: Callable[[str | None, str | None], int]
                = lambda _t, _b: 0) -> int:
    """The say lines a chain (parser.FlowChain) may show with ``settled``:
    those of each arm its test does not rule out, up to the first arm
    always taken (an `else`, or a test the values make true), with what
    an arm's `jump` leads to (``reach``), and the lines after it, and
    what a `jump` there leads to, when one of those arms goes on, or when
    no arm is always taken."""
    possible: list[tuple[int, bool, str | None]] = []
    always = False
    for test, says, leaves, target in chain.arms:
        got = True if test is None else (
            fold(test, settled) if mentions(test, settled) else None)
        if got is False:
            continue
        possible.append((says, leaves, target))  # taken, or may be
        if got is True:
            always = True
            break
    goes_on = not always or any(not leaves for _s, leaves, _t in possible)
    total = sum(says + reach(target, chain.label)
                for says, _l, target in possible)
    if goes_on:
        total += chain.after + reach(chain.after_target, chain.label)
    return total


# How many places a setting's ledger record lists.
PLACES_LISTED = 20


def ledger(parses: list[tuple[str, Any]], prefix: str = ""
           ) -> list[dict[str, Any]]:
    """The build ledger's `settings` for one project (docs/plan.md Phase
    68 item 13): each settled setting its chains or menus read, its
    value, kind and why, and what it hid: the say lines left out for it
    (``lines``) and the places it changed (``places``: each arm, choice
    or menu, with what the fold did), by the parse's notes. A line is
    the setting's when the innermost block holding it is a place a note
    names that setting (an `elif` or `else` arm counted as its chain's
    `if`)."""
    if not parses:
        return []
    settled: dict[str, Setting] = getattr(parses[0][1], "settled", None) \
        or {}
    if not settled:
        return []
    names = sorted(settled, key=len, reverse=True)
    words = {name: re.compile(rf"(?<![\w.]){re.escape(name)} is ")
             for name in names}
    hid: dict[str, dict[str, Any]] = {
        name: {"lines": 0, "places": []} for name in settled}
    for _rel, parsed in parses:
        named: dict[int, list[str]] = {}
        for report in parsed.reports:
            reason = report.reason
            if "setting" not in reason and "disabled" not in reason:
                continue
            found = [n for n in names if words[n].search(reason)]
            if not found:
                continue
            line = int(report.source.rsplit(":", 1)[1])
            named[line] = found
            for name in found:
                places = hid[name]["places"]
                if len(places) < PLACES_LISTED:
                    places.append({"source": prefix + report.source,
                                   "statement": report.statement,
                                   "what": reason.split(":", 1)[0]})
        heads = getattr(parsed, "arm_heads", {}) or {}
        for say in parsed.say_lines:
            if not say.setting_only:
                continue
            for block in reversed(say.blocks):
                found = named.get(block) or named.get(heads.get(block, -1))
                if found:
                    for name in found:
                        hid[name]["lines"] += 1
                    break
    out = []
    for name in sorted(settled):
        one = settled[name]
        if not hid[name]["places"] and one.kind == CONSTANT:
            continue
        out.append({"name": name, "value": one.value, "kind": one.kind,
                    "why": one.why, "hid": hid[name]["lines"],
                    "places": hid[name]["places"]})
    return out
