"""'Which path to follow first' menus become pure choices (docs/plan.md
Phase 61 item 10; docs/extracting.md, "Which path to follow first").

A menu picks which of its storylines comes first: each choice jumps to
its storyline, and each storyline ends in an `if` chain that jumps to
another storyline's start or, once every storyline has been read, on to
one join. Ren'Py then reads every storyline once, in an order the first
pick sets, and goes on at the join. Read as label flow the chains'
jumps rejoin content read elsewhere, so the menu stayed linear (or
worse). Recognised here, before the walk, the menu becomes a decision
whose routes are the storylines, each ending where its chain stood,
the join laid out once after them; kinetic_extract.cli makes it a pure
choice (no `continuingRoute`): each route returns to the choice until
every route has played, then the story goes on past the region, at the
join. The reader picks the order, where Ren'Py's first pick set it.

recognise() proves the shape on the walk's program with label flow's
`$ x = ...` lines in it (flow._program with ``sets``), so it knows
where each storyline sets a flag:

- The menu is a decision candidate (no condition, screen, parser
  reason or conditional choice) of two or more choices, each choice's
  block passing nothing a reader sees (`$` lines, sound) to a `jump` to
  its own storyline's label, a different one per choice.
- Every way from a storyline's start reaches one `if` chain (the
  chain post-dominates the start) before anything else: the storyline
  is everything the walk reads from its start up to that chain, which
  holds no `return`, no computed jump, no other storyline, no other
  chain, no join and not the menu, and which nothing outside enters
  (only the menu's choice and the chains' arms reach its start). A
  nested menu or `if` on the way whose every way meets again before the
  chain, or at it (docs/plan.md Phase 63 item 6), stays a decision
  inside its route, as other nested menus do: when its ways meet at the
  chain, its join is the route's end, and the walk's nested decision
  continues past the route, which the player reads as the route ending.
  An `if` whose arms only jump, none to another storyline, is such a
  nested fork when a chain follows it. The storyline shows a line, a
  picture or a video, on its way or in a nested fork's ways, and past its
  last `call` (a call returning straight into the chain is not proven).
- Each chain's arms pass nothing but labels to a `jump` to another
  storyline's start or to the join, the same op for every chain; the
  join is reached by a literal jump and leads, past labels and jumps,
  then past what shows nothing (cues, `stop`, `with`, `hide`, `pause`,
  `$` lines; Phase 64 item 1), to a line, a picture or a video before
  any other jump, call, fork or return, or to a decision (a menu, a
  screen's choice or an `if` chain the parser converts, a `follows`
  chain among them; Phase 64 item 2) each way of which comes so, past
  literal jumps too, to a line, a picture or a video: the plan names
  its record (``join_record``), which the timeline gives the line a
  decision straight after another decision's join gets, even for a
  chain whose arms jump, so the pure choice closes onto that line and
  the decision hangs off it. An arm going on to another
  storyline may show content first (docs/plan.md Phase 63 item 5: a
  scene between storylines) when every such arm of every chain shows
  the same content (_scene_key: the same statements in the same order,
  each with the same arguments, labels between not counted); an arm
  going on to the join shows none, and no arm runs Python. The plan
  names one such arm (``scene``), which kinetic_extract.flow lays out
  once as the pure choice's between-only shared span.
- The chains' tests read only variables set by the menu's choices (a
  literal `$ x = ...`), by literal `$ x = ...` lines of label flow on
  every way through a storyline, by a literal `default` or `define`, or
  by literal `$ x = ...` lines of label flow before the menu that
  flow.Resets proves give one value there. Played from each choice with
  those values, the chains read every storyline exactly once and then
  go on to the join.

Anything else (an arm going elsewhere, a test reading other state, a
storyline entered from outside) is no such menu and stays as the walk
reads it, with its reports.

A near miss (docs/plan.md Phase 63 item 4) is a menu that passes the
first condition above and has the shape's mark, an `if` fork ending a
storyline (each arm passing labels, `$` lines and anything shown to a
literal `jump`, found before the menu's choices meet) with an arm going
on to another of the menu's storylines, but fails a later condition:
recognise() returns it as a NearMiss naming the condition (one of the
CONDITIONS below, stable words) and the first place it failed, for the
menu's ledger note, the ledger's `followFirstNearMisses` and `kinetic
report`. A menu without the mark (an ordinary menu whose choices jump
to scenes that rejoin) is no near miss."""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import Any

from . import conditions
from .flow import _STORY_KINDS, Resets, _post_dominators, _program
from .parser import FileParse

# How many ops a storyline, a resolution or a post-dominator chain may
# pass before the search gives up (no such menu).
_STEPS_MAX = 20000
# Op kinds that pass on to the next op and show nothing of themselves
# (an `emit` may show something: its event says).
_PASS = frozenset({"label", "set", "assign"})


