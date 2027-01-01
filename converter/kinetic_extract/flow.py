"""The story walk follows labels (docs/plan.md Phase 57 item 4e;
docs/extracting.md, "The walk follows labels").

Ren'Py runs a game from `label start`: on through the statements of the
label's file, past the end of a label's block into whatever follows it in
the same file, to a `jump`'s label, into a `call`'s label and back to the
statement after the call at its `return` (or at the end of a file). This
module reads the parsed scripts the same way and gives the timeline the
story events in that order, each statement once:

- A `jump` or `call` to a label goes there; a target that is no label of
  the walked scripts is reported and not followed.
- A computed target (`jump expression`, `call expression`, `$
  renpy.jump(var)`) has candidates: the labels named by a string literal
  anywhere in the game's code (parser.name_literals: not dialogue, menu
  choices or f-strings), leaving out labels literal flow reaches (found
  by a first walk without candidates) and Ren'Py's entry labels, shared
  out among the sites (item 4f): each label to the sites tied to it
  (their own expression, or the Python that sets their variable, names
  it: _tied_names), else the nearest site in its file, else the first
  site the walk reaches. A site tries its own expression's labels, then
  its share (the names a list's entries or a format string make first,
  in the script's order: kinetic_extract.computed_names), then the
  unowned labels; those not yet walked are walked
  there: for a call each as a call returning to the site, for a jump
  each as a path of its own (a fork with no join), the site's path
  ending after them, as a jump's does. With no candidate it is reported,
  not followed.
- A label a screen starts the story at (`Start("x")`) that nothing
  before reached is walked after the story (other_starts).
- The end of a file returns, as a `return` does. (In Ren'Py falling off
  the end of a file inside a call ends the game; a return keeps the
  content after the call.)
- The walk keeps the call stack (docs/plan.md Phase 60 item 9l): a
  `return` inside a called label goes on after the `call` (_Cont), only
  one with no call under way ending the story. A computed call's
  candidates return each into the next, as they are laid out, the last
  after the call. A menu's choices meet through returns (_menu_join's
  ``ups``): a choice leaving a called label meets the others in the
  caller, and a join past the call is walked as the caller's next task,
  reached through the `return` (item 9o2j: a menu or chain it meets
  before any item gets item 9o2b's line, as past any other `return`).
  So does a choice of a scene the game's code calls, read after the
  story: it goes on at the next one read (docs/plan.md Phase 68 item
  16g; a `back` op).
  A join that only returns, nothing shown before the `return`, is where
  the `return` goes on (item 9o2f), so a called label's menu at the end
  of an enclosing route continues where that route's decision does. A
  join at a block's end is named by the statement it goes on to, and
  its path goes on past the block as past an `if` that shows nothing,
  into the join of an `if` the walk lays out next (item 9o2h).
- A menu that becomes a decision (docs/plan.md Phase 60 item 4) is a
  fork whose blocks are its choices: each choice's path is walked in turn
  up to where the choices meet (_menu_join), between `menu-open`,
  `choice-open` and `menu-close` markers, then the join once. The
  `menu-close` marker's ``outcome`` says how each path ended (at the
  join, back at the menu, at the story's end) or why the menu stays
  linear. Back at the menu includes a jump to content already read from
  which straight-line code reaches the menu (item 4b): it re-reads only
  the decision's lead-in, which is not laid out again. A label two or
  more of a decision's routes go on to before the join is a shared tail
  (docs/plan.md Phase 60 item 9i): its run, read in the first route
  reaching it, is moved after the decision's last route behind a
  `shared-open` marker (lay_out_spans), leaving a `shared-mark`, and the
  `menu-close` outcomes say which routes go on to it (``then``) and
  where it leads (``shared``), filled in once the outermost menu open
  closes (resolve_region), when every route reaching it is known. The
  menu stays linear (a path rejoining content read elsewhere that is no
  shared tail, every choice empty but not all meeting at the join); a
  choice with nothing of its own gets its text as a line
  (kinetic_extract.timeline makes the decision), so a menu every choice
  of which meets the join with nothing of its own (a stat choice, item
  9o) is a decision of its choice lines. Before each menu it opens the
  walk puts a `menu-lead` marker, which the timeline makes the menu's
  line when it follows another decision's join with no item between
  (item 9o), or would hang off another decision's last item (items 9o2
  and 9o2b). A path back to content its own route read (past an `if`
  or a line, no lead-in) is a loop inside that route, no rejoin, for
  each menu whose route that is (item 9o4b). A menu nested in a
  choice's path is preceded by that choice's text as a `route-lead`
  marker once it is a decision (item 8c), a line the timeline keeps when
  the route has no item before the menu. A nested menu whose choices meet
  at the end of the enclosing choice's block, past statements that show
  nothing (a sound, a bare `with`; item 9o2i), meets where the enclosing
  menu's choices do, those statements laid out after its `menu-close`.
- A choice of a nested menu that jumps back to the label holding an
  enclosing menu or screen choice (docs/plan.md Phase 63 item 9;
  going_back) goes back to it: the choice's path ends `back` for its own
  menu and `left` for each menu between, its `menu-close` outcome gives
  the decision gone back to (``return_to``) and the choices going back
  whose only line is their text (``filler``; Phase 64 item 4), and the
  way back to the enclosing menu is no ending of that menu's route. The nested menu's
  join leaves such a choice out (_menu_join's ``back``; _back_jumps for
  the post-dominators), as it leaves out one looping back to it. A menu
  held by or going back to a menu that stays linear keeps those paths as
  rejoins (fail_backs); one whose every choice goes back ends the route
  holding it, which goes back (kinetic_extract.shared_scenes).
- A nested menu whose choices do not all meet (one ends the story or goes
  back), another going on to where an enclosing menu's do, meets at the
  first op every way there passes (docs/plan.md Phase 69 item 8b;
  menu_join's ``leaving``).
- Scenes reached from several depths (docs/plan.md Phase 61 item 13,
  Phase 69 item 8; kinetic_extract.shared_scenes, lay_out_scenes):
  where the shared tails leave a menu linear for a rejoin, the region of
  the outermost menu open is laid out as scenes: each choice's events
  are cut at every place a path elsewhere in the region rejoins, a menu,
  an `if` or a line, the head its route and each run from such a place a
  scene, a span of the nearest decision enclosing (in the layout) every
  route and scene going on to it, holding the menus inside it as
  decisions (a `sharedHolding` span), a route or scene going on into
  another naming it in ``then``. lay_out_spans lays out a scene inside
  another's run where its decision's `menu-close` falls in that run.
- A 'which path to follow first' menu (docs/plan.md Phase 61 item 10;
  kinetic_extract.follow_first proves it): before the walk, the `if`
  chain each storyline ends in becomes a `jump` to the join
  (_follow_first), so the menu is a decision whose routes are the
  storylines, all meeting there; the CLI makes it a pure choice. A
  scene its chains' arms show between storylines (Phase 63 item 5) is
  read once, from one arm, on the way to the join: the chains go to that
  arm, whose `jump` goes to the join; after the walk _lay_out_between
  moves it before the menu's `menu-close` as a shared span every route
  goes on to, marked `between` (a scene it does not find there makes
  the menu a near miss, Phase 63 item 6). A menu nested in a storyline
  whose ways meet at the chain meets at that `jump`, the routes' join:
  its decision continues there, past the route holding it.
- An `if` chain the parser reads as a fork (docs/plan.md Phase 60 item 6)
  is laid out as such a menu, its arms the choices: an arm with nothing
  of its own gets its label in parentheses as its line
  (MenuRecord.line_of, the marker's ``arm``), and an arm whose path leads
  back to the chain keeps it linear.
- A chain on its label's parameter that every call gives a literal
  (docs/plan.md Phase 60 item 9k; parser.FlowStep.pick) is no menu: each
  task carries the values of the call it is in, and the walk goes into
  the arm they pick (outside a call, the parameters' defaults). A later
  call of a label already walked reads, of each such chain the walk
  passed, the arm its values pick that no earlier call read, then
  returns, as the callee's path would.

- A loop only a shown screen's `timer` ends (docs/plan.md Phase 68 item
  1; _timer_loops): the `jump` closing it goes where the timer's action
  jumps, so the loop is read once and a menu whose choice stays in it is
  a decision meeting the others there.
- A timed choice's time-out (docs/plan.md Phase 68 item 1b;
  add_timeouts, before the walk): a menu a shown screen's `timer` runs
  over gains a last choice, `(Let the time run out)`, jumping where the
  timer jumps (a literal, a variable's one literal value at the `show
  screen` or the statement's argument for the screen's parameter),
  unless a choice already goes there; a one-choice menu the parser read
  as narration is a menu again. A trial walk (settle_timeouts) drops a
  time-out the walk would keep its menu linear with. A menu shown on its
  own timed choice screen (`menu (screen="timed", r="too_slow"):`) and
  a choice made on a screen with a timer gain one too, a choice whose
  argument names the label its screen's buttons jump to goes there, and
  a `call screen` of a countdown that only its timer ends is a `jump`
  to the timer's label (item 1c).

After the story the walk can go on from more labels: each `--also-label`
(a Ren'Py entry label such as `splashscreen` the walk never runs, say),
then with `--include-unreached` every label still unreached that holds
dialogue, in file order.

With no `label start` (and no `--label`) the scripts are read in file
order, as before this walk. Labels and scripts the walk never reaches are
listed in the ledger's `walk` and the summary; the reports their
statements made, and their menus' decisions, are left out. Where the walk
left each say line, and why each label it did not read was not, is its
WalkLines, the coverage report's facts (kinetic_extract.coverage).
"""

from __future__ import annotations

from bisect import bisect_right
from collections import Counter, deque
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field, replace
from typing import Any

import ast
import itertools
import re

from . import conditions
from .chance import random_names
from .computed_names import ComputedNames
from .handed_labels import Handed, Turns
from .shared_scenes import Reading, Scenes
from .parser import (CALL_SCREEN, Event, FileParse, FlowStep, Report,
                     ScreenTimer, call_arguments, code_literals, say_key,
                     spaced_action)

_FLOW_KINDS = frozenset({"jump", "call", "return", "fork", "screen"})
# Story events whose file counts as reached or not: what makes an item, a
# line, a picture, a video or a timed pause (one over no picture change is
# an item of its own, docs/plan.md Phase 66 item 3).
_STORY_KINDS = frozenset({"dialogue", "visual", "video", "pause"})
# Events that show no item but leave another picture or sound behind.
_CHANGES = frozenset({"hide", "stop-movie", "audio"})
NOT_REACHED = "not reached from label {start}"
# Why a call is not read again where kinetic_extract.called_again says no more.
READ_ALREADY = "the label is read already"
# What a file of labels called again has after its script's name, and a label
# in one after its own (kinetic_extract.called_again).
COPIES = "~"
NOT_WALKED = ("not reached: no path of the walk reaches it (what comes "
              "before it in its label jumps, calls or returns elsewhere)")
NOT_LAID_OUT = ("inside a block the walk does not read (an if chain not "
                "converted, a loop or another statement's block): its "
                "lines are not laid out")
# Markers a shared tail's run may not hold (docs/plan.md Phase 60 item
# 9i): a shared tail holds no decision (plan_span), only cross-linked
# menus' scenes do (lay_out_scenes; Phase 61 item 13).
_MARKER_KINDS = frozenset({"menu-open", "choice-open", "menu-close",
                           "choice-text", "route-lead", "menu-lead",
                           "path-end",
                           "shared-mark", "shared-open"})
# How a shared tail's path ends -> the span's `result`.
_SPAN_RESULT = {"join": "continue", "exit": "ending", "menu": "return"}
# Keys of shared tails, unique in a run of the converter: a route's
# `then` and its span meet by key (kinetic_extract.cli gives the ids).
_SPAN_KEYS = itertools.count(1)


@dataclass
class _Op:
    """One step of the walk's program: a story event (``emit``), a
    ``label``, ``call``/``jump`` (``target`` a label name, None when
    computed), ``goto`` (``to`` an op index), ``return``, the ``end`` of a
    file, a ``fork`` (``alts`` the op index each block starts at), or a
    ``back``, where the game's code goes on once the scene it called (the
    label ``target``) returns (docs/plan.md Phase 68 item 16g)."""

    kind: str
    file: int
    event: Event | None = None
    source: str = ""
    statement: str = ""
    target: str | None = None
    to: int = -1
    alts: list[int] = field(default_factory=list)
    candidates: list[str] = field(default_factory=list)
    scope: str | None = None
    # A computed target's names as a list's entries or a format string
    # make them, in the script's order (kinetic_extract.computed_names).
    made: list[str] = field(default_factory=list)
    # A menu that becomes a decision: its index in its file's menus, and
    # the op index each alternative's block ends at (its `goto`).
    menu: int | None = None
    alt_ends: list[int] = field(default_factory=list)
    # A chain whose arm each call of its label picks (docs/plan.md Phase
    # 60 item 9k; parser.FlowStep.pick): its ChainCondition.
    pick: Any = None
    # An `if` chain the walk does not convert: its heads and whether its
    # arms only jump (parser.FlowStep.heads, ``bare``).
    heads: list[str] = field(default_factory=list)
    bare: bool = False
    # A `jump` closing a loop only a screen's timer ends, now going where
    # the timer jumps: its FileParse.timer_loops record (_timer_loops).
    timer: dict[str, Any] | None = None
    # A jump a kept screen's button makes (one of its fork's
    # alternatives; docs/plan.md Phase 68 item 14d).
    screen_alt: bool = False
    # A fork of a kept screen's buttons, and whether a menu's choice
    # block holds the op, or an `if` block inside one (_successors).
    screen: bool = False
    in_choice: bool = False
    # The menu fork whose choice block holds the op, through the `if`
    # chains in it (_successors), or -1.
    choice_of: int = -1
    # A menu every choice of which is used up once taken and comes back
    # to it: once none is left Ren'Py goes on past its statement, its
    # fall-through (docs/plan.md Phase 68 item 16b; _fall_throughs).
    falls_through: bool = False
    # The calls a shown screen's buttons make that are not read at the
    # screen (`Call ("x")`, parser.spaced_action), read after the story
    # (docs/plan.md Phase 68 item 16e; screen_calls).
    calls: list[FlowStep] = field(default_factory=list)
    # A menu's choice -> the spans of ops besides its block that are read
    # as its own: the arm of a chain straight after the menu that it takes
    # (docs/plan.md Phase 69 item 6; kinetic_extract.straight_after).
    own: dict[int, list[tuple[int, int]]] = field(default_factory=dict)
    # The statement a `call` op was made of (kinetic_extract.called_again).
    step: Any = None


class _Cont:
    """Where the walk goes on after a `call` (docs/plan.md Phase 60 item
    9l): ``task``, the walk's task for the statement after the call (or
    the next computed candidate, or the next arm a later call reads),
    whose mark names this object; ``done`` once a path took the callee's
    `return` there or a menu's join was walked in its place, so the task
    is not walked again. ``call``: the statement after the call, where
    Ren'Py's `return` goes; not the next label a computed call walks,
    which only the walk's layout puts next. ``reached`` once a path of the
    callee came to its `return` (or a file's end) there, as Ren'Py's flow
    does: a continuation walked with none, its callee's every path
    stopping elsewhere, is walked only so its lines are laid out
    (docs/plan.md Phase 60 item 9o4d)."""

    __slots__ = ("task", "done", "call", "reached", "r0")

    def __init__(self, call: bool = True) -> None:
        self.task: tuple[Any, ...] = ()
        self.done = False
        self.call = call
        self.reached = False
        self.r0 = 0


@dataclass
class Walk:
    """The story events in walk order, for kinetic_extract.timeline: each
    ``(parse, event)``; a ``flush`` event marks a file's end in a
    file-order walk. ``record`` is the ledger's `walk`, ``summary`` its
    summary lines."""

    events: list[tuple[FileParse, Event]]
    record: dict[str, Any]
    summary: list[str]
    # Where the walk left each say statement, for the coverage report
    # (kinetic_extract.coverage); a file-order walk reads every line it
    # parses, in no label.
    lines: WalkLines | None = None
    # The chains read in the choices of the menu straight before them
    # (straight_after.Folded.chains).
    straight: list[Any] = field(default_factory=list)
    # What a trial walk changed on the parses, put back since
    # (settle_straight, take_up).
    changed: list[Any] = field(default_factory=list)


@dataclass
class WalkLines:
    """What the walk did with the story's say statements (docs/plan.md
    Phase 68 item 5): ``says``, each say key of a line the program holds
    -> (whether the walk read it, whether any label leads to it at all,
    the label it is in); ``reached``, the labels the walk read; and
    ``unreached``, each label it did not -> (why, the label the reason
    comes from when it is another's that leads to this one, else None).
    No ``sources`` marks a file-order walk."""

    says: dict[str, tuple[bool, bool, str | None]]
    reached: set[str]
    unreached: dict[str, tuple[str, str | None]]
    # Each label's source (its `label` line).
    sources: dict[str, str] = field(default_factory=dict)
    # The same facts as ``says`` for each statement of the program that
    # shows no line (a menu, an `if` chain, a jump), by its source: a say
    # line the program does not hold (a menu's caption, a line of a
    # block not read) is where its innermost such statement is.
    steps: dict[str, tuple[bool, bool, str | None]] = field(
        default_factory=dict)


def _screen_actions(screens: dict[str, tuple[list[FlowStep], list[str]]],
                    name: str) -> list[FlowStep]:
    """The `Jump`/`Call` actions of a screen and the screens it `use`s,
    in order, each screen once."""
    out: list[FlowStep] = []
    seen: set[str] = set()
    todo = [name]
    while todo:
        screen = todo.pop(0)
        if screen in seen or screen not in screens:
            continue
        seen.add(screen)
        actions, uses = screens[screen]
        out += actions
        todo += uses
    return out


def _bound_actions(blocks: dict[str, tuple[str, list, str]],
                   step: FlowStep, written: list[FlowStep],
                   bound: dict[tuple[str, str], list[FlowStep]]
                   ) -> list[FlowStep]:
    """The jumps and calls a screen's buttons make of the arguments the
    statement showing it passes (`call screen door("yard")` of a
    `Jump(where)` button; docs/plan.md Phase 68 item 14): the labels no
    action written in the screen names, read as the hubs read the screen
    (``bound`` caches them by screen and arguments)."""
    from .hubs import HubFail, read_screen, screen_args
    args = screen_args(step.statement)
    if not args or not step.target:
        return []
    key = (step.target, args)
    if key not in bound:
        named = {a.target for a in written}
        try:
            buttons = read_screen(step.target, blocks, args=args)
        except HubFail:
            buttons = []
        out: list[FlowStep] = []
        for button in buttons:
            for act in button.actions:
                if act.kind in ("jump", "call") and act.target \
                        and act.target not in named:
                    named.add(act.target)
                    out.append(FlowStep(act.kind, button.source,
                                        step.statement, act.target))
        bound[key] = out
    return bound[key]


def _program(parses: list[tuple[str, FileParse]], sets: bool = False,
             assigns: bool = False) -> tuple[list[_Op], dict[str, int]]:
    """The scripts as one program: each file's events in order then its
    ``end``; fork blocks after all files, each ending in a ``goto`` back
    after its fork. A shown screen with `Jump`/`Call` actions is a fork
    of those, and of going on past it. Labels map to their op (the
    first, in walk order, of a name defined twice). The parser's ``set``
    events are ``set`` ops with ``sets`` (Resets), else left out; its
    ``assign`` events too with ``assigns`` (kinetic_extract.values, item
    9q)."""
    ops: list[_Op] = []
    labels: dict[str, int] = {}
    screens: dict[str, tuple[list[FlowStep], list[str]]] = {}
    blocks: dict[str, tuple[str, list, str]] = {}
    for rel, parsed in parses:
        for name, flow in parsed.screens.items():
            screens.setdefault(name, flow)
        for name, (head, block) in parsed.screen_blocks.items():
            blocks.setdefault(name, (head, block, rel))
    bound: dict[tuple[str, str], list[FlowStep]] = {}
    screen_forks: set[int] = set()
    # Each list of a shown screen's jumps -> the label it is written at.
    buttons: dict[tuple[int, ...], str] = {}
    pending: list[tuple[int, list[list[FlowStep]] | list[list[Event]]]] = []

    def add(step: FlowStep, f: int, event: Event | None = None) -> None:
        if step.kind == "label":
            labels.setdefault(step.target or "", len(ops))
        alternatives: list[list[FlowStep]] | list[list[Event]] = \
            step.alternatives
        kind = step.kind
        target = step.target
        calls: list[FlowStep] = []
        waits = parses[f][1].timer_waits.get(step.source) \
            if kind == "screen" else None
        if waits is not None:
            # A `call screen` that waits for its timer (add_timeouts).
            kind, target = "jump", waits
        if kind == "screen":
            # A kept screen's targets are read one after another, as
            # before docs/plan.md Phase 68 item 7b: not an action written
            # `Jump ("x")`, which only a layout reads (hubs): read so, a
            # screen the story comes back to is no story a reader meets.
            written = _screen_actions(screens, step.target or "")
            actions = [a for a in written if not spaced_action(a)]
            calls = [a for a in written if a.kind == "call"
                     and spaced_action(a)]
            actions += _bound_actions(blocks, step, written, bound)
            taken = parses[f][1].timeouts_taken.get(step.source)
            if taken is not None:
                # A timer whose time-out is a menu's route (add_timeouts).
                actions = [a for a in actions if a.source != taken]
            alternatives = [[a] for a in actions] + [[]]
            if parses[f][1].relname.endswith(COPIES):
                # A map shown in a label called again: its buttons' jumps are
                # written once for all the copies.
                jumps = [[a] for a in actions if a.kind == "jump"]
                if len(jumps) > 1:
                    alternatives = [[a] for a in actions
                                    if a.kind != "jump"] + [[FlowStep(
                                        "buttons", step.source,
                                        step.statement, step.target,
                                        alternatives=jumps)], []]
            kind = "fork" if actions else "goto"
            if actions:
                screen_forks.add(len(ops))
        if kind == "buttons":
            jumps_to = tuple(id(jump) for jump, in alternatives)
            kind, target = "jump", buttons.get(jumps_to)
            if target is None:
                kind = "fork"
                name = f"{step.target}{COPIES}buttons{len(buttons)}"
                buttons[jumps_to] = name
                labels[name] = len(ops)
                screen_forks.add(len(ops))
        if kind == "fork" and (step.menu is not None
                               or step.pick is not None):
            alternatives = step.bodies
        if kind == "fork":
            pending.append((len(ops), alternatives))
        ops.append(_Op(kind, f, event, step.source, step.statement,
                       target, to=len(ops) + 1,
                       candidates=list(step.candidates), scope=step.scope,
                       menu=step.menu if kind == "fork" else None,
                       pick=step.pick if kind == "fork" else None,
                       heads=list(step.heads) if kind == "fork" else [],
                       bare=step.bare, screen=len(ops) in screen_forks
                       and step.kind != "buttons",
                       calls=calls, step=step))

    def add_event(event: Event, f: int) -> None:
        if event.kind == "set" or event.kind == "assign":
            if sets and (event.kind == "set" or assigns):
                ops.append(_Op("set", f, event, event.source))
        elif event.kind == "label":
            labels.setdefault(event.name or "", len(ops))
            ops.append(_Op("label", f, event, event.source))
        elif event.kind in _FLOW_KINDS and event.flow is not None:
            add(event.flow, f)
        else:
            ops.append(_Op("emit", f, event, event.source))

    for f, (_rel, parsed) in enumerate(parses):
        for event in parsed.events:
            add_event(event, f)
        ops.append(_Op("end", f))
    while pending:
        at, alternatives = pending.pop(0)
        fork = ops[at]
        for steps in alternatives:
            fork.alts.append(len(ops))
            for step in steps:
                if isinstance(step, Event):
                    add_event(step, fork.file)
                else:
                    add(step, fork.file)
                    if at in screen_forks:
                        ops[fork.alts[-1]].screen_alt = True
            fork.alt_ends.append(len(ops))
            if fork.menu is not None or fork.in_choice:
                # A menu's choice block, and the blocks of the `if`
                # chains in it (_successors).
                held = at if fork.menu is not None else fork.choice_of
                for m in range(fork.alts[-1], len(ops)):
                    ops[m].in_choice = True
                    ops[m].choice_of = held
            ops.append(_Op("goto", fork.file, to=at + 1))
    _timer_loops(parses, ops, labels)
    _fall_throughs(parses, ops, labels)
    computed = [op for op in ops
                if op.kind in ("jump", "call") and op.target is None]
    if computed:
        names = ComputedNames([parsed for _rel, parsed in parses], labels)
        for op in computed:
            op.made = names.of(op.statement, op.scope)
    return ops, labels


# How many ops a choice's way back to its menu may pass (_fall_throughs).
_FALL_THROUGH_MAX = 5000


def _fall_throughs(parses: list[tuple[str, FileParse]], ops: list[_Op],
                   labels: dict[str, int]) -> None:
    """Mark the menus that fall through once used up (docs/plan.md Phase
    68 item 16b): a menu written `menu: set x`, or one each choice of
    which has a test its own block makes false (`"Ask" if not asked:`
    with `$ asked = True`), every choice's every way coming back to the
    menu. Ren'Py drops each choice as it is taken, and once none is left
    it goes on to the statement after the menu, so that statement is the
    menu's way on (_successors). Menus nested in a choice are judged
    first, so an outer menu's choice may come back through one."""
    exit_ = len(ops)
    found: list[tuple[int, str]] = []
    for n in range(exit_ - 1, -1, -1):
        op = ops[n]
        if op.kind != "fork" or op.menu is None:
            continue
        record = parses[op.file][1].menus[op.menu]
        record.falls_through = None
        by = _used_up(record) if record.condition is None \
            and record.screen is None and op.alts else None
        if by is not None:
            found.append((n, by))
    if not found:
        return
    succ = _successors(ops, labels, {})
    before = _Before(ops, succ, labels.get("start"))
    for n, by in found:
        op = ops[n]
        # Where it goes on, past the ends of blocks it closes.
        on, m, steps = {n + 1}, n + 1, 0
        while m < exit_ and ops[m].kind == "goto" and not ops[m].source \
                and steps < _CHAIN_MAX:
            m, steps = ops[m].to, steps + 1
            on.add(m)
        ways = [_comes_back(ops, labels, succ, lo, n, on, before)
                for lo in op.alts]
        if not all(ways) or "menu" not in ways:
            continue
        op.falls_through = True
        succ[n] = succ[n] + [n + 1]
        at = ops[m].source if m < exit_ else ""
        if not at and m < exit_:
            at = f"the end of {parses[ops[m].file][0]}"
        parses[op.file][1].menus[op.menu].falls_through = {
            "by": by, "at": at or "the story's end"}


def _used_up(record: Any) -> str | None:
    """How each choice of the menu ``record`` is gone once taken: `set`,
    the menu has a `set` clause; `tests`, each choice's test is false
    once the assignments written in its block have run; else None."""
    from .hubs import CHANCE, UNKNOWN, evaluate
    from .parser import statement_word
    if any(statement_word(text.strip()) == "set"
           for _source, text in record.passed):
        return "set"
    if not record.choice_tests \
            or len(record.choice_tests) != len(record.choices):
        return None
    for k, test in enumerate(record.choice_tests):
        if not test:
            return None
        state: dict[str, Any] = {}
        for name, operator, expression in (
                record.assignments[k] if k < len(record.assignments)
                else ()):
            if operator != "=":
                state.pop(name, None)
                continue
            try:
                state[name] = ast.literal_eval(expression.strip())
            except (ValueError, SyntaxError, TypeError, MemoryError,
                    RecursionError):
                state.pop(name, None)
        if not state:
            return None
        got = evaluate(test, state)
        if got is UNKNOWN or got is CHANCE or bool(got):
            return None
    return "tests"


class _Before:
    """What the walk has read by a menu fork: the ops written before it in
    its file, and those the story reaches from its `start` label without
    passing it (a menu does not dominate them in the graph from `start`,
    _post_dominators on the graph reversed: one pass for every menu)."""

    def __init__(self, ops: list[_Op], succ: list[list[int]],
                 start: int | None) -> None:
        self.ops = ops
        size = len(succ)
        self.pre = [-1] * size
        self.post = [-1] * size
        if start is None:
            return
        back: list[list[int]] = [[] for _ in range(size)]
        for n, nexts in enumerate(succ):
            for m in nexts:
                if m < size:
                    back[m].append(n)
        back[start].append(size)   # the root, as the reversed exit
        idom = _post_dominators(back)
        children: list[list[int]] = [[] for _ in range(size)]
        for n, d in enumerate(idom):
            if 0 <= d < size and d != n:
                children[d].append(n)
        clock = 0
        stack: list[tuple[int, int]] = [(start, 0)]
        self.pre[start] = clock
        while stack:
            node, k = stack[-1]
            if k < len(children[node]):
                stack[-1] = (node, k + 1)
                child = children[node][k]
                clock += 1
                self.pre[child] = clock
                stack.append((child, 0))
            else:
                stack.pop()
                self.post[node] = clock

    def has(self, m: int, menu: int) -> bool:
        """Whether op ``m`` is read by the time the walk is at ``menu``."""
        if m < menu and self.ops[m].file == self.ops[menu].file:
            return True
        if self.pre[m] < 0:
            return False   # the story does not reach it from `start`
        # Read before unless the menu dominates it.
        return not (self.pre[menu] >= 0
                    and self.pre[menu] <= self.pre[m] <= self.post[menu])


def _straight_to(ops: list[_Op], labels: dict[str, int], m: int,
                 menu: int) -> bool:
    """Whether op ``m`` runs straight to the fork ``menu`` as the walk's
    way back to a menu reads it (_way_to_menu in follow_labels): labels,
    story lines and the ends of blocks, jumps before the first line."""
    lead, steps = False, 0
    while 0 <= m < len(ops) and steps < _LEAD_IN_MAX:
        if m == menu:
            return True
        op = ops[m]
        if op.kind in ("label", "emit"):
            lead = lead or (op.event is not None
                            and op.event.kind in _STORY_KINDS)
            m += 1
        elif op.kind == "goto":
            m = op.to
        elif op.kind == "jump" and op.target in labels and not lead:
            m = labels[op.target or ""]
        else:
            return False
        steps += 1
    return False


def _comes_back(ops: list[_Op], labels: dict[str, int],
                succ: list[list[int]], lo: int, menu: int, on: set[int],
                before: _Before) -> str | None:
    """Where every way on from op ``lo``, a choice's block, leads: `menu`
    when one comes back to the fork ``menu``, `on` when each goes on to
    where the menu does (``on``, the statement after it: a counter's
    `if` jumping there once every choice is taken); None when one
    reaches the exit (a `return`, a file's end, a jump the walk does not
    follow) or stays away for good, or past _FALL_THROUGH_MAX ops. A way
    reaching what the story read before the menu (``before``) must run
    straight from there to the menu, as the walk's way back does: a menu
    behind an `if` there (a guard on what the menu uses up, the game's
    own way past it) is read as before."""
    exit_ = len(ops)
    seen = {lo}
    back_at: set[int] = set()   # ops read before, running to the menu
    todo = [lo]
    while todo:
        m = todo.pop()
        if m == menu or m in on:
            continue
        if before.has(m, menu):
            if not _straight_to(ops, labels, m, menu):
                return None
            back_at.add(m)
            continue
        for x in succ[m]:
            if x >= exit_:
                return None
            if x not in seen:
                if len(seen) >= _FALL_THROUGH_MAX:
                    return None
                seen.add(x)
                todo.append(x)
    # Each op reached must be able to come back or go on: no loop
    # elsewhere that never leads to the menu.
    preds: dict[int, list[int]] = {}
    for m in seen:
        if m != menu and m not in on and m not in back_at:
            for x in succ[m]:
                preds.setdefault(x, []).append(m)
    ends = {menu} | on | back_at
    back = set(ends)
    todo = list(ends)
    while todo:
        m = todo.pop()
        for p in preds.get(m, ()):
            if p not in back:
                back.add(p)
                todo.append(p)
    if not back >= seen:
        return None
    return "menu" if menu in seen or back_at else "on"


# How many ops the search for a loop a screen's timer ends reads from
# the `show screen`, and how many a loop may hold.
_TIMER_REACH_MAX = 20000
_TIMER_LOOP_MAX = 5000


def _op_line(op: _Op) -> int | None:
    """The line number of an op's source, None for an op with none."""
    if not op.source:
        return None
    line = op.source.rpartition(":")[2]
    return int(line) if line.isdigit() else None


