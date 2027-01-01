"""Challenges and their outcomes (docs/plan.md Phase 69 item 10;
docs/extracting.md, "Challenges").

A challenge is a `call screen` the reader plays (a lock to pick, a race
against a bar): its screen gives back what a timer, a test or a game drawn
in Python decides, not what a button says (``played``). Its caller, or a
label wrapping it, tests the result and reads one scene or another: a
decision, whose routes are the outcomes. Kinetic has no skill, so the
reader says how it went.

- ``place``, before the labels called again are copied: a result first
  tested after something else is shown gets its decision at the challenge;
  ``keep_placed`` takes out again one no later test follows. A label that
  jumps to a label its call hands it has those jumps marked (``handed``),
  and ``hand_over``, after the copies, gives each copy its call's.
- ``mark``, before the chains are worded: the chain that first reads a
  challenge's result gets its words: the texts the call passes for success,
  failure and the caption, by its parameters' names, else the converter's
  own (a score keeps its test's words). ``say`` puts them in place.
- ``menu_settings``: the settings with which a game shows a menu of the
  outcomes instead of the challenge.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Iterable

from . import conditions

# What a value, or the name of a parameter or variable, says of the outcome,
# by the words it is made of.
WON = frozenset({
    "win", "wins", "won", "success", "succeed", "succeeded", "successful",
    "pass", "passed", "victory", "solved", "good", "beat", "cleared",
    "complete", "completed", "fixed"})
LOST = frozenset({
    "lose", "loses", "lost", "loss", "fail", "fails", "failed", "failure",
    "defeat", "defeated", "bad", "miss", "missed", "timeout"})
_CAPTION = frozenset({
    "title", "prompt", "caption", "question", "goal", "task", "message",
    "instruction", "instructions", "challenge"})
WON_WORDS = ("challenge", "won")
LOST_WORDS = ("challenge", "lost")

_CALLED_RE = re.compile(
    r"^\s*\$?\s*(?:(\w+)\s*=\s*)?renpy\.call_screen\s*\((.*)\)\s*$", re.S)
_SCREEN_RE = re.compile(r"^call\s+screen\s+(\w+)\s*(?:\((.*)\))?", re.S)
_SET_RE = re.compile(r"^\s*\$?\s*(\w+)\s*=(?!=)\s*(.*?)\s*$", re.S)
_COMPUTED_RE = re.compile(r"^(?:jump|call)\s+expression\s+(\w+)\s*$")
_RETURN_RE = re.compile(r"(?<![\w.])Return\s*\(")
_BUTTON_WORDS = frozenset({"textbutton", "imagebutton", "button", "hotspot",
                           "key", "imagemap"})
# Ren'Py's own pictures, which an `add` may make in place.
_PICTURE_RE = re.compile(
    r"(?:im\.|gui\.|renpy\.)|(?:Solid|Transform|Image|Text|Frame|Crop|"
    r"Composite|LiveComposite|At|Movie|Null|Fixed|Flatten|AlphaMask|SnowBlossom|"
    r"ConditionSwitch|ShowingSwitch|DynamicImage|DynamicDisplayable|HBox|"
    r"VBox|Tile|Sprite|SideImage|persistent|True|False|None)\b")
# Events that show the reader something (or wait): a decision after one does
# not stand where the challenge was.
_SHOWN = frozenset({"dialogue", "visual", "hide", "video", "stop-movie",
                    "audio", "pause", "wait", "screen"})
# How far a result is followed, and through how many labels it goes back.
_FAR, _DEEP = 200, 4


def _says(text: str) -> str | None:
    """``won`` or ``lost`` as the words of ``text`` say, else None."""
    words = set(re.findall(r"[a-z]+", re.sub(
        r"(?<=[a-z])(?=[A-Z])", "_", text).lower()))
    good, bad = bool(words & WON), bool(words & LOST)
    return None if good == bad else "won" if good else "lost"


# -- which screens are played ---------------------------------------------


def given(text: str, action: re.Pattern[str] = _RETURN_RE
          ) -> list[ast.AST | None]:
    """What each `Return(...)`, or other ``action``, of a screen's line
    gives (None: nothing that reads as Python)."""
    out: list[ast.AST | None] = []
    for m in action.finditer(text):
        depth, k = 1, m.end()
        while k < len(text) and depth:
            depth += {"(": 1, ")": -1}.get(text[k], 0)
            k += 1
        inner = text[m.end():k - 1].strip()
        try:
            out.append(ast.parse(inner or "None", mode="eval").body)
        except (SyntaxError, ValueError):
            out.append(None)
    return out


def played(block: list[tuple[int, str, int]]) -> bool:
    """Whether the screen of ``block`` (its lines: number, text, indent) is
    one the reader plays: what it gives back comes from a timer, a test or
    a value worked out, or from a game drawn in Python (`add lock_game`),
    and not from which button is picked or what is typed."""
    stack: list[tuple[int, str]] = []
    picked = named = 0
    decided = drawn = leaves = False
    for _n, text, depth in block:
        while stack and stack[-1][0] >= depth:
            stack.pop()
        word = (re.match(r"\w+", text) or [""])[0]
        outer = [w for _d, w in stack]
        if text.rstrip().endswith(":"):
            stack.append((depth, word))
        if word == "input":
            return False
        added = re.match(r"add\s+([A-Za-z_][\w.]*)", text)
        drawn = drawn or added is not None and not _PICTURE_RE.match(added[1])
        leaves = leaves or word == "use"   # its buttons are another's
        leaves = leaves or bool(re.search(r"\b(?:Jump|Call)\s*\(", text))
        for value in given(text):
            leaves = True
            fixed = value is not None \
                and conditions.literal_node(value) is not conditions.UNKNOWN
            button = word in _BUTTON_WORDS or any(w in _BUTTON_WORDS
                                                  for w in outer)
            if "for" in outer:
                picked += 2   # one of a list
            elif word == "timer" or not button \
                    or re.search(r"\bIf\s*\(", text):
                decided = True
            elif fixed:
                picked += 1
            else:
                decided = True
                named += isinstance(value, ast.Name)
    if picked > 1 or picked and named:
        return False   # a choice, with a time limit at most
    return decided or drawn and not leaves


@dataclass
class _Call:
    """A challenge, where it is called."""

    screen: str
    arguments: str | None
    var: str                     # what holds the result after it
    at: tuple[int, list[Any], int]


@dataclass
class _Found:
    """The chain that first reads a challenge's result: its condition, the
    event it is, where a decision at the challenge would stand (the file,
    the events, the place among them), whether anything is shown between,
    and the labels the result came back through (the calls' statements)."""

    cond: Any
    event: Any
    stands: tuple[int, list[Any], int] | None
    between: bool
    through: list[tuple[str, Any]] = field(default_factory=list)


class _Reader:
    """The scripts' events, to follow a challenge's result on."""

    def __init__(self, parses: list[tuple[str, Any]]) -> None:
        self.parses = parses
        self.labels: dict[str, tuple[int, list[Any], int]] = {}
        self.parent: dict[int, tuple[int, list[Any], int]] = {}
        self.calls: dict[str, list[tuple[int, list[Any], int]]] = {}
        self.screens = {name: one for _rel, parsed in reversed(parses)
                        for name, one in parsed.screen_blocks.items()}
        self.played = {name: played(block)
                       for name, (_head, block) in self.screens.items()}
        self.found: list[_Call] = []
        if any(self.played.values()):
            for f, (_rel, parsed) in enumerate(parses):
                self._index(f, parsed.events)

    def _index(self, f: int, events: list[Any]) -> None:
        for i, event in enumerate(events):
            flow = event.flow
            if event.kind == "label" and event.name:
                self.labels.setdefault(event.name, (f, events, i))
            elif event.kind == "call" and flow.target:
                self.calls.setdefault(flow.target, []).append((f, events, i))
            call = self._challenge(event, (f, events, i))
            if call is not None and self.played.get(call.screen):
                self.found.append(call)
            for body in flow.bodies if flow is not None else ():
                self.parent[id(body)] = (f, events, i)
                self._index(f, body)

    @staticmethod
    def _challenge(event: Any, at: tuple[int, list[Any], int]
                   ) -> _Call | None:
        if event.kind == "screen":
            m = _SCREEN_RE.match(event.flow.statement)
            return None if m is None else _Call(
                m[1], m[2], conditions.RETURN_NAME, at)
        if event.kind in ("set", "assign"):
            m = _CALLED_RE.match(event.text or "")
            if m is None:
                return None
            name, _comma, rest = m[2].partition(",")
            name = name.strip()
            if len(name) < 3 or name[0] not in "\"'":
                return None
            return _Call(name[1:-1], rest, m[1] or conditions.RETURN_NAME,
                         at)
        return None

    def _label_of(self, events: list[Any], k: int) -> str | None:
        while True:
            for j in range(min(k, len(events) - 1), -1, -1):
                if events[j].kind == "label" and events[j].name:
                    return events[j].name
            up = self.parent.get(id(events))
            if up is None:
                return None
            _f, events, k = up

    def first_test(self, call: _Call) -> list[_Found]:
        """The chains that first read ``call``'s result, one for each way
        back out of the labels it is called through."""
        f, events, i = call.at
        return self._follow(f, events, i + 1, {call.var}, (f, events, i + 1),
                            False, [], _FAR)

    def _follow(self, f: int, events: list[Any], k: int, names: set[str],
                stands: tuple[int, list[Any], int] | None, between: bool,
                through: list[tuple[str, Any]], far: int) -> list[_Found]:
        names = set(names)
        while far > 0:
            far -= 1
            if k >= len(events):
                up = self.parent.get(id(events))
                if up is None:
                    return []
                f, events, k = up
                k += 1
                continue
            event, here = events[k], k
            k += 1
            kind = event.kind
            if kind in ("set", "assign"):
                m = _SET_RE.match(event.text or "")
                if m is None:
                    continue
                if m[2].strip("() ") in names:
                    names.add(m[1])
                    if not between:
                        stands = (f, events, k)
                elif m[1] in names:
                    names.discard(m[1])
                if not names:
                    return []
            elif kind == "fork":
                flow = event.flow
                if flow.menu is None:
                    return []
                record = self.parses[f][1].menus[flow.menu]
                cond = record.condition
                if cond is None or cond.named is not None:
                    return []
                if cond.variable in names:
                    return [_Found(cond, event, stands, between,
                                   list(through))]
                between = True
            elif kind in _SHOWN:
                if kind == "screen":
                    names.discard(conditions.RETURN_NAME)
                between = True
            elif kind == "call":
                names.discard(conditions.RETURN_NAME)
                between = True
                if not names:
                    return []
            elif kind == "jump":
                to = self.labels.get(event.flow.target or "")
                if to is None:
                    return []
                f, events, k = to
                k += 1
            elif kind == "return":
                label = self._label_of(events, here)
                text = event.flow.statement.strip()
                text = text[len("return"):].strip("() ")
                kept = names - {conditions.RETURN_NAME}
                if text in names:
                    kept.add(conditions.RETURN_NAME)
                if label is None or not kept or len(through) >= _DEEP:
                    return []
                out = []
                for cf, held, ci in self.calls.get(label, ()):
                    out += self._follow(
                        cf, held, ci + 1, kept,
                        stands if between else (cf, held, ci + 1), between,
                        [*through, (label, held[ci])], far)
                return out
        return []

    # -- the texts a call passes -------------------------------------------

    def texts(self, call: _Call, through: list[tuple[str, Any]]
              ) -> dict[str, str]:
        """The texts the challenge is given: ``won``, ``lost`` and
        ``caption``, each by the name of the parameter that takes it."""
        head = self.screens[call.screen][0]
        m = re.match(r"screen\s+\w+\s*\((.*)\)\s*:?\s*$", head, re.S)
        found = _named_texts(call.arguments, m[1] if m else "")
        label = self._label_of(call.at[1], call.at[2])
        ways = list(through)
        if not ways:
            # The label it stands in tests the result itself.
            sites = self.calls.get(label or "", ())
            if len(sites) == 1:
                _f, events, i = sites[0]
                ways = [(label, events[i])]
        for name, event in ways:
            given = self._label_texts(name, event)
            for what, text in given.items():
                found.setdefault(what, text)
        return found

    def _label_texts(self, label: str, event: Any) -> dict[str, str]:
        from .parser import call_arguments
        params: list[Any] = []
        for _rel, parsed in self.parses:
            params = params or parsed.label_params.get(label, [])
        return _by_name(_bound(call_arguments(event.flow.statement),
                               [p.name for p in params if p.positional]))


def _bound(arguments: str | None, names: list[str]) -> dict[str, ast.AST]:
    try:
        call = ast.parse(f"f({arguments or ''})", mode="eval").body
    except (SyntaxError, ValueError):
        return {}
    assert isinstance(call, ast.Call)
    out: dict[str, ast.AST] = dict(zip(names, call.args))
    out.update((k.arg, k.value) for k in call.keywords if k.arg)
    return out


def _named_texts(arguments: str | None, params: str) -> dict[str, str]:
    from .parser import _parameters
    return _by_name(_bound(arguments, _parameters(params)))


def _text_of(node: ast.AST) -> str | None:
    """The text a reader could be shown that ``node`` is: a string, or one
    marked for translation, which is no label's or file's name."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
            and node.func.id in ("_", "__", "_p") and len(node.args) == 1:
        node = node.args[0]
    if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
        return None
    text = node.value.strip()
    plain = re.fullmatch(r"[\w./\\-]+", text) is not None and (
        text[:1].islower() or re.search(r"[_./\\\d]", text) is not None)
    return None if not text or plain and text.isascii() else text


def _by_name(given: dict[str, ast.AST]) -> dict[str, str]:
    out: dict[str, str] = {}
    for name, node in given.items():
        text = _text_of(node)
        if text is None:
            continue
        what = _says(name) or ("caption" if _CAPTION & set(
            re.findall(r"[a-z]+", name.lower())) else None)
        if what is not None:
            out.setdefault(what, text)
    return out


# -- the words --------------------------------------------------------------


def _outcomes(cond: Any) -> list[str | None] | None:
    """What each arm of a chain on a challenge's result is: ``won``,
    ``lost`` or None for another; None when they are not one of each."""
    out: list[str | None] = []
    turned = _says(cond.variable) == "lost"
    for test in cond.tests:
        said: str | None = None
        if test is not None and (not test.op or test.op in ("==", "is", "!=",
                                                           "is not")
                                 and isinstance(test.values[0], bool)):
            said = "won" if test.holds(True) and not test.holds(False) \
                else "lost" if test.holds(False) and not test.holds(True) \
                else None
            if said is not None and turned:
                said = "lost" if said == "won" else "won"
        elif test is not None and test.op in ("==", "!=", "in", "not in"):
            values = test.values[0] if test.op in ("in", "not in") \
                and isinstance(test.values[0], (tuple, list)) else test.values
            said_of = {_says(v) if isinstance(v, str) else None
                       for v in values}
            said = said_of.pop() if len(said_of) == 1 else None
            if said is not None and test.op in ("!=", "not in"):
                said = "lost" if said == "won" else "won"
        out.append(said)
    if len(out) == 2 and None in out and any(out) \
            and cond.tests[out.index(None)] is None:
        other = out[1 - out.index(None)]
        out[out.index(None)] = "lost" if other == "won" else "won"
    return out if out.count("won") == 1 == out.count("lost") else None


def wrapped(parses: list[tuple[str, Any]]) -> dict[int, Any]:
    """The events of the chains that first read, with nothing shown since,
    the result of a challenge played in a label they call: each with that
    call."""
    reader = _Reader(parses)
    return {id(found.event): found.through[-1][1] for call in reader.found
            for found in reader.first_test(call)
            if found.through and not found.between}


def mark(parses: list[tuple[str, Any]]) -> None:
    """Give the chains that read a challenge's result their words
    (ChainCondition.outcomes, asked_as), and note the labels with one,
    or that call such a label: what those return tells how it went."""
    reader = _Reader(parses)
    places = [(call.at[1], call.at[2]) for call in reader.found]
    while places:
        label = reader._label_of(*places.pop())
        if label is not None and label not in parses[0][1].challenged:
            parses[0][1].challenged.add(label)
            places += [(events, i) for _f, events, i in
                       reader.calls.get(label, ())]
    given: dict[int, list[tuple[Any, dict[str, str]]]] = {}
    for call in reader.found:
        for found in reader.first_test(call):
            texts = reader.texts(call, found.through)
            given.setdefault(id(found.cond), []).append((found.cond, texts))
    for every in given.values():
        cond = every[0][0]
        cond.challenge = True
        # Only what all its challenges are given alike.
        texts = {what: text for what, text in every[0][1].items()
                 if all(more.get(what) == text for _c, more in every)}
        cond.asked_as = texts.get("caption")
        arms = _outcomes(cond)
        if arms is None:
            continue   # a score, or another value: its tests' own words
        words = {"won": WON_WORDS, "lost": LOST_WORDS}
        cond.outcomes = [None if arm is None else
                         ("text", texts[arm]) if arm in texts else words[arm]
                         for arm in arms]


def say(cond: Any) -> None:
    """The outcome's words for the arms left of a chain the reader is asked
    at (``kept``: conditions.prepare)."""
    if cond.outcomes is not None and cond.kind == "words" and cond.unread \
            and len(cond.kept or ()) > 1:
        cond.phrases = [cond.outcomes[arm] or phrase
                        for arm, phrase in zip(cond.kept, cond.phrases)]
        cond.said = list(cond.phrases)


def played_first(cond: Any) -> bool:
    """Whether a chain reads a challenge's result, or follows one that
    does."""
    first = getattr(cond.follow, "condition", None) \
        if cond.kind == "follows" else None
    return cond.challenge or first is not None and first.challenge


def say_after(cond: Any) -> bool:
    """Word a chain that follows a challenge's decision as it; whether it
    was."""
    first = getattr(cond.follow, "condition", None) \
        if cond.kind == "follows" and cond.record.skip_reason is None \
        else None
    if first is None or not first.said or cond is first:
        return False
    done = False
    for k, paths in enumerate(cond.when):
        if len(paths) == 1 and len(paths[0]) == 1 \
                and paths[0][0] < len(first.said):
            cond.phrases[k] = first.said[paths[0][0]]
            done = True
    return done


# -- where the decision stands ----------------------------------------------


def place(parses: list[tuple[str, Any]]) -> None:
    """Put a decision at each challenge whose result is first tested after
    something else is shown, and mark the labels jumped to by what a call
    hands over (module docstring). Runs once, before the copies."""
    from .parser import Event, FlowStep, MenuRecord, slug, ID_MAX
    if not parses or parses[0][1].again is not None:
        return
    _mark_handed(parses)
    reader = _Reader(parses)
    puts: dict[tuple[int, int], tuple[list[Any], int, int, Any, Any]] = {}
    for call in reader.found:
        for found in reader.first_test(call):
            found.cond.challenge = True
            if not found.between or found.stands is None \
                    or found.cond.loop is not None \
                    or found.cond.head is not None:
                continue
            f, events, k = found.stands
            label = reader._label_of(events, k - 1)
            if any(step.kind == "jump" and step.target == label
                   for body in found.event.flow.bodies
                   for step in (e.flow for e in body) if step is not None):
                continue   # played again from there
            at = next((e for e in reversed(events[:k])
                       if e.kind in ("screen", "call")), events[k - 1])
            puts.setdefault((id(events), k),
                            (events, k, f, found.cond, (label, at)))
    for events, k, f, cond, (label, at) in sorted(
            puts.values(), key=lambda put: -put[1]):
        parsed = parses[f][1]
        line = at.source.rsplit(":", 1)[1]
        new = conditions.ChainCondition(
            cond.variable, [None if t is None else replace(t)
                            for t in cond.tests],
            list(cond.heads), [at.source] * len(cond.heads),
            cond.absent_else, unread=cond.unread)
        new.written, new.label = list(cond.written), label
        new.texts, new.placed = list(cond.texts), True
        record = MenuRecord(
            source=at.source, statement=at.text or at.flow.statement,
            decision_id=f"challenge-{slug(label, 'story')}-{line}"[:ID_MAX],
            prompt="", prompt_defaulted=False, choices=list(new.heads),
            choice_sources=list(new.sources), condition=new)
        step = FlowStep("fork", at.source, record.statement,
                        menu=len(parsed.menus),
                        bodies=[[] for _ in new.heads])
        new.step, new.record = step, record
        parsed.menus.append(record)
        events.insert(k, Event("fork", at.source, text=record.statement,
                               flow=step))


def keep_placed(parses: list[tuple[str, Any]]) -> None:
    """A challenge's decision none of whose arms shows anything stands when
    a later test follows it; one ``place`` put in goes when none does."""
    followed = {id(c.follow) for c in conditions.chains(parses)
                if c.kind == "follows" and c.record.skip_reason is None}
    gone = set()
    for cond in conditions.chains(parses):
        if (cond.challenge or cond.placed) \
                and id(cond.record) in followed:
            cond.heard = True
        elif cond.placed:
            cond.record.skip_reason = (
                "the challenge's result is asked at its first test: none "
                "follows a decision here")
            gone.add(id(cond.step))

    def left(events: list[Any]) -> list[Any]:
        for event in events:
            for body in event.flow.bodies if event.flow is not None else ():
                body[:] = left(body)
        return [event for event in events if id(event.flow) not in gone]

    if gone:
        for _rel, parsed in parses:
            parsed.events[:] = left(parsed.events)


# -- labels a call hands over -----------------------------------------------


def _steps(events: Iterable[Any]) -> Iterable[Any]:
    for event in events:
        if event.flow is not None:
            yield event
            for body in event.flow.bodies:
                yield from _steps(body)


def _mark_handed(parses: list[tuple[str, Any]]) -> None:
    """Mark the `jump expression good` of each label whose every call gives
    its parameter ``good`` the name of a label (FlowStep.handed)."""
    params: dict[str, list[Any]] = {}
    sites: dict[str, list[str | None]] = {}
    labels: set[str] = set()
    for _rel, parsed in parses:
        for name, some in parsed.label_params.items():
            params.setdefault(name, some)
        for name, args, _source in parsed.call_sites:
            sites.setdefault(name, []).append(args)
        labels |= {e.name for e in parsed.events if e.kind == "label"}
    changed = {(a.scope, a.var) for _rel, parsed in parses
               for a in parsed.assignment_scan
               if a.op not in ("parameter", "argument")}
    for _rel, parsed in parses:
        label = None
        for event in parsed.events:
            if event.kind == "label":
                label = event.name
            if label not in params:
                continue
            for one in _steps([event]):
                m = _COMPUTED_RE.match(one.flow.statement.strip()) \
                    if one.kind in ("jump", "call") \
                    and one.flow.target is None else None
                if m and (label, m[1]) not in changed \
                        and any(p.name == m[1] for p in params[label]) \
                        and sites.get(label) and all(
                            conditions.call_values(args, params[label]).get(
                                m[1]) in labels for args in sites[label]
                            if args is not None) \
                        and None not in sites[label]:
                    one.flow.handed = m[1]


def hand_over(parses: list[tuple[str, Any]], names: dict[str, str]) -> None:
    """Have each marked jump go to the label its copy's one call gives;
    ``names`` each copied label's name in the script."""
    marked: dict[str, list[Any]] = {}
    params: dict[str, list[Any]] = {}
    calls: dict[str, list[str]] = {}
    for _rel, parsed in parses:
        for name, some in parsed.label_params.items():
            params.setdefault(name, some)
        label = ""
        for event in parsed.events:
            if event.kind == "label":
                label = event.name or ""
            for one in _steps([event]):
                if one.flow.handed is not None:
                    marked.setdefault(label, []).append(one)
                if one.flow.target and one.kind in ("call", "jump"):
                    calls.setdefault(one.flow.target, []).append(
                        one.flow.statement)
    from .parser import call_arguments
    for label, steps in marked.items():
        given = {repr(values): values for values in (
            conditions.call_values(call_arguments(text), params.get(
                names.get(label, label), [])) for text in calls.get(
                    label, ()))}
        if len(given) != 1:
            continue   # one reading for several calls: as it was
        (values,) = given.values()
        for one in steps:
            target = values.get(one.flow.handed)
            if isinstance(target, str):
                one.flow.target = target
                one.flow.candidates = []


# -- a setting that shows a menu instead ------------------------------------


@dataclass
class _Line:
    text: str
    indent: int


class _Scripts:
    """The scripts' lines, to see what an arm of a test comes to first."""

    def __init__(self, lines_of: list[tuple[str, list[str]]]) -> None:
        from .parser import (_gather_block, init_screen, statement_word,
                             strip_comment)
        self.word = statement_word
        self.files: list[list[_Line]] = []
        self.labels: dict[str, tuple[int, int]] = {}
        self.played: dict[str, bool] = {}
        for _rel, lines in lines_of:
            read = []
            for k, raw in enumerate(lines):
                content = strip_comment(raw)
                text = content.strip()
                read.append(_Line(text, len(content) - len(
                    content.lstrip(" \t")) if text else -1))
                m = re.match(r"label\s+(\w+)", text)
                if m and read[-1].indent == 0:
                    self.labels.setdefault(m[1], (len(self.files), k))
                head = init_screen(text)
                if statement_word(head) == "screen" and head.endswith(":"):
                    block, _end = _gather_block(lines, k + 1,
                                                read[-1].indent)
                    name = re.match(r"screen\s+(\w+)", head)
                    if name:
                        self.played.setdefault(name[1], played(block))
            self.files.append(read)

    def block(self, f: int, k: int) -> tuple[int, int]:
        """The lines of the block the line ``k`` opens."""
        lines, j = self.files[f], k + 1
        while j < len(lines) and (not lines[j].text
                                  or lines[j].indent > lines[k].indent):
            j += 1
        return k + 1, j

    def first(self, f: int, k: int, depth: int = 0
              ) -> tuple[str, int, int] | None:
        """What the flow from line ``k`` comes to first: ``menu`` or
        ``challenge`` with its place; None for anything else shown or
        decided before."""
        lines = self.files[f]
        outer = lines[k].indent if k < len(lines) else 0
        while k < len(lines):
            line = lines[k]
            if not line.text:
                k += 1
                continue
            if line.indent > outer:
                k += 1   # a block passed over (Python)
                continue
            word = self.word(line.text)
            if line.indent < outer:
                if word in ("elif", "else"):
                    _lo, k = self.block(f, k)
                    continue
                outer = line.indent
            if word == "menu":
                return "menu", f, k
            m = _SCREEN_RE.match(line.text)
            called = _CALLED_RE.match(line.text)
            name = m[1] if m else called[2].split(",")[0].strip(" \"'") \
                if called else None
            if name is not None:
                return ("challenge", f, k) if self.played.get(name) else None
            if word in ("jump", "call"):
                target = re.match(r"(?:jump|call)\s+(\w+)\s*(?:\(.*\))?\s*"
                                  r"(?:from\s+\w+)?$", line.text)
                at = self.labels.get(target[1]) if target else None
                if at is None or depth > 3:
                    return None
                return self.first(at[0], at[1] + 1, depth + 1)
            if word in ("$", "pass", "window", "label", "python", "elif",
                        "else") or line.text.startswith("$"):
                k += 1
                continue
            return None
        return None

    def outcomes(self, f: int, lo: int, hi: int) -> set[tuple[str, str]]:
        """What lines give: a value returned, a label gone to, a variable
        set."""
        out: set[tuple[str, str]] = set()
        for line in self.files[f][lo:hi]:
            m = re.match(r"return\b\s*(.*)$", line.text)
            if m and m[1]:
                out.add(("return", m[1]))
                continue
            m = re.match(r"jump\s+(\w+)$", line.text)
            if m:
                out.add(("jump", m[1]))
            m = re.match(r"\$\s*(\w+)\s*=(?!=)\s*(.+)$", line.text)
            if m:
                out.add(("set", m[1]))
        return out

    def same(self, menu: tuple[int, int], challenge: tuple[int, int]
             ) -> bool:
        """Whether each choice of the menu gives an outcome the challenge
        has: a value returned, a label gone to or a variable set there
        too."""
        f, k = menu
        lo, hi = self.block(f, k)
        lines = self.files[f]
        inner = min((lines[j].indent for j in range(lo, hi)
                     if lines[j].text), default=0)
        choices = [j for j in range(lo, hi) if lines[j].indent == inner
                   and lines[j].text[:1] in "\"'"
                   and lines[j].text.endswith(":")]
        if len(choices) < 2:
            return False
        g, at = challenge
        end = next((j for j in range(at, len(self.files[g]))
                    if self.files[g][j].indent == 0
                    and self.files[g][j].text), len(self.files[g]))
        # What the scene's own tests of the result give, to its end.
        there = self.outcomes(g, at, end)
        m = _CALLED_RE.match(self.files[g][at].text)
        if m and m[1]:
            there.add(("set", m[1]))
        back = any(what == "return" and not _fixed(value)
                   for what, value in there)
        every = []
        for j in choices:
            got = self.outcomes(f, *self.block(f, j))
            if not any(one in there or back and one[0] == "return"
                       for one in got):
                return False
            every.append(frozenset(got))
        return len(set(every)) > 1


def _fixed(text: str) -> bool:
    try:
        return conditions.literal_node(ast.parse(
            text, mode="eval").body) is not conditions.UNKNOWN
    except (SyntaxError, ValueError):
        return False


def menu_settings(lines_of: list[tuple[str, list[str]]],
                  holds: Callable[[str, str, Any], bool | None],
                  tested: Callable[[str], set[str]]) -> dict[str, Any]:
    """Each setting one value of which shows a menu of a challenge's
    outcomes instead of it: its name -> that value. ``tested`` names the
    settings a test reads, ``holds`` what it is with one of a value."""
    from .parser import _chain_heads, _flow_ifs
    scripts: _Scripts | None = None
    out: dict[str, Any] = {}
    for f, (_rel, lines) in enumerate(lines_of):
        for k, line, indent in _flow_ifs(lines):
            names = tested(line)
            if len(names) != 1:
                continue
            (name,) = names
            if name in out:
                continue
            heads, j = _chain_heads(lines, k + 1, k + 1, line, indent)
            scripts = scripts or _Scripts(lines_of)
            if not any(scripts.played.values()):
                return {}
            came: dict[bool, tuple[str, int, int] | None] = {}
            for value in (True, False):
                at = j
                for n, head in heads:
                    word = re.match(r"\w+", head)[0]
                    got = True if word == "else" else holds(
                        head[len(word):].rstrip()[:-1].strip(), name, value)
                    if got is None:
                        at = None
                        break
                    if got:
                        at = n
                        break
                if at is not None:
                    came[value] = scripts.first(f, at) \
                        if at < len(scripts.files[f]) else None
            for value in (True, False):
                one, other = came.get(value), came.get(not value)
                if one and other and one[0] == "menu" \
                        and other[0] == "challenge" \
                        and scripts.same(one[1:], other[1:]):
                    out[name] = value
    return out
