"""Literal screen hubs (docs/plan.md Phase 68 item 7; kinetic_extract.hubs).

A label holding `call screen S` (or `show screen S` and a pause) whose
buttons jump, call or return literals, with their `if`, `showif` and
`sensitive` tests, is read for the reader state by state and laid out as
ordinary story: a closed visit-all set in rounds of pure choices, or in
one order when its lines depend on the order; any other hub as one
decision per state that moves the story on, states that play the same
thing joined. Visits that move nothing are dropped by kind (`refusal`,
`empty visit`, `repeat`), an order-aware branch the one order skips as
`other order`. Each case converts a free-roam fixture or a synthetic
project end to end and reads the manifest and the build ledger; the
walks to the end are test_hub_walks.py.
"""

from __future__ import annotations

import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import pytest

from helpers import REPO_ROOT
from kinetic_extract import coverage
from kinetic_extract.cli import main as cli_main

FIXTURES = REPO_ROOT / "fixtures" / "free_roam"


def convert(project: Path, out: Path) -> tuple[dict, dict]:
    with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
        assert cli_main([str(project), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return manifest, ledger


def fixture(name: str, tmp_path: Path) -> tuple[dict, dict]:
    return convert(FIXTURES / name, tmp_path / "out")


def synthetic(tmp_path: Path, script: str) -> tuple[dict, dict]:
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    return convert(game.parent, tmp_path / "out")


def texts(manifest: dict, start: str | None = None,
          end: str | None = None) -> list[str]:
    """The lines from item ``start`` to ``end`` (the whole story by
    default), in the manifest's order."""
    ids = [i["id"] for i in manifest["items"]]
    low = ids.index(start) if start else 0
    high = ids.index(end) if end else len(ids) - 1
    return [i["text"] for i in manifest["items"][low:high + 1]
            if i.get("text")]


def branch(manifest: dict, branch_id: str) -> dict:
    return next(b for b in manifest["branches"] if b["id"] == branch_id)


def labels(b: dict) -> list[str]:
    return [r["label"] for r in b["routes"]]


def route_texts(manifest: dict, route: dict) -> list[str]:
    return texts(manifest, route["start"], route["end"])


def shared_texts(manifest: dict, span_id: str) -> list[str]:
    for b in manifest["branches"]:
        for span in b.get("shared", []):
            if span["id"] == span_id:
                return texts(manifest, span["start"], span["end"])
    raise AssertionError(span_id)


def hub(ledger: dict) -> dict:
    (record,) = ledger["hubs"]
    return record


def nested(manifest: dict, route: dict) -> list[dict]:
    """The decisions whose `after` item lies within ``route``."""
    ids = [i["id"] for i in manifest["items"]]
    low, high = ids.index(route["start"]), ids.index(route["end"])
    return [b for b in manifest["branches"]
            if low <= ids.index(b["after"]) <= high]


def test_other_order_is_a_dropped_kind() -> None:
    assert coverage.OTHER_ORDER == "other order"
    assert coverage.OTHER_ORDER in coverage.DROPPED_KINDS


def test_map_screen_is_one_round_then_its_exit(tmp_path: Path) -> None:
    manifest, ledger = fixture("map_screen", tmp_path)
    (only,) = manifest["branches"]
    assert only["id"] == "hub-town-50-r1"
    # The image button with no text takes its scene's name; "Wait a
    # while" leads only back to the map and is no route.
    assert labels(only) == ["bakery", "Library", "Harbour"]
    assert all(r["result"] == "ending" for r in only["routes"])
    # The lighthouse follows the round, read once, and the story ends.
    ids = [i["id"] for i in manifest["items"]]
    assert ids.index("bg-lighthouse-010") == len(ids) - 3
    assert ids.index(only["routes"][-1]["end"]) < ids.index(
        "bg-lighthouse-010")
    record = hub(ledger)
    assert (record["layout"], record["rounds"], record["decisions"]) == (
        "rounds", 1, 1)
    assert record["dropped"] == []
    # The screen and its `_return` chain are answered, not reported.
    assert not [r for r in ledger["report"]
                if r["source"] in ("game/script.rpy:50",
                                   "game/script.rpy:51")]
    assert ledger["walk"]["labelsUnreached"] == []
    assert ledger["walk"]["linesUnreached"] == 0


def test_closed_room_in_rounds_with_its_card_menu(tmp_path: Path) -> None:
    manifest, ledger = fixture("closed_room", tmp_path)
    one = branch(manifest, "hub-cabin_room-42-r1")
    two = branch(manifest, "hub-cabin_room-42-r2")
    assert labels(one) == ["Read the book", "Play cards with Oona",
                           "Fix the radio"]
    # Round 2 offers the second scenes: the radio has none.
    assert labels(two) == ["Read the book", "Play cards with Oona"]
    book_1, cards_1, _radio = one["routes"]
    book_2, cards_2 = two["routes"]
    assert route_texts(manifest, book_1)[0].startswith("A sea story")
    assert route_texts(manifest, book_2)[0].startswith("Chapter two")
    # The menu inside the first card game stays a decision; the second
    # game's test on it follows it.
    (menu,) = nested(manifest, cards_1)
    assert labels(menu) == ["Let her win", "Play to win"]
    (chain,) = nested(manifest, cards_2)
    assert chain["follows"] == menu["id"]
    # The door refuses until the exit opens: dropped as refusals.
    assert ledger["coverage"]["droppedBy"] == {"refusal": 3}
    record = hub(ledger)
    assert (record["layout"], record["rounds"]) == ("rounds", 2)
    assert {d["kind"] for d in record["dropped"]} == {"refusal"}
    # The storm ends after the last round.
    assert manifest["items"][-2]["id"].startswith("bg-morning-")


def test_visit_all_in_one_order_drops_the_other_order(
        tmp_path: Path) -> None:
    manifest, ledger = fixture("visit_all", tmp_path)
    assert manifest.get("branches", []) == []
    lines = texts(manifest)
    # Screen order, Ida, Rowan, Sefa; each order-aware line takes the
    # branch that order gives.
    assert lines.index("You're the first person all night to come over "
                       "here.") < lines.index(
        "There you are. I saw you doing the rounds.") < lines.index(
        "Saved the quiet corner for last?")
    assert "Ida said not to believe a word." in lines
    assert "You've heard the others' news, then. Mine's just this tune." \
        in lines
    cov = ledger["coverage"]
    assert cov["droppedBy"] == {"other order": 4}
    record = hub(ledger)
    assert record["layout"] == "order"
    assert sorted(d["line"] for d in record["dropped"]) == [
        f"game/script.rpy:{n}" for n in (51, 55, 63, 77)]


def test_job_board_pool_one_decision_per_slot(tmp_path: Path) -> None:
    manifest, ledger = fixture("job_board", tmp_path)
    jobs = ["Courier run", "Kitchen shift", "Garden work"]
    missed_line = {
        "Courier run": "Somebody else took the courier run",
        "Kitchen shift": "Cook was asking after you",
        "Garden work": "That goose has been asking after you.",
    }
    day_1 = branch(manifest, "hub-board-41-1")
    assert labels(day_1) == jobs
    for route in day_1["routes"]:
        (day_2,) = nested(manifest, route)
        # The options are the jobs not yet picked.
        assert labels(day_2) == [j for j in jobs if j != route["label"]]
        for second in day_2["routes"]:
            (missed,) = set(jobs) - {route["label"], second["label"]}
            payday = shared_texts(manifest, second["then"])
            # The payday line follows the two picks.
            assert any(t.startswith(missed_line[missed]) for t in payday)
            assert not any(t.startswith(missed_line[j]) for t in payday
                           for j in jobs if j != missed)
            assert payday[-1] == "Rent paid. Just."
    assert hub(ledger)["layout"] == "tree"
    assert ledger["coverage"]["droppedBy"] == {}


def test_fight_loop_state_machine_and_its_ways_out(tmp_path: Path) -> None:
    manifest, ledger = fixture("fight_loop", tmp_path)
    at_0 = branch(manifest, "hub-spar-29-1")
    punch_0, give_up_0 = at_0["routes"]
    (at_1,) = [b for b in nested(manifest, punch_0)
               if b["id"] == "hub-spar-29-2"]
    punch_1, give_up_1 = at_1["routes"]
    (at_2,) = [b for b in nested(manifest, punch_1)
               if b["id"] == "hub-spar-29-3"]
    punch_2, give_up_2 = at_2["routes"]
    assert [labels(b) for b in (at_0, at_1, at_2)] == [
        ["Punch", "Give up"]] * 3
    assert len(manifest["branches"]) == 3
    # Giving up at no hits.
    assert route_texts(manifest, give_up_0) == [
        "Not one swing? Come back when you mean it.",
        "Not today. My hands shake anyway."]
    # Giving up at two hits plays what giving up at one does: joined.
    assert give_up_1["then"] == give_up_2["then"]
    assert shared_texts(manifest, give_up_1["then"]) == [
        "You landed some. Come back when you can finish it.",
        "Not today. My hands shake anyway."]
    # The third hit wins; the locker line follows that way out.
    won = route_texts(manifest, punch_2)
    assert won[-1].startswith("A pass.")
    assert hub(ledger)["tracked"] == ["hits", "passed"]


def test_empty_visits_dropped_by_kind(tmp_path: Path) -> None:
    manifest, ledger = fixture("empty_visits", tmp_path)
    assert manifest.get("branches", []) == []
    cov = ledger["coverage"]
    assert cov["droppedBy"] == {"empty visit": 3, "refusal": 2}
    kinds = {d["line"]: d["kind"] for d in hub(ledger)["dropped"]}
    assert kinds == {
        "game/script.rpy:47": "empty visit",
        "game/script.rpy:60": "empty visit",
        "game/script.rpy:66": "empty visit",
        "game/script.rpy:58": "refusal",
        "game/script.rpy:73": "refusal"}


ROOM = """\
define r = Character("Reader")
default a_seen = 0
default b_seen = False

screen room():
    vbox:
        if a_seen < 2:
            textbutton "Shelf" action Jump("shelf")
        if not b_seen:
            textbutton "Window" action Jump("window")
        textbutton "Leave" action Jump("outside") sensitive (a_seen == 2 and b_seen)

label start:
    r "A small room."
    jump room_hub

label room_hub:
    call screen room

label shelf:
    $ a_seen += 1
    if a_seen == 1:
        r "The first shelf."
    else:
        r "The second shelf."
    jump room_hub

label window:
    r "Rain on the window."
    {window_extra}
    $ b_seen = True
    jump room_hub

label outside:
    r "Out at last."
    return
"""


def test_room_in_rounds_a_round_of_one_has_no_choice(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, ROOM.format(window_extra=""))
    (one,) = manifest["branches"]
    assert labels(one) == ["Shelf", "Window"]
    # Round 2 holds the shelf alone: read with no choice, then the exit.
    lines = texts(manifest)
    assert lines[-2:] == ["The second shelf.", "Out at last."]
    record = hub(ledger)
    assert (record["layout"], record["rounds"]) == ("rounds", 1)


def test_room_with_an_order_aware_line_in_one_order(tmp_path: Path) -> None:
    script = ROOM.format(window_extra=(
        'if a_seen == 0:\n        r "Nothing read yet."'))
    manifest, ledger = synthetic(tmp_path, script)
    assert manifest.get("branches", []) == []
    # Screen order, round by round: shelf, window, shelf; the window's
    # line about the shelf takes the branch that order gives.
    assert texts(manifest) == ["A small room.", "The first shelf.",
                               "Rain on the window.", "The second shelf.",
                               "Out at last."]
    record = hub(ledger)
    assert record["layout"] == "order"
    assert [d["kind"] for d in record["dropped"]] == ["other order"]
    assert ledger["coverage"]["droppedBy"] == {"other order": 1}


def test_a_countdown_on_the_hub_is_a_time_out_route(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, """\
define e = Character("Eve")
default late_label = "too_late"
default asked = False

screen pick():
    timer 5.0 action Jump(late_label)
    vbox:
        if not asked:
            textbutton "Ask" action Jump("ask")
        textbutton "Open the door" action Jump("door")

label start:
    e "The guard is coming."
    jump hall

label hall:
    call screen pick

label ask:
    e "Under the mat."
    $ asked = True
    jump hall

label door:
    e "The door opens."
    return

label too_late:
    e "Too late."
    return
""")
    # Played by story day (Phase 68 item 9): asking moves the story on
    # and leaves every way out as it was, so it is read first; the ways
    # out, the time-out among them, are one decision.
    assert texts(manifest)[:2] == ["The guard is coming.", "Under the mat."]
    ways = branch(manifest, "hub-hall-17")
    assert labels(ways) == ["Open the door", "(Let the time run out)"]
    assert route_texts(manifest, ways["routes"][1]) == ["Too late."]
    assert hub(ledger)["layout"] == "days"
    assert len(ledger["timedChoices"]) == 1


def test_a_hub_it_cannot_read_stays_as_before(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, """\
define e = Character("Eve")
default pick = "a"

screen pick_one():
    vbox:
        textbutton "A" action Return(pick)
        textbutton "B" action Jump("b")

label start:
    e "Start."
    jump hall

label hall:
    call screen pick_one
    if _return == "a":
        e "Picked A."
    jump hall

label b:
    e "Picked B."
    return
""")
    record = hub(ledger)
    assert "Return of a computed value" in record["kept"]
    assert "layout" not in record
    # The walk reads the screen's targets in a row, as before.
    assert "Picked B." in texts(manifest)


# ladder, grind and parallel_chains are played by story day (Phase 68
# item 9, test_simulation.py); switches once per version (item 10,
# test_versions.py).
@pytest.mark.parametrize("name", ["minigame"])
def test_other_fixtures_hubs_are_kept_with_a_reason(
        name: str, tmp_path: Path) -> None:
    _manifest, ledger = fixture(name, tmp_path)
    for record in ledger["hubs"]:
        assert record["kept"]


def test_a_menu_a_later_test_reads_is_not_copied_twice(
        tmp_path: Path) -> None:
    # Job A's menu would be read on the day-1 and the day-2 paths, and
    # payday's test on its pick can follow only one: kept as before.
    _manifest, ledger = synthetic(tmp_path, """\
define q = Character("Quill")
default day = 1
default did_a = False
default did_b = False
default did_c = False
default liked = False

screen board():
    vbox:
        if not did_a:
            textbutton "A" action Jump("job_a")
        if not did_b:
            textbutton "B" action Jump("job_b")
        if not did_c:
            textbutton "C" action Jump("job_c")

label start:
    q "Two days."
    jump board_hub

label board_hub:
    call screen board

label job_a:
    q "Job A."
    menu:
        "Like it":
            $ liked = True
        "Hate it":
            $ liked = False
    $ did_a = True
    jump next_day

label job_b:
    q "Job B."
    $ did_b = True
    jump next_day

label job_c:
    q "Job C."
    $ did_c = True
    jump next_day

label next_day:
    $ day += 1
    if day <= 2:
        jump board_hub
    jump payday

label payday:
    if liked:
        q "I liked A."
    else:
        q "No liking."
    if not did_a:
        q "Missed A."
    elif not did_b:
        q "Missed B."
    else:
        q "Missed C."
    return
""")
    record = hub(ledger)
    assert record["kept"] == (
        "the menu at game/script.rpy:26, whose pick a later test reads, "
        "would be read on more than one path")