@dataclass
class Plan:
    """One menu recognised: its fork's source, each storyline's chain
    (its fork's source and the label each arm's `jump` goes to, the
    join's for the arm the menu becomes) and the join's label."""

    menu_file: int
    menu_source: str
    record: Any
    chains: list[tuple[int, str, str]] = field(default_factory=list)
    join_label: str = ""
    chain_records: list[Any] = field(default_factory=list)
    # The scene between storylines (Phase 63 item 5), None when the arms
    # show nothing: the chain (its file and source) and the arm whose
    # content is laid out, and the first source line of that content.
    scene: tuple[int, str, int] | None = None
    scene_at: str = ""
    # The decision the join opens with (Phase 64 item 2), its menu or
    # chain record; None when the join opens with a line, picture or
    # video.
    join_record: Any = None


# The conditions a near miss names, each a short stable phrase
# (docs/extracting.md, "Which path to follow first"). KEPT is the CLI's
# (kinetic_extract.cli): a menu proven here whose pure choice it cannot
# make; SCENE_NOT_FOUND the walk's (kinetic_extract.flow._lay_out_between):
# a menu proven here whose scene between storylines the walk does not
# read straight after the storylines.
NO_CHAIN = "a storyline does not reach a chain on every way"
NESTED_MENU_LEAVES = "a nested menu's choices leave the storyline"
NESTED_IF_LEAVES = "a nested if's arms leave the storyline"
RETURNS = "a storyline returns before its chain"
COMPUTED = "a storyline makes a computed jump"
TO_MENU = "a storyline goes back to the menu"
TO_JOIN = "a storyline reaches the join before its chain"
TO_OTHER = "a storyline reaches another storyline before its chain"
CALL_MEETS = "a call returns straight into the storyline's chain"
SHOWS_NOTHING = "a storyline shows nothing before its chain"
SCENES_DIFFER = ("chain arms going to another storyline show different "
                 "content")
JOIN_ARM_CONTENT = "a chain arm going to the join shows content"
ARM_UNREAD = ("a chain arm holds statements in an if the converter does "
              "not convert")
ARM_PYTHON = "a chain arm runs Python before its jump"
SHARED_CHAIN = "two storylines end in the same chain"
ARM_OWN = "a chain arm goes back to its own storyline"
ARM_ELSEWHERE = ("a chain arm goes somewhere other than another "
                 "storyline or the join")
NO_JOIN_ARM = "a chain never goes on to the join"
NO_STORYLINE_ARM = "a chain goes on to no other storyline"
JOIN_SHOWS_NOTHING = "the join shows no line, picture or video"
JOIN_DECISION_SHOWS_NOTHING = ("a way of the join's decision shows no line, "
                               "picture or video")
SHARED_CONTENT = "two storylines share content"
ENTERED = "a storyline is entered from elsewhere"
NOT_LITERAL = "a chain tests a value not set to a literal"
SET_ELSEWHERE = "a chain tests a value set elsewhere"
MANY_BEFORE = ("a chain tests a value the menu is reached with more than "
               "one of")
UNREAD_VALUE = "a chain tests a value the converter cannot read"
NO_ARM = "a chain takes no arm"
TWICE = "the chains would read a storyline twice"
UNREAD = "the chains would leave a storyline unread"
KEPT = "the join's first item is not the first item past the storylines"
SCENE_NOT_FOUND = ("the scene between storylines is not read straight "
                   "after the storylines")
CONDITIONS = (
    NO_CHAIN, NESTED_MENU_LEAVES, NESTED_IF_LEAVES, RETURNS, COMPUTED,
    TO_MENU, TO_JOIN, TO_OTHER, CALL_MEETS, SHOWS_NOTHING, SCENES_DIFFER,
    JOIN_ARM_CONTENT, ARM_UNREAD, ARM_PYTHON, SHARED_CHAIN, ARM_OWN,
    ARM_ELSEWHERE, NO_JOIN_ARM, NO_STORYLINE_ARM, JOIN_SHOWS_NOTHING,
    JOIN_DECISION_SHOWS_NOTHING, SHARED_CONTENT, ENTERED, NOT_LITERAL,
    SET_ELSEWHERE, MANY_BEFORE, UNREAD_VALUE, NO_ARM, TWICE, UNREAD, KEPT,
    SCENE_NOT_FOUND)


@dataclass
class NearMiss:
    """A menu with the shape's mark that failed a later condition (module
    doc): the condition (one of CONDITIONS) and the first place it
    failed (`file:line`)."""

    menu_file: int
    menu_source: str
    record: Any
    condition: str
    at: str


