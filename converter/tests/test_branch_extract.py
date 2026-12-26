"""`menu:` -> `branches` extraction (docs/plan.md Phase 13; Phase 60
item 4 for choices that jump and the joins the walk proves).

Golden-fixture assertions cover the detected decisions (after, route
spans, results, the continuing route and `continueAt`); parse/timeline
units cover the shapes (a nested menu, a jump or an unknown statement in a
block, a conditional choice, an empty choice, a menu nothing precedes);
the CLI check covers the ledger notes, the summary line, and validation
of the detected output with tools/validate_content.py. Synthetic projects
for each kind of jump menu are in test_jump_menus.py.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from helpers import DEMO_HOOK, encoded_tracks, mask_tracks
from kinetic_extract import cli as cli_module
from kinetic_extract.cli import main as cli_main
from kinetic_extract.parser import parse_file
from kinetic_extract.timeline import build_timeline

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE = REPO_ROOT / "fixtures" / "renpy_demo"
GOLDEN = Path(__file__).parent / "data" / "renpy_demo.manifest.json"


def extract(tmp_path: Path) -> dict:
    rc = cli_main([str(FIXTURE), str(tmp_path),
                   "--statement-hook", DEMO_HOOK])
    assert rc == 0
    return json.loads((tmp_path / "manifest.json").read_text("utf-8"))


def load_ledger(tmp_path: Path) -> dict:
    return json.loads((tmp_path / "build-ledger.json").read_text("utf-8"))


# --- golden fixture: the detected decision ---------------------------------

def test_golden_manifest_carries_the_decision(tmp_path: Path) -> None:
    manifest = extract(tmp_path)
    encoded = encoded_tracks(manifest, load_ledger(tmp_path))
    assert mask_tracks(manifest, encoded) == mask_tracks(
        json.loads(GOLDEN.read_text("utf-8")), encoded)
    branches = manifest["branches"]
    assert len(branches) == 28
    decision = branches[0]
    ids = [i["id"] for i in manifest["items"]]
    assert decision["id"] == "menu-start-47"
    assert decision["id"] not in ids
    assert decision["prompt"] == "The evening is yours to spend."
    # The yard's `hide` before the menu leaves black, which the menu
    # shows over (docs/plan.md Phase 65 item 4).
    assert decision["after"] == "black-008"
    routes = decision["routes"]
    assert [(r["label"], r["start"], r["end"]) for r in routes] == [
        ("Warm the room again", "bg-room-009", "line-010"),
        ("Walk the garden path", "bg-yard-011", "line-012"),
    ]
    for route in routes:
        assert route["result"] == "continue"
        assert ids.index(route["start"]) <= ids.index(route["end"])
        assert ids.index(route["start"]) > ids.index(decision["after"])
    # Both choices fall through to the line after the menu: the walk's
    # join, so the last is the continuing route (Phase 60 item 4).
    assert decision["continuingRoute"] == "Walk-the-garden-path-2"
    assert decision["continueAt"] == "line-013"
    # The route spans tile the region: block two starts right after the
    # last item of block one, and nothing else was attributed.
    assert ids.index(routes[1]["start"]) == ids.index(routes[0]["end"]) + 1
    # The second menu's first choice jumps straight to label inside, where
    # the second choice's path goes too: its route is its choice text.
    second = branches[1]
    assert (second["id"], second["after"]) == ("menu-start-63", "line-013")
    assert [(r["label"], r["start"], r["end"], r["result"])
            for r in second["routes"]] == [
        ("Go back inside", "line-014", "line-014", "continue"),
        ("Stay under the stars", "line-015", "line-015", "continue")]
    assert manifest["items"][13]["text"] == "Go back inside"
    assert second["continuingRoute"] == "Stay-under-the-stars-2"
    assert second["continueAt"] == "bg-room-016"
    # The nightcap (Phase 60 item 9): a menu whose choices jump to a
    # shared label, the empty first choice its text, the refusal a
    # "return" through the lead-in; an `if` chain on its choice that
    # follows it; a counter chain labelled by ranges.
    drink, chain, counter = branches[2:5]
    assert (drink["id"], drink["after"]) == ("menu-ask_drink-98",
                                             "bg-room-024")
    assert [(r["label"], r["start"], r["end"], r["result"])
            for r in drink["routes"]] == [
        ("Tea, please", "line-025", "line-025", "continue"),
        ("Cocoa", "line-026", "line-026", "continue"),
        ("Not yet", "line-027", "line-027", "return")]
    assert (drink["continuingRoute"], drink["continueAt"]) == (
        "Cocoa-2", "line-028")
    assert (chain["follows"], chain["after"]) == ("menu-ask_drink-98",
                                                  "line-028")
    assert [(r["label"], r["when"]) for r in chain["routes"]] == [
        ("If you chose: Tea, please", ["Tea-please-1"]),
        ("If you chose: Cocoa", ["Cocoa-2"])]
    assert chain["continueAt"] == "line-031"
    assert "follows" not in counter
    assert [r["label"] for r in counter["routes"]] == [
        "warmth 2 or more", "warmth exactly 1", "warmth under 1"]
    assert counter["continueAt"] == "candle-035"
    # The noise in the night (Phase 60 item 9j): `spilled`, which the
    # outer choice "Call out from bed" and the nested "Feel for the light
    # switch" both reach before the routes meet at `morning`, is laid out
    # once, a shared span of the outer menu that rejoins the story there.
    nested, outer = branches[5:7]
    assert (outer["id"], outer["after"]) == ("menu-night_noise-160",
                                             "black-037")
    assert [(r["label"], r["start"], r["end"], r.get("then"))
            for r in outer["routes"]] == [
        ("Creep down the stairs", "line-038", "line-041", None),
        ("Call out from bed", "line-042", "line-042", "shared-spilled"),
        ("Pull the blanket over your head", "line-043", "line-043", None)]
    assert outer["shared"] == [{"id": "shared-spilled", "start": "line-044",
                                "end": "line-045", "result": "continue"}]
    assert (outer["continuingRoute"], outer["continueAt"]) == (
        "Pull-the-blanket-over-your-head-3", "bg-room-046")
    assert (nested["id"], nested["after"]) == ("menu-night_noise-163",
                                               "line-038")
    assert [(r["label"], r["start"], r["end"], r.get("then"))
            for r in nested["routes"]] == [
        ("Feel for the light switch", "line-039", "line-039",
         "shared-spilled"),
        ("Wait for your eyes to adjust", "line-040", "line-041", None)]
    assert nested["continueAt"] == "bg-room-046"
    # The day (Phase 61 item 16): a "which path to follow first" menu, a
    # pure choice whose routes are the two rooms; a choice made on a
    # screen of picture buttons, staying in a "return" route; menus nested
    # in a choice, set `supper` on every way, and the chain on it follows
    # the outer menu through the inner one; and a cross-linked cluster
    # whose orchard holds a menu of its own.
    first, walk, room, supper, chain, lane, orchard, night = branches[7:15]
    assert (first["id"], first["after"]) == ("menu-day_begins-241",
                                             "lantern-050")
    assert [(r["label"], r["start"], r["end"], r["result"])
            for r in first["routes"]] == [
        ("The kitchen", "bg-room-051", "line-052", "ending"),
        ("The garden", "bg-yard-053", "line-054", "ending")]
    assert "continuingRoute" not in first
    assert ids[ids.index("line-054") + 1] == "bg-room-055"
    assert (walk["id"], walk["after"]) == ("screen-pick_walk-274", "line-056")
    assert [(r["label"], r["result"], "picture" in r)
            for r in walk["routes"]] == [
        ("Down to the lake", "continue", True),
        ("Into the woods", "continue", True),
        ("Stay in", "return", False)]
    assert [manifest["items"][ids.index(r["start"])]["text"]
            for r in walk["routes"][:2]] == [
        "The lake, then. The water lies flat and bright.",
        "The woods, then. Pine needles soften every step."]
    assert (room["after"], supper["after"]) == ("line-063", "line-061")
    assert chain["follows"] == supper["id"]
    assert [r["when"] for r in chain["routes"]] == [
        ["Outside-under-the-pear-tree-1"],
        [["Inside-2", room["id"], "The-kitchen-table-1"]],
        [["Inside-2", room["id"], "By-the-window-2"]]]
    assert (night["id"], night["after"]) == ("menu-night_walk-311",
                                             "black-072")
    assert night["sharedHolding"] == [{
        "id": "shared-orchard", "start": "line-077", "end": "line-079",
        "result": "continue"}]
    assert night["shared"] == [{"id": "shared-porch", "start": "line-080",
                                "end": "line-080", "result": "continue"}]
    assert (orchard["after"], lane["after"]) == ("line-077", "line-073")
    assert [r.get("then") for r in lane["routes"]] == [
        "shared-orchard", "shared-porch"]
    assert [r.get("then") for r in orchard["routes"]] == [
        None, "shared-porch"]
    assert [r.get("then") for r in night["routes"]] == [
        None, "shared-orchard"]
    # The next day (Phase 63 item 12): a "which path to follow first"
    # menu whose chains play a scene between the storylines, laid out once
    # as a between-only span, the baker's storyline holding a menu whose
    # ways both fall through to its chain; and a screen choice of
    # full-canvas image buttons whose routes open with a confirmation,
    # "Choose again" going back to the screen.
    baker, visit, fish, flower, stalls = branches[15:20]
    assert (visit["id"], visit["after"]) == ("menu-next_day-370",
                                             "bg-yard-082")
    assert [(r["label"], r["start"], r["end"], r["result"], r.get("then"))
            for r in visit["routes"]] == [
        ("The baker", "bg-room-083", "line-085", "ending", "shared-between"),
        ("The potter", "bg-yard-086", "line-087", "ending",
         "shared-between")]
    assert visit["shared"] == [{"id": "shared-between", "start": "black-088",
                                "end": "black-088", "result": "ending",
                                "between": True}]
    assert "continuingRoute" not in visit
    assert ids[ids.index("black-088") + 1] == "bg-yard-089"
    assert (baker["id"], baker["after"]) == ("menu-baker-382", "bg-room-083")
    assert [(r["label"], r["result"]) for r in baker["routes"]] == [
        ("Ask for a second loaf", "continue"),
        ("Thank him and go", "continue")]
    assert baker["continueAt"] == "bg-yard-089"
    assert (stalls["id"], stalls["after"]) == ("screen-pick_stall-414",
                                               "line-090")
    assert [(r["label"], r["result"], "picture" in r)
            for r in stalls["routes"]] == [
        ("The fish stall", "continue", True),
        ("The flower stall", "continue", True)]
    for confirm, after, back in ((fish, "line-091", "line-093"),
                                 (flower, "line-095", "line-097")):
        assert confirm["after"] == after
        assert [(r["label"], r["start"], r["result"], r.get("returnTo"))
                for r in confirm["routes"]] == [
            ("Go on", ids[ids.index(after) + 1], "continue", None),
            ("Choose again", back, "return", stalls["id"])]


def test_detected_choice_flow_stays_in_the_item_array() -> None:
    """A detected menu's items are ordinary items in flow order."""
    manifest = json.loads(GOLDEN.read_text("utf-8"))
    texts = [i.get("text") for i in manifest["items"]]
    assert "The fire crackles as the room warms." in texts
    assert "Somewhere past the hedge, water runs." in texts
    # Flow after the menu continues as ordinary items.
    assert "The night settles over the house." in texts