def _open_alts(ops: list[_Op], hides: dict[tuple[int, str], list[int]],
               n: int, screen: str) -> list[int]:
    """The blocks of fork op ``n`` (their first ops) that pass no `hide
    screen` of ``screen`` before their first statement: a choice of a
    countdown's menu that hides it first, say, is no way the countdown
    runs on."""
    op = ops[n]
    lines = hides.get((op.file, screen))
    if not lines or not _block_fork(op):
        return list(op.alts)
    out: list[int] = []
    low = _op_line(op) or 0
    for k, alt in enumerate(op.alts):
        own = _alt_lines(ops, op, k)
        if not own or not any(low < h < min(own) for h in lines):
            out.append(alt)
        if own:
            low = max(own)
    return out


def _screen_hides(parses: list[tuple[str, FileParse]]
                  ) -> dict[tuple[int, str], list[int]]:
    """Each `hide screen` line, by file index and screen."""
    hides: dict[tuple[int, str], list[int]] = {}
    for f, (_rel, parsed) in enumerate(parses):
        for line, name in parsed.screen_hides:
            hides.setdefault((f, name), []).append(line)
    return hides


def _block_fork(op: _Op) -> bool:
    """Whether op ``op`` is a fork of blocks written under it (a menu, an
    `if` chain, a loop), not a screen's actions."""
    return op.kind == "fork" and bool(op.alts) \
        and not op.statement.startswith(("show screen", "call screen"))


def _alt_lines(ops: list[_Op], op: _Op, k: int) -> list[int]:
    """The line numbers of the statements of block ``k`` of fork ``op``
    (its own, not a nested block's), in its file."""
    end = op.alt_ends[k] if k < len(op.alt_ends) else op.alts[k]
    return [line for m in range(op.alts[k], end)
            if ops[m].file == op.file
            and (line := _op_line(ops[m])) is not None]


def _passes_hide(ops: list[_Op], hides: dict[tuple[int, str], list[int]],
                 n: int, screen: str) -> bool:
    """Whether op ``n`` passes a `hide screen` of ``screen`` on its way to
    the next statement of its file: for a fork of blocks, past its
    blocks' statements (a `hide screen` in a block is that block's,
    _open_alts)."""
    lines = hides.get((ops[n].file, screen))
    at = _op_line(ops[n])
    if not lines or at is None:
        return False
    if _block_fork(ops[n]):
        at = max([at] + [line for k in range(len(ops[n].alts))
                         for line in _alt_lines(ops, ops[n], k)])
    exit_ = len(ops)
    m = n + 1
    while m < exit_ and ops[m].kind != "end" \
            and _op_line(ops[m]) is None:
        m += 1
    upto = _op_line(ops[m]) if m < exit_ and ops[m].file == ops[n].file \
        else None
    return any(at < h and (upto is None or h < upto) for h in lines)


def screen_timers(parses: list[tuple[str, FileParse]]
                  ) -> dict[str, ScreenTimer]:
    """Each screen's `timer` that jumps to one label (parser.ScreenTimer;
    docs/plan.md Phase 68 item 1): its own, else the first of the
    screens it includes with `use`, which counts as its own (item 1b)."""
    own: dict[str, ScreenTimer] = {}
    screens: dict[str, tuple[list[FlowStep], list[str]]] = {}
    for _rel, parsed in parses:
        for name, timer in parsed.screen_timers.items():
            own.setdefault(name, timer)
        for name, flow in parsed.screens.items():
            screens.setdefault(name, flow)
    if not own:
        return {}
    out: dict[str, ScreenTimer] = {}
    for name in set(screens) | set(own):
        seen: set[str] = set()
        todo = [name]
        while todo:
            screen = todo.pop(0)
            if screen in seen:
                continue
            seen.add(screen)
            if screen in own:
                out[name] = own[screen]
                break
            todo += screens.get(screen, ([], []))[1]
    return out


def shown_timer(parses: list[tuple[str, FileParse]],
                timers: dict[str, ScreenTimer], op: _Op
                ) -> ScreenTimer | None:
    """The timer a `show screen` op starts (screen_timers), its
    ``screen`` the screen shown and its ``target`` the label it jumps to:
    for a `Jump` of a variable, the label the variable names there
    (FileParse.timer_targets, add_timeouts), else None."""
    if not op.statement.startswith("show screen") or op.target is None:
        return None
    timer = timers.get(op.target)
    if timer is None:
        return None
    target = timer.target
    if timer.variable is not None:
        target = parses[op.file][1].timer_targets.get(op.source, "")
    if not target:
        return None
    return replace(timer, screen=op.target, target=target)


def _timer_loops(parses: list[tuple[str, FileParse]], ops: list[_Op],
                 labels: dict[str, int]) -> None:
    """A loop only a shown screen's `timer` ends is read once, then goes
    on where the timer's action jumps (docs/plan.md Phase 68 item 1): a
    `show screen S` whose screen's `timer` jumps to label X
    (parser.ScreenTimer); from it, past no `hide screen S`, the walk
    reaches a `jump` back into what it read whose label leads only back
    into the loop (no way out: no `return`, a file's end, a computed
    jump, a menu or a screen's actions; not X; at most _TIMER_LOOP_MAX
    ops, one of them a story event). Each such `jump` now goes to X, its
    ``FileParse.timer_loops`` record saying so. Any other loop, and one
    whose screen's timer only hides it, is as before."""
    timers = screen_timers(parses)
    if not timers:
        return
    shown: dict[int, Any] = {}
    for n, op in enumerate(ops):
        timer = shown_timer(parses, timers, op)
        if timer is not None and timer.target in labels:
            shown[n] = timer
    shows = list(shown)
    if not shows:
        return
    exit_ = len(ops)
    hides = _screen_hides(parses)

    def passes_hide(n: int, screen: str) -> bool:
        return _passes_hide(ops, hides, n, screen)

    def nexts(n: int, screen: str, menus: bool = True
              ) -> list[int] | None:
        """The ops after op ``n``; None at a way out of a loop (a show of
        the timer's own screen again goes on past it), and without
        ``menus`` at a menu or a screen's actions too."""
        op = ops[n]
        if op.kind in ("emit", "label", "call", "set") or (
                op.statement.startswith("show screen")
                and op.target == screen):
            return [n + 1]
        if op.kind == "goto":
            return [op.to]
        if op.kind == "jump":
            return [labels[op.target]] if op.target in labels else None
        if op.kind == "fork" and (menus or (
                op.menu is None and not op.statement.startswith(
                    ("show screen", "call screen")))):
            return _open_alts(ops, hides, n, screen)
        return None

    def closed(start: int, stop: int, screen: str) -> bool:
        """Whether every way from op ``start`` stays in the loop."""
        seen = {start}
        todo = [start]
        story = False
        while todo:
            n = todo.pop()
            if n == stop or len(seen) > _TIMER_LOOP_MAX \
                    or passes_hide(n, screen):
                return False
            op = ops[n]
            story = story or (op.kind == "emit" and op.event is not None
                              and op.event.kind in _STORY_KINDS)
            got = nexts(n, screen, menus=False)
            if got is None:
                return False
            for m in got:
                if not 0 <= m < exit_:
                    return False
                if m not in seen:
                    seen.add(m)
                    todo.append(m)
        return story

    def after(m: int, stop: int, screen: str) -> list[int]:
        """The ops the search goes on to from op ``m``: none at the
        timer's label or past a `hide screen`."""
        return [] if m == stop or passes_hide(m, screen) \
            else (nexts(m, screen) or [])

    found: dict[int, tuple[int, Any]] = {}
    for show in shows:
        timer = shown[show]
        stop = labels[timer.target]
        if passes_hide(show, timer.screen):
            continue
        # A depth-first search from the statement after the show: a jump
        # to an op on its path is a jump back into what the walk read.
        colour: dict[int, int] = {show + 1: 1}
        back: list[tuple[int, int]] = []
        stack = [(show + 1, after(show + 1, stop, timer.screen))]
        while stack and len(colour) < _TIMER_REACH_MAX:
            n, todo = stack[-1]
            if not todo:
                colour[n] = 2
                stack.pop()
                continue
            m = todo.pop(0)
            if not 0 <= m < exit_:
                continue
            if colour.get(m) == 1:
                if ops[n].kind == "jump":
                    back.append((n, m))
                continue
            if m in colour:
                continue
            colour[m] = 1
            stack.append((m, after(m, stop, timer.screen)))
        for n, m in back:
            if n not in found and closed(m, stop, timer.screen):
                found[n] = (show, timer)
    for n, (show, timer) in found.items():
        op = ops[n]
        parsed = parses[op.file][1]
        record = parsed.timer_loops.setdefault(op.source, {
            "source": op.source, "statement": op.statement,
            "loop": op.target, "screen": timer.screen,
            "shown": ops[show].source, "timer": timer.source,
            "timerStatement": timer.statement, "goesTo": timer.target,
            "notConverted": [{"source": s, "statement": t}
                             for s, t in timer.unconverted],
            "walked": False, "menus": []})
        op.target = timer.target
        op.timer = record


# How many ops the search for the menus a shown timer runs over reads.
_TIMEOUT_REACH_MAX = 20000
# Why a one-choice menu that lost its time-out (settle_timeouts) is no
# decision: its narration lines are what the story shows.
ONE_CHOICE = ("one choice, read as narration lines (its caption, its "
              "choice text) and its block read on")


def _menu_steps(parsed: FileParse) -> dict[int, FlowStep]:
    """Each menu's fork FlowStep in ``parsed``, by the menu's index."""
    out: dict[int, FlowStep] = {}

    def steps(stream: list[FlowStep]) -> None:
        for step in stream:
            if step.kind == "fork" and step.menu is not None:
                out.setdefault(step.menu, step)
            for body in step.bodies:
                events(body)
            for alt in step.alternatives:
                steps(alt)

    def events(stream: list[Event]) -> None:
        steps([event.flow for event in stream if event.flow is not None])

    events(parsed.events)
    return out


def _call_in(text: str, name: str) -> ast.Call | None:
    """The call ``name(...)`` that ``text`` (a `screen` or `show screen`
    statement) holds, read as Python; None when it has no arguments or
    does not read."""
    m = re.search(r"\b" + re.escape(name) + r"\s*\(", text)
    if m is None:
        return None
    depth, at = 0, m.end() - 1
    for k in range(at, len(text)):
        if text[k] == "(":
            depth += 1
        elif text[k] == ")":
            depth -= 1
            if depth == 0:
                try:
                    node = ast.parse(name + text[at:k + 1], mode="eval").body
                except SyntaxError:
                    return None
                return node if isinstance(node, ast.Call) else None
    return None


def _argument(timer: ScreenTimer, statement: str,
              shown: ast.Call | None = None) -> tuple[bool, Any]:
    """The value a `show screen` statement gives the screen's parameter
    ``timer.variable`` (`show screen countdown("too_slow", 3)` for
    `screen countdown(timer_jump, time):`), or a menu's arguments
    ``shown`` give it (`menu (screen="timed", r="too_slow"):`, item 1c):
    ``(False, None)`` when the variable is no parameter of the screen;
    else ``(True, value)``, the argument's (or the parameter's
    default's) literal, None when it is no literal."""
    head = _call_in(timer.head, timer.screen)
    if head is None:
        return False, None
    names = [a.id for a in head.args if isinstance(a, ast.Name)]
    defaults = {k.arg: k.value for k in head.keywords if k.arg}
    names += list(defaults)
    if timer.variable not in names:
        return False, None
    if shown is None:
        shown = _call_in(statement, timer.screen)
    given: ast.AST | None = defaults.get(timer.variable or "")
    if shown is not None:
        at = names.index(timer.variable or "")
        if at < len(shown.args):
            given = shown.args[at]
        for k in shown.keywords:
            if k.arg == timer.variable:
                given = k.value
    try:
        return True, ast.literal_eval(given) if given is not None else None
    except ValueError:
        return True, None


def _jumped_to(bodies: list[list[Event]]) -> set[str]:
    """The labels the `jump` and `call` statements of ``bodies`` (their
    own, not a nested block's) go to."""
    return {event.flow.target for body in bodies for event in body
            if event.flow is not None and event.flow.target
            and event.flow.kind in ("jump", "call")}


def _one_choice_span(parsed: FileParse, event: Event
                     ) -> tuple[list[Event], int, int, int] | None:
    """Where a one-choice menu's narration sits (parser.OneChoice): the
    event list holding its choice line ``event``, the index its lines
    start at (its caption's, else the choice's), the choice line's index
    and the index past its block's events; None when it is not found."""
    one = event.one_choice

    def find(stream: list[Event]) -> list[Event] | None:
        for e in stream:
            if e is event:
                return stream
            if e.flow is not None:
                for body in e.flow.bodies:
                    got = find(body)
                    if got is not None:
                        return got
        return None

    stream = find(parsed.events)
    if stream is None or one is None:
        return None
    at = next(k for k, e in enumerate(stream) if e is event)
    rel = _line(event.source)[0]
    start = at
    if one.caption_line is not None and at > 0 \
            and stream[at - 1].kind == "dialogue" \
            and stream[at - 1].source == f"{rel}:{one.caption_line}":
        start = at - 1
    end = at + 1
    while end < len(stream) and _line(stream[end].source)[0] == rel \
            and _line(stream[end].source)[1] <= one.last:
        end += 1
    return stream, start, at, end


def _promote(parsed: FileParse, one: Any, stream: list[Event], start: int,
             at: int, end: int) -> tuple[Any, FlowStep]:
    """A one-choice menu read as narration made a menu again (docs/plan.md
    Phase 68 item 1b): a MenuRecord of its caption and choice, and a fork
    event in place of its lines whose one block is the choice's block."""
    from . import text_tags
    from .parser import LABEL_MAX, PROMPT_MAX, MenuRecord
    caption = one.caption
    record = MenuRecord(
        source=one.source, statement=one.statement,
        decision_id=one.decision_id,
        prompt=(text_tags.cut(caption, PROMPT_MAX) if caption is not None
                else conditions.default_prompt(conditions.ENGLISH)),
        prompt_defaulted=caption is None, caption=caption,
        choices=[text_tags.cut(one.text.strip(), LABEL_MAX)],
        whole_choices=[one.text.strip()],
        choice_sources=[stream[at].source], choice_tests=[None],
        choice_arguments=[one.arguments],
        caption_source=(f"{_line(one.source)[0]}:{one.caption_line}"
                        if one.caption_line is not None else one.source),
        assignments=[[]], assignment_sources=[[]])
    parsed.menus.append(record)
    step = FlowStep("fork", one.source, one.statement,
                    menu=len(parsed.menus) - 1,
                    bodies=[stream[at + 1:end]])
    fork = Event("fork", one.source, text=one.statement, flow=step)
    # What settle_timeouts puts back should the menu stay linear: its
    # narration lines, then its block (as written: _argument_jump may
    # change the menu's).
    record.one_choice = (fork, stream[start:at + 1], stream[at + 1:end])
    stream[start:end] = [fork]
    return record, step


def _timeout_nexts(ops: list[_Op], labels: dict[str, int],
                   hides: dict[tuple[int, str], list[int]], n: int,
                   screen: str) -> list[int]:
    """The ops the search for a timer's menus goes on to from op ``n``
    (add_timeouts): on through lines, labels, calls (past the callee),
    jumps to a label, `if` chains and loops the walk does not convert
    (each block) and other screens shown (past their actions); none at a
    `return`, a file's end, a computed jump or a `call screen`."""
    op = ops[n]
    if op.kind in ("emit", "label", "call", "set") or (
            op.statement.startswith("show screen") and op.target == screen):
        return [n + 1]
    if op.kind == "goto":
        return [op.to]
    if op.kind == "jump":
        return [labels[op.target]] if op.target in labels else []
    if op.kind == "fork":
        if op.statement.startswith("show screen"):
            return op.alts[-1:]
        if op.statement.startswith("call screen"):
            return []
        return _open_alts(ops, hides, n, screen)
    return []


def _menu_screen(statement: str) -> tuple[str, ast.Call] | None:
    """The choice screen a menu's arguments name (`menu (screen="timed",
    t=2, r="too_slow"):`, docs/plan.md Phase 68 item 1c) and its
    arguments read as Python, which Ren'Py gives that screen beside its
    `items`; None for a menu with no literal `screen` argument."""
    from .renpy_lexer import _Cursor
    m = re.match(r"\s*menu\b\s*(?:[A-Za-z_][\w.]*\s*)?(?=\()", statement)
    if m is None:
        return None
    cur = _Cursor(statement)
    cur.pos = m.end()
    text = cur.parenthesised()
    if text is None:
        return None
    try:
        node = ast.parse("menu" + text, mode="eval").body
    except SyntaxError:
        return None
    if not isinstance(node, ast.Call):
        return None
    for k in node.keywords:
        if k.arg == "screen" and isinstance(k.value, ast.Constant) \
                and isinstance(k.value.value, str):
            return k.value.value, node
    return None


def _closure(screens: dict[str, tuple[list[FlowStep], list[str]]],
             name: str) -> list[str]:
    """``name`` and the screens it includes with `use`, each once."""
    out: list[str] = []
    todo = [name]
    while todo:
        screen = todo.pop(0)
        if screen in out:
            continue
        out.append(screen)
        todo += screens.get(screen, ([], []))[1]
    return out


def _one_choices(parsed: FileParse) -> list[Event]:
    """The choice lines of the one-choice menus ``parsed`` reads as
    narration (parser.OneChoice), in its events and blocks."""
    out: list[Event] = []

    def walk(stream: list[Event]) -> None:
        for event in stream:
            if event.one_choice is not None:
                out.append(event)
            if event.flow is not None:
                for body in event.flow.bodies:
                    walk(body)

    walk(parsed.events)
    return out


def _choice_label(arguments: str | None, key: str) -> str | None:
    """The literal a choice's arguments (`(label="y")`, as written) give
    the keyword ``key``, None for none (item 1c)."""
    if not arguments:
        return None
    try:
        node = ast.parse("choice" + arguments, mode="eval").body
    except SyntaxError:
        return None
    if not isinstance(node, ast.Call):
        return None
    for k in node.keywords:
        if k.arg == key and isinstance(k.value, ast.Constant) \
                and isinstance(k.value.value, str):
            return k.value.value
    return None


def _argument_jumps(parses: list[tuple[str, FileParse]],
                    labels: dict[str, int],
                    screens: dict[str, tuple[list[FlowStep], list[str]]],
                    jumps: dict[str, str]) -> None:
    """A menu shown on its own choice screen whose buttons jump to a label
    a choice's argument names (parser.FileParse.screen_argument_jumps;
    docs/plan.md Phase 68 item 1c): each choice whose arguments give that
    keyword a label of the game goes there, as Ren'Py's button does, its
    block not run (reported when it holds anything)."""
    for _rel, parsed in parses:
        steps: dict[int, FlowStep] | None = None
        for idx, record in enumerate(parsed.menus):
            if _argument_key(record.statement, screens, jumps) is None:
                continue
            if steps is None:
                steps = _menu_steps(parsed)
            step = steps.get(idx)
            if step is not None:
                _argument_jump(parsed, record, step, labels, screens, jumps)


def _argument_key(statement: str,
                  screens: dict[str, tuple[list[FlowStep], list[str]]],
                  jumps: dict[str, str]) -> tuple[str, str] | None:
    """The screen a menu statement shows its choices on and the choice
    argument that screen's buttons jump to (_argument_jumps), None for
    none."""
    shown = _menu_screen(statement) \
        if statement.lstrip().startswith("menu") else None
    if shown is None:
        return None
    key = next((jumps[s] for s in _closure(screens, shown[0])
                if s in jumps), None)
    return (shown[0], key) if key is not None else None


def _argument_jump(parsed: FileParse, record: Any, step: FlowStep,
                   labels: dict[str, int],
                   screens: dict[str, tuple[list[FlowStep], list[str]]],
                   jumps: dict[str, str]) -> None:
    """One menu's choices sent where its screen's buttons jump
    (_argument_jumps)."""
    found = _argument_key(record.statement, screens, jumps)
    if found is None:
        return
    shown, key = found
    for k, arguments in enumerate(record.choice_arguments):
        target = _choice_label(arguments, key)
        if target is None or target not in labels \
                or k >= len(step.bodies):
            continue
        if any(e.kind not in ("label",) for e in step.bodies[k]
               if not (e.kind == "jump" and e.flow is not None
                       and e.flow.target == target)):
            parsed.reports.append(Report(
                record.choice_sources[k]
                if k < len(record.choice_sources) else record.source,
                record.statement,
                f"choice {k + 1} of a menu shown on screen "
                f"{shown}, whose button jumps to the label its "
                f"{key} argument names ({target}): its block is "
                "not run and is left out"))
        statement = f"jump {target}"
        step.bodies[k] = [Event(
            "jump", record.choice_sources[k], text=statement,
            flow=FlowStep("jump", record.choice_sources[k],
                          statement, target))]
        if k < len(record.assignments):
            record.assignments[k] = []
        if k < len(record.assignment_sources):
            record.assignment_sources[k] = []


def add_timeouts(parses: list[tuple[str, FileParse]],
                 start_label: str | None = None,
                 base: str | None = None) -> None:
    """A timed choice's time-out (docs/plan.md Phase 68 items 1b and 1c):
    a menu a screen's `timer` runs over gains one more choice, the route
    a reader who lets the time run out takes.

    A screen (or a screen it includes with `use`) whose `timer` jumps to
    one label (screen_timers): `Jump("x")`, or `Jump(v)`, the label the
    variable ``v`` names there (the statement's argument for a parameter
    of the screen, else its one literal value at that statement,
    kinetic_extract.values; with no one literal value naming a label,
    reported and not followed). The timer runs over:

    - from a `show screen S`, past no `hide screen S`, along every way
      the story goes (_timeout_nexts) up to the timer's own label, each
      first menu met (a `call screen` choice, screen_choices, among
      them), a one-choice menu the parser read as narration
      (parser.OneChoice) among them, made a menu again (_promote); the
      label its value names there is FileParse.timer_targets', for
      every later walk;
    - a menu shown on S as its own choice screen (`menu (screen="S",
      r="too_slow"):`, item 1c; its arguments are the screen's), a
      one-choice one made a menu again;
    - a choice made on screen S by `call screen S` (item 1c).

    Where its label is none of the labels the menu's choices jump or
    call to, the menu gains a last choice labelled in the converter's
    words in the ``base`` language (conditions.TIMEOUT), its block a
    `jump` to that label, and MenuRecord.timeout says so; a shown
    screen's timer `Jump` is no longer one of its actions
    (FileParse.timeouts_taken), which the walk would read first. A menu
    two timers with different labels run over gains none (reported). A
    `call screen S` of a screen with no action but its timer waits until
    the timer jumps: the walk reads it as a `jump` to the label
    (FileParse.timer_waits). A menu's own screen whose buttons jump to a
    label a choice's argument names sends each such choice there first
    (_argument_jumps). Runs once per run (FileParse.timeouts_read on the
    first file's parse)."""
    if not parses or parses[0][1].timeouts_read:
        return
    parses[0][1].timeouts_read = True
    timers = screen_timers(parses)
    jumps: dict[str, str] = {}
    acts: set[str] = set()
    screens: dict[str, tuple[list[FlowStep], list[str]]] = {}
    for _rel, parsed in parses:
        for name, key in parsed.screen_argument_jumps.items():
            jumps.setdefault(name, key)
        acts |= parsed.screen_acts
        for name, flow in parsed.screens.items():
            screens.setdefault(name, flow)
    if not timers and not jumps:
        return
    ops, labels = _program(parses)
    if jumps:
        _argument_jumps(parses, labels, screens, jumps)
    if not timers:
        return
    # Where a timer starts: (kind, file index, source, statement, screen,
    # what) for each `show screen` op (what: its op index), each `call
    # screen` op of a screen that waits for its timer, each menu shown on
    # its own screen (what: its record or one-choice event) and each
    # `call screen` choice (what: its record).
    sites: list[tuple[str, int, str, str, str, Any]] = []
    hides = _screen_hides(parses)
    for n, op in enumerate(ops):
        if op.target not in timers:
            continue
        if op.statement.startswith("show screen"):
            sites.append(("show", op.file, op.source, op.statement,
                          op.target or "", n))
        elif op.statement.startswith("call screen") and op.kind != "jump" \
                and op.menu is None \
                and not acts & set(_closure(screens, op.target or "")) \
                and not _acting_shown(ops, n, screens, acts, hides):
            sites.append(("wait", op.file, op.source, op.statement,
                          op.target or "", n))
    shows = [what for kind, *_rest, what in sites if kind == "show"]
    for f, (_rel, parsed) in enumerate(parses):
        for record in parsed.menus:
            if record.screen is not None:
                name = record.screen.screen.name
                if name in timers:
                    sites.append(("call", f, record.source, record.statement,
                                  name, record))
                continue
            shown = _menu_screen(record.statement) \
                if record.statement.lstrip().startswith("menu") else None
            if shown is not None and shown[0] in timers:
                sites.append(("menu", f, record.source, record.statement,
                              shown[0], record))
        for event in _one_choices(parsed):
            shown = _menu_screen(event.one_choice.statement)
            if shown is not None and shown[0] in timers:
                sites.append(("menu", f, event.one_choice.source,
                              event.one_choice.statement, shown[0], event))
    if not sites:
        return
    # A `Jump` of the screen's parameter: the statement's argument (a
    # menu's arguments); of another variable: its value there.
    given: dict[str, Any] = {}
    for kind, _f, source, statement, screen, _what in sites:
        timer = timers[screen]
        if timer.variable is not None and timer.screen == screen:
            call = None
            if kind == "menu":
                # Ren'Py passes a menu's keyword arguments to its screen
                # beside `items`.
                call = _menu_screen(statement)[1]
                call = ast.Call(call.func, [], call.keywords)
            param, value = _argument(timer, statement, call)
            if param:
                given[source] = value
    wanted = {timers[screen].variable for _k, _f, source, _s, screen, _w
              in sites if source not in given} - {None}
    # The label each site's timer jumps to, by the site's source.
    target_at: dict[str, str] = {}
    from .interpolation import Unknown
    values = None
    if wanted:
        from .values import Values
        values = Values(parses, {}, None, start_label, names=wanted)
    for kind, f, source, statement, screen, _what in sites:
        timer = timers[screen]
        if timer.variable is None:
            target_at[source] = timer.target
            continue
        if source in given:
            value = given[source]
            if value is None:
                value = Unknown(f"is the screen's parameter, which "
                                "this statement gives no literal")
        else:
            value = values.at_statement(source, statement).get(
                timer.variable)
        if type(value) is str and value in labels:
            target_at[source] = value
            if kind == "show":
                parses[f][1].timer_targets[source] = value
            continue
        why = (value.reason if isinstance(value, Unknown)
               else f"is {value!r}, which names no label of the game")
        parses[f][1].reports.append(Report(
            source, statement,
            f"the timer of screen {screen} at {timer.source} jumps "
            f"to the label {timer.variable} names, and {timer.variable} "
            f"{why}: its time-out is not converted"))
    exit_ = len(ops)
    # Each menu a timer runs over, by its record or one-choice event: its
    # file, the record or event, and each run ``(the timer, its label
    # set, the source it starts at, the shown op's file parse or None)``.
    timed: dict[int, tuple[int, Any, int | None,
                           list[tuple[ScreenTimer, str, Any]]]] = {}
    for show in shows:
        timer = shown_timer(parses, timers, ops[show])
        if timer is None or timer.target not in labels \
                or _passes_hide(ops, hides, show, timer.screen):
            continue
        stop = labels[timer.target]
        seen = {show}
        todo = [show + 1]
        while todo and len(seen) < _TIMEOUT_REACH_MAX:
            n = todo.pop()
            if n in seen or not 0 <= n < exit_ or n == stop:
                continue
            seen.add(n)
            op = ops[n]
            what: Any = None
            if op.kind == "fork" and op.menu is not None:
                record = parses[op.file][1].menus[op.menu]
                if record.condition is None:
                    what = record
            elif op.kind == "emit" and op.event is not None \
                    and op.event.one_choice is not None:
                # A one-choice menu read as narration (_promote).
                what = op.event
            if what is not None:
                timed.setdefault(id(what), (op.file, what, op.menu, []))[
                    3].append((timer, ops[show].source,
                               parses[ops[show].file][1]))
                continue
            if _passes_hide(ops, hides, n, timer.screen):
                continue
            todo += _timeout_nexts(ops, labels, hides, n, timer.screen)
    for kind, f, source, statement, screen, what in sites:
        if source not in target_at:
            continue
        timer = replace(timers[screen], screen=screen,
                        target=target_at[source])
        if kind == "wait":
            # A `call screen` that waits for its timer: a jump there.
            parsed = parses[f][1]
            parsed.timer_waits[source] = timer.target
            parsed.reports[:] = [r for r in parsed.reports
                                 if not (r.source == source
                                         and r.reason == CALL_SCREEN)]
            parsed.reports.append(Report(
                source, statement,
                f"call screen {screen}: it has no action but the timer at "
                f"{timer.source}, so it waits until the time runs out and "
                f"goes to label {timer.target}"
                + (f" (the value of {timer.variable})" if timer.variable
                   else "")
                + "; the walk reads it as a jump there"))
        elif kind in ("menu", "call"):
            idx = None if isinstance(what, Event) else next(
                i for i, r in enumerate(parses[f][1].menus) if r is what)
            timed.setdefault(id(what), (f, what, idx, []))[3].append(
                (timer, source, None))
    steps: dict[int, dict[int, FlowStep]] = {}
    for f, what, idx, runs in timed.values():
        parsed = parses[f][1]
        one = what.one_choice if isinstance(what, Event) else None
        source, statement = (one.source, one.statement) if one is not None \
            else (what.source, what.statement)
        goes_to = {timer.target for timer, _at, _in in runs}
        if len(goes_to) > 1:
            parsed.reports.append(Report(
                source, statement,
                "the timers of the screens shown before this menu jump to "
                f"different labels ({', '.join(sorted(goes_to))}): no "
                "time-out route"))
            continue
        timer, shown, _in = runs[0]
        if one is not None:
            span = _one_choice_span(parsed, what)
            found = _argument_key(one.statement, screens, jumps)
            if span is None or timer.target in _jumped_to(
                    [span[0][span[2] + 1:span[3]]]) or (
                    found is not None and _choice_label(
                        one.arguments, found[1]) == timer.target):
                continue
            record, step = _promote(parsed, one, *span)
            _argument_jump(parsed, record, step, labels, screens, jumps)
        else:
            record = what
            step = steps.setdefault(f, _menu_steps(parsed)).get(idx)
            if step is None or timer.target in _jumped_to(step.bodies):
                continue
        _add_timeout(record, step, timer, shown, base,
                     [(shown_in, at, t.source) for t, at, shown_in in runs
                      if shown_in is not None])
    _take_timers(parses)


def _acting_shown(ops: list[_Op], n: int,
                  screens: dict[str, tuple[list[FlowStep], list[str]]],
                  acts: set[str], hides: dict[tuple[int, str], list[int]]
                  ) -> bool:
    """Whether a screen with actions of its own (a button's, a key's) may
    still be showing at op ``n``, a `call screen`: a `show screen` of one
    in its file between the label before it and it, by line, not hidden
    again before it. Its action may end the `call screen`'s wait (a
    minigame's keys beside its countdown, item 1c), so the walk does not
    read that as waiting for the timer."""
    at = _op_line(ops[n])
    if at is None:
        return True
    start = max((line for op in ops if op.file == ops[n].file
                 and op.kind == "label"
                 and (line := _op_line(op)) is not None and line < at),
                default=0)
    for op in ops:
        line = _op_line(op) if op.file == ops[n].file else None
        if line is None or not start < line < at:
            continue
        text = op.statement
        if text.startswith("show screen") and op.target is not None \
                and acts & set(_closure(screens, op.target)):
            if not any(line < h < at
                       for h in hides.get((op.file, op.target), [])):
                return True
    return False


