"""Rolls and minigames: the outcome that moves the story on (docs/plan.md
Phase 68 item 11; docs/extracting.md, "Rolls, pools and minigames").

A game decides some things by chance or by the reader's skill: a dice
roll before a guard lets the hero pass, a bar the reader must stop in
the middle, an exam whose wrong answer starts it again. Kinetic has no
dice and no skill: the converted story takes the outcome that moves it
on, and drops the losing one, reported.

``settle`` reads, before the scene model and the hubs (so a free-roam
world holding a minigame is played as the story the reader then reads),
each `if` chain the parser read as a fork (conditions.ChainCondition) on
a value the story leaves to chance or skill:

- a value drawn at random (every place the scripts set it draws it:
  `renpy.random.randint(1, 6)`, `randint(1, 3)` in a `python` block,
  `renpy.random.choice(...)`), or a test that draws one itself;
- `_return` just after a `call screen`, or after a call of a label that
  plays a challenge and gives its result (kinetic_extract.challenges),
  or a value `ui.interact()` (or
  `renpy.call_screen`) gives just after a `show screen`: what the reader
  did on a screen whose result the story tests.

An arm of such a chain loses when its way (its block, then what follows
the chain when the block falls out of it, through labels, literal jumps
and calls stepped over) comes back to the chain, or to the same screen
or draw earlier in its file, before it meets another screen the story
waits on or another such chain: the roll or the exam played again. An
`if` chain on the way back loops when one of its blocks does; one in the
arm itself, or a menu (try again, or give up), only when each of its
blocks does. A losing arm, which comes back by at most one jump, is
dropped when its test takes every value but some (`else`, the absent
else, `!=`, `not in`, an order test: the low rolls, the wrong answers
lumped together), or when it shows no line and sets nothing (a click on
nothing). A chain an arm of which comes back any other way (a chance
event, then back to the place by way of other labels; a topic asked
about; one of several scenes drawn again and again; a thing picked up)
is left as it was; so is one with no losing arm, or none that goes on.

The losing arms are removed from the fork; a chain left with one arm is
read in line, and what follows the chain to the next label, when that
arm jumps away, with it. Their lines, those of the labels they call and
those on their way back to the chain, are dropped as
coverage.LOSING_OUTCOME (``FileParse.hub_drops``, which a line some item
shows anyway does not override), each chain reported. The screen whose
result such a chain read is settled (``FileParse.chance_screens``, its
statement's source): a free-roam world's scene showing it goes on past it
and it is no hub of its own (kinetic_extract.hubs).

``drawn_tests`` reads a test that draws itself for the parser (a draw
taken as holding, but failing when the arm it opens shows no line and
leaves or keeps another arm's lines from the reader), and
``RANDOM_CALL_RE`` is the hubs' too, where a draw can hold and a pool is
drawn first member first.
"""

from __future__ import annotations

import ast
import re
from typing import Any

from . import challenges, coverage
from .parser import Event, FileParse, Report, say_key

# A call that draws at random, in Python as games write it.
RANDOM_CALL_RE = re.compile(
    r"(?:\brenpy\.random\.\w+|\brandom\.(?:randint|choice|choices|random|"
    r"randrange|uniform|sample|shuffle)|(?<![\w.])(?:randint|randrange))"
    r"\s*\(")
# What a screen's interaction gives a value: `ui.interact()`, a screen
# called from Python.
_INTERACT_RE = re.compile(r"^\s*\$?\s*(\w+)\s*=\s*(?:ui\.interact|"
                          r"renpy\.call_screen)\s*\(")
# Events a chain's value may come through on its way from the screen
# statement or the draw (looking back from the chain).
_BETWEEN = frozenset({"set", "assign", "hide", "with", "wait", "interact",
                      "audio", "pause", "fork", "screen", "visual",
                      "stop-movie"})
_BACK_MAX = 16
# How far a way is followed before it is taken as going on.
_WAY_MAX = 600
# Tests that take every value but some.
_CATCH_ALL_OPS = frozenset({"!=", "not in", "<", "<=", ">", ">="})
REASON = ("a roll or minigame: its losing outcome dropped, the arm that "
          "moves the story on read")


def settle(parses: list[tuple[str, FileParse]]) -> None:
    """Settle the chance and skill chains of ``parses`` (once)."""
    if not parses or getattr(parses[0][1], "chance_settled", False):
        return
    for _rel, parsed in parses:
        parsed.chance_settled = True
    _Settler(parses).run()