def test_ledger_notes_every_menu(tmp_path: Path) -> None:
    extract(tmp_path)
    ledger = load_ledger(tmp_path)
    notes = ledger["branchDetection"]
    detected = [n for n in notes if n["result"] == "detected"]
    skipped = [n for n in notes if n["result"] == "skipped"]
    assert len(detected) == 28
    assert [n["source"] for n in detected] == [
        "game/script.rpy:47", "game/script.rpy:63", "game/script.rpy:98",
        "game/script.rpy:113", "game/script.rpy:118", "game/script.rpy:160",
        "game/script.rpy:163", "game/script.rpy:241", "game/script.rpy:274",
        "game/script.rpy:285", "game/script.rpy:291", "game/script.rpy:300",
        "game/script.rpy:311", "game/script.rpy:319", "game/script.rpy:327",
        "game/script.rpy:370", "game/script.rpy:382", "game/script.rpy:416",
        "game/script.rpy:424", "game/script.rpy:414", "game/script.rpy:493",
        "game/script.rpy:531", "game/script.rpy:555", "game/script.rpy:563",
        "game/script.rpy:565", "game/script.rpy:573", "game/script.rpy:768",
        "game/script.rpy:792"]
    # The `if` chains that end the follow-first menus' storylines go
    # (Phase 61 item 10).
    assert [(n["source"], n["reason"].split(", a 'which")[0])
            for n in skipped] == [
        ("game/script.rpy:254",
         "ends a storyline of the menu at game/script.rpy:241"),
        ("game/script.rpy:263",
         "ends a storyline of the menu at game/script.rpy:241"),
        ("game/script.rpy:388",
         "ends a storyline of the menu at game/script.rpy:370"),
        ("game/script.rpy:400",
         "ends a storyline of the menu at game/script.rpy:370"),
        ("game/script.rpy:504",
         "ends a storyline of the menu at game/script.rpy:493"),
        ("game/script.rpy:511",
         "ends a storyline of the menu at game/script.rpy:493"),
        ("game/script.rpy:542",
         "ends a storyline of the menu at game/script.rpy:531"),
        ("game/script.rpy:549",
         "ends a storyline of the menu at game/script.rpy:531"),
        # The chain straight after a menu (Phase 69 item 6).
        ("game/script.rpy:776",
         "no decision of its own: nothing is said between it and the menu "
         "at game/script.rpy:768, each of whose choices goes on through the "
         "arm its value takes")]
    assert detected[0]["note"] == (
        "decision menu-start-47: 2 routes: 'Warm the room again' continue "
        "(reaches the join at game/script.rpy:59); 'Walk the garden path' "
        "continue (reaches the join at game/script.rpy:59); "
        "continuingRoute Walk-the-garden-path-2, continueAt line-013")
    assert "reaches the join at game/script.rpy:73" in detected[1]["note"]
    assert ("'Not yet' return (jumps back to the menu through its lead-in "
            "at game/script.rpy:97)") in detected[2]["note"]
    # The nightcap's chain (Phase 60 item 9b): its absent `else` is left
    # out, so 2 routes, and "Not yet", which sets nothing, keeps the value
    # the reset in label flow gives.
    assert detected[3]["note"].startswith(
        "decision if-nightcap-113: 2 routes: 'If you chose: Tea, please'")
    assert "kind follows" in detected[3]["note"]
    assert ('the choices there that set nothing start as "" from the '
            "reset at game/script.rpy:94") in detected[3]["note"]
    assert detected[4]["note"].startswith(
        "decision if-nightcap-118: 3 routes:")
    assert "start as" not in detected[4]["note"]
    assert "kind ranges" in detected[4]["note"]
    assert ("'Call out from bed' continue (goes on to the shared span at "
            "game/script.rpy:178, which for this decision reaches the join "
            "at game/script.rpy:183)") in detected[5]["note"]
    assert ("shared span shared-spilled (reaches the join at "
            "game/script.rpy:183; the content at game/script.rpy:178, laid "
            "out once)") in detected[5]["note"]
    assert ("Feel-for-the-light-switch-1 then shared-spilled"
            in detected[6]["note"])
    assert "a 'which path to follow first' menu" in detected[7]["note"]
    assert "a choice made on screen afternoon_walk" in detected[8]["note"]
    assert ("through the choices of menu-pick_walk-291 inside its routes"
            in detected[11]["note"])
    assert ("shared span shared-orchard (reaches the join at "
            "game/script.rpy:341; the content at game/script.rpy:325, laid "
            "out once, holding decisions)") in detected[12]["note"]
    assert ("shared span shared-between (plays between one storyline and "
            "the next, never after the last, between: true"
            in detected[15]["note"])
    assert ("'Choose again' return (goes back to the choice at "
            "game/script.rpy:414 through its lead-in at game/script.rpy:413);"
            " Choose-again-2 goes back to screen-pick_stall-414"
            in detected[17]["note"])
    assert ("a choice made on screen market_stalls"
            in detected[19]["note"])
    reasons = [r["reason"] for r in ledger["report"]]
    assert not any("menu unsupported" in r for r in reasons)