def _add_timeout(record: Any, step: FlowStep, timer: ScreenTimer,
                 shown: str, base: str | None,
                 shows: list[tuple[Any, str, str]]) -> None:
    """Give ``record`` (``step`` its fork) its time-out (add_timeouts): a
    last choice labelled in the converter's words, its block a `jump` to
    the timer's label; ``shown`` where the timer starts, ``shows`` the
    shown screens' ``(FileParse, source, timer source)``."""
    k = len(record.choices)
    label = conditions.timeout_label(base or conditions.ENGLISH)
    record.choices.append(label)
    if len(record.whole_choices) == k:
        record.whole_choices.append(label)
    record.choice_sources.append(record.source)
    for per in (record.choice_tests, record.choice_phrases,
                record.choice_arguments):
        if len(per) == k:
            per.append(None)
    if record.route_labels and len(record.route_labels) == k:
        record.route_labels.append(label)
    if len(record.assignments) == k:
        record.assignments.append([])
    if len(record.assignment_sources) == k:
        record.assignment_sources.append([])
    if record.screen is not None:
        # A choice made on a screen (item 1c): a route no button takes.
        record.screen.routes.append([])
        record.screen.arms.append("")
    statement = f"jump {timer.target}"
    step.bodies.append([Event(
        "jump", record.source, text=statement,
        flow=FlowStep("jump", record.source, statement, timer.target))])
    record.timeout = {
        "choice": k, "screen": timer.screen,
        "shown": shown, "timer": timer.source,
        "timerStatement": timer.statement, "goesTo": timer.target,
        "variable": timer.variable,
        "notConverted": [{"source": src, "statement": text}
                         for src, text in timer.unconverted]}
    record.timeout_shows = shows
    record.timeout_step = step


def _take_timers(parses: list[tuple[str, FileParse]]) -> None:
    """FileParse.timeouts_taken from the menus with a time-out: each
    `show screen` whose timer's `Jump` a menu's time-out reads."""
    for _rel, parsed in parses:
        parsed.timeouts_taken.clear()
    for _rel, parsed in parses:
        for record in parsed.menus:
            if record.timeout is not None:
                for shown_in, source, timer in record.timeout_shows:
                    shown_in.timeouts_taken[source] = timer


def _stream_of(parsed: FileParse, event: Event) -> list[Event] | None:
    """The event list of ``parsed`` (its events, or a block's) holding
    ``event``."""
    def find(stream: list[Event]) -> list[Event] | None:
        for e in stream:
            if e is event:
                return stream
            if e.flow is not None:
                for body in e.flow.bodies:
                    got = find(body)
                    if got is not None:
                        return got
        return None
    return find(parsed.events)


def _walk_state(parses: list[tuple[str, FileParse]]) -> list[Any]:
    """What a walk (follow_labels) changes on the parses, to put back
    after a trial walk (settle_timeouts): each file's reports, statement
    hook counts and loops a timer ends, and each menu's record of the
    walk."""
    import copy
    keys = ("skip_reason", "stat_choice", "follow_first",
            "follow_first_miss", "follow_first_join")
    return [(parsed, list(parsed.reports), list(parsed.hook_converted),
             list(parsed.read_converted),
             copy.deepcopy(parsed.timer_loops),
             [(record, {key: copy.deepcopy(getattr(record, key))
                        for key in keys}) for record in parsed.menus])
            for _rel, parsed in parses]


def _put_back(state: list[Any]) -> None:
    """The parses as _walk_state found them."""
    for parsed, reports, hooks, read, loops, records in state:
        parsed.reports[:] = reports
        parsed.hook_converted[:] = hooks
        parsed.read_converted[:] = read
        parsed.timer_loops.clear()
        parsed.timer_loops.update(loops)
        for record, values in records:
            for key, value in values.items():
                setattr(record, key, value)


def _straight_after(parses: list[tuple[str, FileParse]], ops: list[_Op],
                    labels: dict[str, int], entries: set[str]) -> Any:
    """Read each chain straight after the menu whose choices decide it in
    that menu's choices (docs/plan.md Phase 69 item 6; kinetic_extract.
    straight_after), ``entries`` the labels the walk may come to otherwise
    than by the scripts' jumps; the chain's record says so."""
    from .straight_after import READ_IN, fold
    got = fold(parses, ops, labels, {labels[name] for name in entries
                                     if name in labels})
    for cond, menus, _fork in got.chains:
        menu = menus[0]
        cond.record.skip_reason = READ_IN.format(
            what="if chain" if menu.condition is not None
            else "screen choice" if menu.screen is not None else "menu",
            menu=menu.source)
    return got


def settle_straight(parses: list[tuple[str, FileParse]],
                    start_label: str | None = None,
                    also_labels: list[str] | None = None,
                    include_unreached: bool = False) -> Walk | None:
    """Keep a chain straight after its menu a decision of its own where
    reading it in that menu's choices (_straight_after) would cost one
    (docs/plan.md Phase 69 item 6): trial walks (their changes to the
    parses put back after), one with every such chain a decision and one
    with it read so, find each menu of its choices that is a decision only
    in the first, and each chain that follows such a menu and would lie in
    a choice of it only in the second, where it cannot follow it. Returns
    the last walk with the chains as settled, for take_up; None when there
    was no such chain to try."""
    chains = [parsed.menus[event.flow.menu].condition
              for _rel, parsed in parses for event in _forks(parsed.events)
              if event.flow is not None and event.flow.menu is not None]
    chains = [cond for cond in chains if cond is not None
              and cond.kind == "follows"]

    def walk() -> tuple[Walk, set[int], set[tuple[int, int]]]:
        """The walk, the menus it kept linear and the chains in a choice
        of the menu they follow."""
        state = _walk_state(parses)
        got = follow_labels(parses, start_label, also_labels,
                            include_unreached)
        got.changed = _walk_state(parses)
        _put_back(state)
        linear: set[int] = set()
        within: set[tuple[int, int]] = set()
        around: list[Any] = []
        for parsed, event in got.events:
            if event.kind == "menu-open":
                record = parsed.menus[int(event.name or "")]
                cond = record.condition
                if cond is not None and any(
                        cond.follow is one for one in around):
                    within.add((id(record), id(cond.follow)))
                around.append(record)
            elif event.kind == "menu-close":
                around.pop()
                if (event.outcome or {}).get("linear"):
                    linear.add(id(parsed.menus[int(event.name or "")]))
        return got, linear, within

    if not chains:
        return None
    settled, linear, within = walk()
    if not settled.straight:
        return settled
    for cond in chains:
        cond.apart = True
    _none, linear_before, within_before = walk()
    for cond in chains:
        cond.apart = False
    while settled.straight:
        lost = linear - linear_before
        held = {menu for _chain, menu in within - within_before}
        apart = [cond for cond, menus, _fork in settled.straight
                 if any(id(menu) in lost or id(menu) in held
                        for menu in menus)]
        if not apart:
            break
        for cond in apart:
            cond.apart = True
        settled, linear, within = walk()
    return settled


def take_up(walk: Walk) -> Walk:
    """The trial walk ``walk`` as the story's: what it changed on the
    parses done again."""
    _put_back(walk.changed)
    return walk


def _forks(events: list[Event]) -> Iterator[Event]:
    """Each fork among ``events`` and in their blocks."""
    for event in events:
        if event.kind == "fork" and event.flow is not None:
            yield event
            for body in event.flow.bodies:
                yield from _forks(body)


def settle_timeouts(parses: list[tuple[str, FileParse]],
                    start_label: str | None = None,
                    also_labels: list[str] | None = None,
                    include_unreached: bool = False) -> None:
    """Keep a time-out only where it leaves its menu a decision
    (docs/plan.md Phase 68 item 1b): a trial walk (its changes to the
    parses put back after) finds each menu add_timeouts gave a time-out
    that the walk keeps linear with it, a route of the time-out rejoining
    content read elsewhere, say, or the other choices meeting past
    content they then each read; that menu loses its time-out, reported,
    and is as before (a one-choice menu its narration again, as is one
    the walk never reaches)."""
    timed = [(parsed, record) for _rel, parsed in parses
             for record in parsed.menus if record.timeout is not None]
    if not timed:
        return
    state = _walk_state(parses)
    walk = follow_labels(parses, start_label, also_labels, include_unreached)
    _put_back(state)
    linear: dict[int, str] = {}
    walked: set[int] = set()
    for parsed, event in walk.events:
        if event.kind != "menu-close" or event.outcome is None \
                or not (event.name or "").isdigit():
            continue
        record = parsed.menus[int(event.name or "")]
        walked.add(id(record))
        why = event.outcome.get("linear")
        if why and record.timeout is not None:
            linear.setdefault(id(record), why)
    for parsed, record in timed:
        if id(record) in linear:
            _drop_timeout(parsed, record, linear[id(record)])
        elif id(record) not in walked and record.one_choice is not None:
            _drop_timeout(parsed, record, None)
    _take_timers(parses)


def _drop_timeout(parsed: FileParse, record: Any, why: str | None) -> None:
    """``record`` as before add_timeouts gave it a time-out: its time-out
    choice and block taken off, or a one-choice menu's narration put
    back; reported with ``why`` the walk keeps it linear."""
    timeout = record.timeout
    record.timeout = None
    if why is not None:
        parsed.reports.append(Report(
            record.source, record.statement,
            f"the time-out of the timer of screen {timeout['screen']} at "
            f"{timeout['timer']} (to label {timeout['goesTo']}) is not "
            f"converted: with it the menu would stay linear ({why})"))
    if record.one_choice is not None:
        fork, head, block = record.one_choice
        stream = _stream_of(parsed, fork)
        if stream is not None:
            at = next(k for k, e in enumerate(stream) if e is fork)
            stream[at:at + 1] = head + block
        record.one_choice = None
        record.skip_reason = ONE_CHOICE
        return
    k = timeout["choice"]
    del record.timeout_step.bodies[k]
    for per in (record.choices, record.whole_choices,
                record.choice_sources, record.choice_tests,
                record.choice_phrases, record.route_labels,
                record.assignments, record.assignment_sources,
                record.choice_arguments):
        if len(per) > k:
            del per[k]
    if record.screen is not None:
        for per in (record.screen.routes, record.screen.arms,
                    record.screen.label_from):
            if len(per) > k:
                del per[k]


# How far a choice's post-dominator chain is read when the choices do not
# all meet (one ends the story): they meet within a scene, not a chapter.
_CHAIN_MAX = 5000
# How many ops a jump back to a menu may pass on its way there (a lead-in
# of story lines, or a run of labels and jumps).
_LEAD_IN_MAX = 5000
# How menu_reason says that no choice of a menu goes on.
_ALL_BACK = "every choice goes back to "
# How many calls out a menu's join is looked for (item 9l).
_UP_MAX = 64


class _Unknown(Exception):
    """Where the choices of the menu at op ``args[0]`` meet is not known
    yet (_menu_join)."""


def _menu_join(ops: list[_Op], n: int, ipdom: list[int],
               within: list[int], ups: list[int] | tuple[int, ...] = (),
               back: frozenset[int] = frozenset(),
               known: dict[int, int] | None = None,
               again: Callable[[int, int], bool] = lambda m, n: False,
               ends: Callable[[int, int], bool] = lambda n, met: True
               ) -> tuple[int, int]:
    """Where the choices of the menu fork ``n`` meet (docs/plan.md Phase
    60 item 4): ``(op, level)``, ``(-1, 0)`` for nowhere. Each choice's
    post-dominator chain is read from its block's start, the ops of the
    menu's own choices left out, those of a menu nested in one too
    (``within``: a choice that falls through meets the others after the
    menu, not in its own lines); a choice whose chain passes the menu
    itself loops back to it and is left out. The join is the first op
    common to the most remaining chains: the fork's immediate
    post-dominator when every choice gets there; otherwise where most of
    them meet, so a choice that ends the story leaves the others their
    join. A lone remaining choice, or one with a chain beside choices
    that end at once, meets the story at the first op past its block.

    The graph's exit is a `return` (or a file's end) as much as the
    story's end. Inside a call (item 9l) ``ups`` are the ops the walk
    returns to, innermost first: a chain reaching the exit goes on at
    the next of them, a level up, so choices meet past the `call` when
    they leave the called label. ``level`` is how many calls the join
    lies outside the menu's own.

    ``back``: the menus of the decisions enclosing this menu's choices
    (docs/plan.md Phase 63 item 9): a choice whose chain passes one,
    meeting no other choice's chain before it, goes back to it, and is
    left out as one looping back to this menu is. (Choices whose chains
    meet before such a menu, a route of it looping back past this menu's
    join, meet there as before.)

    A chain that comes to a menu one of whose choices ends the story goes
    on where the others of that menu meet: only the route that ends does
    (docs/plan.md Phase 69 item 8c), as far as an op that leads back to a
    menu asked before (``again``, of an op and the menu the chain is of),
    where no choices meet. ``ends`` says whether a choice of a menu does
    end the story, by a way that does not come to where the others meet.
    ``known`` keeps those places from one menu to the next, for the same
    ``ipdom``."""
    known = {} if known is None else known
    asked: list[int] = []
    while True:
        # Each menu on the way first, its own way on before it.
        try:
            if not asked:
                join = _menu_meets(ops, n, ipdom, within, ups, back, known,
                                   again)
                break
            met, _level = _menu_meets(ops, asked[-1], ipdom, within, (),
                                      frozenset(), known, again)
            at = asked.pop()
            known[at] = met if met >= 0 and ends(at, met) else len(ops)
        except _Unknown as unknown:
            asked.append(unknown.args[0])
            known[asked[-1]] = len(ops)   # should it come round to itself
    if join[0] < 0 and ops[n].falls_through:
        # A menu used up meets past its statement (docs/plan.md Phase 68
        # item 16b) when its chains meet nowhere, as when an enclosing
        # menu's choices pass there too.
        return n + 1, 0
    return join


def _menu_meets(ops: list[_Op], n: int, ipdom: list[int],
                within: list[int], ups: list[int] | tuple[int, ...],
                back: frozenset[int], known: dict[int, int],
                again: Callable[[int, int], bool]) -> tuple[int, int]:
    """_menu_join's reading of the post-dominator chains."""
    exit_ = len(ops)

    def onward(m: int, level: int) -> int:
        """The next op of a chain past op ``m``."""
        if ipdom[m] != exit_ or level < len(ups) or ops[m].menu is None:
            return ipdom[m]
        if m not in known:
            raise _Unknown(m)
        return known[m]

    fork = ops[n]
    blocks = list(zip(fork.alts, fork.alt_ends))
    common = ipdom[n]
    if 0 <= common < exit_ and not _held_in(within, common, n) \
            and not any(_within(common, spans)
                        for spans in fork.own.values()) \
            and not any(_chain_passes(ipdom, lo, back, exit_)
                        for lo, _hi in blocks):
        return common, 0   # every choice gets there: the usual case
    chains: list[list[tuple[int, int]]] = []
    # Per chain kept, whether it stopped at a menu of ``back``.
    going: list[bool] = []
    for k, (lo, hi) in enumerate(blocks):
        own = fork.own.get(k, ())
        chain: list[tuple[int, int]] = []
        m, level, looping, steps = lo, 0, False, 0
        gone = False
        ended = False   # past a menu one of whose choices ends the story
        while steps <= _CHAIN_MAX:
            if m == exit_ and level < len(ups):
                # A return: on in the caller, after its call.
                m, level = ups[level], level + 1
                chain.append((m, level))
                m, steps = onward(m, level), steps + 1
                continue
            if not 0 <= m < exit_ or ended and again(m, n):
                break
            if m == n and level == 0:
                looping = True
                break
            if m in back and level == 0:
                gone = True
                break
            if level or not (lo <= m <= hi or _within(m, own)
                             or _held_in(within, m, n)):
                chain.append((m, level))
            on = ipdom[m] if ops[m].menu is not None and again(m, n) \
                else onward(m, level)
            ended = ended or on != ipdom[m]
            m, steps = on, steps + 1
        if not looping:
            chains.append(chain)
            going.append(gone)
    if any(going):
        sets = [set(chain) for chain in chains]
        chains = [chain for i, chain in enumerate(chains)
                  if not going[i] or any(sets[i] & other
                                         for j, other in enumerate(sets)
                                         if j != i)]
    if len(chains) == 1:
        return chains[0][0] if chains[0] else (-1, 0)
    count: dict[tuple[int, int], int] = {}
    for chain in chains:
        for m in set(chain):
            count[m] = count.get(m, 0) + 1
    best = max(count.values(), default=0)
    if best < 2:
        reaching = [chain for chain in chains if chain]
        return reaching[0][0] if len(reaching) == 1 else (-1, 0)
    for chain in chains:
        for m in chain:
            if count[m] == best:
                return m
    return -1, 0


def _orders(goes_to: list[list[int]]) -> list[tuple[list[int], list[int]]]:
    """Two orders of the ops, each with every op before those it goes on to,
    ways that come round again aside: each op's place in it, and the last
    place it comes to. One op comes to another only when both orders say so
    (_leads)."""
    orders: list[tuple[list[int], list[int]]] = []
    count = len(goes_to)
    for turn in (1, -1):
        first = orders[0][0] if orders else None
        rank, far, left = [0] * count, [0] * count, count
        seen = bytearray(count)

        def onward(m: int) -> list[int]:
            return [k for k in goes_to[m][::turn] if k < count
                    and (first is None or first[k] > first[m])]

        for root in range(count)[::turn]:
            if seen[root]:
                continue
            seen[root] = 1
            stack = [(root, iter(onward(root)))]
            while stack:
                m, nexts = stack[-1]
                for k in nexts:
                    if not seen[k]:
                        seen[k] = 1
                        stack.append((k, iter(onward(k))))
                        break
                else:
                    stack.pop()
                    left -= 1
                    rank[m] = left
                    far[m] = max([left, *(far[k] for k in onward(m)
                                          if rank[k] > left)])
        orders.append((rank, far))
    return orders


def _leads(orders: list[tuple[list[int], list[int]]], m: int, to: int
           ) -> bool:
    """Whether op ``m`` may come to op ``to``, by the _orders: False is
    sure."""
    return m == to or all(rank[m] < rank[to] and far[to] <= far[m]
                          for rank, far in orders)


def _passed_by_all(goes_to: list[list[int]],
                   orders: list[tuple[list[int], list[int]]],
                   starts: list[int], to: int, shut: set[int]) -> list[int]:
    """The ops every way from ``starts`` to op ``to`` passes, in their
    order, ``to`` last; none when no way gets there. A way through an op of
    ``shut`` (a menu asked again) or one that never comes to ``to`` (it
    ends the story, or comes there only by coming round to what was read
    before; ``orders``: _orders) is no way there."""
    came: dict[int, int] = {}
    into: dict[int, list[int]] = {}
    ahead = deque(m for m in dict.fromkeys(starts) if _leads(orders, m, to))
    for m in ahead:
        came[m] = -1
    while ahead:
        m = ahead.popleft()
        if m == to:
            continue
        for k in goes_to[m]:
            if k in shut or k >= len(goes_to) or k not in came \
                    and not _leads(orders, k, to):
                continue
            into.setdefault(k, []).append(m)
            if k not in came:
                came[k] = m
                ahead.append(k)
    if to not in came:
        return []
    leads, back = {to}, [to]
    while back:
        for m in into.get(back.pop(), ()):
            if m not in leads:
                leads.add(m)
                back.append(m)
    # One way there; the others leave it and come back to it further on.
    way = [to]
    while came[way[-1]] >= 0:
        way.append(came[way[-1]])
    way.reverse()
    at = {m: i for i, m in enumerate(way)}
    seen: set[int] = set()
    far, found = -1, []
    for i in range(-1, len(way) - 1):
        ahead = deque(starts if i < 0 else goes_to[way[i]])
        while ahead:
            k = ahead.pop()
            if k in shut or k not in leads:
                continue
            if k in at:
                far = max(far, at[k])
            elif k not in seen:
                seen.add(k)
                ahead.extend(goes_to[k])
        if far == i + 1:
            found.append(way[far])
    return found


def _shows(op: _Op) -> bool:
    """Whether ``op`` shows or plays something of the story."""
    return op.kind == "emit" and op.event is not None \
        and op.event.kind in _STORY_KINDS


def _held_in(within: list[int], m: int, fork: int) -> bool:
    """Whether op ``m`` is in a choice of the menu at op ``fork``, or of one
    nested in it (``within``: each op's innermost, _owners)."""
    m = within[m]
    while m >= 0 and m != fork:
        m = within[m]
    return m >= 0


def _within(m: int, spans: Iterable[tuple[int, int]]) -> bool:
    """Whether op ``m`` is in one of ``spans``."""
    return any(lo <= m <= hi for lo, hi in spans)


def _chain_passes(ipdom: list[int], m: int, forks: frozenset[int],
                  exit_: int) -> bool:
    """Whether the post-dominator chain from op ``m`` passes one of
    ``forks`` before the exit (_menu_join's ``back``)."""
    steps = 0
    while forks and 0 <= m < exit_ and steps <= _CHAIN_MAX:
        if m in forks:
            return True
        m, steps = ipdom[m], steps + 1
    return False


def lay_out_spans(events: list[tuple[FileParse, Event]],
                  moves: list[dict[str, Any]]) -> None:
    """Lay each shared tail out once (docs/plan.md Phase 60 item 9i): its
    run, ``events[e0:e1]``, is cut from where the walk first read it,
    leaving its ``marks`` (a `shared-mark`, after the route's choice text
    when the run was all that route read), and laid out again before the
    `menu-close` of the decision it belongs to (``at``), behind its
    `shared-open` marker, after the decision's last route, in ``rank``
    order where given, then in the order the walk read them. A run may
    hold another's cut or the place another is laid out (a scene in a
    span holding decisions; Phase 61 item 13): both are laid out as the
    run is. A run ending where another starts (a scene falling into the
    next) ends with that one's ``then_mark``, a `shared-mark` of where
    the screen is as it starts. Runs hold no menu markers but those of
    whole menus, and never a part of another run."""
    cuts = {move["e0"]: move for move in moves}
    inserts: dict[int, list[dict[str, Any]]] = {}
    for move in sorted(moves, key=lambda m: (m.get("rank", 0), m["e0"])):
        inserts.setdefault(move["at"], []).append(move)
    out: list[tuple[FileParse, Event]] = []

    def lay(i: int, end: int, own: dict[str, Any] | None) -> None:
        while i < end:
            for move in inserts.pop(i, ()):
                out.append(move["open"])
                lay(move["e0"], move["e1"], move)
                if move.get("then_mark") is not None:
                    out.append(move["then_mark"])
            move = cuts.get(i)
            if move is not None and move is not own:
                out.extend(move["marks"])
                i = move["e1"]
                continue
            out.append(events[i])
            i += 1

    lay(0, len(events), None)
    events[:] = out


def _successors(ops: list[_Op], labels: dict[str, int],
                cands: dict[int, list[int]],
                back: frozenset[int] = frozenset()) -> list[list[int]]:
    """Each op's next ops; ``len(ops)`` is the exit (a return, a file's
    end, or a jump the walk cannot follow). A call goes on to the next op:
    the callee returns to it. A computed jump goes to its candidates
    (``cands``, by op). A jump of ``back`` (a nested menu's choice going
    back to the menu its block lies in: docs/plan.md Phase 63 item 9)
    has none: it never reaches the exit, so the ops it leaves are
    post-dominated by where the other ways go, and a menu holding it
    meets where its other choices do."""
    exit_ = len(ops)
    out: list[list[int]] = []

    def into_choice(fork: _Op) -> bool:
        # A screen's button to a label inside a menu's choice block.
        return any(ops[a].kind == "jump" and op_in_choice(ops[a].target)
                   for a in fork.alts[:-1] if a < exit_)

    def op_in_choice(target: str | None) -> bool:
        at = labels.get(target or "")
        return at is not None and ops[at].in_choice

    def goes_on(menu: int) -> bool:
        # Whether a choice of the menu goes on past its statement (its
        # block does not end in a jump, a `return` or a kept screen), or
        # every choice ends in a kept screen.
        fork = ops[menu] if 0 <= menu < exit_ else None
        if fork is None or fork.menu is None:
            return False
        leaves = False
        for lo, hi in zip(fork.alts, fork.alt_ends):
            last = ops[hi - 1] if hi > lo else None
            if last is not None and last.kind in ("jump", "end", "return"):
                leaves = True
            elif last is None or not (last.kind == "fork" and last.screen):
                return True
        return not leaves

    for n, op in enumerate(ops):
        if n in back:
            out.append([])
        elif op.kind in ("emit", "label", "call", "set"):
            out.append([n + 1])
        elif op.kind == "jump" and op.target is None:
            out.append(cands.get(n) or [exit_])
        elif op.kind == "jump":
            out.append([labels.get(op.target or "", exit_)])
        elif op.kind == "goto":
            out.append([op.to])
        elif op.kind == "fork" and op.screen and op.in_choice \
                and not into_choice(op) and goes_on(op.choice_of):
            # A kept screen a menu's choice block shows: the menu's
            # choices meet where its statement goes on, as for a screen
            # whose buttons are not read; a button leading back to the
            # free roam the scene came from does not decide the menu's
            # join (docs/plan.md Phase 68 item 14d). One asking the
            # choice again (its buttons to labels inside choice blocks)
            # does, as before, and so does one in a menu with a choice
            # jumping away and none going on past it (each ends in a
            # jump or a screen): the statement's way on is no place its
            # choices meet, and taking it there loses the other choices'
            # lines when the menu stays linear.
            out.append([n + 1])
        elif op.kind == "fork" and op.falls_through:
            # A menu used up goes on past its statement (docs/plan.md
            # Phase 68 item 16b): there its choices meet.
            out.append(list(op.alts) + [n + 1])
        elif op.kind == "fork":
            out.append(list(op.alts))
        else:
            out.append([exit_])
    return out


def _shown_screen(op: _Op) -> bool:
    """Whether a fork is a shown screen's buttons (`show screen`, which
    does not wait): the story goes on past it at once."""
    return op.kind == "fork" and op.screen \
        and op.statement.lstrip().startswith("show screen ")


def _owners(ops: list[_Op], held_by: dict[int, int]) -> list[int]:
    """Each op -> the fork whose block holds it directly, -1 for none (a
    nested fork's blocks lie elsewhere in ``ops``, held through that fork).
    ``held_by``: the menu whose choices each chain straight after one is
    read in (kinetic_extract.straight_after), which holds the chain's
    arms."""
    owner = [-1] * len(ops)
    for n, op in enumerate(ops):
        if op.kind == "fork":
            for lo, hi in zip(op.alts, op.alt_ends):
                for m in range(lo, min(hi, len(ops) - 1) + 1):
                    owner[m] = n
    for n, menu in held_by.items():
        owner[n] = menu
    return owner


def _back_jumps(ops: list[_Op], labels: dict[str, int],
                parsed_of: list[FileParse], way_end: Any, way_to_menu: Any,
                owner: list[int]) -> frozenset[int]:
    """The jumps written in a choice of a menu nested in a choice of
    another menu (or screen choice) that go back to that one's label
    (docs/plan.md Phase 63 item 9): from the label, the way to a menu
    (way_end, way_to_menu: its label, or its lead-in) reaches the
    enclosing menu, which is not the innermost menu the jump lies in.
    `if` chains are no menus here, as in going_back. ``owner``: _owners."""
    def is_menu(op: _Op) -> bool:
        return op.kind == "fork" and op.menu is not None \
            and _may_go_back(parsed_of[op.file].menus[op.menu])

    found: set[int] = set()
    for n, op in enumerate(ops):
        if op.kind != "jump" or op.target not in labels:
            continue
        held: list[int] = []
        m, steps = owner[n], 0
        while m >= 0 and steps < _CHAIN_MAX:
            if is_menu(ops[m]):
                held.append(m)
            m, steps = owner[m], steps + 1
        if len(held) < 2:
            continue
        to = labels[op.target or ""]
        target = way_end(to)
        if target in held[1:] and way_to_menu(to, target) is not None:
            found.add(n)
    return frozenset(found)


def _may_go_back(record: Any) -> bool:
    """Whether a choice of the menu ``record`` may go back to an
    enclosing one, or one nested in it go back to it (docs/plan.md Phase
    63 item 9): a menu or screen choice, no `if` chain, that the parser
    does not keep linear."""
    return record.condition is None and record.parse_reason is None \
        and record.skip_reason is None


def _post_dominators(succ: list[list[int]]) -> list[int]:
    """Each node's immediate post-dominator (Cooper, Harvey and Kennedy's
    iterative algorithm on the reversed graph, rooted at the exit node
    ``len(succ)``); -1 for a node that never reaches the exit."""
    exit_ = len(succ)
    preds: list[list[int]] = [[] for _ in range(exit_ + 1)]
    for n, nexts in enumerate(succ):
        for m in nexts:
            preds[m].append(n)
    # Postorder of the reversed graph from the exit.
    order: list[int] = []
    seen = bytearray(exit_ + 1)
    seen[exit_] = 1
    stack: list[tuple[int, int]] = [(exit_, 0)]
    while stack:
        node, k = stack[-1]
        if k < len(preds[node]):
            stack[-1] = (node, k + 1)
            nxt = preds[node][k]
            if not seen[nxt]:
                seen[nxt] = 1
                stack.append((nxt, 0))
        else:
            stack.pop()
            order.append(node)
    number = [-1] * (exit_ + 1)
    for k, node in enumerate(order):
        number[node] = k
    idom = [-1] * (exit_ + 1)
    idom[exit_] = exit_
    rpo = order[::-1][1:]   # the exit first, then left out
    changed = True
    while changed:
        changed = False
        for node in rpo:
            new = -1
            for m in (succ[node] if node < exit_ else ()):
                if idom[m] == -1:
                    continue
                if new == -1:
                    new = m
                    continue
                a, b = m, new
                while a != b:
                    while number[a] < number[b]:
                        a = idom[a]
                    while number[b] < number[a]:
                        b = idom[b]
                new = a
            if new != idom[node]:
                idom[node] = new
                changed = True
    return idom[:exit_]


def _line(source: str) -> tuple[str, int]:
    rel, _sep, line = source.rpartition(":")
    return rel, int(line) if line.isdigit() else 0


# How a route the walk does not see end the story is said to end though
# its result is `ending` (the `menu-close` marker's ``how``).
IN_FILE_ORDER = ("read in file order (no label start): no walk proves a "
                 "join")
ELSEWHERE = "its paths end in other routes"


def choice_marker(record: Any, k: int) -> Event:
    """The `choice-text` marker of choice ``k`` of a menu (its text, which
    Ren'Py translates in a `strings` block) or of arm ``k`` of a condition
    (its label in parentheses, the converter's words: ``arm``)."""
    text, from_strings = record.line_of(k)
    if record.is_timeout(k):
        # A time-out's label, the converter's words (Phase 68 item 1b).
        return Event("choice-text", record.choice_sources[k], text=text,
                     phrase=conditions.TIMEOUT)
    return Event("choice-text", record.choice_sources[k], text=text,
                 from_strings=from_strings,
                 arm=None if from_strings else k)


def _in_file_order(parsed: FileParse, stream: list[Event],
                   out: list[tuple[FileParse, Event]],
                   choice: tuple[Any, int] | None = None) -> bool:
    """``stream``'s story events in file order onto ``out``, a menu that
    becomes a decision laid out between its markers as the walk lays it
    out, with no join (nothing follows a jump here, so nothing proves
    one): every route ``"ending"``, a pure choice. ``choice`` is the
    ``(record, index)`` of the choice whose block ``stream`` is, which a
    menu nested in it is preceded by, as the walk's route lead. True
    when a story event (or a choice's text) was added."""
    story = False
    for event in stream:
        flow = event.flow
        if event.kind == "fork" and flow is not None \
                and flow.menu is not None:
            record = parsed.menus[flow.menu]
            lead = None
            if choice is not None:
                lead = choice_marker(*choice)
                out.append((parsed, lead))
            out.append((parsed, Event("menu-open", event.source,
                                      name=str(flow.menu))))
            texts: list[Event] = []
            filled = []
            for k, body in enumerate(flow.bodies):
                out.append((parsed, Event(
                    "choice-open", record.choice_sources[k],
                    name=f"{flow.menu}:{k}")))
                filled.append(_in_file_order(parsed, body, out,
                                             (record, k)))
                if not filled[-1]:
                    texts.append(choice_marker(record, k))
                    out.append((parsed, texts[-1]))
            linear = record.parse_reason or (None if any(
                    filled) or record.condition is not None
                    and record.condition.heard else (
                "every choice is empty: none reads anything"))
            if linear is None:
                for marker in texts:
                    marker.kind = "dialogue"
                if lead is not None:
                    lead.kind = "route-lead"
                story = True
            out.append((parsed, Event(
                "menu-close", event.source, name=str(flow.menu),
                outcome={"linear": linear,
                         "results": ["ending"] * len(flow.bodies),
                         "how": [IN_FILE_ORDER] * len(flow.bodies),
                         "join": None, "link": None})))
        elif event.kind not in _FLOW_KINDS \
                and event.kind not in ("set", "assign"):
            out.append((parsed, event))
            story = story or event.kind in _STORY_KINDS
    return story


