"""The values walk on a large program (docs/plan.md Phase 68 item 14c;
kinetic_extract.arrivals; docs/extracting.md, "Where the story comes to
the world").

The walk that works out the values the story brings to each way into a
world (kinetic_extract.arrivals) passes over each run of lines, labels
and `$` lines naming none of the values it follows, and with every
call walked together a `return` brings back each value a called label
may set as unknown from the start, instead of sending every caller on
again each time one more value turned unknown. Before, a world whose
scenes call labels from many places, reading many values, ran the walk
past its budget, and the world was kept as before (`... which the
story's flow does not reach`). The walk to the end is
test_values_walk_walks.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from test_hubs import branch, hub, route_texts, synthetic, texts

from kinetic_extract import arrivals as arrivals_mod
from kinetic_extract import hubs as hubs_mod
from kinetic_extract.flow import add_timeouts
from kinetic_extract.parser import parse_project


def library(books: int = 200, rooms: int = 6) -> str:
    """A town the story comes to from two platforms (the late train with
    a day gone and the stranger met), whose library's rooms each call
    every book, each book read once: as many values as books, and each
    book called from every room."""
    out = ['define e = Character("Eve")', "default day = 1",
           "default met = 0"]
    out += [f"default seen{k} = False" for k in range(books)]
    out += ["", "screen town():", "    vbox:",
            '        textbutton "Park" action Jump("park")',
            "        if not seen0:",
            '            textbutton "Library" action Jump("library")',
            '        textbutton "Sleep" action Jump("sleep")',
            "        if met == 2:",
            '            textbutton "Leave" action Jump("leave")', "",
            "label start:", '    e "Arrival."', "    menu:",
            '        "Come early":', "            $ day = 1",
            "            jump early", '        "Come late":',
            "            $ day = 3", "            $ met = 1",
            "            jump late", "",
            "label early:", '    e "Dawn on the platform."',
            "    jump town", "",
            "label late:", '    e "Dusk on the platform."',
            "    jump town", "",
            "label town:", "    call screen town", "",
            "label sleep:", "    $ day += 1", "    jump town", "",
            "label library:"]
    out += [f"    call room{r}" for r in range(rooms)]
    out += ["    jump town", ""]
    for r in range(rooms):
        out += [f"label room{r}:"]
        out += [f"    call book{k}" for k in range(books)]
        out += ["    return", ""]
    for k in range(books):
        out += [f"label book{k}:", f"    if not seen{k}:",
                f"        $ seen{k} = True",
                f'        e "Book {k}, read."', "    return", ""]
    out += ["label park:", "    if met == 0:", "        $ met = 1",
            '        e "A stranger on the bench."',
            "    elif met == 1 and day >= 2:", "        $ met = 2",
            '        e "The stranger again."', "    else:",
            '        e "Nobody."', "    jump town", "",
            "label leave:", '    e "Off we go."', "    return", ""]
    return "\n".join(out)


LIBRARY = library()
BOOKS = [f"Book {k}, read." for k in range(200)]


def test_a_world_behind_many_calls_plays_from_each_way_in(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, LIBRARY)
    record = hub(ledger)
    assert record.get("layout") == "days", record.get("kept")
    assert record["entries"] == 2
    (train,) = manifest["branches"]
    early, late = train["routes"]
    # Each platform plays the town from its own values: the early train
    # meets the stranger twice, a day passing between; the late one has
    # met him already. Each book is read once, the first time the
    # library is open.
    assert route_texts(manifest, early)[:3] == [
        "Dawn on the platform.", "A stranger on the bench.", BOOKS[0]]
    assert route_texts(manifest, late)[:2] == [
        "Dusk on the platform.", "The stranger again."]
    told = texts(manifest)
    assert told[0] == "Arrival." and told[-1] == "Off we go."
    for one in (early, late):
        read = route_texts(manifest, one)
        assert [t for t in read if t.startswith("Book ")] == BOOKS
    assert branch(manifest, train["id"]) is train


def _program(tmp_path: Path, script: str) -> object:
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    parses = parse_project(game, None)[0]
    add_timeouts(parses, None, None)
    return hubs_mod._program(parses, {}, None)


# Lines, labels and `$` lines between the values' changes, a label
# called from four places and more, and a menu: the walk passes over
# each run naming none of its values, and works out the same values as
# when it steps through every line.
RUNS = """\
define e = Character("Eve")
default day = 1
default met = 0
default coins = 0

label start:
    e "One."
    e "Two."
    $ coins = 3
    call shop
    e "Three."
    call shop
    call shop
    call shop
    call shop
    menu:
        "Rest":
            $ day += 1
            e "Asleep."
        "Walk":
            $ met = 1
            e "A walk."
    e "Four."
    jump end

label shop:
    e "The shop."
    $ unrelated = 7
    if coins > 2:
        $ coins -= 1
    e "Thanks."
    return

label end:
    e "Done."
    return
"""


@pytest.mark.parametrize("each_call", [True, False])
def test_runs_passed_over_change_no_value(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        each_call: bool) -> None:
    if not each_call:
        monkeypatch.setattr(arrivals_mod, "CALLS_WORK_MAX", 0)
    prog = _program(tmp_path, RUNS)
    names = {"day", "met", "coins"}
    fast = arrivals_mod.Arrivals(prog, names).state
    prog._arrivals_program = None
    monkeypatch.setattr(arrivals_mod._Program, "plain",
                        lambda self, n, names: False)
    slow = arrivals_mod.Arrivals(prog, names).state
    assert not all(s is None for s in fast)
    assert fast == slow


def test_calls_walked_together_bring_back_what_they_may_set_unknown(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Every call walked together (a story too large for each on its
    # own): after a call, a value any called label may set is unknown,
    # one no called label sets keeps the caller's.
    monkeypatch.setattr(arrivals_mod, "CALLS_WORK_MAX", 0)
    prog = _program(tmp_path, RUNS)
    walk = arrivals_mod.Arrivals(prog, {"day", "met", "coins"})
    assert not walk.gave_up
    program = walk.program
    after = next(n for n, op in enumerate(program.ops)
                 if op.kind == "emit" and op.event is not None
                 and op.event.text == "Three.")
    state = walk.at_op(after)
    assert state["coins"] is hubs_mod.UNKNOWN
    assert state["day"] == 1 and state["met"] == 0