def test_the_evening_joins_and_ways_back(tmp_path: Path) -> None:
    """The evening (Phase 64 item 15): a "which path to follow first"
    menu whose join opens with a sound (item 1), one whose join opens
    with a decision (item 2), and a choice of songs whose confirmations
    go back, the waltz's with a line of its own, the march's as filler
    (items 3 and 4)."""
    manifest = extract(tmp_path)
    ledger = load_ledger(tmp_path)
    by_id = {d["id"]: d for d in manifest["branches"]}
    items = {i["id"]: i for i in manifest["items"]}
    first = {f["decision"]: f for f in ledger["followFirst"]}
    # The clock or the cat first: the join, `supper_bell`, opens with
    # the bell before its picture; the bell rings on the join's item.
    jobs = by_id["menu-evening-493"]
    assert [(r["label"], r["result"]) for r in jobs["routes"]] == [
        ("Wind the clock", "ending"), ("Feed the cat", "ending")]
    assert (first["menu-evening-493"]["join"],
            first["menu-evening-493"]["joinItem"]) == (
        "supper_bell", "bg-room-104")
    assert items["bg-room-104"]["audio"] == {
        "sfx": [{"track": "chime", "channel": "sound"}]}
    # Who washes up first: the join, `after_dishes`, is a menu; the pure
    # choice closes into it, through the converter's lead line.
    sink = first["menu-supper_bell-531"]
    assert (sink["join"], sink["joinItem"]) == ("after_dishes", "line-111")
    assert by_id["menu-after_dishes-555"]["after"] == "line-111"
    assert [r["label"] for r in by_id["menu-after_dishes-555"]["routes"]] \
        == ["Put the kettle on", "Open the window"]
    # The songs: each confirmation's "Pick another" goes back to the
    # choice of songs; the waltz's says a line (content), the march's
    # holds only its choice's text (filler).
    waltz, march = by_id["menu-pick_song-565"], by_id["menu-pick_song-573"]
    assert waltz["routes"][1] == {
        "id": "Pick-another-2", "label": "Pick another",
        "start": "line-117", "end": "line-117", "result": "return",
        "returnTo": "menu-pick_song-563"}
    assert items["line-117"]["text"] == \
        "Not the waltz. It always makes me sleepy."
    assert march["routes"][1] == {
        "id": "Pick-another-2", "label": "Pick another",
        "start": "line-120", "end": "line-120", "result": "return",
        "returnTo": "menu-pick_song-563", "filler": True}
    assert items["line-120"]["text"] == "Pick another"