def file_order(parses: list[tuple[str, FileParse]]) -> Walk:
    """Every file's story events in file order, a ``flush`` after each
    file: the walk before item 4e, for a project with no `label start`."""
    events: list[tuple[FileParse, Event]] = []
    for _rel, parsed in parses:
        _in_file_order(parsed, parsed.events, events)
        events.append((parsed, Event("flush", "")))
    # Every line read, in no label (the coverage report's facts).
    says = {say_key(event.source, event.paragraph): (True, True, None)
            for _parsed, event in events if event.kind == "dialogue"}
    return Walk(events, {"order": "file names (no label start)"},
                ["walk: no label start, scripts read in file-name order"],
                WalkLines(says, set(), {}))


# Labels Ren'Py itself runs (at launch, the main menu, a load, quitting),
# never the story's flow: not candidates of a computed jump, and listed
# apart so --also-label can add one.
ENTRY_LABELS = frozenset({
    "start", "splashscreen", "before_main_menu", "main_menu", "after_load",
    "after_warp", "quit", "hide_windows"})


def entry_label(name: str) -> bool:
    return name in ENTRY_LABELS or name.startswith("_")


def other_starts(parses: list[tuple[str, FileParse]], labels: dict[str, int]
                 ) -> list[tuple[str, str]]:
    """The labels a screen starts the story at (`Start("label")`, a main
    menu's other way in; docs/plan.md Phase 68 item 16d), each with its
    first such button's place, in script order: not one Ren'Py runs
    itself (`start` among them) nor a gallery's copy of a scene."""
    out: dict[str, str] = {}
    for _rel, parsed in parses:
        for name, source in parsed.start_actions:
            if name in labels and not entry_label(name) \
                    and name not in parsed.gallery_labels:
                out.setdefault(name, source)
    return list(out.items())


def screen_calls(ops: list[_Op], labels: dict[str, int]
                 ) -> list[tuple[int, FlowStep]]:
    """The scenes the buttons of the screens the scripts show call that
    the walk does not read at the screen (_Op.calls; docs/plan.md Phase
    68 item 16e), each with its screen's op, in script order: a call
    comes back to the screen, so such a scene is a visit from a room or a
    map, not a pick between two ways on, which is a choice's (hubs)."""
    return [(n, step) for n, op in enumerate(ops) for step in op.calls
            if step.target in labels and not entry_label(step.target or "")]


def called_after(ops: list[_Op], labels: dict[str, int],
                 reached: bytearray) -> Iterator[str]:
    """Each label screen_calls reads after the story, ``reached`` the ops
    read, which grows as each is taken."""
    left = screen_calls(ops, labels)
    while (step := next((s for n, s in left if reached[n]
                         and not reached[labels[s.target or ""]]), None)):
        yield step.target or ""


def handed_starts(parses: list[tuple[str, FileParse]], labels: dict[str, int]
                  ) -> list[Handed]:
    """The labels the game hands its own Python, which jumps to them
    (kinetic_extract.handed_labels; docs/plan.md Phase 68 item 16e), in
    the script's order: not one Ren'Py runs itself, nor a gallery's copy
    of a scene, nor one a free-roam world read into its layout, nor one
    only a computed jump of label flow makes that a string of the scripts
    names, which is that jump's candidate."""
    if not parses:
        return []
    shown: set[str] = set().union(*(p.hub_labels | p.world_labels
                                    for _r, p in parses))
    literals: set[str] = set().union(*(p.literals for _r, p in parses))
    return [one for one in parses[0][1].handed.labels
            if one.label in labels and not entry_label(one.label)
            and one.label.split(".")[0] not in parses[0][1].gallery_labels
            and one.label not in shown
            and (one.in_code or one.label not in literals)]


_STRING_RE = re.compile(r"""\w?(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')""")
_NAME_USE_RE = re.compile(r"([A-Za-z_][\w.]*)(\s*\()?")
# Words of a computed jump's statement and of Python that are not the
# game's own variables or functions.
_NOT_NAMES = frozenset({
    "jump", "call", "expression", "pass", "from", "renpy", "store", "and",
    "or", "not", "in", "is", "if", "else", "elif", "for", "while", "return",
    "lambda", "None", "True", "False", "def", "global", "self", "len",
    "str", "int", "list", "dict", "range", "random", "choice", "min", "max",
    "get", "append", "format"})
_TIE_DEPTH = 4


def _names_used(code: str) -> tuple[list[str], list[str]]:
    """The variables and the functions called in a piece of code, the
    last part of a dotted name (`store.x` is `x`), string literals and
    Python's own words left out."""
    variables: list[str] = []
    functions: list[str] = []
    for m in _NAME_USE_RE.finditer(_STRING_RE.sub(" ", code)):
        name = m.group(1).rsplit(".", 1)[-1]
        if not name or name in _NOT_NAMES or name[0].isdigit():
            continue
        (functions if m.group(2) else variables).append(name)
    return variables, functions


def _tied_names(statement: str, scope: str | None,
                assignments: dict[str, list[tuple[str | None, str]]],
                functions: dict[str, str]) -> list[str]:
    """The label-like literals a computed jump or call is tied to: those
    of the Python that sets the variables its expression reads (an
    assignment in the same label or outside every label: init and python
    blocks, `define`, `default`, screens), of the functions that Python
    or its expression calls, and of the variables those read, a few
    steps deep."""
    expr = re.sub(r"\s+from\s+\w+\s*$", "", statement)
    out: list[str] = []
    seen: set[tuple[str, str]] = set()
    todo: list[tuple[str, str, int]] = []

    def follow(code: str, depth: int) -> None:
        variables, called = _names_used(code)
        todo.extend(("var", v, depth) for v in variables)
        todo.extend(("def", f, depth) for f in called)

    follow(expr, 0)
    while todo:
        kind, name, depth = todo.pop(0)
        if (kind, name) in seen or depth >= _TIE_DEPTH:
            continue
        seen.add((kind, name))
        if kind == "var":
            for where, value in assignments.get(name, []):
                if where is None or where == scope:
                    out += code_literals(value)
                    follow(value, depth + 1)
        elif name in functions:
            out += code_literals(functions[name])
            follow(functions[name], depth + 1)
    return out


# A string literal of a computed jump's expression, and the parts of one
# filled when the game runs (`%s`, `%(n)d`, `{}`, `{n}`).
_PIECE_RE = re.compile(r"""\w?("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')""")
_FILLED_RE = re.compile(r"%(?:\([^)]*\))?[-#0 +]*\d*(?:\.\d+)?[sdirfx]"
                        r"|\{[^{}]*\}")
_COMPUTED_KEEP = 2   # characters a pattern must keep of the names it reads


def computed_pattern(statement: str) -> re.Pattern[str] | None:
    """The label names a computed jump or call can make, read from its
    expression's string literals (`jump expression "day" + str(n)` makes
    `day...`, `renpy.call("ch%d_end" % n)` makes `ch..._end`): the
    literals in order, anything between and around them where the
    expression has more, the parts filled at run time anything; None
    when they keep fewer than two characters (docs/plan.md Phase 68 item
    5: the coverage report's "computed name")."""
    expr = re.sub(r"\s+from\s+\w+\s*$", "", statement).strip()
    m = re.match(r"(?:jump|call)\s+expression\s+(.*)$", expr) or \
        re.match(r"\$?\s*renpy\.(?:jump|call)\w*\s*\((.*)\)\s*$", expr)
    if m is None:
        return None
    expr = m.group(1).strip()
    pieces = list(_PIECE_RE.finditer(expr))
    if not pieces:
        return None
    kept = 0
    parts: list[str] = []
    for piece in pieces:
        value = piece.group(1)[1:-1]
        fixed = _FILLED_RE.split(value)
        kept += sum(len(f) for f in fixed)
        parts.append(".*".join(re.escape(f) for f in fixed))
    if kept < _COMPUTED_KEEP:
        return None
    head = "" if pieces[0].start() == 0 else ".*"
    tail = "" if pieces[-1].end() == len(expr) else ".*"
    return re.compile(head + ".*".join(parts) + tail)


def _taken_arms(ops: list[_Op], visited: bytearray,
                parsed_of: list[FileParse],
                copies: Any) -> set[tuple[str, bool]]:
    """The arms of the `if` chains some reading of their label takes, where
    labels are read at each call (kinetic_extract.called_again): each arm's
    place in the script, and whether it is the case no arm tests. An arm one
    call's value leaves out may be another's."""
    labels: dict[int, tuple[list[int], list[bool]]] = {}
    for n, op in enumerate(ops):
        if op.kind == "label":
            lines, read = labels.setdefault(op.file, ([], []))
            lines.append(_line(op.source)[1])
            read.append(bool(visited[n]))
    taken: set[tuple[str, bool]] = set()
    for file, (lines, read) in labels.items():
        for record in parsed_of[file].menus:
            cond = record.condition
            at = bisect_right(lines, _line(record.source)[1]) - 1
            if cond is None or at < 0 or not read[at] \
                    or record.skip_reason == conditions.DEAD_ARM:
                continue
            over = cond.leftover()
            taken.update((copies.written(source), k == over)
                         for k, source in enumerate(cond.sources))
    return taken


def _walk_lines(ops: list[_Op], labels: dict[str, int],
                visited: bytearray, cands: dict[int, list[int]],
                parsed_of: list[FileParse], literals: set[str],
                computed: list[str], tied: set[str],
                dropped: set[int]) -> WalkLines:
    """WalkLines from the walk's program (docs/plan.md Phase 68 item 5).
    A label leads to a line when the program's flow goes there from it
    (a jump, a computed jump to a candidate, a call's return, a menu's
    choice, falling through); a line no label leads to is dead code. A
    label the walk did not read is so because: Ren'Py itself runs it
    (``entry label``); a screen names it (``screen action``); a computed
    jump or call can make its name (``computed name``: ``tied`` names
    those of the walk's candidates the Python setting its variables
    names, ``computed`` the statements, computed_pattern); the game's
    code names it in a string (``object``: an event object, a list, a
    function's argument); a line the walk did not read in a label it
    read leads to it (``not walked``); nothing names it or leads to it
    (``nothing jumps to it``), or only itself (``loop with no literal
    entry``); else as a label leading to it, named as its entry; else
    it is in a loop no label outside leads into (``loop with no literal
    entry``). The ops ``dropped`` are left out of it all."""
    from .coverage import (COMPUTED_NAME, ENTRY, LOOP, NOT_WALKED_LABEL,
                           NO_JUMP, OBJECT, SCREEN_ACTION)
    exit_ = len(ops)
    label_at = {n: name for name, n in labels.items()}
    # Each op's label: the file's flow up to the next label, a fork's
    # blocks (laid after every file) their fork's.
    label_of: list[str | None] = [None] * exit_
    block_of: dict[int, int] = {}
    for n, op in enumerate(ops):
        if op.kind == "fork":
            for alt in op.alts:
                block_of.setdefault(alt, n)
    current: str | None = None
    for n, op in enumerate(ops):
        if n in block_of:
            current = label_of[block_of[n]]
        if op.kind == "label":
            current = label_at.get(n, current)
        label_of[n] = current
        if op.kind == "end":
            current = None
    succ = _successors(ops, labels, cands)
    reachable = bytearray(exit_ + 1)
    todo = [n for n in label_at]
    for n in todo:
        reachable[n] = 1
    while todo:
        n = todo.pop()
        nexts = list(succ[n])
        op = ops[n]
        if op.kind == "call" and op.target in labels:
            nexts.append(labels[op.target or ""])
        for m in nexts:
            if m < exit_ and not reachable[m]:
                reachable[m] = 1
                todo.append(m)
    says: dict[str, tuple[bool, bool, str | None]] = {}
    steps: dict[str, tuple[bool, bool, str | None]] = {}
    for n, op in enumerate(ops):
        if n in dropped:
            continue
        if op.kind == "emit" and op.event is not None \
                and op.event.kind == "dialogue":
            key, table = say_key(op.source, op.event.paragraph), says
        elif op.kind not in ("emit", "label") and op.source:
            key, table = op.source, steps
        else:
            continue
        was = table.get(key)
        seen = bool(visited[n]) or (was is not None and was[0])
        led = bool(reachable[n]) or (was is not None and was[1])
        table[key] = (seen, led, label_of[n] if was is None else was[2])
    reached = {name for name, n in labels.items() if visited[n]}
    # Each label the walk did not read -> the labels a literal jump,
    # call or fall-through from a line some label leads to reaches it
    # from, and whether one such line was read.
    preds: dict[str, set[str]] = {}
    from_read: set[str] = set()
    for n, op in enumerate(ops):
        if not reachable[n]:
            continue
        targets: list[int] = []
        if op.kind in ("jump", "call") and op.target in labels:
            targets.append(labels[op.target or ""])
        if op.kind != "jump":
            targets += [m for m in succ[n] if m < exit_ and m in label_at]
        for m in targets:
            name = label_at[m]
            if name in reached or label_of[n] == name:
                if label_of[n] == name and name not in reached:
                    preds.setdefault(name, set()).add(name)
                continue
            preds.setdefault(name, set()).add(label_of[n] or "")
            if label_of[n] in reached:
                from_read.add(name)
    screen_named: set[str] = set()
    for parsed in parsed_of:
        screen_named |= parsed.screen_literals
        for actions, _uses in parsed.screens.values():
            screen_named.update(a.target for a in actions if a.target)
    patterns = [p for p in map(computed_pattern, dict.fromkeys(computed))
                if p is not None]
    patterns = list({p.pattern: p for p in patterns}.values())
    unreached: dict[str, tuple[str, str | None]] = {}
    for name, n in sorted(labels.items(), key=lambda kv: kv[1]):
        if name in reached:
            continue
        if name in ENTRY_LABELS:
            unreached[name] = (ENTRY, None)
        elif name in screen_named:
            unreached[name] = (SCREEN_ACTION, None)
        elif name in tied or any(p.fullmatch(name) for p in patterns):
            unreached[name] = (COMPUTED_NAME, None)
        elif name in literals:
            unreached[name] = (OBJECT, None)
        elif name in from_read:
            unreached[name] = (NOT_WALKED_LABEL, None)
        elif not preds.get(name, set()) - {name, ""}:
            # A loop on itself alone, or nothing names it.
            unreached[name] = (LOOP if preds.get(name) else NO_JUMP, None)
    # The rest take the reason of a label leading to them.
    order = [name for name, _n in sorted(labels.items(), key=lambda kv: kv[1])
             if name not in reached]
    succs: dict[str, list[str]] = {}
    for name in order:
        for pred in sorted(preds.get(name, ())):
            if pred and pred != name:
                succs.setdefault(pred, []).append(name)
    queue = deque(name for name in order if name in unreached)
    while queue:
        name = queue.popleft()
        reason, entry = unreached[name]
        for nxt in succs.get(name, []):
            if nxt not in unreached:
                unreached[nxt] = (reason, entry or name)
                queue.append(nxt)
    for name in order:
        if name not in unreached:
            unreached[name] = (LOOP, None)
    return WalkLines(says, reached, unreached,
                     {name: ops[n].source for name, n in labels.items()},
                     steps)


FOLLOW_FIRST = ("ends a storyline of the menu at {menu}, a 'which path "
                "to follow first' menu: a pure choice whose routes are the "
                "storylines, read in the reader's order, then the join")


@dataclass
class _Between:
    """A scene between a 'which path to follow first' menu's storylines
    (docs/plan.md Phase 63 item 5), read once on the way to the join:
    the menu's record, the scene's events (by identity), the parse of
    its file, its first line, the join's label and the ops each chain
    became, a `goto` to the scene (by index), whose sources a nested
    decision meeting at its storyline's chain names (Phase 63 item 6b)."""

    record: Any
    events: set[int]
    parsed: FileParse
    source: str
    join: str
    chains: set[int] = field(default_factory=set)


BETWEEN = ("plays between one storyline and the next, never after the "
           "last, between: true")


def _follow_first(parses: list[tuple[str, FileParse]], ops: list[_Op],
                  start: str) -> list[_Between]:
    """Rewrite each 'which path to follow first' menu's storyline ends
    (docs/plan.md Phase 61 item 10; kinetic_extract.follow_first): the
    `if` chain a storyline ends in becomes a `jump` to the join, so the
    walk reads the menu as a decision whose routes are the storylines,
    all meeting there; the menu's record says so for the CLI, which makes
    it a pure choice, and each chain's record why it is no decision. The
    parser's report of a chain it did not convert goes: the chain is the
    menu's now. A near miss (Phase 63 item 4) only says so on its menu's
    record: the condition it failed and where. A scene between storylines
    (Phase 63 item 5): each chain goes to the arm the plan names, whose
    `jump` goes to the join, so the walk reads the scene once, first
    thing on the way to the join; returned for _lay_out_between."""
    from .follow_first import NearMiss, recognise

    parsed_of = [parsed for _rel, parsed in parses]
    between: list[_Between] = []
    for plan in recognise(parses, start):
        if isinstance(plan, NearMiss):
            plan.record.follow_first_miss = {"condition": plan.condition,
                                             "at": plan.at}
            continue
        at = {(f, source): statement for f, source, statement in plan.chains}
        scene: int | None = None
        if plan.scene is not None:
            f, source, arm = plan.scene
            fork = next(n for n, op in enumerate(ops) if op.kind == "fork"
                        and (op.file, op.source) == (f, source))
            scene = n = ops[fork].alts[arm]
            seen: set[int] = set()
            while ops[n].kind != "jump":
                if ops[n].kind in ("emit", "label") \
                        and ops[n].event is not None:
                    seen.add(id(ops[n].event))
                n = ops[n].to if ops[n].kind == "goto" else n + 1
            jump = ops[n]
            ops[n] = _Op("jump", jump.file, source=jump.source,
                         statement=jump.statement, target=plan.join_label)
            between.append(_Between(plan.record, seen, parsed_of[f],
                                    plan.scene_at, plan.join_label))
        for n, op in enumerate(ops):
            if op.kind == "fork" and (op.file, op.source) in at:
                if scene is None:
                    ops[n] = _Op("jump", op.file, source=op.source,
                                 statement=op.statement,
                                 target=plan.join_label)
                else:
                    ops[n] = _Op("goto", op.file, source=op.source,
                                 statement=op.statement, to=scene)
                    between[-1].chains.add(n)
        plan.record.follow_first = {
            "chains": [source for _f, source, _s in plan.chains],
            "join": plan.join_label}
        if plan.join_record is not None:
            plan.join_record.follow_first_join = plan.menu_source
        for record in plan.chain_records:
            record.skip_reason = FOLLOW_FIRST.format(menu=plan.menu_source)
        for f, source, _statement in plan.chains:
            parsed_of[f].reports[:] = [
                r for r in parsed_of[f].reports
                if not (r.source == source
                        and r.reason.startswith("if chain not converted"))]
    return between


def _lay_out_between(events: list[tuple[FileParse, Event]],
                     between: list[_Between]) -> None:
    """Make each scene between storylines a between-only shared span of
    its menu (docs/plan.md Phase 63 item 5): the walk read it once,
    straight after the menu's `menu-close` (_follow_first); it moves
    before that marker behind a `shared-open` one, every route goes on to
    it (``then``) and the routes' join is the join past it. A menu that
    stays linear keeps the scene where the walk read it: its storylines
    in a row, the scene once, then the join. A decision whose scene the
    walk did not read straight after its `menu-close` is a near miss
    (Phase 63 item 6): its record says so, and the CLI keeps the walk's
    decision, the scene in the join's content, as for a menu it keeps
    (kinetic_extract.cli._follow_first_close)."""
    from .follow_first import SCENE_NOT_FOUND

    for scene in between:
        at = next((i for i, (parsed, event) in enumerate(events)
                   if event.kind == "menu-close" and event.outcome is not None
                   and event.name is not None and event.name.isdigit()
                   and int(event.name) < len(parsed.menus)
                   and parsed.menus[int(event.name)] is scene.record), None)
        if at is None:
            continue
        outcome = events[at][1].outcome
        assert outcome is not None
        if outcome.get("linear") is not None:
            continue
        end = at + 1
        while end < len(events) and id(events[end][1]) in scene.events:
            end += 1
        if end == at + 1:
            scene.record.follow_first_miss = {"condition": SCENE_NOT_FOUND,
                                              "at": scene.source}
            continue
        run = events[at + 1:end]
        del events[at + 1:end]
        key = f"between-{next(_SPAN_KEYS)}"
        events[at:at] = [(scene.parsed, Event("shared-open", scene.source,
                                              name=key))] + run
        join = scene.join
        outcome["join"] = f"label {join}"
        outcome["shared"] = [*outcome.get("shared", []), {
            "key": key, "result": "continue",
            "how": f"{BETWEEN}; past the last, the story goes on at label "
                   f"{join}",
            "source": scene.source, "label": "between", "between": True}]
        results = outcome.get("results") or []
        outcome["then"] = {k: key for k, got in enumerate(results)
                           if got == "continue"}
        outcome["how"] = [
            f"goes on to the scene between storylines at {scene.source} "
            f"while another storyline is unread, else to label {join}"
            if got == "continue" else how
            for got, how in zip(results, outcome.get("how") or [])]