def random_names(parses: list[tuple[str, FileParse]],
                 helpers: bool = False) -> set[str]:
    """The names every story place the scripts set draws at random; with
    ``helpers``, a call of a function of the game's own that draws counts
    (`$ roll = dice(6)`)."""
    drawn: dict[str, bool] = {}
    drawers = {d.name for _rel, parsed in parses for d in parsed.py_defs
               if RANDOM_CALL_RE.search(d.text)} if helpers else set()
    draws = RANDOM_CALL_RE if not drawers else re.compile(
        rf"{RANDOM_CALL_RE.pattern}|(?<![\w.])(?:"
        rf"{'|'.join(map(re.escape, sorted(drawers)))})\s*\(")
    for _rel, parsed in parses:
        for a in getattr(parsed, "assignment_scan", []):
            if a.op in ("default", "define"):
                continue
            value = a.value
            if a.op == "python":
                value = value.split("=", 1)[1] if "=" in value else ""
            hit = bool(draws.search(value)) \
                and not _INTERACT_RE.match(f"{a.var} = {value.strip()}")
            drawn[a.var] = drawn.get(a.var, True) and hit
    return {name for name, every in drawn.items() if every}


class _Settler:
    def __init__(self, parses: list[tuple[str, FileParse]]) -> None:
        self.parses = parses
        self.by_rel = {parsed.relname: parsed for _rel, parsed in parses}
        # label -> (file, holder, index); holder id -> (file, parent
        # holder, index of the fork holding it).
        self.labels: dict[str, tuple[int, list[Event], int]] = {}
        self.parent: dict[int, tuple[int, list[Event], int]] = {}
        for f, (_rel, parsed) in enumerate(parses):
            self._index(f, parsed.events)
        self.random = random_names(parses)
        # The chains on a challenge played in a label, which its call
        # before them reads (docs/plan.md Phase 69 item 10).
        self.wrapped = challenges.wrapped(parses)

    def _index(self, f: int, events: list[Event]) -> None:
        for i, event in enumerate(events):
            if event.kind == "label" and event.name:
                self.labels.setdefault(event.name, (f, events, i))
            flow = getattr(event, "flow", None)
            if flow is not None and flow.bodies:
                for body in flow.bodies:
                    self.parent[id(body)] = (f, events, i)
                    self._index(f, body)

    # -- finding the chains --------------------------------------------

    def run(self) -> None:
        # First every chain's outcome, read on the scripts as written;
        # then the losing arms taken out.
        self.decided: dict[int, list[int]] = {}
        for f, (_rel, parsed) in enumerate(self.parses):
            self._decide(f, parsed, parsed.events)
        for f, (_rel, parsed) in enumerate(self.parses):
            parsed.events[:] = self._apply(parsed, parsed.events)

    def _decide(self, f: int, parsed: FileParse,
                events: list[Event]) -> None:
        for i, event in enumerate(events):
            flow = getattr(event, "flow", None)
            if flow is None or not flow.bodies:
                continue
            if event.kind == "fork" and flow.menu is not None:
                record = parsed.menus[flow.menu]
                if record.condition is not None and record.screen is None \
                        and record.skip_reason is None:
                    losing = self._settle(f, parsed, events, i, event,
                                          record)
                    if losing:
                        self.decided[id(event)] = losing
            for body in flow.bodies:
                self._decide(f, parsed, body)

    def _apply(self, parsed: FileParse, events: list[Event]) -> list[Event]:
        out: list[Event] = []
        dead = False
        for event in events:
            if dead:
                if event.kind != "label":
                    # Only the losing outcome came past the chain (its
                    # lines dropped): no way reads on to here.
                    continue
                dead = False
            flow = getattr(event, "flow", None)
            losing = self.decided.get(id(event))
            if losing is not None:
                left = self._drop(parsed, event, losing)
                if left is not None:
                    body = self._apply(parsed, left)
                    out += body
                    dead = bool(body) and body[-1].kind in ("jump",
                                                            "return")
                    continue
            if flow is not None and flow.bodies:
                for body in flow.bodies:
                    body[:] = self._apply(parsed, body)
            out.append(event)
        return out

    def _source_of(self, events: list[Event], i: int, var: str,
                   heads: list[str]) -> tuple[str, Event | None] | None:
        """How the chain at ``events[i]`` testing ``var`` comes by its
        value: ``("random", None)``, ``("screen", the screen statement)``,
        else None."""
        if var in self.random or any(RANDOM_CALL_RE.search(h or "")
                                     for h in heads):
            return "random", None
        interacted = False
        for j in range(i - 1, max(-1, i - 1 - _BACK_MAX), -1):
            event = events[j]
            if event.kind not in _BETWEEN:
                return None
            text = event.text or ""
            got = _INTERACT_RE.match(text) if event.kind in (
                "set", "assign") else None
            if got is not None and got.group(1) == var:
                if "call_screen" in text:
                    # A screen called from Python: its result is the
                    # value.
                    return "screen", None
                interacted = True
                continue
            if event.kind == "screen" and event.flow is not None:
                statement = event.flow.statement
                if var == "_return" and statement.startswith("call screen") \
                        or interacted and statement.startswith("show screen"):
                    return "screen", event
                return None
        return None

    def _settle(self, f: int, parsed: FileParse, events: list[Event],
                i: int, event: Event, record: Any) -> list[int] | None:
        """The losing arms of the chain ``event`` (``events[i]``) when it
        tests a roll or a minigame's result and some arm moves the story
        on (dropped lines noted, the chain reported), else None."""
        cond = record.condition
        how = self._source_of(events, i, cond.variable, cond.heads)
        call = self.wrapped.get(id(event))
        if how is None and call is not None:
            how = "screen", call
        if how is None:
            return None
        kind, screen = how
        flow = event.flow
        losing: list[int] = []
        winning: list[int] = []
        says: dict[int, list[str]] = {}
        again = _again(event, cond.variable, screen)
        for k, body in enumerate(flow.bodies):
            outcome, lines, hops, sets = self._way(f, body, 0, event,
                                                   again)
            says[k] = lines
            if outcome == "on":
                winning.append(k)
                continue
            test = cond.tests[k] if k < len(cond.tests) else None
            catch_all = test is None or not test.positive \
                or test.op in _CATCH_ALL_OPS
            if hops <= 1 and (catch_all or not lines and not sets):
                losing.append(k)
                continue
            # Comes back by way of other labels (a chance event, then back
            # to the place; a place of a world), or on a test of one value
            # with lines of its own (a topic; a scene drawn again and
            # again from several, each a pool member) or setting a value
            # (a thing picked up): not a lost round.
            return None
        if not losing or not winning:
            return None
        for k in losing:
            for key in says[k]:
                target = self.by_rel.get(key.rsplit(":", 1)[0])
                if target is not None:
                    target.hub_drops.setdefault(key, coverage.LOSING_OUTCOME)
        lost = ", ".join(cond.heads[k] or "the absent else" for k in losing)
        parsed.reports.append(Report(
            event.source, event.text or flow.statement,
            f"{'roll' if kind == 'random' else 'minigame'}: losing outcome "
            f"dropped ({lost}), the outcome that moves the story on read"))
        if screen is not None and screen.kind == "screen":
            parsed.chance_screens.add(screen.source)
        return losing

    def _drop(self, parsed: FileParse, event: Event, losing: list[int]
              ) -> list[Event] | None:
        """Take the losing arms out of the chain ``event``: the one arm
        left (read in line), else None."""
        flow = event.flow
        record = parsed.menus[flow.menu]
        cond = record.condition
        for k in losing:
            _dead_records(flow.bodies[k], parsed)
        for k in reversed(losing):
            for column in (flow.bodies, record.choices,
                           record.choice_sources, cond.tests, cond.heads,
                           cond.sources, cond.phrases,
                           cond.drop_when_following):
                if k < len(column):
                    del column[k]
            if cond.when and k < len(cond.when):
                del cond.when[k]
        if len(flow.bodies) == 1:
            record.skip_reason = REASON
            return list(flow.bodies[0])
        return None

    # -- following a way -----------------------------------------------

    def _way(self, f: int, holder: list[Event], at: int, chain: Event,
             again: Any, budget: list[int] | None = None,
             seen: set[int] | None = None, hops: int = 0,
             jumped: bool = False) -> tuple[str, list[str], int, bool]:
        """Follow the way on from ``holder[at]``: ``("loop", lines,
        hops, sets)`` when it comes back to ``chain``, or to a statement
        ``again`` finds playing the roll or the minigame again from an
        earlier point, else ``("on", [], 0, False)``. An `if` chain on
        the way back, past a jump, loops when one of its blocks does; a
        chain in the arm itself, or a menu (try again, or give up), only
        when each of its blocks does; another roll or
        minigame's chain is a later round, where the way goes on, and so
        is any other screen the story waits on. Falling out of the chain
        into a label before any jump goes on too (an absent else under a
        world's screen, whose places follow it in the file). ``lines``
        are the say keys shown on the way (those of the labels it calls
        included), ``hops`` the labels it jumps to, ``sets`` whether it
        sets a value."""
        budget = [_WAY_MAX] if budget is None else budget
        seen = set() if seen is None else seen
        lines: list[str] = []
        sets = False
        on = ("on", [], 0, False)
        while True:
            budget[0] -= 1
            if budget[0] < 0:
                return on
            if at >= len(holder):
                up = self.parent.get(id(holder))
                if up is None:
                    return on
                f, holder, at = up
                at += 1
                continue
            event = holder[at]
            if event is chain or again(event):
                return "loop", lines, hops, sets
            kind = event.kind
            flow = getattr(event, "flow", None)
            if kind == "label" and not jumped:
                return on
            if kind in ("set", "assign"):
                sets = True
            if kind == "dialogue":
                if getattr(event, "phrase", None) is None:
                    lines.append(say_key(event.source, event.paragraph))
            elif kind == "fork" and flow is not None and flow.bodies:
                if id(event) in seen or self._chance_at(f, holder, at):
                    return on
                seen.add(id(event))
                record = self.parses[f][1].menus[flow.menu] \
                    if flow.menu is not None else None
                # A menu, or a chain in the arm itself (a pool member
                # drawn again only when it cannot play): each block must
                # come back; a chain on the way back, past a jump (the
                # place's own test, as the round starts over), one.
                every = record is None or record.condition is None \
                    or not jumped
                most, looped = hops, False
                for body in flow.bodies:
                    got, more, used, setting = self._way(
                        f, body, 0, chain, again, budget, seen, hops, jumped)
                    if got != "loop":
                        if every:
                            return on
                        continue
                    looped = True
                    lines += more
                    most = max(most, used)
                    sets = sets or setting
                return ("loop", lines, most, sets) if looped else on
            elif kind == "fork":
                return on
            elif kind == "screen" and flow is not None \
                    and flow.statement.startswith("call screen"):
                return on
            elif kind == "jump":
                target = flow.target if flow is not None else None
                if target is None or target not in self.labels:
                    return on
                f, holder, at = self.labels[target]
                if id(holder[at]) in seen:
                    return on
                seen.add(id(holder[at]))
                hops += 1
                jumped = True
                continue
            elif kind == "call":
                target = flow.target if flow is not None else None
                if target is not None and target in self.labels:
                    lines += self._called(target, set())
            elif kind == "return":
                return on
            at += 1

    def _chance_at(self, f: int, holder: list[Event], at: int) -> bool:
        """Whether the fork ``holder[at]`` is a roll's or a minigame's
        chain of its own (a later round)."""
        flow = holder[at].flow
        if flow.menu is None:
            return False
        record = self.parses[f][1].menus[flow.menu]
        cond = record.condition
        return cond is not None and record.screen is None \
            and (id(holder[at]) in self.wrapped or self._source_of(
                holder, at, cond.variable, cond.heads) is not None)

    def _called(self, label: str, seen: set[str]) -> list[str]:
        """The say keys of label ``label``'s block up to its `return`,
        its forks' blocks and the labels it calls included."""
        if label in seen or len(seen) > 32:
            return []
        seen.add(label)
        f, holder, at = self.labels[label]
        out: list[str] = []

        def walk(events: list[Event], start: int) -> bool:
            for event in events[start:]:
                if event.kind == "dialogue" \
                        and getattr(event, "phrase", None) is None:
                    out.append(say_key(event.source, event.paragraph))
                flow = getattr(event, "flow", None)
                if event.kind == "call" and flow is not None \
                        and flow.target in self.labels:
                    out.extend(self._called(flow.target, seen))
                if flow is not None and flow.bodies:
                    for body in flow.bodies:
                        walk(body, 0)
                if event.kind in ("return", "jump"):
                    return True
                if event.kind == "label" and event is not holder[at]:
                    return True
            return False

        walk(holder, at)
        return out


