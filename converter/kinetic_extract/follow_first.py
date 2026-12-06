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
  (only the menu's choice and the chains' arms reach its start). On the
  way, past its last nested menu, `if` or `call` the storyline shows a
  line, a picture or a video, so no nested decision meets where the
  storyline ends.
- Each chain's arms pass nothing but labels to a `jump` to another
  storyline's start or to the join, the same op for every chain; the
  join is reached by a literal jump and leads, past labels and jumps
  only, to a line, a picture or a video.
- The chains' tests read only variables set by the menu's choices (a
  literal `$ x = ...`), by literal `$ x = ...` lines of label flow on
  every way through a storyline, by a literal `default` or `define`, or
  by literal `$ x = ...` lines of label flow before the menu that
  flow.Resets proves give one value there. Played from each choice with
  those values, the chains read every storyline exactly once and then
  go on to the join.

Anything else (an arm going elsewhere, a test reading other state, a
storyline entered from outside) is no such menu and stays as the walk
reads it, with its reports."""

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


class _Unknown(Exception):
    """A test reads a value the shape does not prove."""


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
              start_label: str) -> list[Plan]:
    """The 'which path to follow first' menus the program proves (module
    doc), in program order."""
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
                    to = [labels[x] for x in op.candidates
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
                nexts, more = list(op.alts), []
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

    def chain_arms(c: int) -> list[ast.AST | None] | None:
        """Each arm's test of the `if` fork ``c``, None for an `else`;
        None for a fork that is no chain read here."""
        op = ops[c]
        if op.menu is not None:
            record = parsed_of[op.file].menus[op.menu]
            cond = record.condition
            if cond is None or record.screen is not None \
                    or op.pick is not None:
                return None
            heads = list(cond.heads)
        elif op.heads and op.bare:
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
        return ops[c].kind == "fork" and chain_arms(c) is not None \
            and all(resolve(alt, [])[1] is not None for alt in ops[c].alts)

    def plan(m: int) -> Plan | None:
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
        # Each storyline's chain: the first `if` fork on its start's
        # post-dominator chain; the flags it sets on every way through.
        chains: list[int] = []
        sets: list[list[int]] = []
        for s in starts:
            n, steps, shown, on_way = s, 0, False, []
            # Past where the menu's choices meet, the storyline has ended
            # with no chain: the menu's usual join.
            while 0 <= n < exit_ and n != ipdom[m] and steps < _STEPS_MAX:
                op = ops[n]
                if tail_chain(n):
                    break
                if op.kind in ("fork", "call"):
                    shown = False
                elif story(n):
                    shown = True
                elif op.kind == "set":
                    on_way.append(n)
                n = ipdom[n]
                steps += 1
            else:
                return None
            if not shown:
                return None
            chains.append(n)
            sets.append(on_way)
        if len(set(chains)) != len(chains):
            return None
        # Each chain's arms: to another storyline's start or to the join.
        join: int | None = None
        dests: list[list[int | None]] = []
        tests: list[list[ast.AST | None]] = []
        join_label = ""
        for k, c in enumerate(chains):
            arms = chain_arms(c)
            assert arms is not None
            mine: list[int | None] = []
            for alt, test in zip(ops[c].alts, arms):
                path: list[int] = []
                to, label = resolve(alt, path)
                if label is None:
                    return None
                entry.extend(path)
                if to in heads and heads[to] != k:
                    mine.append(heads[to])
                    continue
                if to in heads or (join is not None and to != join):
                    return None
                join = to
                join_label = join_label or label
                mine.append(None)
            if None not in mine or all(d is None for d in mine):
                return None
            dests.append(mine)
            tests.append(arms)
        assert join is not None
        n, _label = resolve(join, [])
        if not (0 <= n < exit_ and story(n)):
            return None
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
                    return None
                for nxt in succ[n]:
                    if nxt == exit_ or nxt == m or nxt == join:
                        return None
                    op = ops[nxt] if nxt < exit_ else None
                    if op is not None and op.kind == "jump" \
                            and op.target is None:
                        return None
                    if nxt != c and nxt not in span:
                        span.add(nxt)
                        todo.append(nxt)
            if any(other in span for other in chains):
                return None
            spans.append(span | {c})
        for k, span in enumerate(spans):
            if any(span & other for j, other in enumerate(spans) if j != k):
                return None
            for n in span:
                if any(p not in span and p not in allowed for p in preds[n]):
                    return None
        # The tests: what they read, and its value before the storylines.
        read = set().union(*(_names(t) for arms in tests for t in arms
                             if t is not None))
        state: dict[str, Any] = {}
        on_way = {ops[n].source: k for k, way in enumerate(sets)
                  for n in way}
        choice_sources = {src for srcs in record.assignment_sources
                          for src in srcs}
        for var in read:
            initial: Any = conditions.UNKNOWN
            before: dict[str, Any] = {}
            for place in variables.get(var, []):
                value = place.literal()
                if place.source in choice_sources \
                        or place.source in on_way:
                    if place.op != "=" or value is conditions.UNKNOWN:
                        return None
                elif place.op in ("default", "define") \
                        and value is not conditions.UNKNOWN:
                    initial = value
                elif place.op == "=" and value is not conditions.UNKNOWN \
                        and place.source in set_at:
                    before[place.source] = value
                else:
                    return None
            if before:
                got = resets_of().values_before(record, before, initial)
                values = {(type(v), v) for v, _src in got or ()}
                if got is None or len(values) != 1 \
                        or got[0][0] is conditions.UNKNOWN:
                    return None
                initial = got[0][0]
            if initial is not conditions.UNKNOWN:
                state[var] = initial
        # Played from each choice, every storyline once, then the join.
        for k in range(len(starts)):
            now = dict(state)
            for var, op, expr in record.assignments[k]:
                if var in read:
                    value = conditions.Assignment(var, op, expr, "").literal()
                    if value is conditions.UNKNOWN:
                        return None
                    now[var] = value
            order: list[int] = []
            cur: int | None = k
            while cur is not None:
                if cur in order:
                    return None
                order.append(cur)
                for n in sets[cur]:
                    event = ops[n].event
                    if event is not None and event.name in read:
                        place = next((p for p in variables.get(
                            event.name or "", [])
                            if p.source == event.source), None)
                        if place is None:
                            return None
                        now[event.name or ""] = place.literal()
                try:
                    arm = next(a for a, test in enumerate(tests[cur])
                               if test is None or _truth(test, now))
                except (_Unknown, StopIteration):
                    return None
                cur = dests[cur][arm]
            if sorted(order) != list(range(len(starts))):
                return None
        found = Plan(fork.file, fork.source, record, join_label=join_label)
        for c in chains:
            op = ops[c]
            found.chains.append((op.file, op.source, op.statement))
            if op.menu is not None:
                found.chain_records.append(parsed_of[op.file].menus[op.menu])
        return found

    plans: list[Plan] = []
    for n, op in enumerate(ops):
        if op.kind == "fork" and op.menu is not None:
            got = plan(n)
            if got is not None:
                plans.append(got)
    return plans