def test_cli_summary_counts_branches(tmp_path: Path, capsys) -> None:
    cli_main([str(FIXTURE), str(tmp_path / "out"),
              "--statement-hook", DEMO_HOOK])
    out = capsys.readouterr().out
    assert "branches: 28 detected, 9 menus skipped (ends a storyline" in out


def test_detected_output_validates(tmp_path: Path) -> None:
    """The fixture now carries branches; the real validator must accept."""
    out = tmp_path / "out"
    proc = subprocess.run(
        [sys.executable, "-m", "kinetic_extract", str(FIXTURE), str(out)],
        capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "tools" / "validate_content.py"),
         str(out)],
        capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stdout + proc.stderr


# --- reported-skipped shapes: parser units ---------------------------------

MENU_OK = ('menu "P?":\n    "one":\n        "a"\n    "two":\n        "b"\n')


def _bodies(parsed) -> list[list[tuple]]:
    (fork,) = [e.flow for e in parsed.events if e.kind == "fork"]
    return [[(e.kind, e.flow.target if e.flow and e.kind != "fork"
              else e.text) for e in body] for body in fork.bodies]


def test_nested_menu_is_a_fork_in_its_choice() -> None:
    """A menu in a choice block is read with the block (Phase 60 item 4):
    the outer menu's fork carries it, as a fork of its own, in the
    choice's events."""
    text = ("label start:\n"
            '    "lead"\n'
            "    menu:\n"
            '        "one":\n'
            '            "a"\n'
            "            menu:\n"
            '                "deep":\n'
            '                    "b"\n'
            '                "deeper":\n'
            '                    "c"\n'
            '        "two":\n'
            '            "d"\n')
    parsed = parse_file(text, "game/x.rpy")
    assert parsed.reports == []
    assert [m.choices for m in parsed.menus] == [["one", "two"],
                                                 ["deep", "deeper"]]
    assert all(m.skip_reason is None for m in parsed.menus)
    assert _bodies(parsed) == [[("dialogue", "a"), ("fork", "menu:")],
                               [("dialogue", "d")]]