def _line(source: str) -> tuple[str, int]:
    rel, _, line = source.rpartition(":")
    try:
        return rel, int(line)
    except ValueError:
        return rel, -1


def _again(chain: Event, var: str, screen: Event | None) -> Any:
    """Whether an event plays the chain's roll or minigame again from an
    earlier point: the same screen shown (or the value drawn again) at or
    before the chain's line in its file (an exam started over from its
    first question; the next question, further on, is no such point)."""
    rel, line = _line(chain.source)
    drawn = re.compile(r"(?:^|[\s;$])" + re.escape(var) + r"\s*=(?!=)")

    def test(event: Event) -> bool:
        at_rel, at = _line(event.source)
        if at_rel != rel or at > line:
            return False
        if screen is not None:
            return event.kind == screen.kind and event.flow is not None \
                and event.flow.target == screen.flow.target
        text = event.text or ""
        return event.kind in ("set", "assign") \
            and bool(drawn.search(text)) and bool(RANDOM_CALL_RE.search(text))

    return test


def _dead_records(events: list[Event], parsed: FileParse) -> None:
    for event in events:
        flow = getattr(event, "flow", None)
        if event.kind == "fork" and flow is not None \
                and flow.menu is not None:
            parsed.menus[flow.menu].skip_reason = \
                "inside a roll or minigame's losing outcome"
            for body in flow.bodies:
                _dead_records(body, parsed)