def follow_labels(parses: list[tuple[str, FileParse]],
                  start_label: str | None = None,
                  also_labels: list[str] | None = None,
                  include_unreached: bool = False,
                  at_most: int | None = None) -> Walk:
    """The story events from ``start_label`` (default `start`) as Ren'Py
    runs them (module doc), then each of ``also_labels`` and, with
    ``include_unreached``, every label still unreached that holds
    dialogue. With no `start` and no ``start_label``, file order. An
    unknown ``start_label`` or ``also_labels`` name is fatal (SystemExit),
    as before. ``at_most``: for one walked again, how many menus with no
    way on it may leave and be kept."""
    state = _walk_state(parses)
    ops, labels = _program(parses)
    start = start_label or "start"
    if start not in labels:
        if start_label is not None:
            raise SystemExit(f"kinetic-extract: label {start_label!r} not "
                             "found in the parsed script")
        return file_order(parses)
    for name in also_labels or []:
        if name not in labels:
            raise SystemExit(f"kinetic-extract: --also-label {name!r} not "
                             "found in the parsed script")
    between = _follow_first(parses, ops, start)
    # The `goto` each storyline's chain became when its menu has a scene
    # between storylines (_follow_first): a nested decision meeting there
    # meets at the scene, its enclosing menu's join, and names the chain.
    chain_gotos = {n for scene in between for n in scene.chains}
    # The labels the game's code is handed (handed_starts) and the scenes a
    # shown screen's buttons call (_Op.calls), read after the story. One
    # the game only calls comes back at its `return`: there the walk goes
    # on to what it reads next (docs/plan.md Phase 68 item 16g).
    given = handed_starts(parses, labels) if start_label is None else []
    calling = screen_calls(ops, labels)
    jumped = {one.label for one in given if not one.called}
    back_at: dict[str, int] = {}
    for name in [one.label for one in given] + [
            step.target or "" for _n, step in calling]:
        if name not in jumped and name not in back_at:
            back_at[name] = len(ops)
            ops.append(_Op("back", ops[labels[name]].file, target=name))
    parsed_of = [parsed for _rel, parsed in parses]
    # The labels called again (kinetic_extract.called_again).
    copies = parsed_of[0].again if parsed_of else None
    in_order = sorted(labels.items(), key=lambda kv: kv[1])
    literals: set[str] = set().union(*(p.literals for p in parsed_of))
    # The chains read in the menus straight before them, and the program
    # as written, which what was read is told by.
    written_labels = dict(labels)
    straight = _straight_after(parses, ops, labels, literals | {
        start, *(also_labels or ()), *(one.label for one in given),
        *(step.target or "" for _n, step in calling),
        *(name for name, _source in other_starts(parses, labels)
          if start_label is None)})
    stands_for = straight.stands_for
    written = straight.before or ops
    exit_ = len(ops)
    dynamic_ops = [n for n, op in enumerate(ops)
                   if op.kind in ("jump", "call") and op.target is None]
    # The ops a path can stop at as already walked (a label, where a
    # block's end goes): where the walk first read them is kept for
    # shared tails (Phase 60 item 9i).
    targetable = bytearray(exit_)
    for n, op in enumerate(ops):
        if op.kind == "label":
            targetable[n] = 1
        elif op.kind == "goto" and 0 <= op.to < exit_:
            targetable[op.to] = 1
    # Those, where a call goes on and where a menu's choices meet: where a
    # scene may start (kinetic_extract.shared_scenes).
    startable = bytearray(targetable)
    for n, op in enumerate(ops):
        if op.kind == "call" and n + 1 < exit_:
            startable[n + 1] = 1

    ways: dict[tuple[int, int], str | None] = {}

    def way_to_menu(n: int, menu: int) -> str | None:
        """_way_to_menu, kept per op and menu: the program does not change
        while the walk runs."""
        key = (n, menu)
        if key not in ways:
            ways[key] = _way_to_menu(n, menu)
        return ways[key]

    def _way_to_menu(n: int, menu: int) -> str | None:
        """How the walk from op ``n`` reaches the menu fork ``menu``, None
        when it does not: ``""`` with no story event between (its own
        label, a named menu, or a label that jumps or runs straight to
        it); else through the decision's lead-in (docs/plan.md Phase 60
        item 4b), the source of its first story event. Past a story
        event only straight-line code may follow (story events, labels
        falling through, the end of a block): a jump, call, return or
        fork there makes the way no lead-in."""
        lead: str | None = None
        steps = 0
        while 0 <= n < exit_ and steps < _LEAD_IN_MAX:
            if n == menu:
                return lead or ""
            op = ops[n]
            if op.kind == "label" or op.kind == "emit":
                if lead is None and op.event is not None \
                        and op.event.kind in _STORY_KINDS:
                    lead = op.source
                n += 1
            elif op.kind == "goto":
                n = op.to
            elif op.kind == "jump" and op.target in labels \
                    and lead is None:
                n = labels[op.target or ""]
            else:
                return None
            steps += 1
        return None

    ends_of: dict[int, int] = {}

    def way_end(n: int) -> int:
        """Where _way_to_menu's walk from op ``n`` stops (-1 for none):
        the one menu fork it can reach (way_to_menu(n, menu) is not None
        only for that menu), kept per op."""
        if n in ends_of:
            return ends_of[n]
        start, lead, steps = n, False, 0
        found = -1
        while 0 <= n < exit_ and steps < _LEAD_IN_MAX:
            op = ops[n]
            if op.kind == "label" or op.kind == "emit":
                lead = lead or (op.event is not None
                                and op.event.kind in _STORY_KINDS)
                n += 1
            elif op.kind == "goto":
                n = op.to
            elif op.kind == "jump" and op.target in labels and not lead:
                n = labels[op.target or ""]
            else:
                found = n
                break
            steps += 1
        ends_of[start] = found
        return found

    # Item 9k: each label's parameters, and the forks whose arm each call
    # of their label picks (FlowStep.pick), by label. A task carries the
    # values of the call it is in (``bind``: the label and its
    # parameters' values, conditions.call_values), None outside one.
    params_of: dict[str, list[Any]] = {}
    for parsed in parsed_of:
        for name, params in parsed.label_params.items():
            params_of.setdefault(name, params)
    picks_in: dict[str, list[int]] = {}
    for n, op in enumerate(ops):
        if op.kind == "fork" and op.pick is not None:
            picks_in.setdefault(op.pick.label or "", []).append(n)
    Bind = tuple[str, dict[str, Any]] | None

    def call_bind(op: _Op) -> Bind:
        params = params_of.get(op.target or "")
        if params is None:
            return None
        return (op.target or "", conditions.call_values(
            call_arguments(op.statement), params))

    def pick_arm(cond: Any, bind: Bind) -> int | None:
        """The arm of a pick fork the values ``bind`` holds take (its
        label's defaults outside a call of it), None when unknown, or when
        it is the head of a loop (conditions.ChainCondition.loop)."""
        if cond.loop is not None:
            return None
        if bind is None or bind[0] != cond.label:
            bind = (cond.label, conditions.call_values(
                None, params_of.get(cond.label or "", [])))
        value = bind[1].get(cond.variable, conditions.UNKNOWN)
        return None if value is conditions.UNKNOWN else cond.arm_of(value)

    # The menus whose choices were made to meet later (past_shared) or
    # nowhere (asked_again), each with the record's field that says not to,
    # and those that left no decision, or one with no way on: walked again
    # without.
    moved_on: set[tuple[int, str]] = set()
    early: list[tuple[Any, str]] = []
    # goes_to turned round, and what is worked out from it (turn_round),
    # kept from walk to walk.
    turned: dict[str, Any] = {"of": None}
    ordered: dict[str, Any] = {"of": None}

    # Where the choices of each menu one of whose choices ends the story
    # meet, for the ``ipdom`` at hand (_menu_join's ``known``).
    meets_of: dict[str, Any] = {"of": None}

    random_values: set[str] | None = None

    def turn_round() -> dict[str, Any]:
        """``turned`` for the ``goes_to`` at hand: ``from``, the ops leading
        to each op, a way back to a menu too, which goes_to leaves out;
        ``returning`` (comes_back) and ``joins`` (past_shared)."""
        if turned["of"] is not goes_to:
            comes_from: list[list[int]] = [[] for _ in range(exit_ + 1)]
            for m, nexts in enumerate(goes_to):
                for to in nexts or [labels.get(ops[m].target or "", exit_)]:
                    comes_from[to].append(m)
            turned.update({"of": goes_to, "from": comes_from,
                           "returning": None, "joins": {}})
        return turned

    def drawn(cond: Any) -> bool:
        """Whether an `if` chain tests a value the scripts draw at random."""
        nonlocal random_values
        if random_values is None:
            random_values = random_names(parses, helpers=True)
        return cond.variable in random_values

    def orders() -> list[tuple[list[int], list[int]]]:
        """_orders of the ``goes_to`` at hand."""
        if ordered["of"] is not goes_to:
            ordered.update({"of": goes_to, "orders": _orders(goes_to)})
        return ordered["orders"]

    def run(entries: list[tuple[int, frozenset[int], int]],
            cands: dict[int, list[int]], ipdom: list[int],
            visited: bytearray, final: bool, back: int | None = None,
            wait: tuple[list[Any], ...] | None = None) -> dict[str, Any]:
        """Walk from each entry ``(op, stops, site)`` in turn (a site >= 0
        marks a computed jump's or call's candidate), marking
        ``visited``; with ``final``, the events and counts too. ``back``:
        the `back` op the entry's `return` goes to, a scene the game's
        code calls. ``wait``: what a decision whose join's path has shown
        nothing yet waits with, kept from one such scene to the next,
        which it goes on at (docs/plan.md Phase 68 item 16g).

        A menu that becomes a decision is walked as a fork whose join is
        _menu_join's, laid out between markers: `menu-open`, then per
        choice `choice-open` and its path up to the join, then
        `menu-close` (its ``outcome``: how each path ended) and the join
        once. A task carries the menu choices it is inside (``ctx``, each
        ``(fork op, choice, stops at the choice's start)``, outermost
        first), how many of them a call inside cuts off (``floor``:
        where a callee's path ends says nothing of the choice's) and the
        calls it is inside (``rets``, each a _Cont, innermost last; item
        9l): a `return` goes on after the call, as the callee's own task
        when the caller's next task is that, and as the choice's path in
        a choice of a menu opened in the callee, so only a `return` with
        no call under way ends the story."""
        out: dict[str, Any] = {"events": [], "rejoins": 0,
                               "not_repeated": [], "unfollowed": [],
                               "walked": {}, "sites": []}
        events = out["events"]
        menus: dict[int, dict[str, Any]] = {}
        # The joins of those menus.
        menu_join_ops: set[int] = set()
        # Each menu fork walked -> where its choices meet.
        menu_joins: dict[int, int] = {}
        # What asked_again found, by menu, join and the menus around.
        alone_at: dict[tuple[int, ...], bool] = {}
        # Each op a menu's join passed on its way out of a call (item
        # 9o2f) -> the join in the caller, the caller's ``floor`` and the
        # call the op is in.
        via: dict[int, tuple[int, int, _Cont]] = {}
        # Each op that shows nothing a menu's join passed on its way to
        # an enclosing menu's join (item 9o2i) -> that join.
        skip_to: dict[int, int] = {}
        # Each call continuation a menu's join took (it lies past the
        # `return` that goes on there) -> that join and the continuation
        # it lies in, so a menu nested in one of its choices whose join
        # returns there meets it too (item 9o2k).
        took: dict[_Cont, tuple[int, _Cont]] = {}
        # From a decision's `menu-close` until its join's path shows a
        # story event, opens a menu or ends (a `path-end` marker): the
        # joins of the `if` forks met on the join's path since, else None.
        # A block of such an `if` stopping at its join, walked next, does
        # not end the join's path (item 9l).
        awaiting: list[set[int] | None] = [None] if wait is None else wait[0]
        # Whether the join's path went on through a `return`, or past a
        # block of an `if` on it (item 9l): a menu it then meets before
        # any item gets a line before it, which the decision continues at
        # (a `path-end` marker named ``crossed``; item 9o2b).
        crossed = [False] if wait is None else wait[1]
        Ctx = tuple[tuple[int, int, frozenset[int]], ...]
        # Shared tails (docs/plan.md Phase 60 item 9i), final walk only:
        # every path end (``n``, ``kind``, ``ctx``, ``floor`` and ``got``,
        # depth -> how the choice there ended); each op that can be a
        # rejoin's target -> (events, ends, tasks, pops, ctx, awaiting)
        # when first walked; each task popped -> (events, ends, tasks
        # left); the menus closed since the outermost one open opened,
        # resolved at its close; the runs laid out again as spans.
        ends_log: list[dict[str, Any]] = []
        # The path ends a loop inside a route left out (path_end, ``loops``;
        # item 9o4b), put back where the menu's join shows no item.
        loop_ends: list[int] = []
        # The path ends inside a call that rejoin content read elsewhere
        # for a choice outside the call (path_end; item 9o4c), put in
        # where no decision goes on where that choice's menu does.
        call_ends: list[int] = []
        visit_at: dict[int, tuple[Any, ...]] = {}
        # The same for every op a scene may start at (``startable``).
        first_read: dict[int, tuple[Any, ...]] = {}
        # Each task popped: (events, ends, tasks left, the call
        # continuation it is, if one, and whether it is walked: not taken
        # already).
        pops: list[tuple[int, int, int, _Cont | None, bool]] = []
        # Each pop's next pop with fewer tasks left (-1 for none yet), and
        # the pops still without one, so a run's end is found by jumps
        # (first_below), not by reading every pop after it.
        below_next: list[int] = []
        unresolved: list[int] = []
        # The pops of call continuations no path of their callee reached
        # (_Cont.reached), walked so their lines are laid out (item 9o4d),
        # and of every continuation walked.
        fallbacks: list[int] = []
        walked_at: dict[_Cont, int] = {}
        region: list[int] = []
        moves: list[dict[str, Any]] = []

        def read(n: int) -> None:
            """Mark op ``n`` read, and the statements as written it stands
            for (kinetic_extract.straight_after)."""
            visited[n] = 1
            for m in stands_for.get(n, ()):
                visited[m] = 1

        def report(op: _Op, reason: str) -> None:
            if final:
                parsed_of[op.file].reports.append(
                    Report(op.source, op.statement, reason))
                out["unfollowed"].append({
                    "source": op.source, "statement": op.statement,
                    "reason": reason})

        def left_out(op: _Op) -> bool:
            """Whether this call is not read again for its label's length
            (kinetic_extract.called_again)."""
            return copies is not None and copies.why(
                copies.written(op.source), op.target or "")[1] is not None

        def unread_arms(label: str, callee: Bind) -> list[int]:
            """At a call of ``label`` already walked: the first op of each
            arm its values pick, of a pick fork walked before, that no
            earlier call read (item 9k)."""
            found: list[int] = []
            for p in picks_in.get(label, ()):
                if not visited[p]:
                    continue
                k = pick_arm(ops[p].pick, callee)
                if k is not None and not visited[ops[p].alts[k]]:
                    found.append(ops[p].alts[k])
            return found

        def target_of(op: _Op) -> int | None:
            if op.target not in labels:
                report(op, f"{op.kind} target {op.target!r} is not a label "
                           "of the walked scripts; not followed")
                return None
            return labels[op.target]

        def path_end(kind: str, n: int, stops: frozenset[int], ctx: Ctx,
                     floor: int, returned: bool = False,
                     rets: tuple[_Cont, ...] = ()) -> None:
            """A path ended at op ``n``: a ``stop`` (a join or an op
            already walked), an ``exit`` (a return, a file's end) or
            ``unfollowed``. Each menu choice it is inside notes how
            (``returned``: the path left a called label by its `return`
            on the way; ``rets``, the calls it is inside). A return
            inside a call from a choice of a menu whose join returns at
            once, nothing shown between, reaches the join (item 9l: a
            computed call's candidate, which goes on into the next). A
            stop at a `return` a menu's join passed in the caller's
            direction (item 9o2f) is a stop at that join, and so is one
            at a statement showing nothing that a menu's join passed on
            to an enclosing menu's join (item 9o2i)."""
            if not final:
                return
            pending, at = awaiting[0], n
            moved = read_next = False
            if kind == "stop" and n in via \
                    and any(c is via[n][2] for c in rets):
                # A `return` a menu's join follows (item 9o2f), in the
                # same call: the path goes on there, in the caller, as
                # through the return.
                n, floor, _cont = via[n]
                returned = moved = True
            steps = 0
            # The stops of a fork the caller holds, a block's end each,
            # that the path passes (docs/plan.md Phase 68 item 16g).
            outside: list[int] = []
            while kind == "stop" and n < exit_ and steps < _LEAD_IN_MAX:
                if ops[n].kind == "goto" and n not in stops:
                    # A block's end another path already passed: where it
                    # goes is where this path ends (a menu at the end of
                    # a choice's block meets the enclosing menu's join).
                    n = ops[n].to
                elif ops[n].kind == "goto" and ctx and n in ctx[-1][2] \
                        and n not in menus[ctx[-1][0]]["stops"] \
                        and not any(menus[f]["join"] == n
                                    for f, _k, _s in ctx):
                    # The path left a called label by its `return`, to
                    # where the buttons of a kept screen (or the blocks
                    # of an `if` not converted) that called it meet, a
                    # block's end: no fork inside the choice, which goes
                    # on where that block's end does.
                    outside.append(n)
                    n = ops[n].to
                elif n in skip_to:
                    # A statement showing nothing that a menu's join
                    # passed on to an enclosing menu's join (item 9o2i).
                    n = skip_to[n]
                    moved = read_next = True
                else:
                    break
                steps += 1
            if pending is not None and kind == "stop" and not visited[at] \
                    and (at in pending or walked_next(at)):
                # The join of an `if` the join's path is inside, past
                # its block's end (item 9o2h), as one met on the way.
                crossed[0] = True
            elif pending is not None:
                awaiting[0] = None
                # A join's path reaching an enclosing menu's join before
                # any item (past a call of a label that shows nothing and
                # a `return` that goes on there, say) goes on where that
                # menu's routes do (item 9o2k): named for the timeline.
                outer = next((f for f, _k, _s in reversed(ctx)
                              if kind == "stop" and menus[f]["join"] == n),
                             None)
                if outer is None and kind == "stop":
                    # Or reaching it past statements showing nothing that
                    # another route read first (a sound, a value set, a
                    # `jump` to the label the enclosing menu's choices
                    # meet at; docs/plan.md Phase 68 item 14d).
                    j = quiet_way(n, {menus[f]["join"]
                                      for f, _k, _s in ctx})
                    outer = next((f for f, _k, _s in reversed(ctx)
                                  if j is not None
                                  and menus[f]["join"] == j), None)
                if outer is not None and not route_ends_next(ctx, []):
                    outer = None
                # Or the story ends there (docs/plan.md Phase 69 item 6).
                events.append((parsed_of[ops[min(at, exit_ - 1)].file],
                               Event("path-end", "", outcome={"link": (
                                   parsed_of[ops[outer].file],
                                   ops[outer].menu)} if outer is not None
                                   else {"at_end": True} if kind == "exit"
                                   and not rets else None)))
            passing: list[tuple[int, Event | None]] = []
            if kind == "stop" and visited[at] and not read_next:
                # The sounds on a way another path read first are this
                # path's too (docs/plan.md Phase 69 item 8c: before, only
                # the first's) where an enclosing menu's choices meet past
                # them, or, as lay_out_scenes finds, a shared scene stands.
                # (``read_next``: they come after the menu, item 9o2i.)
                way: list[int] = []
                met = quiet_way(at, {menus[f]["join"] for f, _k, _s in ctx},
                                passed=way) is not None
                for m in way:
                    sound = ops[m].event if ops[m].kind == "emit" else None
                    if sound is not None and sound.kind == "audio":
                        sound = replace(
                            sound, kind="audio" if met else "passed-audio")
                        events.append((parsed_of[ops[m].file], sound))
                    else:
                        sound = None
                    passing.append((m, None if met else sound))
            # Where the path ended in the events and whether it stopped at
            # a fork's join inside its choice (an `if` the walk does not
            # convert), for lay_out_scenes; ``moved``: its op is where a
            # `return` or a statement showing nothing led on to.
            record: dict[str, Any] = {
                "n": n, "kind": kind, "ctx": ctx, "floor": floor,
                "rets": rets, "got": {}, "at": len(events),
                "moved": moved, "returned": returned, "passing": passing,
                "internal": kind == "stop" and n in stops
                and (not ctx or n not in menus[ctx[-1][0]]["stops"])}
            ends_log.append(record)
            # A stop inside a call made in a choice ends that choice too
            # (docs/plan.md Phase 60 item 9o4c): Ren'Py reads the content
            # there, its `return` coming back after the call, so a route
            # reaching content read elsewhere rejoins it and a way back to
            # the menu is an end there; before, it said nothing and the
            # route skipped that content. Content the route read already
            # is a loop inside it, and any other end inside the call
            # still says nothing of the choice's.
            low = 0 if kind == "stop" else floor
            # Whether the stop meets a menu deeper than the one at hand,
            # kept from depth to depth (stop_got), and how many of the
            # path's choices the stop's op was first read in.
            hit = False
            same = 0
            # The one menu a way from n reaches (meets, worked out once).
            ends_at = way_end(n) if kind == "stop" else None
            if kind == "stop" and floor and n in visit_at:
                first = visit_at[n][4]
                most = min(len(first), floor)
                while same < most and first[same][0] == ctx[same][0] \
                        and first[same][1] == ctx[same][1]:
                    same += 1
            # Below both the floor and the choices the stop's op was first
            # read in, a depth whose menu the stop does not meet goes on
            # (below): only those it meets are judged (none unless n is a
            # menu's join or the way from it reaches a menu).
            cut = max(min(floor, same), low)
            judged = list(range(len(ctx) - 1, cut - 1, -1))
            if cut > low and (ends_at in menus or n in menu_join_ops):
                judged += [d for d in range(min(cut, len(ctx)) - 1, low - 1,
                                            -1)
                           if ctx[d][0] == ends_at
                           or menus[ctx[d][0]]["join"] == n]
            stop = kind == "stop"
            # The choices the stop's op was first read in: a rejoin at a
            # depth whose choice it was first walked in is a loop inside
            # that route, which says nothing of how it ends (``loops``;
            # docs/plan.md Phase 60 item 9o4b).
            first_ctx = visit_at[n][4] if stop and n in visit_at else ()
            in_stops = stop and n in stops
            me = len(ends_log) - 1
            # A choice going back to an enclosing decision (docs/plan.md
            # Phase 63 item 9): the stop's way reaches the menu or screen
            # choice of a shallower depth of ``ctx`` (its label, or its
            # lead-in, as a way back to a menu's own label), from a menu's
            # choice: the depth it goes back to, else None.
            back_to = going_back(n, ctx, floor) \
                if stop and ends_at is not None and ends_at >= 0 else None
            if back_to is not None:
                record["back"] = back_to
            # The depths whose rejoin is put in later (``called``) or is a
            # loop inside the route (``looped``), once there are any.
            called: list[int] | None = None
            looped: list[int] | None = None
            for depth in judged:
                fork, k, frame_stops = ctx[depth]
                info = menus[fork]
                got = kind
                deeper = hit
                at_join = n == info["join"]
                if outside and not (at_join and all(
                        x in frame_stops for x in outside)):
                    # Read on past the fork that called the label, which
                    # is inside this choice or leads elsewhere than its
                    # menu's join: that says nothing of how it ends.
                    continue
                meet = stop and (at_join or ends_at == fork)
                hit = hit or meet
                # A stop of a frame inside this choice: a fork there.
                inside = in_stops and n not in info["stops"]
                if depth < floor and not meet and (
                        deeper or depth < same or inside):
                    # Inside the call: a fork there goes on, or content
                    # the route read already (below).
                    continue
                if kind == "exit" and rets and info["join_returns"]:
                    got = "join"
                elif stop:
                    # stop_got, with what is known here: way_to_menu(n,
                    # fork) is not None only for the menu way_end names.
                    if at_join:
                        got = "join"
                    elif ends_at == fork:
                        got = "menu"
                    elif inside or deeper:
                        continue   # a fork inside the choice goes on there
                    elif back_to is not None and depth > back_to:
                        # The choice holding the jump goes back
                        # (``back``); a menu between leaves its route
                        # (``left``), which says nothing of how it ends.
                        got = "back" if depth == len(ctx) - 1 else "left"
                    else:
                        got = "rejoin"
                    loops = got == "rejoin" and len(first_ctx) > depth \
                        and first_ctx[depth][0] == fork \
                        and first_ctx[depth][1] == k
                    if got == "rejoin" and depth < floor:
                        if not loops:
                            # Content read elsewhere: a rejoin, put in at
                            # resolve_region. Content this route read
                            # already is a loop inside it: Ren'Py's
                            # `return` there comes back after the call,
                            # where the walk goes on in the route.
                            if called is None:
                                call_ends.append(me)
                                called = record["called"] = []
                            called.append(depth)
                        continue
                    if loops:
                        # Content this route read already (a label it
                        # reached, looping back past an `if` or a line):
                        # the route goes on as it did there (item 9o4b).
                        info["looped"].setdefault(k, ops[n].source)
                        if looped is None:
                            loop_ends.append(me)
                            looped = record["looped"] = []
                        looped.append(depth)
                        continue
                    if got == "menu":
                        way = way_to_menu(n, fork)
                        if way and info["lead"][k] is None:
                            info["lead"][k] = way
                record["got"][depth] = got
                if got == "join" and returned:
                    info["returned"][k] = True
                info["ends"][k].append(me)
                info["endings"][k].add(got)
                if got in ("rejoin", "unfollowed", "back", "left") \
                        and info["where"][k] is None:
                    info["where"][k] = ops[n].source if n < exit_ else ""

        def menu_join(n: int, ups: list[_Cont], ipdom: list[int],
                      back: frozenset[int], around: Ctx
                      ) -> tuple[int, int]:
            """_menu_join inside the calls ``ups``. The last may be a
            scene the story only reads next (a computed call's next label,
            or a `back` op). The choices meet there only when one of them
            always leaves the scene by `return`: a menu whose choices can
            all get to the place they meet inside the scene keeps it, a
            `return` on some way through one being a nested menu's or
            chain's. So does one inside a choice (``around``, those open
            in the scene) of a menu that meets inside the scene: its ways
            meet there, or nowhere the reader could go on at (docs/plan.md
            Phase 68 item 16g). But the choices of a menu in a computed
            call with a `return` in their own lines (``leaves``), as those
            around it have then, meet there as after any other call: what
            the others read before it is a scene they share (docs/plan.md
            Phase 69 item 9b)."""
            at = [c.task[0] for c in ups]
            if meets_of["of"] is not ipdom:
                meets_of.update({"of": ipdom, "meets": {}, "shut": {
                    m: exit_ for m, op in enumerate(ops)
                    if op.menu is not None}})
            meet = meets_of["meets"]
            far = _menu_join(ops, n, ipdom, within, at, back, meet,
                             asked_before, ends_story)
            if far[0] >= 0 and not far[1] and not asks(n) \
                    and quiet_way(far[0], set(), True) is not None:
                # A chain's arms that meet only where the story just ends,
                # one ending it inside a menu, each end it (docs/plan.md
                # Phase 69 item 8c).
                far = _menu_join(ops, n, ipdom, within, at, back,
                                 meets_of["shut"], asked_before)
            again = not far[1] and asked_again(n, far[0], around)
            if again:
                far = -1, 0
            if around and not far[1]:
                join = leaving(n, far[0], around, far[0] == ipdom[n], again,
                               not ups)
                if join == far[0] != ipdom[n]:
                    join = further_on(n, join, around, ipdom)
                far = join, 0
            if not ups or far[1] < len(ups) or not reads_next(ups[-1]):
                return far
            apart = any(menu_joins.get(f) != far[0] for f, _k, _s in around)
            if n in leaves and not apart \
                    and ops[ups[-1].task[0]].kind != "back":
                return far
            near = _menu_join(ops, n, ipdom, within, at[:-1], back, meet,
                              asked_before, ends_story)
            if apart or near[0] >= 0 and (near[1] or all(
                    gets_to(alt, near[0], n) for alt in ops[n].alts)):
                return near
            return far

        def asked_before(m: int, n: int) -> bool:
            """Whether op ``m`` leads straight to a menu asked before the
            one at op ``n``, or to that one: a way back."""
            fork = way_end(m)
            return fork == n or fork >= 0 and all(
                rank[fork] < rank[n] for rank, _far in orders())

        def ends_story(n: int, met: int) -> bool:
            """Whether a choice of the menu at op ``n`` ends the story on a
            way that neither comes to op ``met``, where the others meet, nor
            round again to what comes before the menu."""
            known = orders()
            seen, ahead = {n, met}, [*ops[n].alts]
            while ahead:
                m = ahead.pop()
                if m >= exit_:
                    return True
                if m in seen or all(rank[m] < rank[n] for rank, _far in known):
                    continue
                seen.add(m)
                ahead += goes_to[m]
            return False

        def asked_again(n: int, join: int, around: Ctx) -> bool:
            """Whether ``join`` is where one choice of the menu at op ``n``
            jumps to alone, the others coming back to it, and a menu on the
            way on from there goes back to it too, not through a menu around
            it (``around``). That choice holds what it reads then, as it
            would with its lines in its own block, so the later menu goes
            back to a decision around it (docs/plan.md Phase 69 item 8c)."""
            if not 0 <= join < exit_ or menu_of(n).keeps_join \
                    or not _may_go_back(menu_of(n)):
                return False
            forks = [f for f, _k, _s in around]
            key = n, join, *forks
            if key not in alone_at:
                alone_at[key] = len(ops[n].alts) > 1 and sum(
                    gets_to(m, join, n) for m in ops[n].alts) == 1 \
                    and gets_to(join, n, *forks)
            if alone_at[key]:
                moved_on.add((n, "keeps_join"))
            return alone_at[key]

        def leaving(n: int, join: int, around: Ctx, all_meet: bool,
                    again: bool, over: bool) -> int:
            """Where the choices of the menu at op ``n`` meet, ``join``
            where most of them do, when one of them goes on further out: to
            where a menu around it (``around``) meets, past ``join`` (docs/
            plan.md Phase 69 item 8b). The first op every way there passes:
            what the others read before it is a scene they share. The same
            ``join`` when every way passes it (``all_meet``: every way on
            does), a menu around meets there too, or none gets there, and
            when no choice shows anything before that op. With ``again``
            (asked_again) one choice alone reads what is before the place
            the menu around meets, so there; nowhere when that leads back
            to this menu too."""
            shut, known = {n, *(f for f, _k, _s in around)}, orders()
            rank = known[0][0]
            for f, _k, _s in reversed(around):
                to = menu_joins.get(f, -1)
                if not 0 <= to < exit_:
                    continue
                if to == join or all_meet and 0 <= join < exit_ \
                        and rank[join] < rank[to]:
                    break
                passed = _passed_by_all(goes_to, known, ops[n].alts, to, shut)
                first = first_past(n, passed, join) if passed else join
                if again or join < 0 and asked_again(n, first, around):
                    return join if leading_to([n])[to] else to
                if passed:
                    # (Choices that show nothing and meet nowhere, or
                    # where the story just ends (``over``: at a `return`):
                    # one of them ends it. docs/plan.md Phase 69 item 8c.)
                    return first if shows_before(n, first) or asks(n) and (
                        join < 0 or over
                        and quiet_way(join, set(), True) is not None) \
                        else join
            return join

        def asks(n: int) -> bool:
            """Whether the menu at op ``n`` is one the reader picks from, or
            an `if` chain on a random draw, whose arm the reader picks."""
            cond = parsed_of[ops[n].file].menus[ops[n].menu].condition
            return cond is None or drawn(cond)

        def further_on(n: int, join: int, around: Ctx, ipdom: list[int]
                       ) -> int:
            """The first place on the way from ``join`` that a choice of the
            menu at op ``n`` comes to by another way, short of where a menu
            around it (``around``) meets; else ``join``. The choices meet
            there, one reading what lies before it on its own: a jump to
            the scene another choice falls through into (docs/plan.md Phase
            69 item 8b)."""
            forks = [f for f, _k, _s in around]
            outs = {menu_joins.get(f, -1) for f in forks}
            onward: list[int] = []
            m = join
            while 0 <= m < exit_ and m not in outs and m not in forks \
                    and len(onward) <= _CHAIN_MAX:
                onward.append(m)
                m = ipdom[m]
            if len(onward) < 2:
                return join
            known, seen = orders(), {n, join, *forks}
            ahead = [*ops[n].alts]
            while ahead:
                m = ahead.pop()
                if m not in seen and m < exit_ \
                        and _leads(known, m, onward[-1]):
                    seen.add(m)
                    ahead += goes_to[m]
            at = next((m for m in onward[1:] if m in seen), join)
            return at if shows_before(n, at) else join

        def first_past(n: int, passed: list[int], join: int) -> int:
            """The first of ``passed`` outside the choices of the menu at op
            ``n``; ``join`` when it is one of them."""
            if join in passed:
                return join
            return next((m for m in passed if not _held_in(within, m, n)),
                        join)

        def reads_next(cont: _Cont) -> bool:
            """Whether a `return` to ``cont`` goes on only at a scene the
            story reads next, not after a call (menu_join)."""
            return not cont.call or ops[cont.task[0]].kind == "back"

        def gets_to(m: int, to: int, *shut: int) -> bool:
            """Whether a way from op ``m`` reaches op ``to`` without
            passing one of ``shut``."""
            seen, ahead = {*shut}, [m]
            while ahead:
                m = ahead.pop()
                if m == to:
                    return True
                if m not in seen and 0 <= m < exit_:
                    seen.add(m)
                    ahead += goes_to[m]
            return False

        def back_forks(n: int, ctx: Ctx, floor: int) -> frozenset[int]:
            """The menus a choice of the menu at op ``n`` may go back to
            (going_back), for its join (_menu_join): those of the
            decisions enclosing it above ``floor`` that _may_go_back
            allows, and none for a menu it does not."""
            def menu_of(fork: int) -> Any:
                return parsed_of[ops[fork].file].menus[ops[fork].menu]

            if not _may_go_back(menu_of(n)):
                return frozenset()
            return frozenset(f for f, _k, _s in ctx[floor:]
                             if _may_go_back(menu_of(f)))

        def going_back(n: int, ctx: Ctx, floor: int) -> int | None:
            """The depth of ``ctx`` whose menu or screen choice a path
            stopping at op ``n`` goes back to from the choice of a menu
            nested in it (docs/plan.md Phase 63 item 9), else None: the
            way from n reaches that menu as a way back to a menu's own
            label does (way_to_menu: its label, or its lead-in), the
            innermost choice is a menu's or a screen choice's and the
            menu gone back to is one (_may_go_back: no `if` chain, none
            the parser keeps linear), and no call made between cuts the
            path off it (``floor``)."""
            target = way_end(n)
            if len(ctx) < 2 or target == ctx[-1][0] \
                    or way_to_menu(n, target) is None:
                return None
            depth = next((d for d in range(len(ctx) - 2, -1, -1)
                          if ctx[d][0] == target), None)
            if depth is None or depth < floor:
                return None
            for fork in (ctx[-1][0], target):
                record = parsed_of[ops[fork].file].menus[ops[fork].menu]
                if not _may_go_back(record):
                    return None
            return depth

        def back_target(fork: int, k: int) -> int | None:
            """The fork op of the decision choice ``k`` of the menu at op
            ``fork`` goes back to (going_back), when every path of it
            going back goes back to the same one, else None."""
            depth = menus[fork]["depth"]
            targets = {ends_log[r]["ctx"][ends_log[r]["back"]][0]
                       for r in menus[fork]["ends"][k]
                       if ends_log[r]["got"].get(depth) == "back"}
            return targets.pop() if len(targets) == 1 else None

        def meets(n: int, fork: int) -> bool:
            """Whether op ``n`` is the menu at op ``fork``'s join or a way
            back to it."""
            return n == menus[fork]["join"] or way_end(n) == fork

        def stop_got(n: int, depth: int, ctx: Ctx,
                     stops: frozenset[int],
                     deeper: bool | None = None) -> str | None:
            """How a path stopping at op ``n`` ends the choice of the menu
            at ``ctx[depth]`` (path_end): at its join, back at the menu,
            a rejoin of content read elsewhere, or None where a fork
            inside the choice goes on there. ``deeper``: whether n meets
            a menu deeper in ``ctx``, when the caller knows."""
            fork = ctx[depth][0]
            if n == menus[fork]["join"]:
                return "join"
            if way_to_menu(n, fork) is not None:
                return "menu"
            if deeper is None:
                deeper = any(meets(n, inner)
                             for inner, _k2, _s in ctx[depth + 1:])
            if (n in stops and n not in menus[fork]["stops"]) or deeper:
                return None
            return "rejoin"

        def finish_choice(fork: int, k: int) -> None:
            """A choice with no story event of its own gets its text as a
            line, enabled at `menu-close` if the menu is a decision and no
            menu nested in the choice is one (judge_region)."""
            info = menus[fork]
            if info["story_n"][k]:
                return
            record = parsed_of[ops[fork].file].menus[ops[fork].menu]
            marker = choice_marker(record, k)
            cond = record.condition
            if cond is not None and cond.absent_else \
                    and k == len(record.choices) - 1:
                # Whether another arm reaches the join, which a following
                # decision that leaves this absent else out passes to.
                marker.outcome = {"others_join": any(
                    "join" in ends for ends in info["endings"][:k])}
            info["texts"].append((k, marker))
            events.append((parsed_of[ops[fork].file], marker))

        def quiet_way(n: int, joins: set[int] | frozenset[int],
                      end: bool = False, passed: list[int] | None = None
                      ) -> int | None:
            """The first of ``joins`` the way from op ``n`` reaches past
            ops that show nothing (labels, gotos, sounds and values set,
            `jump`s to a label), else None; with ``end``, the `return` or
            file's end it reaches so too. ``passed`` takes the ops on the
            way."""
            steps = 0
            while 0 <= n < exit_ and steps < _LEAD_IN_MAX:
                if n in joins or end and ops[n].kind in ("return", "end"):
                    return n
                op = ops[n]
                if passed is not None:
                    passed.append(n)
                if op.kind == "goto":
                    n = op.to
                elif op.kind == "jump" and op.target in labels:
                    n = labels[op.target or ""]
                elif op.kind == "label" or op.kind == "emit" and (
                        op.event is None
                        or op.event.kind not in _STORY_KINDS):
                    n += 1
                else:
                    return None
                steps += 1
            return None

        def enclosing_join(join: int, ctx: Ctx) -> tuple[int, list[int]]:
            """A menu whose choices meet at the end of an enclosing
            choice's block (its `goto`, nothing between) meets where that
            enclosing menu's choices do (Phase 60 item 8c): its routes
            continue there, as a jump there would. So does one whose
            choices meet at statements that show nothing (a sound, a bare
            `with` or `pause`) before that end (item 9o2i): with that
            join, the ops passed on the way, laid out after the
            `menu-close` as item 9o2f lays out those before a `return`."""
            joins = {menu_joins.get(f) for f, _k, _s in ctx}
            m, steps, way = join, 0, []
            while 0 <= m < exit_ and steps < _LEAD_IN_MAX:
                op = ops[m]
                if op.kind == "goto":
                    m = op.to
                elif m in skip_to:
                    # Passed already, by the join of a menu enclosing
                    # this one: on to where that join goes.
                    m = skip_to[m]
                    break
                elif op.kind == "emit" and op.event is not None \
                        and op.event.kind not in _STORY_KINDS \
                        and not visited[m] and m not in joins:
                    # Not past an enclosing menu's join itself.
                    way.append(m)
                    m += 1
                else:
                    break
                steps += 1
            if m != join and any(menu_joins.get(f) == m
                                 for f, _k, _s in ctx):
                return m, way
            return join, []

        def storyline_chain(join: int) -> int | None:
            """The `goto` a 'which path to follow first' menu's storyline
            chain became (chain_gotos) that a nested menu's join at op
            ``join`` reaches past the ends of blocks, else None: its ways
            meet at that chain, whose source its notes name (docs/plan.md
            Phase 63 item 6b), though the walk's join is the scene past
            it, the enclosing menu's."""
            m, steps = join, 0
            while 0 <= m < exit_ and ops[m].kind == "goto" \
                    and steps < _LEAD_IN_MAX:
                if m in chain_gotos:
                    return m
                m, steps = ops[m].to, steps + 1
            return None

        def route_lead(ctx: Ctx) -> Event | None:
            """Before a menu nested in a choice's path, that choice's text
            as a marker (Phase 60 item 8c): a `route-lead` line once the
            menu is a decision, which the timeline keeps when the route
            has no item of its own before the menu, so the nested
            decision hangs inside its route."""
            if not ctx:
                return None
            outer, k, _s = ctx[-1]
            record = parsed_of[ops[outer].file].menus[ops[outer].menu]
            marker = choice_marker(record, k)
            events.append((parsed_of[ops[outer].file], marker))
            return marker

        def menu_reason(fork: int, bad: set[int],
                        endings: list[set[str]]) -> str | None:
            """Why the menu stays linear, or None: in choice order, a
            choice leading where the walk does not follow or one in
            ``bad`` (rejoining content read elsewhere that no shared span
            lays out); then every choice empty; then an arm whose
            ``endings`` (its effective ones) lead back to its condition."""
            info = menus[fork]
            record = parsed_of[ops[fork].file].menus[ops[fork].menu]
            # A menu between a choice going back and the decision it goes
            # back to leaves its route there (``left``), which says
            # nothing of how the route ends.
            endings = [ends - {"left"} for ends in endings]
            for k, label in enumerate(record.choices):
                where = info["where"][k]
                if "unfollowed" in info["endings"][k]:
                    return (f"choice {k + 1} ({label}) leads where the "
                            f"walk does not follow, at {where}")
                if k in bad or (not endings[k] and k in info["looped"]) \
                        or ("back" in endings[k] and (
                            endings[k] != {"back"}
                            or back_target(fork, k) is None)):
                    # (A choice whose every path loops back into what it
                    # read rejoins that content: item 9o4b. One going
                    # back to an enclosing decision on some paths only is
                    # no route that goes back: Phase 63 item 9.)
                    return (f"choice {k + 1} ({label}) rejoins content "
                            f"read at {where or info['looped'].get(k)}")
            if endings and all(ends == {"back"} for ends in endings):
                # A decision needs a route that does not go back
                # (docs/content-format.md, rule 36).
                target = back_target(fork, 0)
                return (f"{_ALL_BACK}the choice at "
                        f"{ops[target].source if target is not None else '?'}"
                        ": a decision needs a choice that does not go back")
            known: list[set[str]] = [{"join"}, {"back"}, {"exit"}]
            if {"exit"} in endings or info["at_end"]:
                known.append({"menu"})
            if not any(info["story"]) and not (
                    record.condition is not None and record.condition.heard
                    or endings and all(ends in known for ends in endings)
                    and (record.condition is None or {"exit"} in endings
                         and drawn(record.condition))):
                # A menu every choice of which meets the others at the
                # join is a stat choice (docs/plan.md Phase 60 item 9o):
                # its routes are its choice lines. So is one of whose
                # choices ends the story there, though another comes back
                # to the menu, and a chain on a random draw of whose arms
                # one does (Phase 69 item 8c).
                return ("every choice is empty: none reads anything "
                        "before where the choices meet")
            if record.condition is not None:
                back = next((k for k, ends in enumerate(endings)
                             if "menu" in ends and "join" not in ends),
                            None)
                if back is not None:
                    head = record.condition.heads[back] or "the absent else"
                    return (f"arm {back + 1} ({head}) leads back to the "
                            "condition")
            return None

        def close_menu(fork: int, ctx: Ctx) -> None:
            """Every choice of the menu is walked: its `menu-close` marker
            goes out now, its outcome filled in when the outermost menu
            open closes (resolve_region), once every route reaching a
            label two of them share is known (Phase 60 item 9i)."""
            info = menus[fork]
            op = ops[fork]
            info["close_at"] = len(events)
            info["outcome"] = {}
            # The `menu-lead` marker reads it too: the timeline gives no
            # line to a menu that stays linear (item 9o2).
            info["lead_event"].outcome = info["outcome"]
            # A nested decision is content of its enclosing routes: so
            # far as its choices' endings show now, settled when the
            # outermost menu open closes (judge_region; item 9o2d).
            decided = menu_reason(fork, set(), info["endings"]) is None
            for outer, k, _s in ctx:
                menus[outer]["inner"][k].append(fork)
                if decided:
                    menus[outer]["story"][k] = True
            events.append((parsed_of[op.file],
                           Event("menu-close", op.source,
                                 name=str(op.menu), outcome=info["outcome"])))
            # The events of what the join passed on its way out of the
            # call (item 9o2f), as the walk past the `return` read them.
            events.extend((parsed_of[p.file], p.event) for p in info["passed"])
            # Whether the join's path is walked next (a decision held by
            # this one waits on it: kinetic_extract.timeline).
            info["outcome"]["awaits"] = bool(
                info["walk_join"] and not visited[info["join"]])
            if info["outcome"]["awaits"]:
                awaiting[0] = set()
                # A join in the caller (items 9l, 9o2f) is reached
                # through the `return` its choices cross (item 9o2j); one
                # at a block's end (item 9o2h) goes on past that block, as
                # past an `if` that shows nothing.
                crossed[0] = info["into_caller"] \
                    or block_end(info["join"])
            region.append(fork)
            if not ctx:
                closed = [(f, key) for f in region for key in _MEETING
                          if (f, key) in moved_on]
                resolve_region()
                early.extend(
                    (menu_of(f), key) for f, key in closed
                    if final and _no_way_on(menus[f]["outcome"])
                    and getattr(menu_of(f), key) is None)

        def classify(n: int, kind: str, fork: int) -> str:
            """How a path ending at op ``n`` ends a choice of menu
            ``fork``, as path_end judges it; ``other`` for none of the
            join, the menu and the story's end."""
            if kind != "stop":
                return kind
            if n == menus[fork]["join"]:
                return "join"
            if way_to_menu(n, fork) is not None:
                return "menu"
            return "other"

        def linked_past(f: int, menus_in: list[int]) -> bool:
            """Whether a menu nested in a route of the menu at op ``f``,
            a decision at its close, goes on where ``f``'s choices meet
            (its link) while a story event of that route follows its
            `menu-close` (item 9o4b): as a decision, ``f`` would leave
            that event to no reader."""
            parsed = parsed_of[ops[f].file]
            menu = str(ops[f].menu)
            for g in menus_in:
                info = menus[g]
                if info["link"] != f or any("rejoin" in ends for ends in
                                            info["endings"]) \
                        or menu_reason(g, set(), info["endings"]) \
                        is not None:
                    continue
                for at in range(info["close_at"] + 1, len(events)):
                    owner, event = events[at]
                    if owner is parsed and (
                            (event.kind == "menu-close"
                             and event.name == menu)
                            or (event.kind == "choice-open"
                                and (event.name or "").split(":")[0]
                                == menu)):
                        break
                    if event.kind in _STORY_KINDS:
                        return True
            return False

        def plan_span(x: int, rs: list[int], deepest: dict[int, int],
                      menus_in: list[int]) -> dict[str, Any] | None:
            """The run from op ``x`` (up to where its path ends: a join,
            the story's end, a way back to a menu) that the rejoins ``rs``
            reach, as a shared tail of the innermost decision enclosing
            every route reaching it (docs/plan.md Phase 60 item 9i), or
            None where the shape does not fit: the run holds a menu that
            is a decision (one that stays linear is lines; item 9o4),
            ends in more than one way or elsewhere, a route reaching it
            also ends elsewhere, or a call cuts the decision off a route
            reaching it: one inside a call made in its route of that
            decision fits only where the run's `return`s go back into
            each such route with nothing laid out before where the run
            ends (returns_to; item 9o4b), the run going on past a
            `return` the walk takes up as the caller's next task (run_of;
            item 9o4d) only where every route reaches it so. A route of a
            decision nested in that one leaves its decision and the
            routes holding it at the span; Play all routes offers that
            decision again at the span's end (item 9i2). A nested
            decision whose choices meet at the label (its join, or a
            `jump` there with nothing between: item 9o4) joins at the
            span instead: the route
            holding it is the one reaching the label. A span item 9o4
            adds (one holding a menu, one a join's `jump` reaches) needs
            each menu whose routes reach it to have a join that shows an
            item (join_shows)."""
            v = visit_at.get(x)
            if v is None:
                return None
            e0, r0, left, p0, c0, waiting, v_rets = v
            if not c0 or e0 < menus[menus_in[-1]]["open_at"]:
                return None
            joining = [f for f in menus_in if menus[f]["join"] == x]
            if waiting and not joining:
                # Read on the join's path of a nested menu whose `jump`
                # reaches it with nothing between (item 9o4): that menu
                # joins at the span.
                joining = [f for f in menus_in
                           if bare_way(menus[f]["join"], x)]
                if not joining:
                    return None
            chains = [c0] + [ends_log[r]["ctx"][:deepest[r] + 1]
                             for r in rs]
            depth = 0
            while all(len(c) > depth for c in chains) \
                    and len({c[depth][0] for c in chains}) == 1:
                depth += 1
            if depth == 0:
                return None
            d_o = depth - 1
            owner = c0[d_o][0]
            run_end, through = run_of(p0, left, r0, v_rets, d_o, owner)
            if run_end is None:
                return None
            e1, r1 = run_end
            # The menus the run holds, which may stay in it only if each
            # stays linear (resolve_region): a shared tail holds no
            # decision (lay_out_scenes lays out the scenes that do), but a
            # menu read in a row is lines (item 9o4). One with no rejoin
            # that is a decision at its close stays one.
            held = [f for f in menus_in if e0 <= menus[f]["open_at"] < e1]
            if any(menus[f].get("close_at") is None
                   or menus[f]["close_at"] >= e1
                   or (not any("rejoin" in ends
                               for ends in menus[f]["endings"])
                       and menu_reason(f, set(), menus[f]["endings"])
                       is None) for f in held):
                return None
            # Where the held menus' markers lie: from each outermost
            # one's `menu-open` to its `menu-close`, and its join's path
            # ends after it.
            bounds = []
            for f in sorted(held, key=lambda f: menus[f]["open_at"]):
                if bounds and menus[f]["open_at"] <= bounds[-1][1]:
                    continue
                bounds.append((menus[f]["open_at"], menus[f]["close_at"]))
            story, b = 0, 0
            for at in range(e0, e1):
                event = events[at][1]
                while b < len(bounds) and bounds[b][1] < at:
                    b += 1
                if event.kind in _MARKER_KINDS and not (
                        event.kind not in ("shared-mark", "shared-open")
                        and ((b < len(bounds) and bounds[b][0] <= at)
                             or (b and event.kind == "path-end"))):
                    return None
                story += event.kind in _STORY_KINDS
            gots: set[str] = set()
            end: tuple[int, str] | None = None
            end_rets: tuple[_Cont, ...] = ()
            for r in range(r0, r1):
                rec = ends_log[r]
                got = rec["got"].get(d_o)
                if got is None or rec["ctx"][d_o][0] != owner:
                    continue
                gots.add(got)
                end = (rec["n"], rec["kind"])
                end_rets = rec["rets"]
            if len(gots) != 1 or not gots <= {"join", "exit", "menu"} \
                    or end is None:
                return None
            cut = [r for r in rs if ends_log[r]["floor"] > d_o]
            allowed_also: set[int] = set()
            if through and len(cut) < len(rs):
                # The run went on past its `return` into the first
                # reading's route (run_of): a route reaching the label
                # outside a call made in its route ends where its own
                # `return` goes.
                return None
            if cut:
                # A route reaching the label inside a call made in its
                # route of the owner (docs/plan.md Phase 60 item 9o4b):
                # Ren'Py's `return`s at the run's end go back into that
                # route, after its calls. The span fits where the run as
                # first read crossed those returns, and every route's
                # calls go on from them to where the run ends with
                # nothing laid out between, so each route reaches the
                # span's end as Ren'Py's flow does.
                k = len(v_rets) - len(end_rets)
                if k < 1 or any(a is not b for a, b in zip(end_rets,
                                                           v_rets)) \
                        or end[1] != "stop" \
                        or not returns_to(v_rets, k, end[0], d_o) \
                        or not all(returns_to(ends_log[r]["rets"], k,
                                              end[0], d_o) for r in cut):
                    return None   # a call cuts the decision off a route
                for r in cut:
                    for cont in ends_log[r]["rets"][-k:]:
                        if cont in walked_at:
                            # Its walk, past nothing laid out to where the
                            # run ends (returns_to), ends as the span does.
                            allowed_also.update(range(
                                *ends_in(walked_at[cont])))
            got = gots.pop()
            first = (c0[-1][0], c0[-1][1])
            routes = {first: ""}
            for r in rs:
                f, k, _s = ends_log[r]["ctx"][deepest[r]]
                routes[(f, k)] = ""
            allowed = set(range(r0, r1)) | set(rs) | allowed_also
            for f, k in routes:
                if any(r not in allowed for r in menus[f]["ends"][k]):
                    return None
                cls = classify(end[0], end[1], f)
                record = parsed_of[ops[f].file].menus[ops[f].menu]
                if record.condition is not None and cls == "menu":
                    return None
                routes[(f, k)] = cls
            involved = {f for c in chains for f, _k, _s in c[d_o:]}
            if (held or any(menus[f]["join"] != x for f in joining)) \
                    and not all(join_shows(f, menus_in[-1])
                                for f in involved):
                # A span item 9o4 adds makes decisions of the menus whose
                # routes reach it, linear before, whose lines read in a row
                # read on: only where each one's join shows an item, so
                # none is a pure choice ending the story there.
                return None
            return {"x": x, "e0": e0, "e1": e1, "owner": owner,
                    "got": got, "end": end, "routes": routes,
                    "first": first, "involved": involved, "story": story,
                    "joining": joining, "held": held}

        def first_below(p: int, left: int) -> int:
            """The first pop from ``p`` on with fewer than ``left`` tasks
            left, -1 for none: each pop jumped over leads to the next with
            fewer left than it, and none between has fewer."""
            while 0 <= p < len(pops):
                if pops[p][2] < left:
                    return p
                p = below_next[p]
            return -1

        def ends_in(p: int) -> tuple[int, int]:
            """The path ends recorded while the walk read on from the task
            of pop ``p``, before it popped one from under it."""
            q = below_next[p]
            return pops[p][1], pops[q][1] if q >= 0 else len(ends_log)

        def run_of(p: int, left: int, r0: int, v_rets: tuple[_Cont, ...],
                   d_o: int, owner: int
                   ) -> tuple[tuple[int, int] | None, int]:
            """Where the run of a label first read at pop ``p``, ``left``
            tasks under it, ends: ``(events, ends)`` at the first task
            popped from under it (None if none), and how many calls of
            ``v_rets`` (the calls it was read in) it went on past. A
            `return` the walk takes up as the caller's next task, no path
            ending on the way for the menu at op ``owner`` (depth
            ``d_o``), goes on there, as Ren'Py's flow does: the run goes
            on in the caller, past the continuations a path took already
            (docs/plan.md Phase 60 item 9o4d; before, it ended there, and
            no span was planned)."""
            through = 0
            while (p := first_below(p, left)) >= 0:
                e_p, r_p, left_p, cont, walks = pops[p]
                p += 1
                if cont is not None and not walks and p < len(pops) \
                        and pops[p][:2] == (e_p, r_p):
                    continue   # taken already: passed over
                if cont is None or not walks or not cont.reached \
                        or through >= len(v_rets) \
                        or cont is not v_rets[-1 - through] \
                        or any(ends_log[r]["got"].get(d_o) is not None
                               and ends_log[r]["ctx"][d_o][0] == owner
                               for r in range(r0, r_p)):
                    return (e_p, r_p), through
                through += 1
                left = left_p
            return None, through

        def effective_endings(fork: int, plans: dict[int, dict[str, Any]],
                              classes: dict[tuple[int, int], str],
                              reached: list[set[int]],
                              returning: list[tuple[list[int], list[int]]],
                              failed: set[int]) -> list[set[str]]:
            """Each choice's endings with its rejoins into planned shared
            tails taken out (``reached``: the ops each choice's rejoins
            reach) and, for a route reaching one, how that tail ends for
            it. A way back to this menu that a choice of a menu nested in
            it goes back by (going_back; docs/plan.md Phase 63 item 9) is
            taken out too (``returning``: each choice's going_ways), unless
            that choice's claim ``failed`` (the path ends' indexes): the
            nested route goes back, and this route ends as its other paths
            do."""
            out = []
            for k, endings in enumerate(menus[fork]["endings"]):
                got = set(endings)
                if reached[k] and all(x in plans for x in reached[k]):
                    got.discard("rejoin")
                    # A tail with nothing to show is no span: each route
                    # coming to it ends as its paths do.
                    got |= {classify(*plans[x]["end"], fork)
                            for x in reached[k]
                            if not plans[x]["story"]} - {"other"}
                backs, met = returning[k]
                if backs and failed.isdisjoint(backs):
                    got.discard("menu")
                if met and "exit" in got and failed.isdisjoint(met):
                    # So is one to where this menu's choices meet, when
                    # that is the way back a choice around it takes (docs/
                    # plan.md Phase 69 item 8c).
                    got.discard("join")
                if (fork, k) in classes:
                    got.add(classes[(fork, k)])
                out.append(got)
            return out

        def going_ways(depth: int, backs: list[int], met: list[int]
                       ) -> tuple[list[int], list[int]]:
            """Of a choice at ``depth``: its path ends that come back to its
            menu (``backs``), and those that come to its join (``met``),
            each none unless a nested menu's choice goes back by them all."""
            if not (any(map(claims_back, backs)) and all(
                    ends_log[r].get("back") == depth
                    and (claims_back(r) or from_join(r)) for r in backs)):
                backs = []
            return backs, met if all(map(claims_back, met)) else []

        def claims_back(r: int) -> bool:
            """Whether path end ``r`` goes back to an enclosing decision
            for the menu whose choice holds it (path_end's ``back``)."""
            rec = ends_log[r]
            return rec.get("back") is not None \
                and rec["got"].get(len(rec["ctx"]) - 1) == "back"

        def from_join(r: int) -> bool:
            """Whether path end ``r`` is a choice coming to its own menu's
            join: how what holds that menu ends is said by the way on from
            there, walked for itself (docs/plan.md Phase 69 item 8c)."""
            rec = ends_log[r]
            return rec["got"].get(len(rec["ctx"]) - 1) == "join"

        def fail_backs(backs: list[int], linear: set[int],
                       failed: set[int], bad: dict[int, set[int]]) -> bool:
            """Mark ``failed`` each path end of ``backs`` going back to an
            enclosing decision (going_back) whose menu or the decision it
            goes back to stays linear (``linear``): it rejoins content
            read elsewhere for each menu between them, and for its own
            menu when the one gone back to is linear (``bad``), as before
            Phase 63 item 9. True when any newly failed."""
            changed = False
            for r in backs:
                rec = ends_log[r]
                ctx, back = rec["ctx"], rec["back"]
                inner = len(ctx) - 1
                if r in failed or not claims_back(r):
                    continue
                if ctx[inner][0] not in linear and ctx[back][0] not in linear:
                    continue
                failed.add(r)
                changed = True
                last = inner + 1 if ctx[back][0] in linear else inner
                for d in range(back + 1, last):
                    f, k, _s = ctx[d]
                    if f in bad:
                        bad[f].add(k)
            return changed

        def resolve_region() -> None:
            """The outermost menu open closed: every rejoin of the menus
            closed since it opened is known. A label reached by two or
            more routes before their decision's join becomes a shared
            tail where its shape fits (plan_span); a menu with a rejoin
            no tail takes, or holding a route of a tail one of whose
            menus stays linear, stays linear (to a fixed point). Then
            each menu's outcome is filled in and the tails' runs are
            set to move (lay_out_spans)."""
            menus_in = list(region)
            region.clear()
            # A choice whose paths loop back into what its route read
            # (path_end, ``loops``) is judged by its other paths only where
            # the menu's join shows an item (item 9o4b): else the menu,
            # linear before, would be a pure choice ending the story
            # where its lines read in a row read on, so those loops are
            # rejoins for it, as before. So they are where a decision
            # nested in its routes goes on where this menu does (its
            # link) while more of the route follows it, laid out in a
            # row from a block of an `if` or a screen the walk does not
            # convert, which no reader would then reach (linked_past).
            gated = {f for f in menus_in if menus[f]["looped"]
                     and (linked_past(f, menus_in)
                          or not join_shows(f, menus_in[-1]))}
            for r in loop_ends if gated else ():
                rec = ends_log[r]
                for depth in rec["looped"]:
                    f, k, _s = rec["ctx"][depth]
                    if f not in gated:
                        continue
                    rec["got"][depth] = "rejoin"
                    menus[f]["ends"][k].append(r)
                    menus[f]["endings"][k].add("rejoin")
                    if menus[f]["where"][k] is None:
                        menus[f]["where"][k] = ops[rec["n"]].source
            # A path inside a call that reaches content read elsewhere
            # rejoins it for the choices outside the call (path_end; item
            # 9o4c). A decision nested in such a menu that goes on where it
            # does (its link), or one waiting on its lines, goes on where
            # those lines read in a row do (kinetic_extract.timeline; item
            # 9o4d). Not for a menu met on an earlier decision's join's
            # path before any item that says no line of its own and whose
            # own join shows none (join_shows): made linear, it would
            # leave that decision a pure choice ending the story where
            # Ren'Py goes on.
            called = {ends_log[r]["ctx"][d][0] for r in call_ends
                      for d in ends_log[r]["called"]}
            kept = {f for f in called if menus[f]["after_join"]
                    and not any(events[at][1].kind == "dialogue"
                                for at in range(menus[f]["open_at"],
                                                menus[f]["close_at"]))
                    and not join_shows(f, menus_in[-1])}
            for r in call_ends:
                rec = ends_log[r]
                for depth in rec["called"]:
                    f, k, _s = rec["ctx"][depth]
                    if f in kept:
                        continue
                    rec["got"][depth] = "rejoin"
                    menus[f]["ends"][k].append(r)
                    menus[f]["endings"][k].add("rejoin")
                    if menus[f]["where"][k] is None:
                        menus[f]["where"][k] = ops[rec["n"]].source
            call_ends.clear()
            unreached()
            deepest: dict[int, int] = {}
            # Per menu, per choice, the ops its rejoins reach
            # (effective_endings): no path end changes while the region
            # is resolved.
            reached: dict[int, list[set[int]]] = {}
            returning: dict[int, list[tuple[list[int], list[int]]]] = {}
            for f in menus_in:
                d = menus[f]["depth"]
                reached[f], returning[f] = [], []
                for ends in menus[f]["ends"]:
                    xs: set[int] = set()
                    to_menu: list[int] = []
                    to_join: list[int] = []
                    for r in ends:
                        rec = ends_log[r]
                        got = rec["got"]
                        how = got.get(d)
                        if how == "rejoin":
                            xs.add(rec["n"])
                            if r not in deepest:
                                deepest[r] = max(dd for dd, g in got.items()
                                                 if g == "rejoin")
                        elif how == "menu":
                            to_menu.append(r)
                        elif how == "join":
                            to_join.append(r)
                    reached[f].append(xs)
                    returning[f].append(going_ways(d, to_menu, to_join))
            groups: dict[int, list[int]] = {}
            for r in sorted(deepest):
                groups.setdefault(ends_log[r]["n"], []).append(r)
            plans: dict[int, dict[str, Any]] = {}
            for x, rs in groups.items():
                plan = plan_span(x, rs, deepest, menus_in)
                if plan is not None:
                    plans[x] = plan
            # A tail whose run holds a menu that owns a tail inside it
            # would make that decision lines (a shared tail holds no
            # decision):
            # the inner tail is kept, the outer one stays a rejoin (item
            # 9o4b).
            swallowing = [x for x, plan in plans.items() if plan["story"]
                          and any(other is not plan and other["story"]
                                  and other["owner"] in plan["held"]
                                  and plan["e0"] <= other["e0"]
                                  < plan["e1"]
                                  for other in plans.values())]
            for x in swallowing:
                del plans[x]
            last = -1
            for x in sorted(plans, key=lambda x: plans[x]["e0"]):
                if not plans[x]["story"]:
                    continue
                if plans[x]["e0"] < last:
                    del plans[x]   # inside another tail's run
                else:
                    last = plans[x]["e1"]
            # The choices each label's rejoins make bad (rejoining content
            # read elsewhere) when no tail lays it out: added to ``bad`` as
            # the label's plan goes, as plans only go in the loop below.
            bad: dict[int, set[int]] = {f: set() for f in menus_in}

            def unplanned(x: int) -> None:
                for r in groups[x]:
                    rec = ends_log[r]
                    for dep, got in rec["got"].items():
                        if got == "rejoin" and rec["ctx"][dep][0] in bad:
                            bad[rec["ctx"][dep][0]].add(rec["ctx"][dep][1])

            for x in groups:
                if x not in plans:
                    unplanned(x)
            # The path ends going back to an enclosing decision (Phase 63
            # item 9) in this region, and those whose claim failed.
            backs = [r for r in range(menus[menus_in[-1]]["r_open"],
                                      len(ends_log))
                     if "back" in ends_log[r]]
            failed: set[int] = set()
            while True:
                classes = {fk: cls for plan in plans.values()
                           for fk, cls in plan["routes"].items()}
                eff = {f: effective_endings(f, plans, classes, reached[f],
                                            returning[f], failed)
                       for f in menus_in}
                reasons = judge_region(menus_in, bad, eff)
                linear = {f for f in menus_in if reasons[f]}
                gone = [x for x, plan in plans.items()
                        if plan["involved"] & linear
                        or any(f not in linear for f in plan["held"])]
                if not fail_backs(backs, linear, failed, bad) and not gone:
                    break
                for x in gone:
                    del plans[x]
                    unplanned(x)
            if final and any(
                    reasons[f] and (" rejoins content read at " in reasons[f]
                                    or reasons[f].startswith(_ALL_BACK))
                    for f in menus_in) and lay_out_scenes(menus_in, reasons):
                return
            then_of: dict[tuple[int, int], tuple[str, str]] = {}
            owned: dict[int, list[dict[str, Any]]] = {}
            # A nested decision whose choices meet at a shared tail joins
            # at its span's first item.
            join_span: dict[int, str] = {}
            for plan in sorted(plans.values(), key=lambda p: p["e0"]):
                if not plan["story"]:
                    continue
                plan["key"] = f"shared{next(_SPAN_KEYS)}"
                for fk in plan["routes"]:
                    then_of[fk] = (plan["key"], ops[plan["x"]].source)
                owned.setdefault(plan["owner"], []).append(plan)
                for f in plan["joining"]:
                    join_span[f] = plan["key"]
            for f in menus_in:
                finish_menu(f, reasons[f], eff[f],
                            then_of, owned.get(f, []))
                if f in join_span:
                    menus[f]["outcome"]["join_span"] = join_span[f]
            for plan in sorted(plans.values(), key=lambda p: p["e0"]):
                if plan["story"]:
                    move_span(plan)

        def lay_out_scenes(menus_in: list[int], reasons: dict[int, Any]
                           ) -> bool:
            """Lay out the region of the outermost menu open, which holds a
            choice rejoining content read elsewhere that no shared tail
            takes, as decisions whose shared scenes are spans laid out once
            (docs/plan.md Phase 61 item 13, Phase 69 item 8;
            kinetic_extract.shared_scenes): True when fewer of its menus
            stay linear so, else nothing changes."""
            def reason(f: int, endings: list[set[str]], story: list[bool]
                       ) -> str | None:
                kept, menus[f]["story"] = menus[f]["story"], story
                try:
                    return menu_reason(f, set(), [
                        {"join"} if got == {"back"} else got
                        for got in endings])
                finally:
                    menus[f]["story"] = kept

            fixed = {f for f in menus_in if "unfollowed" in set().union(
                *menus[f]["endings"]) or menu_of(f).parse_reason}
            plan = Scenes(Reading(
                ops, labels, events, ends_log, first_read, menus, skip_to,
                _STORY_KINDS, menu_of, way_end, _may_go_back, comes_back,
                lambda n, joins: quiet_way(n, joins, True),
                reason), menus_in, fixed).plan()
            before = sum(1 for f in menus_in if reasons[f])
            if plan is None or len(plan.linear) >= before:
                return False
            keys = {x: f"shared{next(_SPAN_KEYS)}" for x in plan.order}
            spans: dict[int, list[dict[str, Any]]] = {}
            for x in plan.order:
                onward = plan.then.get(("s", x))
                spans.setdefault(plan.owner[x], []).append({
                    "x": x, "key": keys[x], "got": plan.got[x],
                    "end": plan.end[x],
                    "then": None if onward is None else
                    (keys[onward], ops[onward].source),
                    "holding": x in plan.holding, "cross": True})
            then_of = {p[1]: (keys[x], ops[x].source)
                       for p, x in plan.then.items() if p[0] == "r"}
            for f in menus_in:
                info = menus[f]
                if f in plan.linear:
                    fault = plan.linear[f]
                    said = reasons[f] or menu_reason(
                        f, set(), info["endings"]) \
                        if fault is None else reasons[f] or (
                            f"choice {fault[0] + 1} "
                            f"({menu_of(f).choices[fault[0]]}) goes on where "
                            "the walk does not follow it") \
                        if not fault[1] else (
                            f"choice {fault[0] + 1} "
                            f"({menu_of(f).choices[fault[0]]}) " + (
                                f"comes round again to {fault[1]}, with no "
                                "menu between to ask again" if fault[2] else
                                f"rejoins content read at {fault[1]}"))
                    finish_menu(f, said or reasons[f] or (
                        "every choice is empty: none reads anything before "
                        "where the choices meet"), info["endings"], {}, [])
                    continue
                own = [plan.story[(f, k)] for k in range(len(ops[f].alts))]
                info["story"] = [own[k] or (f, k) in then_of
                                 for k in range(len(own))]
                info["link"] = plan.link[f]
                info["past_route"] = plan.past.get(f)
                info["back"] = {k: plan.back[(f, k)]
                                for k in range(len(own))
                                if (f, k) in plan.back}
                finish_menu(f, None, plan.endings[f], then_of,
                            spans.get(f, []))
                for k, marker in info["texts"]:
                    if k is not None and not own[k]:
                        # A route that only goes on into a scene reads its
                        # choice's text, as a shared tail's route does.
                        marker.kind = "dialogue"
                if f in plan.joins_at:
                    # Its choices meet where nothing shows before a scene:
                    # it joins at that scene's span (item 9i's join_span).
                    info["outcome"]["join_span"] = keys[plan.joins_at[f]]
            for r in plan.passing:
                # It goes on past a scene that shows nothing to one that
                # does: what that one plays is this path's too.
                for m, sound in ends_log[r]["passing"]:
                    if m in plan.runs:
                        break
                    if sound is not None:
                        sound.kind = "audio"
            starts = {e0: x for x, (e0, _e1) in plan.runs.items()}
            for rank, x in enumerate(plan.order):
                e0, e1 = plan.runs[x]
                parsed = parsed_of[ops[x].file]
                marks: list[tuple[FileParse, Event]] = []
                if x in plan.bare:
                    f, k = plan.bare[x]
                    marker = choice_marker(menu_of(f), k)
                    marker.kind = "dialogue"
                    menus[f]["texts"].append((None, marker))
                    marks.append((parsed_of[ops[f].file], marker))
                marks.append((parsed, Event("shared-mark", ops[x].source,
                                            name=keys[x])))
                nxt = starts.get(e1)
                moves.append({
                    "e0": e0, "e1": e1, "marks": marks,
                    "at": menus[plan.owner[x]]["close_at"], "rank": rank,
                    "open": (parsed, Event("shared-open", ops[x].source,
                                           name=keys[x])),
                    # The scene it falls into is first read here: where
                    # the screen is as that one starts.
                    "then_mark": None if nxt is None else (
                        parsed_of[ops[nxt].file],
                        Event("shared-mark", ops[nxt].source,
                              name=keys[nxt]))})
            return True

        def menu_of(fork: int) -> Any:
            return parsed_of[ops[fork].file].menus[ops[fork].menu]

        def comes_back(n: int) -> bool:
            """Whether the way from op ``n`` may come to a `return` (or
            where the walk cannot follow it), which goes on elsewhere for
            each call it is in."""
            known = turn_round()
            if known["returning"] is None:
                known["returning"] = leading_to([exit_])
            return bool(known["returning"][n])

        def leading_to(places: list[int], fork: int = -1) -> bytearray:
            """The ops a way leads from to one of ``places``, none passing
            the op ``fork``."""
            comes_from = turn_round()["from"]
            found = bytearray(exit_ + 1)
            for m in places:
                found[m] = 1
            ahead = list(places)
            while ahead:
                for m in comes_from[ahead.pop()]:
                    if not found[m] and m != fork:
                        found[m] = 1
                        ahead.append(m)
            return found

        def past_shared(fork: int, join: int) -> int:
            """Where the choices of the menu at op ``fork``, no other
            around it, meet when one of them does not come to ``join``: a
            scene that one reads may be come to from ``join`` too (a bad
            end several menus lead to), and no decision would hold both
            ways in. The first op past ``join`` every way passes with none
            of that content left to come to, -1 for none (docs/plan.md
            Phase 69 item 8)."""
            if ipdom[fork] == join or parsed_of[ops[fork].file].menus[
                    ops[fork].menu].meets_early:
                return join
            known = turn_round()
            comes_from, joins = known["from"], known["joins"]
            if (fork, join) in joins:
                return joins[(fork, join)]
            first = join
            apart, shown = going_round(fork, join)
            for on in bare_ops(join):
                # A choice that comes to a place just past it, nothing
                # shown between, meets the others there (docs/plan.md
                # Phase 69 item 8b).
                if on in apart:
                    join = on
            if join != first:
                apart, shown = going_round(fork, join)
            m = join
            if shown and any(on != fork and (on == join or on not in apart)
                             for own in apart - {fork, join}
                             for on in comes_from[own]):
                left = leading_to(shown, fork)
                while 0 <= m < exit_ and left[m]:
                    m = ipdom[m]
            if m != first:
                moved_on.add((fork, "meets_early"))
            joins[(fork, first)] = m if 0 <= m < exit_ else -1
            return joins[(fork, first)]

        def shows_before(fork: int, join: int) -> bool:
            """Whether a choice of the menu at op ``fork`` comes to something
            shown, a menu too, without passing ``join``."""
            seen, ahead = {fork, join}, [*ops[fork].alts]
            while ahead:
                m = ahead.pop()
                if m in seen or not 0 <= m < exit_:
                    continue
                seen.add(m)
                if _shows(ops[m]) or ops[m].kind == "fork" \
                        and ops[m].menu is not None and asks(m):
                    return True
                ahead += goes_to[m]
            return False

        def going_round(fork: int, join: int) -> tuple[set[int], list[int]]:
            """The ops the choices of the menu at op ``fork`` come to
            without passing ``join``, those two too, and which of them show
            something."""
            apart, ahead = {fork, join}, [
                alt for alt in ops[fork].alts if alt != join]
            shown: list[int] = []
            while ahead:
                m = ahead.pop()
                if m in apart or not 0 <= m < exit_:
                    continue
                apart.add(m)
                if _shows(ops[m]):
                    shown.append(m)
                ahead += goes_to[m]
            return apart, shown

        def bare_ops(m: int) -> Iterator[int]:
            """The ops the way from op ``m`` comes to past labels, the ends
            of blocks and literal jumps alone, up to the first other one."""
            for _step in range(_LEAD_IN_MAX):
                op = ops[m]
                if op.kind == "label":
                    m += 1
                elif op.kind == "goto":
                    m = op.to
                elif op.kind == "jump" and op.target in labels:
                    m = labels[op.target or ""]
                else:
                    return
                if not 0 <= m < exit_ or ops[m].kind in ("return", "end"):
                    return
                yield m

        def unreached() -> None:
            """A call in a route whose callee's every path that says how
            the route ends goes back to its menu, none coming to the
            `return` (_Cont.reached), never goes on after the call in
            Ren'Py: the ends of the walk of the statement after it, laid
            out so its lines are kept, say nothing of the route, which
            goes back to the menu (docs/plan.md Phase 60 item 9o4d;
            before, it read the join that walk reached)."""
            for p in fallbacks:
                r0, r1 = ends_in(p)
                cont = pops[p][3]
                inside = [rec for rec in ends_log[cont.r0:r0]
                          if any(c is cont for c in rec["rets"])]
                ctx = cont.task[3]
                for d, (f, k, _s) in enumerate(ctx):
                    gots = {rec["got"][d] for rec in inside
                            if d in rec["got"]
                            and rec["ctx"][d][:2] == (f, k)}
                    if gots != {"menu"}:
                        continue
                    info = menus[f]
                    info["ends"][k] = [r for r in info["ends"][k]
                                       if not r0 <= r < r1]
                    for rec in ends_log[r0:r1]:
                        rec["unreached"] = True
                    info["endings"][k] = {ends_log[r]["got"][d]
                                          for r in info["ends"][k]}
            fallbacks.clear()

        def judge_region(menus_in: list[int], bad: dict[int, set[int]],
                         eff: dict[int, list[set[str]]]
                         ) -> dict[int, str | None]:
            """Why each menu closed since the outermost one open opened
            stays linear, or None (menu_reason), in the order they closed,
            so a nested menu is judged before the menus holding it. A
            choice's story is its own story events and the menus nested
            in it judged decisions here: at its close a nested menu was
            judged on the endings known then, and a rejoin a shared tail
            takes later can make it a decision after all (item 9o2d), or
            one judged a decision then can stay linear."""
            reasons: dict[int, str | None] = {}
            for f in menus_in:
                info = menus[f]
                info["story"] = [
                    bool(own) or any(g in reasons and reasons[g] is None
                                     for g in inner)
                    for own, inner in zip(info["story_n"], info["inner"])]
                reasons[f] = menu_reason(f, bad[f], eff[f])
            return reasons

        def block_end(m: int) -> bool:
            """Whether op ``m`` is a block's end, a `goto` with no line
            of its own (not a `show screen` the walk passes)."""
            return 0 <= m < exit_ and ops[m].kind == "goto" \
                and not ops[m].source

        def join_text(join: int) -> str | None:
            """Where a join that follows its `return` to the caller (item
            9o2f), or has no line of its own (item 9o2h: a block's end,
            say a nested menu's at the end of its choice, or a file's
            end), is, for its outcome and notes: a block's end by the
            statement it goes on to, a file's end by its file; None for
            no join."""
            m = past_blocks(join)
            if not 0 <= m < exit_:
                return None
            if ops[m].kind == "back":
                return f"the end of label {ops[m].target}"
            return ops[m].source or f"the end of {parses[ops[m].file][0]}"

        def finish_menu(fork: int, linear: str | None,
                        endings: list[set[str]],
                        then_of: dict[tuple[int, int], tuple[str, str]],
                        spans: list[dict[str, Any]]) -> None:
            """Fill in the menu's `menu-close` outcome: how each path
            ended (its effective ``endings``), each route's shared tail
            (``then``), the tails it lays out (``shared``) or why it stays
            linear."""
            info = menus[fork]
            join = info["join"]
            past = info.get("past_route")
            if linear is None and past is not None:
                # What holds it goes back to the menu at op ``past`` with it
                # (docs/plan.md Phase 69 item 8b).
                info["at_end"] = False
                join_source = ("the end of what holds this choice, which goes "
                               f"back to the choice at {ops[past].source}")
            elif info.get("chain_at") is not None:
                # Its ways meet at a storyline's chain (storyline_chain).
                join_source = ops[info["chain_at"]].source
            elif not 0 <= join < exit_:
                join_source = None
            elif info["past_return"] or block_end(join) \
                    or ops[join].kind in ("end", "back"):
                join_source = join_text(join)
            else:
                join_source = ops[join].source
            results, how = [], []
            # Each route going back to an enclosing decision (docs/plan.md
            # Phase 63 item 9) -> that decision's menu, (parse, index).
            return_to: dict[int, tuple[FileParse, int]] = {}
            for k, (ends, lead) in enumerate(zip(endings, info["lead"])):
                known = info.get("back", {}).get(k)
                target = known[0] if known is not None else \
                    back_target(fork, k) if ends - {"left"} == {"back"} \
                    else None
                if target is not None:
                    results.append("return")
                    return_to[k] = (parsed_of[ops[target].file],
                                    ops[target].menu)
                    way = way_to_menu(known[1], target) \
                        if known is not None else next(
                            (way_to_menu(ends_log[r]["n"], target)
                             for r in info["ends"][k] if claims_back(r)),
                            None)
                    how.append(f"goes back to the choice at "
                               f"{ops[target].source}" + (
                                   f" through its lead-in at {way}"
                                   if way else ""))
                elif "join" in ends and "menu" in ends \
                        and ops[fork].falls_through:
                    # A choice of a menu used up that comes back to it,
                    # or goes on where the menu does once every choice is
                    # taken (a counter's `if`; docs/plan.md Phase 68 item
                    # 16b): read with the others, then the way on.
                    results.append("return")
                    how.append("jumps back to the menu" + (
                        f" through its lead-in at {lead}" if lead else "")
                        + f", or on to {join_source} once the menu is "
                        "used up")
                elif "join" in ends:
                    results.append("continue")
                    how.append(f"goes on to {join_source}"
                               if linear is None and past is not None else
                               f"reaches the join at {join_source}" + (
                        " through a return to its caller"
                        if info["returned"][k] else ""))
                    timer = info["timers"].get(k)
                    if timer is not None:
                        # Phase 68 item 1.
                        how[-1] += (
                            f"; it reads the loop at label {timer['loop']} "
                            f"once: a loop ended by the timer of screen "
                            f"{timer['screen']} at {timer['timer']}, which "
                            f"jumps to label {timer['goesTo']}")
                elif "menu" in ends:
                    results.append("return")
                    how.append("jumps back to the menu" + (
                        f" through its lead-in at {lead}" if lead else ""))
                else:
                    results.append("ending")
                    how.append("reaches the story's end"
                               if "exit" in ends else ELSEWHERE)
                if linear is None and (fork, k) in then_of:
                    how[-1] = (f"goes on to the shared span at "
                               f"{then_of[(fork, k)][1]}, which for this "
                               f"decision {how[-1]}")
                timeout = parsed_of[ops[fork].file].menus[
                    ops[fork].menu].timeout
                if timeout is not None and timeout["choice"] == k:
                    # Phase 68 item 1b.
                    how[-1] = (
                        f"the time-out of the timer of screen "
                        f"{timeout['screen']} at {timeout['timer']} (shown "
                        f"at {timeout['shown']}), which jumps to label "
                        f"{timeout['goesTo']}"
                        + (f" (the value of {timeout['variable']})"
                           if timeout["variable"] else "")
                        + f"; then it {how[-1]}")
            shared = []
            if linear is None and not any(info["story"]):
                parsed_of[ops[fork].file].menus[ops[fork].menu] \
                    .stat_choice = True
            if linear is None:
                for k, marker in info["texts"]:
                    if k is None or not info["story"][k]:
                        marker.kind = "dialogue"
                if info["route_lead"] is not None:
                    info["route_lead"].kind = "route-lead"
                for plan in spans:
                    x = plan["x"]
                    if plan["got"] == "join":
                        said = f"reaches the join at {join_source}"
                    elif plan["got"] == "menu":
                        way = way_to_menu(plan["end"][0], fork)
                        said = "jumps back to the menu" + (
                            f" through its lead-in at {way}" if way else "")
                    else:
                        said = "reaches the story's end"
                    if plan.get("then") is not None:
                        # A span going on to another (docs/plan.md Phase
                        # 61 item 13): its own result is the chain's end,
                        # for a player older than 1.16.0.
                        said = (f"goes on to the shared span at "
                                f"{plan['then'][1]}, which for this "
                                f"decision {said}")
                    span = {
                        "key": plan["key"],
                        "result": _SPAN_RESULT[plan["got"]],
                        "how": said, "source": ops[x].source,
                        "label": (ops[x].event.name if ops[x].kind == "label"
                                  and ops[x].event is not None else None)}
                    if plan.get("then") is not None:
                        span["then"] = plan["then"][0]
                    if plan.get("holding"):
                        # It holds decisions: `sharedHolding`.
                        span["holding"] = True
                    if plan.get("cross"):
                        # A scene of cross-linked menus, which routes of
                        # menus inside other spans may reach.
                        span["cross"] = True
                    shared.append(span)
            link = info["link"]
            info["outcome"].update({
                "linear": linear, "results": results, "how": how,
                "join": join_source,
                "at_end": info["at_end"],
                "link": None if link is None else
                (parsed_of[ops[link].file], ops[link].menu),
                "shared": shared,
                "return_to": {} if linear is not None else return_to,
                # Each route going back whose only line is its choice's
                # text, the block showing nothing before its jump
                # (docs/plan.md Phase 64 item 4): `filler: true`.
                "filler": set() if linear is not None else {
                    k for k in return_to if not info["story"][k]},
                "then": {} if linear is not None else {
                    k: key for (f, k), (key, _src) in then_of.items()
                    if f == fork},
            })
            cond = parsed_of[ops[fork].file].menus[ops[fork].menu].condition
            last = None if cond is None else cond.leftover()
            if linear is None and last is not None and (
                    results[last] != "continue" or (fork, last) in then_of
                    or info["story"][last] or info["changes"][last]
                    or info["at_end"]):
                # The case no arm tests ends the story, reads lines of its
                # own or changes the picture or the sound: a decision that
                # follows keeps it as a route (docs/plan.md Phase 69 items
                # 5c and 6).
                info["outcome"]["leftover_stays"] = True

        def move_span(plan: dict[str, Any]) -> None:
            """Cut the tail's run from where the walk first read it,
            leaving a `shared-mark` (and the route's choice text when the
            run was all it read), to lay it out at its decision's
            `menu-close` behind a `shared-open` marker."""
            x = plan["x"]
            parsed = parsed_of[ops[x].file]
            marks = []
            f0, k0 = plan["first"]
            if menus[f0]["story_n"][k0] <= plan["story"]:
                record = parsed_of[ops[f0].file].menus[ops[f0].menu]
                marker = choice_marker(record, k0)
                marker.kind = "dialogue"
                menus[f0]["texts"].append((None, marker))
                marks.append((parsed_of[ops[f0].file], marker))
            marks.append((parsed, Event("shared-mark", ops[x].source,
                                        name=plan["key"])))
            moves.append({
                "e0": plan["e0"], "e1": plan["e1"], "marks": marks,
                "at": menus[plan["owner"]]["close_at"],
                "open": (parsed, Event("shared-open", ops[x].source,
                                       name=plan["key"]))})

        def up_conts(rets: tuple[_Cont, ...]) -> list[_Cont]:
            """The calls a path is inside, innermost first, each to the
            place its `return` goes on (item 9l); up to the first that is
            a computed call's next label, that one included (docs/plan.md
            Phase 68 item 16g: before, a choice returning there ended the
            story)."""
            ups: list[_Cont] = []
            while rets and len(ups) < _UP_MAX:
                ups.append(rets[-1])
                if not rets[-1].call:
                    break
                rets = rets[-1].task[7]
            return ups

        def push_calls(after: tuple[Any, ...],
                       starts: list[tuple[int, int, Bind]],
                       ctx: Ctx, rets: tuple[_Cont, ...]) -> None:
            """A call's tasks: ``after`` (the statement after it, without
            its mark) and each label it walks in turn (``starts``: the
            op, the site, the values bound), the first on top. Each
            callee returns to the next, the last to ``after``, so a
            callee's `return` goes on where the walk goes next (a menu's
            choices too, where they meet there; Phase 68 item 16g)."""
            nxt = _Cont()
            nxt.task = (*after[:5], ("ret", nxt), *after[6:])
            # The path ends of the callee follow (unreached).
            nxt.r0 = len(ends_log)
            tasks.append(nxt.task)
            for k in reversed(range(len(starts))):
                m, site_k, bind_k = starts[k]
                task = (m, frozenset(), site_k, ctx, len(ctx), None, bind_k,
                        (*rets, nxt))
                if k:
                    nxt = _Cont(call=False)
                    nxt.task = (*task[:5], ("ret", nxt), *task[6:])
                    task = nxt.task
                tasks.append(task)

        def reach(rets: tuple[_Cont, ...]) -> None:
            """A path came to a `return` inside the calls ``rets``: where
            Ren'Py's flow goes on is reached, past the next labels a
            computed call's candidates walk (item 9o4d)."""
            while rets:
                cont = rets[-1]
                cont.reached = True
                if cont.call:
                    break
                rets = cont.task[7]

        def bare_return(m: int) -> list[int] | None:
            """The ops the walk from op ``m`` passes to the `return` (or
            file's end) it reaches with no story event, flow or fork
            between, that one included; None when it reaches none."""
            way: list[int] = []
            while 0 <= m < exit_ and len(way) < _LEAD_IN_MAX:
                way.append(m)
                op = ops[m]
                if op.kind in ("return", "end"):
                    return way
                if op.kind == "goto":
                    m = op.to
                elif op.kind == "label" or (
                        op.kind == "emit" and op.event is not None
                        and op.event.kind not in _STORY_KINDS):
                    m += 1
                else:
                    return None
            return None

        def returns_again(m: int, stops: frozenset[int],
                          rets: tuple[_Cont, ...]) -> int | None:
            """The `return` a path inside a call that stops at op ``m``,
            walked before, comes to with nothing shown on the way
            (bare_return), else None: a label called again whose arm
            this call's arguments pick (item 9k) ends at the `return`
            the first call read. A join, a way a menu's join passed
            (``via``) or a file's end is no such return."""
            if not rets or m in stops or not visited[m]:
                return None
            way = bare_return(m)
            if way is None or ops[way[-1]].kind != "return" \
                    or any(k in stops or k in via for k in way):
                return None
            return way[-1]

        def taken_next() -> list[_Cont]:
            """The call continuations the walk takes up next, one after
            another, before any other task (those already taken passed
            over)."""
            found: list[_Cont] = []
            for task in reversed(tasks):
                mark = task[5]
                if mark is None or mark[0] != "ret":
                    break
                if not mark[1].done:
                    found.append(mark[1])
            return found

        def join_shows(fork: int, outer: int) -> bool:
            """Whether the join of the menu at op ``fork`` shows an item
            of its own (item 9o4), the outermost menu open being at op
            ``outer``, whose join the walk takes next. A menu the walk
            does not take its join from continues where an enclosing
            menu does (its link): as that menu's join shows; with no link
            (an enclosing frame's stop, a call's continuation another
            path takes), none. A nested menu's join the walk took already
            shows one when its path showed a story event first, before any
            marker (a menu opening, the path's end). The outermost's,
            still to walk, shows one when it is not read
            yet, nor past a `return` in the caller (items 9l, 9o2f: the
            caller's other paths go on there too), and the walk from it
            reaches a story event or a menu it has not read yet, along
            labels, the ends of blocks, literal jumps and calls and each
            block of an `if`: content already read ends a path there,
            and so does a `return`."""
            m = menus[fork]["join"]
            if not 0 <= m < exit_:
                return False
            if not menus[fork]["walk_join"]:
                link = menus[fork]["link"]
                return link is not None and link != fork \
                    and join_shows(link, outer)
            if fork != outer:
                for at in range(menus[fork]["close_at"] + 1, len(events)):
                    event = events[at][1]
                    if event.kind in _STORY_KINDS:
                        return True
                    if event.kind in _MARKER_KINDS \
                            or event.kind == "interact":
                        return False
                return False
            if visited[m] or menus[fork]["into_caller"]:
                return False
            todo, seen = [m], set()
            while todo and len(seen) < _LEAD_IN_MAX:
                m = todo.pop()
                if not 0 <= m < exit_ or m in seen or visited[m]:
                    continue
                seen.add(m)
                op = ops[m]
                if _shows(op):
                    return True
                if op.kind == "fork" and op.menu is not None:
                    return True   # a decision there gets a line
                if op.kind in ("emit", "label", "set"):
                    todo.append(m + 1)
                elif op.kind == "goto":
                    todo.append(op.to)
                elif op.kind in ("jump", "call") and op.target in labels:
                    if op.kind == "call":
                        todo.append(m + 1)
                    todo.append(labels[op.target or ""])
                elif op.kind == "fork":
                    todo += reversed(op.alts)
            return False

        def returns_to(rets: tuple[_Cont, ...], k: int, to: int,
                       d_o: int) -> bool:
            """Whether a path inside the calls ``rets`` (innermost last)
            that takes the `return`s of the innermost ``k`` reaches op
            ``to`` from the last of them with nothing laid out on the way
            (each call's statement after it going on through the ends of
            blocks and labels to the next `return`, the last through
            literal jumps too: bare_way), back in a route of the menu at
            depth ``d_o`` (docs/plan.md Phase 60 item 9o4b)."""
            if len(rets) < k:
                return False
            for i in range(1, k + 1):
                cont = rets[-i]
                if not cont.call:
                    return False
                m = cont.task[0]
                if i == k:
                    return cont.task[4] <= d_o and bare_way(m, to)
                steps = 0
                while 0 <= m < exit_ and ops[m].kind in ("goto", "label") \
                        and steps < _LEAD_IN_MAX:
                    m = ops[m].to if ops[m].kind == "goto" else m + 1
                    steps += 1
                if not 0 <= m < exit_ or ops[m].kind not in ("return",
                                                              "end"):
                    return False
            return False

        def bare_way(m: int, x: int) -> bool:
            """Whether the walk from op ``m`` reaches op ``x`` passing
            only the ends of blocks, labels and literal jumps, nothing
            laid out between (a join whose `jump` goes to a shared
            tail's label; docs/plan.md Phase 60 item 9o4)."""
            steps = 0
            while 0 <= m < exit_ and m != x and steps < _LEAD_IN_MAX:
                op = ops[m]
                if op.kind == "goto":
                    m = op.to
                elif op.kind == "jump" and op.target in labels:
                    m = labels[op.target or ""]
                elif op.kind == "label":
                    m += 1
                else:
                    return False
                steps += 1
            return m == x

        def past_blocks(m: int) -> int:
            """Where op ``m`` goes on past the ends of blocks."""
            steps = 0
            while 0 <= m < exit_ and ops[m].kind == "goto" \
                    and steps < _LEAD_IN_MAX:
                m, steps = ops[m].to, steps + 1
            return m

        def pending_below(cont: _Cont) -> bool:
            """Whether the walk reads another way of the caller before
            where the call's statement after goes on to: the task under
            ``cont``'s is a block of an `if` it does not convert, laid
            out in a row with the one the call is in (item 9o2f), not a
            menu's choice or the statement a block's end reaches."""
            at = next((i for i in range(len(tasks) - 1, -1, -1)
                       if tasks[i] is cont.task), None)
            if not at:
                return False
            below = tasks[at - 1]
            return below[5] is None \
                and past_blocks(below[0]) != past_blocks(cont.task[0])

        def walked_next(n: int) -> bool:
            """Whether the walk's next task, past the call continuations
            already taken, reads on from op ``n`` with no mark, or from
            a block's end that goes there (an `if`'s missing `else`):
            the join of an `if` it does not convert whose other blocks
            it has read (item 9o2h)."""
            for task in reversed(tasks):
                mark = task[5]
                if mark is not None and mark[0] == "ret" and mark[1].done:
                    continue
                return mark is None and past_blocks(task[0]) == n
            return False

        def next_cont() -> _Cont | None:
            """The call continuation the walk takes up next, past those
            already taken, or None when its next task is another."""
            for task in reversed(tasks):
                mark = task[5]
                if mark is None or mark[0] != "ret":
                    return None
                if not mark[1].done:
                    return mark[1]
            return None

        def route_ends_next(ctx: Ctx, passing: list[_Cont]) -> bool:
            """Whether the walk's next task, past the call continuations
            already taken or in ``passing``, opens the next choice of the
            menu the path is in or closes it: nothing more of the route
            it is in comes before (no block of an `if` the walk does not
            convert, say), so the route may go on where that menu's, or
            an enclosing one's, routes do (item 9o2k)."""
            if not ctx:
                return False
            fork = ctx[-1][0]
            for task in reversed(tasks):
                mark = task[5]
                if mark is not None and mark[0] == "ret" and (
                        mark[1].done or any(mark[1] is c for c in passing)):
                    continue
                return mark is not None and mark[0] in ("open", "close") \
                    and mark[1] == fork
            return False

        for entry in entries:
            tasks: list[tuple[Any, ...]] = []
            if back is None:
                tasks.append((*entry, (), 0, None, None, ()))
            else:
                push_calls((back, frozenset(), -1, (), 0, None, None, ()),
                           [(entry[0], entry[2], None)], (), ())
            while tasks:
                n, stops, site, ctx, floor, mark, bind, rets = tasks.pop()
                if final:
                    ret = mark[1] if mark is not None and mark[0] == "ret" \
                        else None
                    pops.append((len(events), len(ends_log), len(tasks),
                                 ret, ret is not None and not ret.done))
                    below_next.append(-1)
                    while unresolved and pops[unresolved[-1]][2] > len(tasks):
                        below_next[unresolved.pop()] = len(pops) - 1
                    unresolved.append(len(pops) - 1)
                if mark is not None and mark[0] == "ret":
                    # Where a call goes on, unless a path went on there.
                    if mark[1].done:
                        continue
                    mark[1].done = True
                    if final:
                        walked_at[mark[1]] = len(pops) - 1
                        if not mark[1].reached and mark[1].call:
                            fallbacks.append(len(pops) - 1)
                elif mark is not None:
                    if final and mark[0] == "open":
                        _kind, fork, k = mark
                        if k > 0:
                            finish_choice(fork, k - 1)
                        record = parsed_of[ops[fork].file].menus[
                            ops[fork].menu]
                        events.append((parsed_of[ops[fork].file], Event(
                            "choice-open", record.choice_sources[k],
                            name=f"{ops[fork].menu}:{k}")))
                    elif final and mark[0] == "close":
                        fork = mark[1]
                        finish_choice(fork, len(ops[fork].alts) - 1)
                        close_menu(fork, ctx)
                    continue
                jumped = returned = False
                if site >= 0 and n != exit_ and n not in stops \
                        and not visited[n]:
                    out["walked"][site] = out["walked"].get(site, 0) + 1
                ended = "exit"
                while n != exit_:
                    if n in stops or visited[n]:
                        again = returns_again(n, stops, rets)
                        if again is None:
                            # A jump to the place the fork's paths meet,
                            # or to a label already walked: flow rejoins
                            # what is read once.
                            out["rejoins"] += jumped
                            ended = "stop"
                            break
                        # The `return` of a label called again, read
                        # before, with nothing shown on the way: the
                        # path goes on after this call, as at a return
                        # read first (docs/plan.md Phase 68 item 14c),
                        # no content read elsewhere.
                        n = again
                    else:
                        read(n)
                        if final and startable[n]:
                            first_read[n] = (len(events), len(ends_log),
                                             len(tasks), len(pops), ctx,
                                             awaiting[0] is not None, rets)
                            if targetable[n]:
                                visit_at[n] = first_read[n]
                    op = ops[n]
                    jumped = False
                    if op.kind in ("emit", "label"):
                        if op.event is not None and final:
                            events.append((parsed_of[op.file], op.event))
                            if op.event.kind in _STORY_KINDS:
                                awaiting[0] = None
                                for fork, k, _s in ctx:
                                    menus[fork]["story"][k] = True
                                    menus[fork]["story_n"][k] += 1
                            elif op.event.kind in _CHANGES:
                                for fork, k, _s in ctx:
                                    menus[fork]["changes"][k] = True
                        n += 1
                    elif op.kind in ("jump", "call") and op.target is None:
                        # Computed: each candidate in turn, a call
                        # returning here, a jump's path ending after them.
                        out["sites"].append(n)
                        found = cands.get(n, [])
                        if op.kind == "call":
                            if found:
                                push_calls(
                                    (n + 1, stops, -1, ctx, floor, None,
                                     bind, rets),
                                    [(c, n, None) for c in found], ctx, rets)
                                ended = ""
                                break
                            n += 1
                        else:
                            tasks += [(c, stops, n, ctx, floor, None, None,
                                       rets) for c in reversed(found)]
                            ended = "" if found else "unfollowed"
                            break
                    elif op.kind == "call":
                        to = target_of(op)
                        callee = call_bind(op)
                        if to is not None and visited[to]:
                            # Item 9k: the arms this call's arguments pick
                            # that no earlier call read.
                            arms = unread_arms(op.target or "", callee)
                            if final and (not arms or left_out(op)):
                                out["not_repeated"].append({
                                    "source": op.source,
                                    "statement": op.statement,
                                    "label": op.target})
                            if arms:
                                push_calls(
                                    (n + 1, stops, -1, ctx, floor, None,
                                     bind, rets),
                                    [(a, -1, callee) for a in arms], ctx,
                                    rets)
                                ended = ""
                                break
                        elif to is not None:
                            push_calls((n + 1, stops, -1, ctx, floor, None,
                                        bind, rets), [(to, -1, callee)],
                                       ctx, rets)
                            ended = ""
                            break
                        n += 1
                    elif op.kind == "jump":
                        to = target_of(op)
                        if to is None:
                            ended = "unfollowed"
                            break
                        if op.screen_alt and ctx \
                                and (visited[to] or to in stops):
                            # A kept screen's button, in a choice's
                            # route, leading to content read elsewhere
                            # or to where an enclosing fork's paths meet
                            # (the free roam the scene came from, its
                            # map read first where the walk met it): the
                            # route goes on as the screen's other ways
                            # do, no rejoin of the choice, as before the
                            # screen's buttons were read (docs/plan.md
                            # Phase 68 item 14d).
                            if final:
                                menus[ctx[-1][0]].setdefault(
                                    "astray", set()).add(ctx[-1][1])
                            ended = ""
                            break
                        if final and op.timer is not None:
                            # A loop only a screen's timer ends, read
                            # once (docs/plan.md Phase 68 item 1).
                            op.timer["walked"] = True
                            for outer, k, _s in ctx:
                                menus[outer]["timers"].setdefault(k, op.timer)
                                if ops[outer].source not in \
                                        op.timer["menus"]:
                                    op.timer["menus"].append(
                                        ops[outer].source)
                        n, jumped = to, True
                    elif op.kind == "goto":
                        n = op.to
                    elif op.kind == "fork" and op.menu is not None:
                        ups = up_conts(rets)
                        join, level = menu_join(
                            n, ups, ipdom, back_forks(n, ctx, floor),
                            ctx[floor:])
                        if not ctx and not rets and 0 <= join < exit_:
                            startable[join] = 1
                            join = past_shared(n, join)
                        # A join that only returns (item 9o2f): the
                        # choices meet where the `return` goes on, in the
                        # caller, as Ren'Py's flow does, when the walk
                        # takes that up next (no other path of the called
                        # label is still to walk, which would return
                        # there too). The ops passed on the way are read,
                        # their events (a sound, a transition) laid out
                        # after the `menu-close`, and a path stopping at
                        # one meets the others at the join (path_end).
                        # A `return` an enclosing menu's join passed on
                        # its way out (``via``) leads to that join.
                        passed: list[tuple[int, _Cont]] = []
                        ready = taken_next()
                        found_at = level
                        while 0 <= join < exit_ and level < len(ups) \
                                and ups[level].call and (
                                    way := bare_return(join)) is not None:
                            hit = next((k for k, m in enumerate(way)
                                        if m in via and any(
                                            c is via[m][2]
                                            for c in ups[level:])), None)
                            if hit is not None:
                                passed += [(m, ups[level])
                                           for m in way[:hit]]
                                join, _floor, cont = via[way[hit]]
                                level = next(k for k, c in enumerate(ups)
                                             if c is cont) + 1
                                break
                            taken = took.get(ups[level])
                            if taken is not None and any(
                                    menu_joins.get(f) == taken[0]
                                    for f, _k, _s in ctx) and any(
                                    c is taken[1] for c in ups[level:]) \
                                    and route_ends_next(ctx, ups[:level]):
                                # The `return` goes on where an enclosing
                                # menu's join, walked after its choices,
                                # took the call's continuation (item
                                # 9o2k): the choices meet at that join.
                                passed += [(m, ups[level]) for m in way]
                                join = taken[0]
                                level = next(k for k, c in enumerate(ups)
                                             if c is taken[1]) + 1
                                break
                            if not any(c is ups[level] for c in ready) \
                                    or pending_below(ups[level]):
                                break
                            passed += [(m, ups[level]) for m in way]
                            join, level = ups[level].task[0], level + 1
                        chain_at = storyline_chain(join)
                        join, skipped = enclosing_join(join, ctx)
                        laid = [ops[m] for m, _c in passed
                                if not visited[m] and ops[m].event is not None]
                        laid += [ops[m] for m in skipped]
                        for m, cont in passed:
                            read(m)
                            via[m] = (join, ups[level - 1].task[4], cont)
                        for m in skipped:
                            # A path stopping at one meets the others at
                            # the join (path_end).
                            read(m)
                            skip_to[m] = join
                        # A join past the call the menu is in (item 9l):
                        # walked as the caller's next task would be.
                        up = ups[level - 1] if level else None
                        jstops = stops if up is None else stops | up.task[1]
                        if any(join in c.task[1] for c in ups[:level]) \
                                and any(menu_joins.get(f) == join
                                        for f, _k, _s in ctx):
                            # A stop of a call frame the join is past that
                            # an enclosing menu's choices meet at: that
                            # menu's join (item 9o2f).
                            jstops = jstops | {join}
                        menu_joins[n] = join
                        if 0 <= join < exit_:
                            startable[join] = 1
                        has_join = 0 <= join < exit_
                        inner = stops | {join} if has_join else stops
                        walk_join = has_join and join not in jstops
                        if walk_join and up is not None:
                            jtask = (join, up.task[1], up.task[2], ctx,
                                     up.task[4], None, up.task[6],
                                     up.task[7])
                        elif walk_join:
                            jtask = (join, stops, -1, ctx, floor, None,
                                     bind, rets)
                        if has_join and up is not None:
                            for c in ups[:level]:
                                c.done = True
                                took[c] = (join, up)
                        if final:
                            link = None
                            if has_join and join in jstops:
                                link = next((f for f, _k, _s in
                                             reversed(ctx)
                                             if menus[f]["join"] == join),
                                            None)
                            count = len(op.alts)
                            menu_join_ops.add(join if has_join else -1)
                            menus[n] = {
                                "join": join if has_join else -1,
                                "stops": inner,
                                "walk_join": walk_join,
                                "join_returns": has_join and level == 0
                                and bare_return(join) is not None,
                                "link": link,
                                # Whether the story ends at its join with
                                # nothing shown (Phase 69 item 6).
                                "at_end": has_join and not (
                                    rets if up is None else up.task[7])
                                and quiet_way(join, set(), True) is not None,
                                "endings": [set() for _ in range(count)],
                                "where": [None] * count,
                                "lead": [None] * count,
                                "returned": [False] * count,
                                "story": [False] * count, "texts": [],
                                "story_n": [0] * count,
                                "changes": [False] * count,
                                "inner": [[] for _ in range(count)],
                                "ends": [[] for _ in range(count)],
                                "open_at": len(events), "depth": len(ctx),
                                "ctx": ctx, "rets": rets,
                                "r_open": len(ends_log),
                                "past_return": level > found_at,
                                "into_caller": level > 0,
                                "looped": {},
                                "timers": {},
                                "passed": laid,
                                "chain_at": chain_at}
                            if awaiting[0] is not None and crossed[0]:
                                events.append((parsed_of[op.file],
                                               Event("path-end", "",
                                                     name="crossed")))
                            # Met on a decision's join's path before any
                            # item (resolve_region; item 9o4c).
                            menus[n]["after_join"] = awaiting[0] is not None
                            awaiting[0] = None
                            # The line a menu straight after another
                            # decision's join gets (docs/plan.md Phase 60
                            # item 9o): the timeline keeps it when no item
                            # came since that decision closed.
                            lead = Event("menu-lead", op.source,
                                         name=str(op.menu))
                            events.append((parsed_of[op.file], lead))
                            menus[n]["lead_event"] = lead
                            menus[n]["route_lead"] = route_lead(ctx)
                            events.append((parsed_of[op.file], Event(
                                "menu-open", op.source, name=str(op.menu))))
                        if walk_join:
                            tasks.append(jtask)
                        tasks.append((-1, stops, -1, ctx, floor,
                                      ("close", n), bind, rets))
                        for k in reversed(range(len(op.alts))):
                            frame = (*ctx, (n, k, inner))
                            tasks.append((op.alts[k], inner, -1, frame,
                                          floor, None, bind, rets))
                            tasks.append((-1, inner, -1, frame, floor,
                                          ("open", n, k), bind, rets))
                        ended = ""
                        break
                    elif op.kind == "fork" and op.pick is not None \
                            and (k := pick_arm(op.pick, bind)) is not None:
                        # Item 9k: the arm this call's value picks.
                        n = op.alts[k]
                    elif op.kind == "fork":
                        join = ipdom[n]
                        inner = stops
                        if 0 <= join < exit_:
                            tasks.append((join, stops, -1, ctx, floor, None,
                                          bind, rets))
                            inner = stops | {join}
                            if awaiting[0] is not None:
                                awaiting[0].add(join)
                        alts = op.alts
                        if _shown_screen(op):
                            # A shown screen does not wait: the story goes
                            # on past it first, and its buttons' ways are
                            # read after, so a menu after it reads its
                            # choices before a button's scene (a door
                            # shown with a menu whose choice opens it too;
                            # docs/plan.md Phase 68 item 15b).
                            alts = alts[-1:] + alts[:-1]
                        tasks += [(alt, inner, -1, ctx, floor, None, bind,
                                   rets) for alt in reversed(alts)]
                        ended = ""
                        break
                    elif op.kind == "back" and not ctx:
                        # The game's code goes on: the walk does with what
                        # it reads next, a decision waiting on its join's
                        # path past the scene's `return` too.
                        if awaiting[0] is not None:
                            events.append((parsed_of[op.file],
                                           Event("path-end", "",
                                                 name="crossed")))
                        ended = ""
                        break
                    elif rets and len(ctx) > floor and (
                            not reads_next(rets[-1]) or menu_joins.get(
                                ctx[-1][0]) == rets[-1].task[0]):
                        # A return (or a file's end) in a choice of a menu
                        # opened in this call (item 9l): the choice's
                        # path goes on after the call, in the caller; or
                        # at the scene read next, where the menu's choices
                        # meet (menu_join; docs/plan.md Phase 68 item
                        # 16g).
                        cont = rets[-1]
                        cont.done = cont.reached = returned = True
                        (m, c_stops, c_site, _ctx, c_floor, _mark, bind,
                         rets) = cont.task
                        # The caller's stops lie outside the choices of
                        # the menus opened in the call (path_end).
                        ctx = (*ctx[:floor], *(
                            (f, k, held | c_stops)
                            for f, k, held in ctx[floor:]))
                        floor = c_floor
                        stops = stops | c_stops
                        if c_site >= 0 and m not in stops and not visited[m]:
                            out["walked"][c_site] = \
                                out["walked"].get(c_site, 0) + 1
                        n = m
                    else:
                        # A return, a file's end. The caller's next task
                        # walks on after the call: this path goes on there
                        # (item 9l), so a join reached through the return
                        # is not cut short.
                        reach(rets)
                        if rets and not rets[-1].done \
                                and next_cont() is rets[-1]:
                            ended = ""
                            crossed[0] = True
                        break
                if ended:
                    path_end(ended, n, stops, ctx, floor, returned, rets)
        if region:
            resolve_region()
        if moves:
            lay_out_spans(events, moves)
        return out

    def meets(goes_to: list[list[int]]) -> list[int]:
        """_post_dominators of ``goes_to``. A call read as a jump
        (kinetic_extract.called_again) that never gets to the story's end, as
        where the player roams for good, counts as an end of it: else no choice
        on such a way would have a place where it meets the others."""
        ipdom = _post_dominators(goes_to)
        lost = [] if copies is None or not copies.gone else [
            n for n, op in enumerate(ops) if op.kind == "jump"
            and ipdom[n] == -1 and copies.written(op.source) in copies.gone]
        if not lost:
            return ipdom
        goes_to = list(goes_to)
        for n in lost:
            goes_to[n] = goes_to[n] + [exit_]
        return _post_dominators(goes_to)

    owner = _owners(ops, straight.held_by)
    back_jumps = _back_jumps(ops, labels, parsed_of, way_end, way_to_menu,
                             owner)
    # The same with what a chain straight after a menu reads in its choices
    # (_Op.own).
    within = list(owner)
    for n, op in enumerate(ops):
        for spans in op.own.values():
            for lo, hi in spans:
                for m in range(lo, hi + 1):
                    if within[m] < 0:
                        within[m] = n
    # The menus with a `return` in their choices' own lines (menu_join).
    leaves: set[int] = set()
    for n, op in enumerate(ops):
        m = within[n] if op.kind == "return" else -1
        while m >= 0 and m not in leaves:
            leaves.add(m)
            m = within[m]
    # 1. Literal flow alone: which labels it reaches.
    first = bytearray(exit_)
    # Each op's next ops, as ``ipdom`` is made from (run's gets_to).
    goes_to = _successors(ops, labels, {}, back_jumps)
    run([(labels[start], frozenset(), -1)], {}, meets(goes_to),
        first, False)
    # 2. Each computed jump or call's candidates. The labels named by a
    # string literal anywhere in the game's code that literal flow does
    # not reach and Ren'Py does not run itself are shared out: a label
    # goes to the sites tied to it (their expression, or the Python that
    # sets their variables, names it), else to the nearest site in its
    # own file, else to whichever site the walk reaches first. A site
    # tries the labels its own expression names first, then its share,
    # then the unowned ones, each group in file order (a share's names a
    # list or a format string makes first, in the script's order).
    # A label a world played by story day read into its copies
    # (kinetic_extract.hubs) is shown there: no candidate (docs/plan.md
    # Phase 68 item 9c).
    # The names a site makes from a list's entries or a format string
    # (_Op.made, docs/plan.md Phase 68 item 16d) are tied to it, and
    # read in the order the script gives them.
    made = {d: [labels[x] for x in ops[d].made] for d in dynamic_ops}
    all_made = {n for found in made.values() for n in found}
    eligible = [n for name, n in in_order
                if (name in literals or n in all_made)
                and not first[n] and not entry_label(name)
                and name not in parsed_of[ops[n].file].world_labels]
    assigned: dict[str, list[tuple[str | None, str]]] = {}
    functions: dict[str, str] = {}
    for parsed in parsed_of:
        for var, where, value in parsed.assignments:
            assigned.setdefault(var, []).append((where, value))
        for name, body in parsed.functions.items():
            functions.setdefault(name, body)
    own_of: dict[int, list[int]] = {}
    tied: dict[int, set[int]] = {}
    for d in dynamic_ops:
        own_of[d] = [labels[x] for x in dict.fromkeys(ops[d].candidates)
                     if x in labels]
        tied[d] = {labels[x] for x in _tied_names(
            ops[d].statement, ops[d].scope, assigned, functions)
            if x in labels} | set(made[d])
    # A label only the game's own code jumps to (handed_starts) is no
    # target of a computed jump nothing ties it to: it is read after the
    # story, when what registers it has been.
    code_only = {labels[one.label] for one in given if not one.in_flow}
    owners: dict[int, list[int]] = {}   # label op -> its sites; [] all
    for n in list(eligible):
        sites = [d for d in dynamic_ops if n in tied[d] or n in own_of[d]]
        if not sites and n in code_only:
            eligible.remove(n)
            continue
        if not sites:
            rel, line = _line(ops[n].source)
            near = [(abs(_line(ops[d].source)[1] - line), d)
                    for d in dynamic_ops if _line(ops[d].source)[0] == rel]
            sites = [min(near)[1]] if near else []
        owners[n] = sites

    def candidates() -> tuple[dict[int, list[int]], dict[int, int]]:
        cands: dict[int, list[int]] = {}
        share: dict[int, int] = {}
        unowned = [n for n in eligible if not owners[n]]
        for d in dynamic_ops:
            own = own_of[d]
            mine = [n for n in eligible if d in owners[n] and n not in own]
            order = {n: k for k, n in enumerate(made[d])}
            mine.sort(key=lambda n: order.get(n, len(order)))
            first_part = own + mine
            share[d] = len(first_part)
            cands[d] = first_part + [n for n in unowned
                                     if n not in first_part]
        return cands, share

    entries = [(labels[start], frozenset(), -1)] + [
        (labels[name], frozenset(), -1) for name in also_labels or []]
    # The other labels a screen starts the story at, each read after the
    # story when nothing before it reached it (other_starts).
    starts = other_starts(parses, labels) if start_label is None else []
    # The lines of dialogue, a bit set per op, for tells.
    talk = int.from_bytes(bytes(
        op.event is not None and op.event.kind == "dialogue"
        for op in ops), "big")

    def after_story(seen: Callable[[int], bool], given: list[Handed]
                    ) -> Iterator[tuple[str, str, bool]]:
        """The labels to start at after the story, each with its source
        and whether the game's code is handed it (one of ``given``), in
        the order they are read, ``seen`` saying whether an op has
        been."""
        for name, source in starts:
            yield name, source, False
        turns = Turns(parses[0][1].handed, given)
        opened: set[str] = set()

        def read(name: str) -> bool:
            return name in labels and seen(labels[name])

        while start_label is None:
            one = turns.next(read)
            if one is None:
                call = next((step for n, step in calling if seen(n)
                             and step.target not in opened), None)
                if call is not None and call.target is not None:
                    opened.add(call.target)
                    yield call.target, call.source, True
                    continue
                one = turns.next(read, rest=True)
            if one is None:
                return
            yield one.label, one.source, True

    def tells(name: str, seen: bytearray
              ) -> tuple[bytearray, list[int]] | None:
        """What is read, and the computed sites met, once the story is
        walked from the label ``name`` too, ``seen`` read before; None
        when that shows no line of dialogue more (a main menu's updater
        or save tool)."""
        at = labels[name]
        if seen[at]:
            return None
        after = bytearray(seen)
        sites = run([(at, frozenset(), -1)], cands, ipdom, after, False,
                    back_at.get(name))["sites"]
        new = int.from_bytes(after, "big") & ~int.from_bytes(seen, "big")
        return (after, sites) if new & talk else None

    # A label whose sites the walk never reaches goes to whichever site
    # it reaches first, until that settles.
    for _round in range(len(dynamic_ops) + 1):
        cands, share = candidates()
        goes_to = _successors(ops, labels, cands, back_jumps)
        ipdom = meets(goes_to)
        trial = bytearray(exit_)
        reached = set(run(entries, cands, ipdom, trial, False)["sites"])
        # A label a computed jump of label flow may make is that jump's
        # share, not read after the story, until this settles.
        for name, _source, _given in after_story(
                lambda n: bool(trial[n]),
                [one for one in given if not one.in_flow]):
            told = tells(name, trial)
            if told is not None:
                trial = told[0]
                reached.update(told[1])
        moved = False
        for n, sites in owners.items():
            if sites and not trial[n] and not reached.intersection(sites):
                owners[n] = []
                moved = True
        if not moved:
            break
    visited = bytearray(exit_)
    main = run([(labels[start], frozenset(), -1)], cands, ipdom, visited,
               True)
    also = run([(labels[name], frozenset(), -1)
                for name in also_labels or []], cands, ipdom, visited, True)
    begun: list[dict[str, Any]] = []
    handed_on: list[dict[str, Any]] = []
    others: list[dict[str, Any]] = []
    # A decision waiting on its join's path, from one scene the game's
    # code calls to the next (run's ``wait``).
    wait: tuple[list[Any], ...] = ([None], [False])
    for name, source, is_given in after_story(
            lambda n: bool(visited[n]), given):
        if tells(name, visited) is not None:
            (handed_on if is_given else begun).append(
                {"label": name, "source": source})
            others.append(run([(labels[name], frozenset(), -1)], cands,
                              ipdom, visited, True, back_at.get(name),
                              wait))
    # Each label's dialogue lines, up to the next label of its file.
    label_lines: dict[int, int] = {}
    current = None
    for n, op in enumerate(written):
        if op.kind == "end":
            current = None
        elif op.kind == "label" and op.event is not None:
            current = n if labels.get(op.event.name or "") == n else None
            if current is not None:
                label_lines[current] = 0
        elif (op.kind == "emit" and op.event is not None
              and op.event.kind == "dialogue" and current is not None):
            label_lines[current] += 1
    appended: list[dict[str, Any]] = []
    extra: list[dict[str, Any]] = []
    if include_unreached:
        for name, n in in_order:
            if n in label_lines and label_lines[n] and not visited[n]:
                appended.append({"label": name, "source": written[n].source,
                                 "lines": label_lines[n]})
                extra.append(run([(n, frozenset(), -1)], cands, ipdom,
                                 visited, True))
    walks = [main, also, *others, *extra]
    events = [e for w in walks for e in w["events"]]
    rejoins = sum(w["rejoins"] for w in walks)
    not_repeated = [e for w in walks for e in w["not_repeated"]]
    unfollowed = [e for w in walks for e in w["unfollowed"]]
    dynamic: list[dict[str, Any]] = []
    for w in walks:
        for site in w["sites"]:
            op = ops[site]
            got = w["walked"].get(site, 0)
            if cands.get(site):
                reason = (f"{op.kind} expression: the target is computed "
                          f"when the game runs; walked {got} of "
                          f"{len(cands[site])} candidate labels named in "
                          "the game's code")
            else:
                reason = (f"{op.kind} expression: the target is computed "
                          "when the game runs; not followed")
                unfollowed.append({"source": op.source,
                                   "statement": op.statement,
                                   "reason": reason})
            parsed_of[op.file].reports.append(
                Report(op.source, op.statement, reason))
            dynamic.append({"source": op.source, "statement": op.statement,
                            "candidates": len(cands.get(site, [])),
                            "own": share.get(site, 0), "walked": got})

    # A line, a menu or a test only a call's own reading of its label comes to
    # (kinetic_extract.called_again) is read. What no copy of its label holds,
    # an arm no call's value takes, is no part of the program (``dropped``).
    dropped: set[int] = set()
    # Each `if` chain's arms some reading takes: (the arm's place, whether it
    # is the case no arm tests).
    taken: set[tuple[str, bool]] = set()
    if copies is not None and copies.files:
        ours = {n for n, op in enumerate(written)
                if parsed_of[op.file].relname in copies.files}
        told = {(op.kind, copies.written(op.source)) for n in ours
                if visited[n] for op in (written[n],)}
        read = bytearray(bool(visited[n]) or (op.kind, op.source) in told
                         for n, op in enumerate(written)) \
            + visited[len(written):]
        held = {copies.written(written[n].source) for n in ours}
        copied = {f"{rel}:{line}" for lines in copies.places.values()
                  for rel, line, _key in lines} - held
        dropped = {n for n, op in enumerate(written)
                   if not read[n] and op.source in copied}
        taken = _taken_arms(written, visited, parsed_of, copies)
        once: dict[tuple[str, str], dict[str, Any]] = {}
        for entry in not_repeated:
            source = copies.written(entry["source"])
            once.setdefault((source, entry["statement"]),
                            {**entry, "source": source})
        not_repeated = list(once.values())
    else:
        ours, read = set(), visited
    for entry in not_repeated:
        label = entry.pop("label")
        why, items = (READ_ALREADY, None) if copies is None \
            else copies.why(entry["source"], label)
        entry["reason"] = why
        if items is not None:
            entry["items"] = items

    start_desc = f"label {start}" if start_label is None \
        else f"--label {start}"
    reached: list[str] = []
    unreached: list[dict[str, Any]] = []
    entries_unreached: list[str] = []
    # Per file: (label line, reached) in line order, for the spans below.
    spans: dict[str, list[tuple[int, bool]]] = {}
    file_story = [False] * len(parses)
    file_reached = [False] * len(parses)
    lines_unreached = 0
    current: dict[str, Any] | None = None
    # Per file: (label line, a label a screen hub read into its copies
    # that the walk does not reach), and each unreached line's place.
    hub_spans: dict[int, list[tuple[int, bool]]] = {}
    unread: list[tuple[int, int]] = []
    for n, op in enumerate(written):
        if n in ours or n in dropped:
            continue
        if op.kind == "end":
            current = None
            continue
        if read[n]:
            file_reached[op.file] = True
        if op.kind == "label" and op.event is not None:
            name = op.event.name or ""
            if copies is not None and name in copies.names:
                continue
            rel, line = _line(op.source)
            # A screen hub's labels (kinetic_extract.hubs): its own copies
            # sit at the file's end, and the labels it read into them
            # count as read.
            hub_read = name in parsed_of[op.file].hub_labels
            if "~" not in name:
                spans.setdefault(parses[op.file][0], []).append(
                    (line, bool(read[n]) or hub_read))
                hub_spans.setdefault(op.file, []).append(
                    (line, hub_read and not read[n]))
            file_story[op.file] = True
            if labels.get(name) != n or hub_read and not read[n]:
                current = None
                continue
            if read[n]:
                reached.append(name)
                current = None
            else:
                current = {"label": name, "source": op.source, "lines": 0}
                unreached.append(current)
                if entry_label(name) and not name.startswith("_"):
                    entries_unreached.append(name)
        elif op.kind == "emit" and op.event is not None:
            if op.event.kind in _STORY_KINDS:
                file_story[op.file] = True
            if op.event.kind == "dialogue" and not read[n]:
                unread.append((op.file, _line(op.source)[1]))
                if current is not None:
                    current["lines"] += 1
    for f, line in unread:
        copied = False
        for label_line, flag in sorted(hub_spans.get(f, [])):
            if label_line > line:
                break
            copied = flag
        if not copied:
            lines_unreached += 1
    files_unreached = [parses[f][0] for f in range(len(parses))
                       if file_story[f] and not file_reached[f]]

    def in_unreached_label(source: str) -> bool:
        rel, line = _line(copies.written(source) if ours else source)
        last = None
        for label_line, was_reached in spans.get(rel, []):
            if label_line > line:
                break
            last = was_reached
        return last is False

    reports_dropped = 0
    reason = NOT_REACHED.format(start=start)
    for _rel, parsed in parses:
        keep = parsed.reports[:parsed.story_reports_from]
        for rep in parsed.reports[parsed.story_reports_from:]:
            if in_unreached_label(rep.source):
                reports_dropped += 1
            elif not (taken and copies is not None
                      and rep.reason.startswith(conditions.NEVER_TAKEN)
                      and (copies.written(rep.source), rep.reason.startswith(
                          conditions.NO_LEFTOVER)) in taken):
                keep.append(rep)
        parsed.reports[:] = keep
        # The statements the statement hook converted, counted where the
        # walk reaches them, as their reports would be (Phase 64 item 12).
        parsed.hook_converted[:] = [
            (source, counts) for source, counts in parsed.hook_converted
            if not in_unreached_label(source)]
        parsed.read_converted[:] = [
            entry for entry in parsed.read_converted
            if not in_unreached_label(entry[0])]
        for menu in parsed.menus:
            if in_unreached_label(menu.source):
                menu.skip_reason = reason
    # A menu in a label the walk reaches that it never lays out says why
    # (docs/plan.md Phase 60 item 9l), not "region not completed".
    forks: set[int] = set()
    for n, op in enumerate(written):
        if op.kind == "fork" and op.menu is not None:
            menu = parsed_of[op.file].menus[op.menu]
            forks.add(id(menu))
            if not visited[n] and menu.skip_reason is None:
                menu.skip_reason = NOT_WALKED
    for parsed in parsed_of:
        for menu in parsed.menus:
            if id(menu) not in forks and menu.skip_reason is None:
                menu.skip_reason = NOT_LAID_OUT

    record: dict[str, Any] = {
        "start": start_desc,
        "labelsReached": len(reached),
        "labelsUnreached": unreached,
        "scriptsUnreached": files_unreached,
        "linesUnreached": lines_unreached,
        "reportsUnreached": reports_dropped,
        "rejoins": rejoins,
        "callsNotRepeated": not_repeated,
        "notFollowed": unfollowed,
        "dynamic": dynamic,
        "entryLabelsUnreached": entries_unreached,
        "alsoLabels": list(also_labels or []),
        "startWays": begun,
        "handedLabels": handed_on,
        "appendedUnreached": appended,
    }
    names = [u["label"] for u in unreached]
    shown = ", ".join(names[:20]) + (f" and {len(names) - 20} more"
                                     if len(names) > 20 else "")
    count = Counter(entry["reason"] for entry in not_repeated)
    reasons = "; ".join(f"{count[why]} {why}" for why in sorted(
        count, key=lambda why: (-count[why], why)))
    summary = [
        f"walk: from {start_desc}; labels reached {len(reached)}, "
        f"unreached {len(unreached)}" + (f" ({shown})" if names else "")
        + f"; lines unreached {lines_unreached}",
        f"walk: scripts unreached {len(files_unreached)}"
        + (f" ({', '.join(files_unreached)})" if files_unreached else "")
        + f"; rejoins {rejoins}; calls not repeated {len(not_repeated)}"
        + (f" ({reasons})" if reasons else "") + "; "
        f"jumps and calls not followed {len(unfollowed)}",
    ]
    if dynamic:
        summary.append(
            f"walk: computed jumps and calls {len(dynamic)}, candidate "
            f"labels walked {sum(d['walked'] for d in dynamic)}")
    if also_labels:
        summary.append(f"walk: --also-label walked {', '.join(also_labels)}"
                       " after the story")
    if begun:
        summary.append("walk: a screen also starts the story at "
                       + ", ".join(b["label"] for b in begun)
                       + ": walked after the story")
    if handed_on:
        summary.append(f"walk: {len(handed_on)} label"
                       f"{'s' if len(handed_on) != 1 else ''} handed to the "
                       "game's code, which jumps to them, walked after the "
                       "story")
    if include_unreached:
        summary.append(
            f"walk: --include-unreached appended {len(appended)} labels "
            f"({sum(a['lines'] for a in appended)} lines) after the story")
    if entries_unreached:
        summary.append(
            "walk: Ren'Py entry labels not walked: "
            + ", ".join(entries_unreached)
            + " (--also-label NAME walks one after the story)")
    if between:
        _lay_out_between(events, between)
    # The labels the Python setting a computed jump's variables names.
    tied_names = {ops[n].event.name for d in dynamic_ops
                  for n in [*own_of[d], *tied[d]]
                  if ops[n].event is not None and ops[n].event.name}
    lines = _walk_lines(written, written_labels, read, cands, parsed_of,
                        literals, [ops[d].statement for d in dynamic_ops],
                        tied_names, dropped)
    walk = Walk(events, record, summary, lines, straight.chains)
    no_way = _with_no_way_on(walk)
    if not early or at_most is not None and no_way - len(early) > at_most:
        return walk
    # Walked again, the choices of one field's menus meeting where they first
    # do, then of the other's, and this walk kept only when each of those
    # leaves more menus with no way on.
    for field in _MEETING:
        again = [(menu, key) for menu, key in early if key == field]
        if not again:
            continue
        walked = _walk_state(parses)
        unsettled = [(menu, key) for parsed in parsed_of
                     for menu in parsed.menus for key in _MEETING
                     if getattr(menu, key) is None]
        _put_back(state)
        for menu, key in again:
            setattr(menu, key, True)
        other = follow_labels(parses, start_label, also_labels,
                              include_unreached, no_way)
        if _with_no_way_on(other) <= no_way:
            return other
        _put_back(walked)
        for menu, key in unsettled:
            if getattr(menu, key):
                setattr(menu, key, False)
    return walk


