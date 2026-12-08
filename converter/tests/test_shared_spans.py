"""Shared spans in the folder model and the tools (docs/content-format.md,
"Branches"; docs/plan.md Phase 60 item 9e): `resolve_decisions` carries
a decision's `shared` spans and each route's `then`, `span_problems`
words a span's breaks as the validator does, and `kinetic report`,
`routes` and `export` run on a manifest that has them."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from kinetic_extract import folder_model

REPO_ROOT = Path(__file__).resolve().parents[2]
VALIDATOR = REPO_ROOT / "tools" / "validate_content.py"
BOUND_S = 30


def text(item_id: str) -> dict[str, Any]:
    return {"id": item_id, "type": "text", "text": f"Line {item_id}."}


ITEMS = [text(i) for i in "abcdefghijk"]


def route(route_id: str, start: str, end: str, **extra: Any
          ) -> dict[str, Any]:
    return {"id": route_id, "label": route_id.upper(), "start": start,
            "end": end, **extra}


# `outer` off a: o1 at b..f holding `inner`, o2 at g (continuing, joining
# at j), the span `fall` at h..i ("continue"); `inner` off c: i1 at d,
# then `fall`, the enclosing decision's span, and i2 at e (continuing,
# joining at f).
NESTED: list[Any] = [
    {"id": "outer", "prompt": "?", "after": "a", "continuingRoute": "o2",
     "continueAt": "j",
     "routes": [route("o1", "b", "f"), route("o2", "g", "g")],
     "shared": [{"id": "fall", "start": "h", "end": "i",
                 "result": "continue"}]},
    {"id": "inner", "prompt": "?", "after": "c", "continuingRoute": "i2",
     "continueAt": "f",
     "routes": [route("i1", "d", "d", then="fall"), route("i2", "e", "e")]},
]


def decisions_of(branches: list[Any]) -> list[folder_model.Decision]:
    return folder_model.resolve_decisions(ITEMS, branches)


def test_decisions_carry_their_spans_and_thens() -> None:
    outer, inner = decisions_of(NESTED)
    assert [(s.start, s.end, s.result, s.id) for s in outer.shared] == [
        (7, 8, "continue", "fall")]
    assert inner.shared == []
    assert outer.thens == [None, None]
    assert inner.thens == [(outer.index, 0), None]
    # The routes keep their shape for the tools that read them.
    assert outer.routes == [(1, 5, "ending"), (6, 6, "ending")]


def test_a_then_resolves_to_its_own_decision_first() -> None:
    branches = json.loads(json.dumps(NESTED))
    branches[1]["shared"] = [{"id": "fall", "start": "f", "end": "f"}]
    branches[1]["continueAt"] = "g"  # past the inner span
    branches[0]["routes"][0]["end"] = "f"
    outer, inner = decisions_of(branches)
    assert inner.thens == [(inner.index, 0), None]
    assert [(s.start, s.end, s.result) for s in inner.shared] == [
        (5, 5, "ending")]


def test_an_unresolved_then_reads_as_absent() -> None:
    branches = json.loads(json.dumps(NESTED))
    branches[1]["routes"][0]["then"] = "ghost"
    _outer, inner = decisions_of(branches)
    assert inner.thens == [None, None]


def overlapping() -> list[Any]:
    branches = json.loads(json.dumps(NESTED))
    branches[0]["shared"][0]["start"] = "g"  # onto the route o2
    return branches


def test_span_problems_name_a_span_overlapping_a_route() -> None:
    assert folder_model.span_problems(decisions_of(overlapping())) == [
        "manifest.json: branches[0].shared[0]: shared span items[6]..items[8]"
        " overlaps the span items[6]..items[6] of branches[0].routes[1]"]


def write(tmp_path: Path, branches: list[Any]) -> Path:
    folder = tmp_path / "game"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps(
        {"schemaVersion": 1, "title": "Shared", "items": ITEMS,
         "branches": branches}), encoding="utf-8")
    return folder


def run(*argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, *argv], capture_output=True,
                          text=True, timeout=BOUND_S, cwd=REPO_ROOT)


def kinetic(*args: str) -> subprocess.CompletedProcess[str]:
    return run("-m", "kinetic_extract.kinetic_cli", *args)


def test_span_problems_are_the_validators_lines(tmp_path: Path) -> None:
    proc = run(str(VALIDATOR), str(write(tmp_path, overlapping())))
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert set(folder_model.span_problems(decisions_of(overlapping()))) \
        <= set(proc.stdout.splitlines())


@pytest.mark.parametrize("args", [
    ["report"], ["report", "--json"], ["routes"], ["routes", "--dot"],
    ["routes", "--json"], ["export"]])
def test_the_tools_run_on_shared_spans(tmp_path: Path,
                                       args: list[str]) -> None:
    folder = write(tmp_path, NESTED)
    proc = kinetic(args[0], str(folder), *args[1:])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Traceback" not in proc.stderr


def test_the_reach_walk_follows_a_then_into_its_span() -> None:
    """Play-all from the opening (`shown_by_play_all`): o1 first, its
    nested i1 reads `fall`, the enclosing decision's span; the span's end
    offers `inner` again while i2 is unplayed (docs/plan.md Phase 60 item
    9i2), o1 open again, so i2 joins at f, o1's end; then `outer` again
    for o2, which joins at j."""
    shown = folder_model.shown_by_play_all(ITEMS, decisions_of(NESTED))
    assert sorted(shown) == list(range(11))


def two_levels(p_end: str) -> tuple[list[Any], list[Any]]:
    """`d` off b: a (c..j, holding `m`), b2 at k (continuing, joining at
    m); the span `fail` at l ("return"). `m` off d inside a: p (e..p_end,
    holding `q`), t at i (continuing, joining at j). `q` off f inside p, a
    pure choice: r at g and s at h, both `then` `fail`, two levels out.
    With ``p_end`` "h" p ends with `q`'s region; "x" adds one more item to
    p after it, which shifts every later item on by one."""
    names = list("abcdefgh") + (["x"] if p_end == "x" else []) + list(
        "ijklmn")
    items = [text(n) for n in names]
    branches = [
        {"id": "d", "prompt": "?", "after": "b", "continuingRoute": "b2",
         "continueAt": "m",
         "routes": [route("a", "c", "j"), route("b2", "k", "k")],
         "shared": [{"id": "fail", "start": "l", "end": "l",
                     "result": "return"}]},
        {"id": "m", "prompt": "?", "after": "d", "continuingRoute": "t",
         "continueAt": "j",
         "routes": [route("p", "e", p_end), route("t", "i", "i")]},
        {"id": "q", "prompt": "?", "after": "f",
         "routes": [route("r", "g", "g", then="fail"),
                    route("s", "h", "h", then="fail")]},
    ]
    return items, branches


def test_the_reach_walk_offers_each_nested_decision_again_outwards() -> None:
    """r's span end offers `q` again for s; s's offers `m` (its pure
    `q` played through, its close past p's end), a open again, for t,
    which joins at j, a's end; then `d` for b2. Every item is shown."""
    items, branches = two_levels("h")
    shown = folder_model.shown_by_play_all(
        items, folder_model.resolve_decisions(items, branches))
    assert sorted(shown) == list(range(len(items)))


def test_the_reach_walk_closes_a_nested_pure_choice_inside_its_route() -> None:
    """With p going on past `q`'s region, s's span end closes `q` there
    (every route played), reading p's last item."""
    items, branches = two_levels("x")
    shown = folder_model.shown_by_play_all(
        items, folder_model.resolve_decisions(items, branches))
    assert sorted(shown) == list(range(len(items)))


def test_the_reach_walk_through_a_chain_of_menus() -> None:
    """`A` off b: a1 (c..k, holding `B`), a2 at l (then `S`), a3 at m
    (continuing, joining at p); the span `S` at n..o ("return"). `B` off
    d in a1: b1 (e..i, holding `C`; continuing, joining at k), b2 at j
    (then `S`). `C` off f in b1: c1 at g (then `S`), c2 at h (continuing,
    joining at i). Each nested decision is offered again, innermost
    first, so every item is shown."""
    items = [text(n) for n in "abcdefghijklmnopq"]
    branches = [
        {"id": "A", "prompt": "?", "after": "b", "continuingRoute": "a3",
         "continueAt": "p",
         "routes": [route("a1", "c", "k"), route("a2", "l", "l", then="S"),
                    route("a3", "m", "m")],
         "shared": [{"id": "S", "start": "n", "end": "o",
                     "result": "return"}]},
        {"id": "B", "prompt": "?", "after": "d", "continuingRoute": "b1",
         "continueAt": "k",
         "routes": [route("b1", "e", "i"), route("b2", "j", "j", then="S")]},
        {"id": "C", "prompt": "?", "after": "f", "continuingRoute": "c2",
         "continueAt": "i",
         "routes": [route("c1", "g", "g", then="S"), route("c2", "h", "h")]},
    ]
    shown = folder_model.shown_by_play_all(
        items, folder_model.resolve_decisions(items, branches))
    assert sorted(shown) == list(range(len(items)))


def test_the_reach_walk_closes_a_pure_choice_past_its_span() -> None:
    """A pure choice whose routes both read a span laid after them: each
    route's end goes into the span, its end re-offers the choice, and
    with every route played the close continues past the span."""
    branches = [{"id": "p", "prompt": "?", "after": "a",
                 "routes": [route("p1", "b", "b", then="tail"),
                            route("p2", "c", "c", then="tail")],
                 "shared": [{"id": "tail", "start": "e", "end": "f"}]}]
    shown = folder_model.shown_by_play_all(ITEMS, decisions_of(branches))
    assert sorted(shown) == [0, 1, 2, 4, 5] + list(range(6, 11))


# Spans that hold decisions (docs/plan.md Phase 61 item 12). `fork` off
# a: r1 at b and r2 at c going on to `scene`, r3 at d (continuing,
# joining at j); `scene` at e..i ("continue"). `inner` off f, inside
# `scene`: x at g, y at h (continuing, joining at i).
HOLDING: list[Any] = [
    {"id": "fork", "prompt": "?", "after": "a", "continuingRoute": "r3",
     "continueAt": "j",
     "routes": [route("r1", "b", "b", then="scene"),
                route("r2", "c", "c", then="scene"), route("r3", "d", "d")],
     "sharedHolding": [{"id": "scene", "start": "e", "end": "i",
                        "result": "continue"}]},
    {"id": "inner", "prompt": "?", "after": "f", "continuingRoute": "y",
     "continueAt": "i",
     "routes": [route("x", "g", "g"), route("y", "h", "h")]},
]


def holding() -> list[Any]:
    return json.loads(json.dumps(HOLDING))


def test_shared_holding_spans_resolve_after_shared_ones() -> None:
    """A decision's spans resolve `shared`'s first, then
    `sharedHolding`'s, each keeping its list and place for messages."""
    branches = holding()
    branches[0]["shared"] = [{"id": "coda", "start": "j", "end": "j"}]
    branches[0]["continueAt"] = "k"
    fork = decisions_of(branches)[0]
    assert [(s.id, s.where) for s in fork.shared] == [
        ("coda", "shared[0]"), ("scene", "sharedHolding[0]")]
    assert decisions_of(branches)[1].holder_span == 1


def test_a_span_encloses_the_decision_it_holds() -> None:
    fork, inner = decisions_of(HOLDING)
    assert (inner.parent, inner.holder_span) == (fork.index, 0)
    # `follows` still counts route spans only.
    assert inner.route_parent == -1
    assert (fork.parent, fork.holder_span) == (-1, -1)
    assert folder_model.holder_end(decisions_of(HOLDING), inner) == 8


def test_a_held_decision_leaving_its_span_is_dropped() -> None:
    branches = holding()
    branches[0]["sharedHolding"][0]["end"] = "g"  # y at h is outside it now
    branches[0]["continueAt"] = "j"
    assert [d.id for d in decisions_of(branches)] == ["fork"]


def test_the_reach_walk_plays_a_held_decision() -> None:
    """r1 reads `scene` and plays `inner`'s x and y; r2 reaches `scene`
    again (skipped through as read, `inner` passed as every route of it
    played); r3 joins at j."""
    shown = folder_model.shown_by_play_all(ITEMS, decisions_of(HOLDING))
    assert sorted(shown) == list(range(11))


def test_the_reach_walk_ends_a_span_at_a_held_join_past_it() -> None:
    """`inner` joins past `scene`'s end, which ends the span there; i, in
    `fork`'s region but in none of its routes or spans, is never shown."""
    branches = holding()
    branches[0]["sharedHolding"][0]["end"] = "h"
    branches[1]["continueAt"] = "j"
    shown = folder_model.shown_by_play_all(ITEMS, decisions_of(branches))
    assert sorted(shown) == [k for k in range(11) if k != 8]


def test_a_route_inside_a_span_reaches_an_enclosing_span() -> None:
    """x names `coda`, a span of `fork`, the decision holding `scene`;
    coda's end ("return") offers `inner` again first, `scene`'s lead open
    again, so y joins inside `scene`."""
    branches = holding()
    fork, inner = branches
    fork["routes"] = [route("r1", "b", "b", then="scene"),
                      route("r2", "c", "c")]
    fork["continuingRoute"] = "r2"
    fork["sharedHolding"] = [
        {"id": "scene", "start": "d", "end": "h", "result": "continue"},
        {"id": "coda", "start": "i", "end": "i", "result": "return"}]
    inner.update({"after": "e", "continueAt": "h",
                  "routes": [route("x", "f", "f", then="coda"),
                             route("y", "g", "g")]})
    decisions = decisions_of(branches)
    assert decisions[1].thens == [(0, 1), None]
    shown = folder_model.shown_by_play_all(ITEMS, decisions)
    assert sorted(shown) == list(range(11))


def test_a_span_goes_on_into_another() -> None:
    """`coda` names `scene` in its own `then`: r2 reads coda, then scene
    (inner played there), whose "continue" joins at j."""
    branches = holding()
    fork, inner = branches
    fork["routes"][1]["then"] = "coda"
    fork["sharedHolding"] = [
        {"id": "scene", "start": "e", "end": "h", "result": "continue"},
        {"id": "coda", "start": "i", "end": "i", "then": "scene"}]
    fork["routes"][0]["start"] = fork["routes"][0]["end"] = "b"
    inner["continueAt"] = "h"
    inner["routes"] = [route("x", "g", "g"), route("y", "h", "h")]
    # y at h ends `scene` with its join past it.
    inner["continueAt"] = "j"
    decisions = decisions_of(branches)
    assert decisions[0].span_thens == [None, (0, 0)]
    assert folder_model.span_chain(decisions, (0, 1)) == [(0, 1), (0, 0)]
    shown = folder_model.shown_by_play_all(ITEMS, decisions)
    assert sorted(shown) == list(range(11))


def test_a_then_leading_back_into_its_span_is_dropped() -> None:
    branches = holding()
    branches[1]["routes"][0]["then"] = "scene"
    decisions = decisions_of(branches)
    assert decisions[1].thens == [None, None]
    assert folder_model.then_loops(ITEMS, branches) == [
        (1, "routes", 0, "scene", "scene", "fork")]


@pytest.mark.parametrize("args", [
    ["report"], ["report", "--json"], ["routes"], ["routes", "--dot"],
    ["routes", "--json"], ["export"]])
def test_the_tools_run_on_spans_holding_decisions(tmp_path: Path,
                                                  args: list[str]) -> None:
    folder = write(tmp_path, HOLDING)
    proc = kinetic(args[0], str(folder), *args[1:])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Traceback" not in proc.stderr


def test_the_validator_finds_no_problem_or_unshown_item() -> None:
    from kinetic_extract import validate_content
    manifest = {"schemaVersion": 1, "items": ITEMS, "branches": HOLDING}
    assert validate_content.branches_problems(manifest) == []
    assert validate_content.shared_problems(manifest) == []
    assert validate_content.reach_warnings(manifest) == []


# Between-only spans (docs/content-format.md, "Branches", `between`;
# docs/plan.md Phase 63 item 3). `pick` off a, a pure choice: s1 at b,
# s2 at c (and s3 at d), each going on to `gap` at e..f, played only
# while another route is unplayed this pass; g..k follow the region.

def between(routes: int = 2, **span: Any) -> list[Any]:
    names = "bcd"[:routes]
    return [{"id": "pick", "prompt": "Which path first?", "after": "a",
             "routes": [route(f"s{n + 1}", at, at, then="gap")
                        for n, at in enumerate(names)],
             "shared": [{"id": "gap", "start": "e", "end": "f",
                         "between": True, **span}]}]


def test_a_between_span_resolves_on_a_pure_choice_only() -> None:
    (pick,) = decisions_of(between())
    assert [s.between for s in pick.shared] == [True]
    assert folder_model.between_span(decisions_of(between()), pick, 0)
    # With a `then` of its own, or with a join, it plays as any span.
    (pick,) = decisions_of(between(then="gap"))
    assert [s.between for s in pick.shared] == [False]
    branches = between()
    branches[0]["routes"][1].pop("then")
    branches[0].update(continuingRoute="s2", continueAt="g")
    (pick,) = decisions_of(branches)
    assert [s.between for s in pick.shared] == [False]
    # In `sharedHolding` it reads as an ordinary span too.
    branches = between()
    branches[0]["sharedHolding"] = branches[0].pop("shared")
    (pick,) = decisions_of(branches)
    assert [s.between for s in pick.shared] == [False]


@pytest.mark.parametrize("routes", [2, 3])
def test_the_reach_walk_plays_a_between_span(routes: int) -> None:
    """Play-all reads the span after each route but the last: every item
    shows, the span included."""
    branches = between(routes)
    shown = folder_model.shown_by_play_all(ITEMS, decisions_of(branches))
    assert sorted(shown) == [n for n in range(11)
                             if n < 1 + routes or n >= 4]


def test_the_reach_walk_skips_a_between_span_after_the_last_route() -> None:
    """Only the longer route s2 (c..d) going on to `gap`: play-all reads
    s1 first, then s2 last, whose end skips the span and closes the
    choice past it (the validator refuses the shape, but the walk is the
    player's)."""
    branches = between()
    branches[0]["routes"] = [route("s1", "b", "b"),
                             route("s2", "c", "d", then="gap")]
    shown = folder_model.shown_by_play_all(ITEMS, decisions_of(branches))
    assert sorted(shown) == [0, 1, 2, 3] + list(range(6, 11))
    # Without `between` the span plays after s2 too.
    del branches[0]["shared"][0]["between"]
    shown = folder_model.shown_by_play_all(ITEMS, decisions_of(branches))
    assert sorted(shown) == list(range(11))


def test_the_validator_passes_a_between_span() -> None:
    from kinetic_extract import validate_content
    manifest = {"schemaVersion": 1, "items": ITEMS, "branches": between(3)}
    assert validate_content.branches_problems(manifest) == []
    assert validate_content.shared_problems(manifest) == []
    assert validate_content.reach_warnings(manifest) == []


@pytest.mark.parametrize("args", [
    ["report"], ["report", "--json"], ["routes"], ["routes", "--dot"],
    ["routes", "--json"], ["export"]])
def test_the_tools_run_on_a_between_span(tmp_path: Path,
                                         args: list[str]) -> None:
    folder = write(tmp_path, between(3))
    proc = kinetic(args[0], str(folder), *args[1:])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Traceback" not in proc.stderr