def drawn_tests(tests: list[str | None],
                hidden: list[bool] | None = None
                ) -> list[tuple[int, str | None]] | None:
    """An `if` chain's tests (None for `else`) with each random draw in
    them decided: the arms left to read, each with its index and its test,
    an arm whose test is then always true the chain's `else`, the arms
    after it never taken. A draw is taken as holding (an encounter's
    `renpy.random.randint(1, 100) <= 13` the first time the rest of its
    test holds; a picture drawn from two, `renpy.random.randint(1, 2) ==
    1`, as its first), but as failing in an arm ``hidden`` marks: one
    that shows no line and leaves (`return`, `jump`) or whose chain shows
    lines in another arm, so that a draw never keeps a scene from the
    reader; such an arm whose test then never holds is not read. None
    when no test draws, or one draws in a way this does not read (a draw
    compared with a value the story holds)."""
    out: list[tuple[int, str | None]] = []
    changed = False
    for k, test in enumerate(tests):
        if test is None or not RANDOM_CALL_RE.search(test):
            out.append((k, test))
            if test is None:
                break
            continue
        try:
            tree = ast.parse(test.strip(), mode="eval")
        except (SyntaxError, ValueError):
            return None
        fails = hidden is not None and k < len(hidden) and hidden[k]
        got = _failing(tree.body) if fails else _holding(tree.body)
        if got is None:
            return None
        changed = True
        if got is False:
            continue
        if got is True:
            out.append((k, None))
            break
        out.append((k, ast.unparse(got)))
    if not changed:
        return None
    return out