def test_jump_and_unknown_statement_read_as_label_flow() -> None:
    """A choice block is label flow: a jump ends its path, an unknown
    statement is reported as in a label and the menu stays a decision."""
    jumpy = ('label s:\n    "lead"\n    menu:\n        "one":\n'
             "            jump elsewhere\n        \"two\":\n            \"b\"\n")
    parsed = parse_file(jumpy, "game/x.rpy")
    assert parsed.reports == []
    assert _bodies(parsed) == [[("jump", "elsewhere")], [("dialogue", "b")]]

    weird = ('label s:\n    "lead"\n    menu:\n        "one":\n'
             '            "a"\n            imgfl 12345\n        "two":\n'
             '            "b"\n')
    parsed = parse_file(weird, "game/x.rpy")
    assert [r.reason for r in parsed.reports] == [
        "unrecognized statement: imgfl 12345"]
    assert _bodies(parsed) == [[("dialogue", "a")], [("dialogue", "b")]]


def test_conditional_choice_and_label_in_a_block_are_read() -> None:
    """A conditional choice is a choice with its test, and a label in a
    choice block is read as label flow (Phase 60 item 9o)."""
    parsed = parse_file('menu:\n    "one" if x:\n        "a"\n    "two":\n'
                        '        "b"\n', "game/x.rpy")
    assert parsed.reports == []
    assert parsed.menus[0].choices == ["one", "two"]
    assert parsed.menus[0].choice_tests == ["x", None]
    assert parsed.menus[0].parse_reason is None
    parsed = parse_file('menu:\n    "one":\n        label inner:\n'
                        '        "a"\n    "two":\n        "b"\n',
                        "game/x.rpy")
    assert parsed.reports == []
    (fork,) = [e for e in parsed.events if e.kind == "fork"]
    assert fork.flow.menu == 0
    assert [[(e.kind, e.name or e.text) for e in body]
            for body in fork.flow.bodies] == [
        [("label", "inner"), ("dialogue", "a")], [("dialogue", "b")]]