# The fields of a menu's record that keep its choices' meeting where they
# first have it (parser.MenuRecord).
_MEETING = ("keeps_join", "meets_early")


def _no_way_on(outcome: dict[str, Any] | None) -> bool:
    """Whether a menu's ``outcome`` leaves it linear, or a decision every
    choice of which comes back to it."""
    return bool(outcome) and (
        bool(outcome.get("linear"))
        or set(outcome.get("results") or ()) == {"return"})


def _with_no_way_on(walk: Walk) -> int:
    """How many menus ``walk`` left so (_no_way_on)."""
    return sum(event.kind == "menu-close" and _no_way_on(event.outcome)
               for _parsed, event in walk.events)


class Resets:
    """Where the story walk meets each `$ x = ...` line of label flow
    (the parser's ``set`` events), for an `if` chain whose variable label
    flow sets before the menu whose choices set it (docs/plan.md Phase 60
    item 6c; kinetic_extract.conditions._followed). It runs before the
    walk, as conditions.prepare does, on the walk's program with those
    lines in it: a graph of where each statement may go next, a `jump`
    to its label, a `call` into its label and past it (the callee
    returns), a computed one to the labels its own expression names and
    every label a string literal of the game names (more than the walk
    tries), a fork to each block, a `return` or a file's end nowhere,
    except after the menu (below). Graph paths, not one walk's visiting
    order: a line the walk reaches first may still run again after the
    menu (a loop), and two ways to the menu may set different values."""

    def __init__(self, parses: list[tuple[str, FileParse]],
                 start_label: str | None = None) -> None:
        ops, labels = _program(parses, sets=True)
        self.ops = ops
        self.start = labels.get(start_label or "start")
        literals: set[str] = set().union(*(p.literals for _r, p in parses))
        named = [n for name, n in labels.items() if name in literals]
        self.succ: list[list[int]] = []
        # Each call op's callees.
        self.callees: dict[int, list[int]] = {}
        self.set_at: dict[str, int] = {}
        self.menu_at: dict[int, int] = {}
        # Each menu fork op's record, and (built on first use) each menu
        # a choice reaches by `jump` (jump_parent).
        self.record_at: dict[int, Any] = {}
        self._jumped: dict[int, tuple[Any, int] | None] | None = None
        for n, op in enumerate(ops):
            if op.kind in ("emit", "label", "set"):
                nexts = [n + 1]
            elif op.kind in ("jump", "call"):
                if op.target is None:
                    to = [labels[x] for x in [*op.candidates, *op.made]
                          if x in labels] + named
                else:
                    to = [labels[op.target]] if op.target in labels else []
                nexts = list(dict.fromkeys(to))
                if op.kind == "call":
                    self.callees[n] = list(nexts)
                    nexts.append(n + 1)
            elif op.kind == "goto":
                nexts = [op.to]
            elif op.kind == "fork":
                # A menu used up goes on past its statement (Phase 68
                # item 16b).
                nexts = list(op.alts) + ([n + 1] if op.falls_through
                                         else [])
            else:
                nexts = []   # a return, a file's end
            self.succ.append([m for m in nexts if 0 <= m < len(ops)])
            if op.kind == "set":
                self.set_at[op.source] = n
            if op.kind == "fork" and op.menu is not None:
                record = parses[op.file][1].menus[op.menu]
                self.menu_at[id(record)] = n
                self.record_at[n] = record
        self.preds: list[list[int]] = [[] for _ in ops]
        for n, nexts in enumerate(self.succ):
            for m in nexts:
                self.preds[m].append(n)
        roots = [] if self.start is None else [self.start]
        if start_label is None and self.start is not None:
            roots += [labels[name] for name, _source
                      in other_starts(parses, labels)]
            roots += [labels[one.label]
                      for one in handed_starts(parses, labels)]
        self.from_start = self._closure(roots, self.succ)
        if start_label is None and self.start is not None:
            for name in called_after(ops, labels, self.from_start):
                roots.append(labels[name])
                self.from_start[:] = self._closure(roots, self.succ)

    @staticmethod
    def _closure(roots: list[int], edges: list[list[int]]) -> bytearray:
        seen = bytearray(len(edges))
        todo = list(roots)
        for n in todo:
            seen[n] = 1
        while todo:
            n = todo.pop()
            for m in edges[n]:
                if not seen[m]:
                    seen[m] = 1
                    todo.append(m)
        return seen

    def _jumped_to(self, alt: int, fork: int) -> int | None:
        """The menu fork op a choice block starting at op ``alt`` (of the
        menu at op ``fork``) reaches by a `jump`, on the one way its
        statements go: through lines, labels, `$` lines, `jump`s to a
        label and block ends, with no fork, `call`, `return` or computed
        jump before it, and not falling out of the block to the menu's
        join first. None otherwise (a menu written in the block is the
        parser's ``parent_menu``, not this)."""
        n, jumped, seen = alt, False, set()
        while n not in seen and len(seen) < _LEAD_IN_MAX:
            seen.add(n)
            op = self.ops[n]
            if op.kind == "fork":
                record = self.record_at.get(n)
                return n if jumped and n != fork and record is not None \
                    and getattr(record, "condition", None) is None else None
            if op.kind not in ("emit", "label", "set", "jump", "goto") \
                    or len(self.succ[n]) != 1 \
                    or (op.kind == "goto" and op.to == fork + 1):
                return None
            jumped = jumped or op.kind == "jump"
            n = self.succ[n][0]
        return None

    def jump_parent(self, record: Any) -> tuple[Any, int] | None:
        """(menu, choice index) when the menu ``record`` is reached by a
        `jump` from that one choice of that menu (_jumped_to) and from no
        other choice, and every way from the story's start to it passes
        that choice (docs/plan.md Phase 63 item 7: nesting the walk lays
        out, which kinetic_extract.timeline confirms: the menu's decision
        lies inside that choice's route); else None, as with no `label
        start`."""
        if self._jumped is None:
            found: dict[int, list[tuple[Any, int, int]]] = {}
            for fork, holder in self.record_at.items():
                if getattr(holder, "condition", None) is not None:
                    continue
                for k, alt in enumerate(self.ops[fork].alts):
                    to = self._jumped_to(alt, fork)
                    if to is not None:
                        found.setdefault(to, []).append((holder, k, alt))
            self._jumped = {}
            for to, parents in found.items():
                if len(parents) != 1 or self.start is None \
                        or not self.from_start[to]:
                    continue
                holder, k, alt = parents[0]
                edges = [[] if n == alt else nexts
                         for n, nexts in enumerate(self.succ)]
                if self.start != alt \
                        and not self._closure([self.start], edges)[to]:
                    self._jumped[to] = (holder, k)
        n = self.menu_at.get(id(record))
        return None if n is None else self._jumped.get(n)

    def values_before(self, record: Any, resets: dict[str, Any],
                      initial: Any) -> list[tuple[Any, str | None]] | None:
        """The values the variable may have as the walk reaches the menu
        ``record`` when label flow sets it only at ``resets`` (source ->
        literal) and it starts as ``initial`` (its `default`), each with
        where it comes from: the last reset on each way from the story's
        start to the menu (its source), ``initial`` on a way that passes
        none (None); resets in program order, ``initial`` first. None
        when that is not proven: no
        `label start`, the menu or a reset not on the way from it, or a
        reset that may run again after the menu (later in the story, or
        in a loop back to before the menu), or one the walk has no place
        for (in a choice block or an `if` arm, or skipped)."""
        menu = self.menu_at.get(id(record))
        if menu is None or self.start is None or not self.from_start[menu]:
            return None
        to_menu = self._closure([menu], self.preds)
        at: dict[int, tuple[Any, str | None]] = {}
        for source, value in resets.items():
            n = self.set_at.get(source)
            if n is None or not self.from_start[n] or not to_menu[n]:
                return None
            at[n] = (value, source)
        # After the menu, a return or a file's end goes back past each
        # call whose callee leads to the menu (one that may be under way
        # there): more than Ren'Py may, never less.
        back = [c + 1 for c, callees in self.callees.items()
                if any(to_menu[t] for t in callees) and c + 1 < len(self.ops)]
        after_edges = [nexts if nexts or self.ops[n].kind == "jump"
                       else back for n, nexts in enumerate(self.succ)]
        after = self._closure(self.succ[menu], after_edges)
        if any(after[n] for n in at):
            return None
        # The values reaching the menu, along the ways that lead to it.
        values: dict[int, list[tuple[Any, str | None]]] = {
            self.start: [(initial, None)]}
        todo = [self.start]
        while todo:
            n = todo.pop()
            out = [at[n]] if n in at else values[n]
            for m in self.succ[n]:
                if not to_menu[m]:
                    continue
                have = values.setdefault(m, [])
                fresh = [v for v in out if not _among(v, have)]
                if fresh:
                    have += fresh
                    todo.append(m)
        got = values.get(menu)
        return None if got is None else sorted(
            got, key=lambda v: -1 if v[1] is None else self.set_at[v[1]])


def _among(start: tuple[Any, str | None],
           starts: list[tuple[Any, str | None]]) -> bool:
    """Whether ``start`` (a value and its source) is one of ``starts``,
    the value by type and value (`1` is not `True`)."""
    value, source = start
    return any(type(v) is type(value) and v == value and s == source
               for v, s in starts)