def _draws(node: ast.AST) -> bool:
    return any(isinstance(n, ast.Call)
               and RANDOM_CALL_RE.match(ast.unparse(n.func) + "(")
               for n in ast.walk(node))


def _holding(node: ast.AST) -> ast.AST | bool | None:
    """``node`` with each part a draw decides taken as holding: True when
    it all holds then, else the rest of the test; None when a draw sits
    where this does not read it."""
    if not _draws(node):
        return node
    if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And):
        rest = []
        for value in node.values:
            got = _holding(value)
            if got is None:
                return None
            if got is not True:
                rest.append(got)
        if not rest:
            return True
        return rest[0] if len(rest) == 1 else ast.BoolOp(ast.And(), rest)
    if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
        return True
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return True if _holding(node.operand) is True else None
    if isinstance(node, ast.Compare):
        # A draw against numbers or a list written out: it can hold.
        parts = [node.left, *node.comparators]
        if all(_draws(p) or _literal_node(p) for p in parts):
            return True
        return None
    if isinstance(node, ast.Call):
        return True
    return None


def _failing(node: ast.AST) -> ast.AST | bool | None:
    """``node`` with each part a draw decides taken as failing: False when
    it never holds then, else the rest of the test; None when a draw sits
    where this does not read it."""
    if not _draws(node):
        return node
    if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And):
        rest = []
        for value in node.values:
            got = _failing(value)
            if got is None:
                return None
            if got is False:
                return False
            rest.append(got)
        return rest[0] if len(rest) == 1 else ast.BoolOp(ast.And(), rest)
    if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
        rest = []
        for value in node.values:
            got = _failing(value)
            if got is None:
                return None
            if got is not False:
                rest.append(got)
        if not rest:
            return False
        return rest[0] if len(rest) == 1 else ast.BoolOp(ast.Or(), rest)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return False if _holding(node.operand) is True else None
    if isinstance(node, ast.Compare):
        parts = [node.left, *node.comparators]
        if all(_draws(p) or _literal_node(p) for p in parts):
            return False
        return None
    if isinstance(node, ast.Call):
        return False
    return None


def _literal_node(node: ast.AST) -> bool:
    try:
        ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError):
        return False
    return True