class _Miss(Exception):
    """A later condition failed: its name and where."""

    def __init__(self, condition: str, at: str) -> None:
        super().__init__(condition)
        self.condition = condition
        self.at = at


class _Unknown(Exception):
    """A test reads a value the shape does not prove."""


def _scene_key(event: Any) -> tuple[Any, ...]:
    """What makes two statements of a scene between storylines the same
    (Phase 63 item 5): the event's kind and every argument the converter
    converts (a line's text and speaker, a picture's name, file,
    attributes and transition, an audio statement as written with its
    spaces collapsed, a video's file and fields, an ATL block's lines),
    not where it stands."""
    cue = event.cue
    cutscene = event.cutscene
    return (
        event.kind, event.text, event.speaker, event.speaker_named,
        event.asset, event.name, event.transition,
        None if cue is None else " ".join(cue.statement.split()),
        event.attributes, event.temporary, event.scene, event.bare,
        event.from_strings, event.phrase, event.paragraph, event.box,
        event.side, event.box_clear,
        None if event.atl is None else tuple(
            " ".join(text.split()) for _n, text, _d in event.atl),
        None if cutscene is None else (
            cutscene.file, tuple(sorted(cutscene.fields.items())),
            cutscene.stop_music, cutscene.moves_on))


def _value(node: ast.AST, state: dict[str, Any]) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.Tuple, ast.List)):
        return tuple(_value(e, state) for e in node.elts)
    name = _name(node)
    if name is not None:
        if name not in state:
            raise _Unknown(name)
        return state[name]
    raise _Unknown(ast.dump(node))