def test_single_choice_and_dedented_tail_reject() -> None:
    # A lone conditional choice stays linear, its block walked (Phase 60
    # item 9o); a lone plain one is a line (Phase 60 item 3,
    # test_one_choice_menu.py).
    parsed = parse_file('menu:\n    "only" if x:\n        "a"\n',
                        "game/x.rpy")
    assert parsed.menus[0].parse_reason == "fewer than two choices"
    # After a rejected menu the walker resumes at the dedented lines.
    parsed = parse_file('menu\n    "one":\n        "a"\nlabel after:\n'
                        '    "tail"\n', "game/x.rpy")
    kinds = [e.kind for e in parsed.events]
    assert "menu-open" not in kinds
    assert any(e.kind == "label" and e.name == "after" for e in parsed.events)


# --- reported-skipped shapes: timeline units -------------------------------

def _run(tmp_path: Path, text: str):
    parsed = parse_file(text, "game/x.rpy")
    result = build_timeline([("game/x.rpy", parsed)], {}, {}, tmp_path)
    return parsed, result


def test_menu_with_no_items_before_hangs_off_black(tmp_path: Path) -> None:
    """A menu before any picture follows a black still, Ren'Py's empty
    scene (docs/plan.md Phase 60 item 9n3; it stayed linear before)."""
    parsed, result = _run(tmp_path, MENU_OK)
    assert len(result.branch_candidates) == 1
    assert result.branch_candidates[0]["after_idx"] == 0
    assert not any("no item precedes" in r.reason for r in parsed.reports)
    assert parsed.menus[0].skip_reason is None
    assert [(r.item["type"], r.item.get("text"), r.generated)
            for r in result.items] == [("image", None, "black"),
                                       ("text", "a", None),
                                       ("text", "b", None)]