def _name(node: ast.AST) -> str | None:
    """A variable a test reads: `x`, or `store.x`."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) \
            and node.value.id == "store":
        return node.attr
    return None


_COMPARE = {
    ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b,
    ast.Lt: lambda a, b: a < b, ast.LtE: lambda a, b: a <= b,
    ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
    ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
    ast.Is: lambda a, b: a is b, ast.IsNot: lambda a, b: a is not b,
}


def _truth(node: ast.AST, state: dict[str, Any]) -> bool:
    """Whether a test holds for ``state``; _Unknown when it reads a
    value not there or a form not read here."""
    if isinstance(node, ast.BoolOp):
        values = [_truth(v, state) for v in node.values]
        return all(values) if isinstance(node.op, ast.And) else any(values)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return not _truth(node.operand, state)
    if isinstance(node, ast.Compare):
        left = _value(node.left, state)
        for op, right_node in zip(node.ops, node.comparators):
            right = _value(right_node, state)
            how = _COMPARE.get(type(op))
            if how is None:
                raise _Unknown(type(op).__name__)
            try:
                if not how(left, right):
                    return False
            except TypeError as e:
                raise _Unknown(str(e)) from e
            left = right
        return True
    return bool(_value(node, state))


def _names(node: ast.AST) -> set[str]:
    return {name for sub in ast.walk(node)
            if (name := _name(sub)) is not None}


def _test_of(head: str) -> ast.AST | None:
    """An arm's test from its head (`if x:`, `elif x:`), None for an
    `else` (or an absent one, ``""``); ValueError for one not Python."""
    head = head.strip()
    if not head or head.split(":")[0].strip() == "else":
        return None
    word = "elif" if head.startswith("elif") else "if"
    text = head[len(word):].rstrip()
    text = text[:-1] if text.endswith(":") else text
    try:
        return ast.parse(text.strip(), mode="eval").body
    except SyntaxError as e:
        raise ValueError(head) from e


def recognise(parses: list[tuple[str, FileParse]],
              start_label: str) -> list[Plan | NearMiss]:
    """The 'which path to follow first' menus the program proves and its
    near misses (module doc), in program order."""
    ops, labels = _program(parses, sets=True, assigns=True)
    exit_ = len(ops)
    if start_label not in labels:
        return []
    parsed_of = [parsed for _rel, parsed in parses]
    literals: set[str] = set().union(*(p.literals for p in parsed_of))
    named = [n for name, n in labels.items() if name in literals]
    # The walk's graph, a call going on past itself (its callee returns)
    # and a computed jump nowhere, with its post-dominators; the ops
    # reached from the story's start by every edge Ren'Py may take, a
    # call into its callee too and a computed one to each label the
    # game's code names, and their predecessors, for who may enter a
    # storyline. Made once a menu's choices pass the cheap test.
    succ: list[list[int]] = []
    ipdom: list[int] = []
    reached = bytearray(exit_)
    preds: list[list[int]] = [[] for _ in ops]

    def graph() -> None:
        if succ:
            return
        edges: list[list[int]] = []
        for n, op in enumerate(ops):
            if op.kind in ("emit", "label", "set", "assign"):
                nexts, more = [n + 1], []
            elif op.kind in ("jump", "call"):
                if op.target is None:
                    to = [labels[x] for x in [*op.candidates, *op.made]
                          if x in labels] + named
                else:
                    to = [labels[op.target]] if op.target in labels \
                        else []
                if op.kind == "call":
                    nexts, more = [n + 1], to
                else:
                    nexts = to if op.target is not None and to \
                        else [exit_]
                    more = to
            elif op.kind == "goto":
                nexts, more = [op.to], []
            elif op.kind == "fork":
                # A menu used up goes on past its statement (docs/plan.md
                # Phase 68 item 16b).
                nexts, more = list(op.alts) + (
                    [n + 1] if op.falls_through else []), []
            else:
                nexts, more = [exit_], []
            succ.append(nexts)
            edges.append([m for m in dict.fromkeys(nexts + more)
                          if 0 <= m < exit_])
        ipdom.extend(_post_dominators(succ))
        todo = [labels[start_label]]
        reached[todo[0]] = 1
        while todo:
            n = todo.pop()
            for m in edges[n]:
                if not reached[m]:
                    reached[m] = 1
                    todo.append(m)
        for n, nexts in enumerate(edges):
            if reached[n]:
                for m in nexts:
                    preds[m].append(n)

    variables: dict[str, list[conditions.Assignment]] = {}
    for parsed in parsed_of:
        for var, places in parsed.known_variables.items():
            variables.setdefault(var, places)
    set_at = {op.source: n for n, op in enumerate(ops) if op.kind == "set"}
    resets: list[Resets] = []

    def resets_of() -> Resets:
        if not resets:
            resets.append(Resets(parses, start_label))
        return resets[0]

    def story(n: int) -> bool:
        op = ops[n]
        return op.kind == "emit" and op.event is not None \
            and op.event.kind in _STORY_KINDS

    def resolve(n: int, path: list[int]) -> tuple[int, str | None]:
        """Where op ``n`` leads past labels, block ends and literal jumps
        (the op, and the label of the first jump on the way, None when
        none), each op passed added to ``path``."""
        first: str | None = None
        steps = 0
        while 0 <= n < exit_ and steps < _STEPS_MAX:
            op = ops[n]
            if op.kind == "label":
                path.append(n)
                n += 1
            elif op.kind == "goto":
                path.append(n)
                n = op.to
            elif op.kind == "jump" and op.target in labels:
                path.append(n)
                first = first if first is not None else op.target
                n = labels[op.target or ""]
            else:
                break
            steps += 1
        return n, first

    def shows_first(n: int, jumps: bool = False) -> int:
        """Where op ``n`` comes to, read past what shows nothing (cues,
        `stop`, a bare `with`, a hide's `with`, a `pause`, `$` lines,
        labels; docs/plan.md Phase 64 item 1) and, with ``jumps``, literal
        jumps: a line, a picture or a video, or the jump, call, fork,
        return or end that stops it (``exit_`` past the program)."""
        steps = 0
        while 0 <= n < exit_ and steps < _STEPS_MAX:
            if story(n):
                return n
            op = ops[n]
            if op.kind == "goto":
                n = op.to
            elif op.kind == "jump" and jumps and op.target in labels:
                n = labels[op.target or ""]
            elif op.kind in ("emit", *_PASS):
                n += 1
            else:
                return n
            steps += 1
        return exit_

    def join_decision(c: int) -> bool:
        """Whether fork ``c`` is one the walk may make a decision (Phase
        64 item 2): a menu, a screen's choice or an `if` chain the parser
        converts (a `follows` chain among them), with no reason of its
        own to stay linear known before the walk."""
        op = ops[c]
        if op.menu is None:
            return False
        record = parsed_of[op.file].menus[op.menu]
        return record.skip_reason is None and record.parse_reason is None

    def join_shows(n: int) -> tuple[bool, int | None]:
        """Whether the join, read from op ``n`` past what shows nothing
        (shows_first), comes to a line, a picture or a video, or to a
        decision each way of which comes to one past what shows nothing
        and literal jumps (Phase 64 item 2: the pure choice closes into
        it), before a jump, call, other fork, return or the end, and that
        decision's fork (None for none); the cues passed play on that
        first item, as before any join. _Miss for a decision with a way
        that shows nothing first."""
        n = shows_first(n)
        if n < exit_ and story(n):
            return True, None
        if n >= exit_ or ops[n].kind != "fork" or not join_decision(n):
            return False, None
        for alt in ops[n].alts:
            got = shows_first(alt, jumps=True)
            if got >= exit_ or not story(got):
                # At what stops the way (its `return`, `jump`, fork), else
                # at the decision.
                raise _Miss(JOIN_DECISION_SHOWS_NOTHING,
                            ops[got].source if got < exit_
                            and ops[got].source else ops[n].source)
        return True, n

    def where(n: int) -> str:
        """Op ``n``'s source, or the nearest one before it in its block
        (a block's closing `goto` has none)."""
        while n > 0 and not ops[n].source and ops[n].kind != "end":
            n -= 1
        return ops[n].source

    def is_if(n: int) -> bool:
        """Whether fork ``n`` is an `if` (a chain, converted or not), not
        a menu or a screen's buttons."""
        op = ops[n]
        if op.menu is not None:
            return parsed_of[op.file].menus[op.menu].condition is not None
        return bool(op.heads)

    def chain_arms(c: int, loose: bool = False
                   ) -> list[ast.AST | None] | None:
        """Each arm's test of the `if` fork ``c``, None for an `else`;
        None for a fork that is no chain read here (``loose``: its arms
        may hold more than jumps)."""
        op = ops[c]
        if op.menu is not None:
            record = parsed_of[op.file].menus[op.menu]
            cond = record.condition
            if cond is None or record.screen is not None \
                    or op.pick is not None:
                return None
            heads = list(cond.heads)
        elif op.heads and (op.bare or loose):
            heads = list(op.heads)
        else:
            return None
        if len(heads) != len(op.alts):
            return None
        try:
            return [_test_of(head) for head in heads]
        except ValueError:
            return None

    def tail_chain(c: int) -> bool:
        """Whether fork ``c`` is a chain each arm of which passes
        nothing but labels to a literal jump (a storyline's end)."""
        return 0 <= c < exit_ and ops[c].kind == "fork" \
            and chain_arms(c) is not None \
            and all(resolve(alt, [])[1] is not None for alt in ops[c].alts)

    def arm_run(alt: int) -> tuple[int, int | None, int | None] | None:
        """A chain arm read straight from ``alt`` to a literal jump: the
        jump, the first op on the way that shows or plays something and
        the first `$` line (None for none); None for an arm that forks,
        calls, returns or jumps to a computed label first."""
        n, steps = alt, 0
        shown: int | None = None
        python: int | None = None
        while 0 <= n < exit_ and steps < _STEPS_MAX:
            op = ops[n]
            if op.kind == "label":
                n += 1
            elif op.kind == "goto":
                n = op.to
            elif op.kind == "emit":
                shown = n if shown is None else shown
                n += 1
            elif op.kind in _PASS:
                python = n if python is None else python
                n += 1
            elif op.kind == "jump" and op.target in labels:
                return n, shown, python
            else:
                return None
            steps += 1
        return None

    def arm_path(alt: int) -> tuple[list[int], list[int]]:
        """A chain arm arm_run read: the ops it passes from ``alt`` to its
        literal jump, that one last, and those of them that show or play
        something."""
        path: list[int] = []
        shown: list[int] = []
        n = alt
        while ops[n].kind != "jump":
            path.append(n)
            if ops[n].kind == "emit":
                shown.append(n)
            n = ops[n].to if ops[n].kind == "goto" else n + 1
        path.append(n)
        return path, shown

    def storyline_end(c: int, k: int, heads: dict[int, int]
                      ) -> list[tuple[int, int | None, int | None]] | None:
        """The arms' runs of fork ``c`` when it ends storyline ``k`` (the
        shape's mark, module doc): an `if` whose every arm runs straight
        to a literal jump, one of them to another storyline; else None."""
        if ops[c].kind != "fork" or chain_arms(c, loose=True) is None:
            return None
        runs = [arm_run(alt) for alt in ops[c].alts]
        if any(run is None for run in runs):
            return None
        sure = [run for run in runs if run is not None]
        if all(heads.get(resolve(j, [])[0], k) == k for j, _s, _p in sure):
            return None
        return sure

    def marked(m: int, starts: list[int], heads: dict[int, int]) -> bool:
        """Whether a storyline reaches, before the menu's choices meet, an
        `if` ending it with an arm going on to another of the storylines
        (the near miss's threshold, module doc)."""
        stops = {exit_, m, *starts}
        for k, s in enumerate(starts):
            seen, todo = {s}, [s]
            own = {s} | {x for x, j in heads.items() if j == k}
            while todo and len(seen) <= _STEPS_MAX:
                n = todo.pop()
                if n == ipdom[m] and n not in own:
                    # Where the choices meet: no further, but it may be a
                    # chain the storylines share.
                    n = resolve(n, [])[0]
                    if 0 <= n < exit_ \
                            and storyline_end(n, k, heads) is not None:
                        return True
                    continue
                if storyline_end(n, k, heads) is not None:
                    return True
                for nxt in succ[n]:
                    if nxt not in seen and nxt not in stops:
                        seen.add(nxt)
                        todo.append(nxt)
        return False

    def plan(m: int) -> Plan | NearMiss | None:
        fork = ops[m]
        record = parsed_of[fork.file].menus[fork.menu]
        if record.condition is not None or record.screen is not None \
                or record.skip_reason is not None \
                or record.parse_reason is not None \
                or any(record.choice_tests) or len(fork.alts) < 2:
            return None
        # Each choice's storyline: its block passes nothing a reader sees
        # to a jump to a label.
        starts: list[int] = []
        entry: list[int] = []
        for lo, hi in zip(fork.alts, fork.alt_ends):
            n = lo
            while n < hi and (ops[n].kind in ("set", "assign")
                              or (ops[n].kind == "emit" and not story(n))):
                entry.append(n)
                n += 1
            if ops[n].kind != "jump" or ops[n].target not in labels:
                return None
            entry.append(n)
            starts.append(labels[ops[n].target or ""])
        if len(set(starts)) != len(starts):
            return None
        graph()
        if not reached[m]:
            return None
        heads = {resolve(s, [])[0]: k for k, s in enumerate(starts)}
        if len(heads) != len(starts):
            return None
        try:
            return prove(m, record, starts, entry, heads)
        except _Miss as miss:
            if not marked(m, starts, heads):
                return None
            return NearMiss(fork.file, fork.source, record, miss.condition,
                            miss.at)

    def shows(fork: int) -> bool:
        """Whether a way of nested fork ``fork`` shows a line, a picture
        or a video before its ways meet (its post-dominator)."""
        meet = ipdom[fork]
        seen, todo = {fork}, [fork]
        while todo and len(seen) <= _STEPS_MAX:
            n = todo.pop()
            if n != fork and story(n):
                return True
            for nxt in succ[n]:
                if nxt != meet and 0 <= nxt < exit_ and nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        return False

    def nested_if(c: int, k: int, heads: dict[int, int],
                  stops: set[int]) -> bool:
        """Whether tail_chain fork ``c`` of storyline ``k`` is a nested
        `if` whose arms only jump (Phase 63 item 6): none of its arms
        goes on to another storyline, and its post-dominator chain
        reaches, short of ``stops`` (the menu, the other storylines,
        where the menu's choices meet), a chain with an arm that does."""
        if any(heads.get(resolve(alt, [])[0], k) != k
               for alt in ops[c].alts):
            return False
        n, steps = ipdom[c], 0
        while 0 <= n < exit_ and n not in stops and steps < _STEPS_MAX:
            if storyline_end(n, k, heads) is not None:
                return True
            n = ipdom[n]
            steps += 1
        return False

    def walk_storyline(m: int, k: int, s: int, starts: list[int],
                       heads: dict[int, int]) -> tuple[int, list[int]]:
        """Storyline ``k``'s chain, the first `if` fork on its start's
        post-dominator chain (past nested `if`s whose arms only jump,
        nested_if), and the flags it sets on every way through; _Miss for
        a storyline that does not end so."""
        n, steps, shown, on_way = s, 0, False, []
        prev: int | None = None
        call: int | None = None
        others = {x for x, j in heads.items() if j != k} \
            | {x for j, x in enumerate(starts) if j != k}
        own = {s} | {x for x, j in heads.items() if j == k}
        while 0 <= n < exit_ and steps < _STEPS_MAX:
            op = ops[n]
            if n == m:
                raise _Miss(TO_MENU, where(prev if prev is not None else s))
            if n in others:
                raise _Miss(TO_OTHER, where(prev if prev is not None else s))
            # Past where the menu's choices meet, the storyline has ended
            # with no chain (the menu's usual join), unless that is its
            # own start (every other storyline goes on into it) or a
            # chain (the storylines share it).
            if n == ipdom[m] and n not in own \
                    and not tail_chain(resolve(n, [])[0]):
                raise _Miss(*left_at(prev, True, s))
            if tail_chain(n) and not nested_if(
                    n, k, heads, others | {m, ipdom[m]}):
                break
            runs = storyline_end(n, k, heads)
            if runs is not None:
                # A chain whose arms show content (a scene between
                # storylines, Phase 63 item 5): prove reads the arms.
                python = [p for _j, _x, p in runs if p is not None]
                if python:
                    raise _Miss(ARM_PYTHON, where(python[0]))
                if op.menu is None and not op.bare:
                    # An `if` the parser does not convert: its arms'
                    # statements are not in the program.
                    raise _Miss(ARM_UNREAD, where(n))
                break
            if op.kind == "call":
                shown = False
                call = n
            elif op.kind == "fork":
                # A nested menu or `if` whose ways meet again on the way,
                # perhaps at the chain (Phase 63 item 6): a decision
                # inside its route, what its ways show the route's.
                shown = shown or shows(n)
            elif story(n):
                shown = True
            elif op.kind == "set":
                on_way.append(n)
            if op.kind != "label":
                prev = n
            n = ipdom[n]
            steps += 1
        else:
            raise _Miss(*left_at(prev, False, s))
        if not shown:
            if call is None:
                raise _Miss(SHOWS_NOTHING, where(s))
            raise _Miss(CALL_MEETS, where(call))
        return n, on_way

    def left_at(prev: int | None, met: bool, s: int) -> tuple[str, str]:
        """Why a storyline's post-dominator chain ran out with no chain,
        from the last op it passed: a nested fork some of whose ways
        leave, a `return`, a computed jump, the menu's join (``met``)."""
        if prev is None:
            return NO_CHAIN, where(s)
        op = ops[prev]
        if op.kind == "fork":
            return (NESTED_IF_LEAVES if is_if(prev)
                    else NESTED_MENU_LEAVES), where(prev)
        if op.kind in ("return", "end"):
            return RETURNS, where(prev)
        if op.kind in ("jump", "call") and op.target is None:
            return COMPUTED, where(prev)
        if met:
            return TO_JOIN, where(prev)
        return NO_CHAIN, where(s)

    def prove(m: int, record: Any, starts: list[int], entry: list[int],
              heads: dict[int, int]) -> Plan:
        """The rest of the shape (module doc) for the menu fork ``m``,
        whose choices jump to ``starts``; _Miss names the first condition
        that fails and where."""
        fork = ops[m]
        chains: list[int] = []
        sets: list[list[int]] = []
        for k, s in enumerate(starts):
            c, on_way = walk_storyline(m, k, s, starts, heads)
            if c in chains:
                raise _Miss(SHARED_CHAIN, where(c))
            chains.append(c)
            sets.append(on_way)
        # Each chain's arms: to another storyline's start or to the join,
        # an arm going on to another storyline perhaps through a scene
        # (Phase 63 item 5): each such arm's shown ops, its chain and arm
        # index and its jump.
        join: int | None = None
        dests: list[list[int | None]] = []
        tests: list[list[ast.AST | None]] = []
        join_label = ""
        scenes: list[tuple[list[int], int, int, int]] = []
        for k, c in enumerate(chains):
            arms = chain_arms(c, loose=True)
            assert arms is not None
            mine: list[int | None] = []
            for a, (alt, test) in enumerate(zip(ops[c].alts, arms)):
                path, shown = arm_path(alt)
                jump_op = path[-1]
                to, label = resolve(jump_op, path)
                assert label is not None
                entry.extend(path)
                jump = where(jump_op)
                if to in heads and heads[to] != k:
                    mine.append(heads[to])
                    scenes.append((shown, c, a, jump_op))
                    continue
                if to in heads:
                    raise _Miss(ARM_OWN, jump)
                if join is not None and to != join:
                    raise _Miss(ARM_ELSEWHERE, jump)
                if shown:
                    raise _Miss(JOIN_ARM_CONTENT, where(shown[0]))
                join = to
                join_label = join_label or label
                mine.append(None)
            if None not in mine:
                raise _Miss(NO_JOIN_ARM, where(c))
            if all(d is None for d in mine):
                raise _Miss(NO_STORYLINE_ARM, where(c))
            dests.append(mine)
            tests.append(arms)
        assert join is not None
        shown, join_fork = join_shows(resolve(join, [])[0])
        if not shown:
            raise _Miss(JOIN_SHOWS_NOTHING, where(join))
        # The scene between storylines: the same in every arm going on to
        # another storyline, or none in any.
        first_scene = [_scene_key(ops[x].event) for x in scenes[0][0]]
        for shown, _c, _a, jump_op in scenes[1:]:
            got = [_scene_key(ops[x].event) for x in shown]
            if got != first_scene:
                i = next((i for i, (x, y) in enumerate(zip(got, first_scene))
                          if x != y), min(len(got), len(first_scene)))
                raise _Miss(SCENES_DIFFER, where(
                    shown[i] if i < len(shown) else jump_op))
        # The storylines: what the walk reads from each start up to its
        # chain, entered only by the menu's choices and the chains' arms.
        allowed = set(entry)
        spans: list[set[int]] = []
        for s, c in zip(starts, chains):
            span = {s}
            todo = [s]
            while todo:
                n = todo.pop()
                if len(span) > _STEPS_MAX:
                    raise _Miss(NO_CHAIN, where(s))
                for nxt in succ[n]:
                    if nxt == m:
                        raise _Miss(TO_MENU, where(n))
                    if nxt == join:
                        raise _Miss(TO_JOIN, where(n))
                    if nxt == exit_:
                        op = ops[n]
                        raise _Miss(COMPUTED if op.kind == "jump"
                                    and op.target is None else RETURNS,
                                    where(n))
                    op = ops[nxt]
                    if op.kind == "jump" and op.target is None:
                        raise _Miss(COMPUTED, where(nxt))
                    if nxt != c and nxt not in span:
                        span.add(nxt)
                        todo.append(nxt)
            other = next((x for x in chains if x in span), None)
            if other is not None:
                raise _Miss(TO_OTHER, where(other))
            spans.append(span | {c})
        for k, span in enumerate(spans):
            for j, other in enumerate(spans):
                if j != k and span & other:
                    raise _Miss(SHARED_CONTENT, where(min(span & other)))
            for n in sorted(span):
                outside = next((p for p in preds[n] if p not in span
                                and p not in allowed), None)
                if outside is not None:
                    raise _Miss(ENTERED, where(outside))
        # The tests: what they read, and its value before the storylines.
        read = set().union(*(_names(t) for arms in tests for t in arms
                             if t is not None))
        state: dict[str, Any] = {}
        on_way = {ops[n].source: k for k, way in enumerate(sets)
                  for n in way}
        choice_sources = {src for srcs in record.assignment_sources
                          for src in srcs}
        for var in sorted(read):
            initial: Any = conditions.UNKNOWN
            before: dict[str, Any] = {}
            for place in variables.get(var, []):
                value = place.literal()
                if place.source in choice_sources \
                        or place.source in on_way:
                    if place.op != "=" or value is conditions.UNKNOWN:
                        raise _Miss(NOT_LITERAL, place.source)
                elif place.op in ("default", "define") \
                        and value is not conditions.UNKNOWN:
                    initial = value
                elif place.op == "=" and value is not conditions.UNKNOWN \
                        and place.source in set_at:
                    before[place.source] = value
                elif place.op in ("=", "default", "define") \
                        and value is conditions.UNKNOWN:
                    raise _Miss(NOT_LITERAL, place.source)
                elif place.op in ("=", "default", "define"):
                    raise _Miss(SET_ELSEWHERE, place.source)
                else:
                    raise _Miss(NOT_LITERAL, place.source)
            if before:
                got = resets_of().values_before(record, before, initial)
                values = {(type(v), v) for v, _src in got or ()}
                if got is None or len(values) != 1 \
                        or got[0][0] is conditions.UNKNOWN:
                    raise _Miss(MANY_BEFORE, record.source)
                initial = got[0][0]
            if initial is not conditions.UNKNOWN:
                state[var] = initial
        # Played from each choice, every storyline once, then the join.
        for k in range(len(starts)):
            now = dict(state)
            srcs = record.assignment_sources[k] \
                if k < len(record.assignment_sources) else []
            for i, (var, op, expr) in enumerate(record.assignments[k]):
                if var in read:
                    value = conditions.Assignment(var, op, expr, "").literal()
                    if value is conditions.UNKNOWN:
                        raise _Miss(NOT_LITERAL, srcs[i] if i < len(srcs)
                                    else record.source)
                    now[var] = value
            order: list[int] = []
            cur: int | None = k
            while cur is not None:
                order.append(cur)
                for n in sets[cur]:
                    event = ops[n].event
                    if event is not None and event.name in read:
                        place = next((p for p in variables.get(
                            event.name or "", [])
                            if p.source == event.source), None)
                        if place is None:
                            raise _Miss(SET_ELSEWHERE, event.source)
                        now[event.name or ""] = place.literal()
                try:
                    arm = next(a for a, test in enumerate(tests[cur])
                               if test is None or _truth(test, now))
                except _Unknown as e:
                    raise _Miss(UNREAD_VALUE, where(chains[cur])) from e
                except StopIteration as e:
                    raise _Miss(NO_ARM, where(chains[cur])) from e
                nxt = dests[cur][arm]
                if nxt is not None and nxt in order:
                    raise _Miss(TWICE, where(chains[cur]))
                cur = nxt
            if sorted(order) != list(range(len(starts))):
                raise _Miss(UNREAD, where(chains[order[-1]]))
        found = Plan(fork.file, fork.source, record, join_label=join_label)
        if join_fork is not None:
            op = ops[join_fork]
            found.join_record = parsed_of[op.file].menus[op.menu]
        if first_scene:
            shown, c, a, _jump = scenes[0]
            found.scene = (ops[c].file, ops[c].source, a)
            found.scene_at = where(shown[0])
        for c in chains:
            op = ops[c]
            found.chains.append((op.file, op.source, op.statement))
            if op.menu is not None:
                found.chain_records.append(parsed_of[op.file].menus[op.menu])
        return found

    out: list[Plan | NearMiss] = []
    for n, op in enumerate(ops):
        if op.kind == "fork" and op.menu is not None:
            got = plan(n)
            if got is not None:
                out.append(got)
    return out