def test_empty_choice_block_gets_its_text(tmp_path: Path) -> None:
    parsed, result = _run(tmp_path,
                          '"lead"\nmenu:\n    "one":\n        with dissolve\n'
                          '    "two":\n        "b"\n')
    assert [r.item.get("text") for r in result.items] == ["lead", "one", "b"]
    (cand,) = result.branch_candidates
    assert cand["route_spans"] == [("one", 1, 1), ("two", 2, 2)]
    assert result.items[1].string_sources == {"game/x.rpy:3"}
    assert parsed.reports == []


def test_menu_every_choice_of_which_is_empty_is_unsupported(
        tmp_path: Path) -> None:
    parsed, result = _run(tmp_path,
                          '"lead"\nmenu:\n    "one":\n        pass\n'
                          '    "two":\n        with dissolve\n"after"\n')
    assert result.branch_candidates == []
    assert [r.item.get("text") for r in result.items] == ["lead", "after"]
    assert any("menu unsupported (every choice is empty" in r.reason
               for r in parsed.reports)


def test_clean_menu_after_lead_in_becomes_a_candidate(tmp_path: Path) -> None:
    parsed, result = _run(tmp_path, '"lead"\n' + MENU_OK)
    assert len(result.branch_candidates) == 1
    cand = result.branch_candidates[0]
    assert cand["after_idx"] == 0
    assert [label for label, _s, _e in cand["route_spans"]] == ["one", "two"]
    assert parsed.reports == []
    assert parsed.menus[0].skip_reason is None


# --- decision ids: unique within the id limit, in linear work --------------

# A label name of 60 characters, the most a slug keeps: every menu's
# decision id in it, `menu-<label>-<line>`, is cut to the 64-character
# limit before its line number, so all of them start out the same.
LONG_LABEL = "a_label_whose_name_fills_the_whole_of_a_decision_id_limit_xy"


def test_decisions_sharing_a_cut_id_each_take_a_suffix_at_once(
        tmp_path: Path, monkeypatch) -> None:
    """Decisions whose ids are the same once cut at the id limit get
    `-2`, `-3`, ... within the limit, each found in one try (docs/plan.md
    Phase 60 item 9n4b: the limit cut the suffix off, so the search for
    a free id never ended, and it started from `-2` each time)."""
    assert len(LONG_LABEL) == 60
    count = 300
    text = f"label {LONG_LABEL}:\n" + "".join(
        f'    "lead {k}"\n    menu:\n        "one {k}":\n'
        f'            "a {k}"\n        "two {k}":\n            "b {k}"\n'
        for k in range(count))
    parsed, result = _run(tmp_path, text)
    assert len({m.decision_id for m in parsed.menus}) == 1
    tried: list[int] = []
    real = cli_module.suffixed_id

    def counted(base: str, n: int) -> str:
        if base.startswith("menu-"):   # not a route id (item 9o2e)
            tried.append(n)
        return real(base, n)

    monkeypatch.setattr(cli_module, "suffixed_id", counted)
    branches, _notes = cli_module.finalize_branches(
        result, [("game/x.rpy", parsed)], [])
    ids = [b["id"] for b in branches]
    first = parsed.menus[0].decision_id
    assert len(first) == 64
    assert ids[:3] == [first, first[:62] + "-2", first[:62] + "-3"]
    assert ids[-1] == first[:60] + f"-{count}"
    assert len(set(ids)) == count
    assert all(len(i) <= 64 for i in ids)
    assert not set(ids) & {r.item["id"] for r in result.items}
    # One try per decision after the first: linear in the decisions.
    assert len(tried) == count - 1
