"""Tests for the kinetic-extract parser and CLI over fixtures/renpy_demo."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from helpers import (DEMO_HOOK, encoded_tracks, is_content_addressed,
                     mask_tracks)
from kinetic_extract.cli import main as cli_main
from kinetic_extract.parser import parse_file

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


def test_golden_manifest(tmp_path: Path) -> None:
    manifest = extract(tmp_path)
    golden = json.loads(GOLDEN.read_text("utf-8"))
    # The looping MP3 music and the movie's MP3 soundtrack are encoded to
    # AAC: compared by format here, by recipe and length in
    # test_audio_ship.
    encoded = encoded_tracks(manifest, load_ledger(tmp_path))
    assert encoded == {"theme", "theme-2", "talk"}
    assert mask_tracks(manifest, encoded) == mask_tracks(golden, encoded)


def test_movie_item_gets_duration_via_ffprobe(tmp_path: Path) -> None:
    manifest = extract(tmp_path)
    videos = {i["id"]: i for i in manifest["items"] if i["type"] == "video"}
    # The day's renpy.movie_cutscene (Phase 61 item 14) plays the first
    # clip again, as a video that does not carry on; the film night's
    # looping `Movie` image (Phase 65 item 13) plays it under the sprites,
    # split for Dmitri's arrival and playing on (`continues`).
    assert list(videos) == ["clip-004", "talk-023", "clip-049", "film-131",
                            "film-132"]
    video = videos["clip-004"]
    # The fixture clip is 1 s; allow a little slack for ffprobe rounding.
    assert 0.9 < video["durationSeconds"] <= 1.1
    assert video["file"].endswith(".mp4")
    assert video["poster"].rsplit(".", 1)[1] in ("png", "jxl")
    assert is_content_addressed(tmp_path, video["file"])
    assert is_content_addressed(tmp_path, video["poster"])
    cutscene = videos["clip-049"]
    assert cutscene["file"] == video["file"]
    assert cutscene["carries"] is False
    assert "text" not in cutscene
    # Ren'Py returns from the call when the movie ends (Phase 67 item
    # 11b): no stop on its last frame.
    assert cutscene["moveOn"] == "media"


def test_skipped_report_contents(tmp_path: Path) -> None:
    extract(tmp_path)
    ledger = load_ledger(tmp_path)
    reasons = [r["reason"] for r in ledger["report"]]
    statements = [r["statement"] for r in ledger["report"]]
    assert "unrecognized statement: imgfl 12345" in reasons
    assert "imgfl 12345" in statements
    # Both menus are decisions since Phase 60 item 4 (the second's choices
    # jump): none is reported unsupported.
    assert not any("menu unsupported" in r for r in reasons)
    # The walk follows labels (Phase 57 item 4e): a call to a label no
    # walked script defines is reported, not followed.
    assert ("call target 'distant_scene' is not a label of the walked "
            "scripts; not followed") in reasons
    assert any("transform statement" in r for r in reasons)
    # The yard's `hide` takes the scene's picture away (docs/plan.md
    # Phase 65 item 4): no longer skipped.
    assert not any("hide skipped" in r for r in reasons)
    # Every item carries its source location and (where known) asset.
    for entry in ledger["items"].values():
        assert entry["source"].startswith("game/script.rpy:")
    assert ledger["items"]["bg-room-001"]["asset"] == "game/data/bg-room.png"
    assert ledger["items"]["clip-004"]["asset"] == "game/data/clip.mp4"
    assert ledger["inputs"] == ["game/script.rpy"]
    assert ledger["simplifications"]


def test_character_display_name_mapping(tmp_path: Path) -> None:
    manifest = extract(tmp_path)
    speakers = {i["id"]: i.get("speaker") for i in manifest["items"]}
    assert speakers["bg-room-001"] == "Ana"          # define a = Character
    assert speakers["line-007"] == "Гостья"          # Cyrillic display name
    assert speakers["line-002"] == "Viktor"          # raw name passes through
    assert speakers["bg-yard-006"] is None           # narration: no speaker
    entry = load_ledger(tmp_path)["items"]["bg-room-001"]
    assert any("display name" in n for n in entry["notes"])


def test_cyrillic_round_trip(tmp_path: Path) -> None:
    manifest = extract(tmp_path)
    texts = [i.get("text") for i in manifest["items"]]
    assert "Тени танцуют на стене." in texts
    assert "Тишина в саду. [wind]" in texts
    raw = (tmp_path / "manifest.json").read_bytes()
    assert "Тени".encode("utf-8") in raw  # stored as real UTF-8, not escaped


def test_interpolation_filled_or_kept(tmp_path: Path) -> None:
    """Phase 60 item 9q: `[greeting]`, set by a `$` line before it, shows
    its value; `[wind]`, which nothing sets, stays as written, noted."""
    manifest = extract(tmp_path)
    by_id = {i["id"]: i for i in manifest["items"]}
    assert by_id["line-002"]["text"] == "The lights are dim. Are you ready?"
    assert by_id["bg-yard-006"]["text"] == "Тишина в саду. [wind]"
    ledger = load_ledger(tmp_path)
    assert "filled [greeting] as 'Are you ready'" in \
        ledger["items"]["line-002"]["notes"]
    assert any(n.startswith("kept as written: [wind]")
               for n in ledger["items"]["bg-yard-006"]["notes"])
    assert not any("interpolation" in n or "filled" in n
                   for n in ledger["items"]["bg-room-001"]["notes"])


def test_bom_and_cyrillic_parse_direct() -> None:
    text = ("\ufefflabel start:\n"
            "    scene bg\n"
            "    a \"Привет, мир.\"\n")
    parsed = parse_file(text, "game/x.rpy")
    dialogue = [e for e in parsed.events if e.kind == "dialogue"]
    assert [e.text for e in dialogue] == ["Привет, мир."]
    assert [e.speaker for e in dialogue] == ["a"]
    assert parsed.reports == []


def test_non_breaking_spaces_in_indentation_parse_as_plain() -> None:
    # Ren'Py's lexer takes a line's indent from its leading spaces and
    # skips the whitespace after them, U+00A0 included, as it reads the
    # statement: each level here has more leading spaces than the one
    # it is inside, so Ren'Py reads it as the plain script.
    nbsp = " "
    lines = [
        (0, 'label start:'),
        (1, 'scene bg'),
        (1, 'a "Hello."'),
        (1, 'menu:'),
        (2, '"Left":'),
        (3, 'a "You go left."'),
        (2, '"Right":'),
        (3, '"You go right."'),
        (1, 'if seen:'),
        (2, 'jump later'),
        (1, '"Both roads meet."'),
        (0, 'label later:'),
        (1, 'a "Later."'),
        (1, 'jump .there'),
        (0, 'label .there:'),
        (1, '$ seen = True'),
        (1, 'return'),
    ]
    plain = "".join(f'{"    " * level}{text}\n' for level, text in lines)
    # A line with no leading space is at the top level, whatever
    # whitespace follows (Ren'Py's indent is 0 there).
    mixed = "".join(
        f'{"  " * level}{nbsp}{" " * level}{nbsp}{text}{nbsp}\r\n'
        for level, text in lines)
    want = parse_file(plain, "game/x.rpy")
    got = parse_file(mixed, "game/x.rpy")

    def said(events):
        # The menu's choice blocks are its fork's bodies (Phase 60 item 4).
        for e in events:
            if e.kind == "dialogue":
                yield e.text
            for body in (e.flow.bodies if e.flow is not None else []):
                yield from said(body)

    assert list(said(want.events)) == [
        "Hello.", "You go left.", "You go right.", "Both roads meet.",
        "Later."]
    # The menu, and the `if` on `seen`, which the script sets (Phase 60
    # item 6).
    assert len(want.menus) == 2
    assert want.menus[1].condition.variable == "seen"
    assert got.events == want.events
    assert got.menus == want.menus
    assert got.reports == want.reports
    assert ("seen", "later", "True") in want.assignments
    assert got.assignments == want.assignments


# The characters str.splitlines breaks at that Ren'Py's lexer does not:
# it breaks only at \n, \r and \r\n.
NOT_LINE_BREAKS = ["\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85",
                   " ", " "]


@pytest.mark.parametrize("char", NOT_LINE_BREAKS,
                         ids=lambda c: f"U+{ord(c):04X}")
def test_only_ren_py_line_breaks_split_a_script(char: str) -> None:
    text = ("label start:\n"                      # 1
            f'    a "Before{char}after."\n'       # 2
            '    a "Next."\r\n'                   # 3
            '    "Last."\r'                       # 4
            '    "End."\n')                       # 5
    parsed = parse_file(text, "game/x.rpy")
    dialogue = [e for e in parsed.events if e.kind == "dialogue"]
    assert [(e.text, e.source) for e in dialogue] == [
        (f"Before{char}after.", "game/x.rpy:2"),
        ("Next.", "game/x.rpy:3"),
        ("Last.", "game/x.rpy:4"),
        ("End.", "game/x.rpy:5")]
    assert parsed.reports == []


def test_unknown_statement_reported_not_fatal() -> None:
    parsed = parse_file("imgfl 12345\nfoo bar \"baz\" qux\n", "game/x.rpy")
    reasons = [r.reason for r in parsed.reports]
    assert any(reason.startswith("unrecognized statement") for reason in reasons)
    assert len(parsed.reports) == 2  # both unknown lines reported


def test_cli_end_to_end(tmp_path: Path) -> None:
    out = tmp_path / "out"
    proc = subprocess.run(
        [sys.executable, "-m", "kinetic_extract", str(FIXTURE), str(out),
         "--statement-hook", DEMO_HOOK],
        capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert "reported statements:" in proc.stdout  # skipped/notes summary
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    assert manifest == json.loads(GOLDEN.read_text("utf-8"))
    shim = (out / "manifest.js").read_text("utf-8")
    assert shim.startswith("window.KINETIC_MANIFEST = ")
    assert json.loads(shim[len("window.KINETIC_MANIFEST = "):-2]) == manifest


def test_validator_passes_with_ledger(tmp_path: Path) -> None:
    """The asset pass shipped every file; the ledger is a tolerated extra."""
    out = tmp_path / "out"
    assert cli_main([str(FIXTURE), str(out), "--statement-hook",
                     DEMO_HOOK]) == 0
    assert (out / "build-ledger.json").exists()
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "tools" / "validate_content.py"),
         str(out)],
        capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.strip() == ""


def test_the_evening_layers_boxes_and_chat(tmp_path: Path) -> None:
    """The evening (Phase 64 item 15): two sprites at the left and the
    right and a `layeredimage` drawn as layers (item 9); an NVL page
    with a clear and a `show text` caption in the built-in boxes (item
    11); the `chat` statements turned into lines in the phone's box by
    the demo's statement hook (item 12), its `TEXT_TAGS` mapping the
    game's `{whisper}` (item 13)."""
    manifest = extract(tmp_path)
    ledger = load_ledger(tmp_path)
    by_id = {i["id"]: i for i in manifest["items"]}

    def boxes(item_id: str) -> list[tuple]:
        return [(layer["x"], layer["y"], layer["width"], layer["height"])
                for layer in by_id[item_id].get("layers", [])]

    # Ana at the left, then Dmitri at the right, each trimmed to the
    # figure; the cat's body and open eyes at the centre, then shut.
    ana, dmitri = (14, 66, 33, 114), (274, 66, 33, 114)
    assert boxes("bg-room-104") == [ana]
    assert boxes("bg-room-105") == [ana, dmitri]
    assert boxes("bg-room-106") == [ana, dmitri, (130, 122, 61, 57),
                                    (149, 137, 16, 6)]
    assert boxes("bg-room-107")[3] == (149, 140, 16, 1)
    assert boxes("bg-room-108") == []
    eyes = {by_id[i]["layers"][3]["file"] for i in ("bg-room-106",
                                                     "bg-room-107")}
    assert len(eyes) == 2
    assert ledger["sprites"]["leftOut"] == {}
    # The letter: an NVL run, a new page after `nvl clear`; the caption.
    letter = [(i, by_id[i].get("box"), by_id[i].get("boxClear"))
              for i in ("black-122", "line-123", "line-124", "line-125")]
    assert letter == [("black-122", "nvl", True), ("line-123", "nvl", None),
                      ("line-124", "nvl", True), ("line-125", "text", None)]
    assert set(manifest["boxes"]) == {"nvl", "text", "phone"}
    # The chat: Mira's lines on the in side, Ana's own on the out side,
    # over the phone shown as a sprite at the centre.
    assert boxes("bg-room-126") == [(110, 5, 100, 170)]
    chat = [(by_id[i]["speaker"], by_id[i]["text"], by_id[i]["box"],
             by_id[i].get("side", "in")) for i in
            ("line-127", "line-128", "line-129")]
    assert chat == [
        ("Mira", "Got your letter! Spring it is.", "phone", "in"),
        ("Ana", "The pear tree is waiting for you.", "phone", "out"),
        ("Mira", "{i}Tell Dmitri I said hello.{/i}", "phone", "in")]
    phone = manifest["boxes"]["phone"]
    for side in ("in", "out"):
        assert is_content_addressed(tmp_path, phone["bubbles"][side]["file"])
    # `{whisper}` is italics wherever the game writes it.
    assert by_id["line-121"]["text"] == \
        "{i}The cat is asleep, keep it soft.{/i}"
    hook = ledger["statementHook"]
    assert (hook["hook"], hook["converted"]) == (DEMO_HOOK, 3)
    assert ledger["customTextTags"]["mapped"] == {
        "whisper": {"to": "i", "texts": 3}}


def test_the_chat_without_the_hook_is_reported(tmp_path: Path) -> None:
    """Converted with no statement hook, the demo's `chat` statements are
    reported and make no items, and `{whisper}` is kept and counted."""
    assert cli_main([str(FIXTURE), str(tmp_path), "--no-translations"]) == 0
    manifest = json.loads((tmp_path / "manifest.json").read_text("utf-8"))
    ledger = load_ledger(tmp_path)
    texts = [i.get("text") for i in manifest["items"]]
    assert "Got your letter! Spring it is." not in texts
    assert "{whisper}The cat is asleep, keep it soft.{/whisper}" in texts
    assert "phone" not in manifest["boxes"]
    chats = [r for r in ledger["report"]
             if r["statement"].startswith("chat ")]
    assert len(chats) == 3
    assert all(r["reason"].startswith("creator-defined statement")
               for r in chats)


def test_the_film_night_motion_shakes_and_transitions(
        tmp_path: Path) -> None:
    """The film night (Phase 65 item 13): sprites over a looping video
    that plays on across Dmitri's arrival (items 2, 3 and 3b); the
    scene's own tag hidden, the note standing on black (item 4); timed
    ATL as motion (items 6 and 7); a white flash and a punch (items 10
    to 12); a frame list in a corner as an animated layer whose frame
    ticks (items 8 and 9); and each of Ren'Py's other built-in
    transitions as its kind (items 11, 11b and 12), with nothing
    reported."""
    manifest = extract(tmp_path)
    ledger = load_ledger(tmp_path)
    by_id = {i["id"]: i for i in manifest["items"]}

    def boxes(item_id: str) -> list[tuple]:
        return [(layer["x"], layer["y"], layer["width"], layer["height"])
                for layer in by_id[item_id].get("layers", [])]

    film, again = by_id["film-131"], by_id["film-132"]
    assert (film["type"], again["type"]) == ("video", "video")
    assert again["file"] == film["file"] == by_id["clip-004"]["file"]
    assert "holdLastFrame" not in film and again["continues"] is True
    ana, dmitri = (14, 66, 33, 114), (274, 66, 33, 114)
    assert (boxes("film-131"), boxes("film-132")) == ([ana], [ana, dmitri])
    # `hide bg-room` then `show note`: the note, smaller than the screen,
    # at its default place (centred, on the bottom) over black.
    note = by_id["black-134"]
    assert note["file"] != by_id["bg-room-133"]["file"]
    assert boxes("black-134") == [(100, 100, 120, 80)]
    # The push-in plays on under the next two lines; the Ken Burns pan
    # loops for ever on a picture zoomed to 1.2.
    push = by_id["street-135"]["motion"]["tracks"]
    assert push["zoom"] == {"from": 1, "steps": [{"to": 1.25,
                                                  "seconds": 6.0}]}
    assert [by_id[i]["type"] for i in ("line-136", "line-137")] == \
        ["text", "text"]
    pan = by_id["street-138"]["motion"]["tracks"]
    assert pan["zoom"] == {"from": 1.2}
    assert pan["xalign"]["repeat"] is True
    assert [s["to"] for s in pan["xalign"]["steps"]] == [1, 0]
    assert by_id["bg-yard-140"]["transition"] == {
        "kind": "fade", "out": 0.1, "hold": 0.0, "in": 0.5,
        "color": "#ffffff"}
    assert by_id["line-141"]["shake"] == {
        "amplitude": 10, "axis": "y", "seconds": 0.275, "period": 0.1}
    (firefly,) = by_id["bg-yard-142"]["layers"]
    assert len(firefly["frames"]) == 2 and "file" not in firefly
    assert firefly["frameSounds"] == [None, ["tick"]]
    assert boxes("bg-yard-142") == [(296, 0, 24, 24)]    # top right
    ids = [i["id"] for i in manifest["items"]]
    kinds = [(by_id[i]["transition"]["kind"],
              by_id[i]["transition"].get("direction"))
             for i in ids[ids.index("bg-room-143"):
                          ids.index("bg-yard-152") + 1]]
    assert kinds == [("wipe", "right"), ("slide", "left"),
                     ("slideaway", "right"), ("push", "up"), ("iris", "out"),
                     ("zoom", "in"), ("imageDissolve", None),
                     ("squares", None), ("blinds", None),
                     ("pixellate", None)]
    assert is_content_addressed(
        tmp_path, by_id["bg-room-149"]["transition"]["mask"])
    film_night = [r for r in ledger["report"]
                  if int(r["source"].rsplit(":", 1)[1]) > 600]
    assert film_night == []


def test_the_late_night_moves_on_by_itself(tmp_path: Path) -> None:
    """The late night (Phase 66 item 8), each shape one where Ren'Py
    moves on with no click: the yard hidden with a dissolve, then
    `black` and a line, is one black item whose fade out is the dissolve
    (item 2); the room's dissolve and `pause 1.0` a timed item, the line
    after it said over it (item 3); the clock's `show`, `pause`, `hide`
    three times over the room one animation playing once, the tick at
    its second frame, then the room again under the line (items 4 and
    4b); a line keeping its pause tags for the player (item 6); and a
    double space shown as one (item 7). Nothing is reported."""
    manifest = extract(tmp_path)
    ledger = load_ledger(tmp_path)
    ids = [i["id"] for i in manifest["items"]]
    late = manifest["items"][ids.index("bg-yard-153"):
                             ids.index("line-162") + 1]
    assert [(i["id"], i["type"], i.get("moveOn")) for i in late] == [
        ("bg-yard-153", "image", None),
        ("black-154", "image", None),
        ("bg-room-155", "image", 1.5),
        ("line-156", "text", None),
        ("clock-1-157", "animation", "media"),
        ("bg-room-160", "image", None),
        ("line-161", "text", None),
        ("line-162", "text", None)]
    yard, black, room, _, clock, room_again, paced, spaced = late
    assert black["text"] == "The yard lamp goes out."
    assert black["transition"] == {"kind": "fade", "out": 0.5, "hold": 0.0,
                                   "in": 0.0}
    assert "text" not in room
    assert room["transition"] == {"kind": "dissolve", "seconds": 0.5}
    assert room["file"] == room_again["file"] != yard["file"]
    assert len(clock["frames"]) == 3 and clock["fps"] == 10
    assert clock["frameSounds"] == [None, ["tick"], None]
    assert clock["loopCount"] == 1 and clock["holdLastFrame"] is True
    assert paced["text"] == ("Listen.{w} The clock has stopped.{w=1.0} "
                             "No, there it goes.{nw}")
    assert spaced["text"] == "Time for bed, then."
    # The second fold is the small hours' (Phase 67 item 12).
    assert ledger["transitions"]["foldedToBlack"] == 2
    assert ledger["transitions"]["flipBooks"] == {
        "animations": 1, "pictures": 3, "frameDissolves": 0}
    assert ledger["transitions"]["pauses"]["timed"] == 4
    late_night = [r for r in ledger["report"]
                  if int(r["source"].rsplit(":", 1)[1]) > 700]
    assert late_night == []


def test_the_small_hours_stop_only_on_lines(tmp_path: Path) -> None:
    """The small hours (Phase 67 item 12), each shape one where Ren'Py
    never stops on a screen with no line: the street before an `if` on
    the choice just made is said over by each route's line from the arm,
    as the chain is read in the menu's choices (Phase 69 item 6; Phase 67
    item 1's `follows` decision, moving on at once, before); the yard shown and at once shown again `at push_in`
    is one item (item 5); the street just before `scene bg-room with
    Dissolve(0.3)` the dissolve's first frame, shown for no time (item
    2); the room dissolved out, the game's black picture and the yard
    faded in one fade, its out the dissolve (item 4); a route's `hide
    note` before its `jump` to a join that hides the other route's yard
    and shows the street leaves no item (item 3); and the yard dissolved
    in, then `with vpunch`, shakes once the dissolve ends (item 10). The
    only stops with no line are the demo's own `" "` lines."""
    manifest = extract(tmp_path)
    ledger = load_ledger(tmp_path)
    ids = [i["id"] for i in manifest["items"]]
    small = manifest["items"][ids.index("bg-room-163"):]
    assert [(i["id"], i.get("moveOn"), "text" in i) for i in small] == [
        ("bg-room-163", None, True),
        ("line-164", None, True),
        ("street-165", None, True),
        ("bg-room-166", None, True),
        ("street-167", None, True),
        ("yard-168", None, True),
        ("street-169", 0.0, False),
        ("bg-room-170", None, True),
        ("yard-171", None, True),
        ("bg-room-172", None, True),
        ("bg-room-173", None, True),
        ("yard-174", None, True),
        ("street-175", None, True),
        ("yard-176", None, True)]
    by_id = {i["id"]: i for i in small}
    window, note = manifest["branches"][-2:]
    assert [(r["start"], r["end"]) for r in window["routes"]] == [
        ("line-164", "street-165"), ("bg-room-166", "street-167")]
    assert by_id["yard-168"]["motion"]["tracks"]["zoom"] == {
        "from": 1, "steps": [{"to": 1.25, "seconds": 6.0}]}
    assert by_id["street-169"]["file"] == by_id["street-165"]["file"]
    assert by_id["bg-room-170"]["transition"] == {
        "kind": "dissolve", "seconds": 0.3}
    assert by_id["yard-171"]["transition"] == {
        "kind": "fade", "out": 0.5, "hold": 0.5, "in": 0.5}
    assert [(r["start"], r["end"]) for r in note["routes"]] == [
        ("bg-room-173", "bg-room-173"), ("yard-174", "yard-174")]
    assert note["continueAt"] == "street-175"
    assert by_id["yard-176"]["transition"] == {
        "kind": "dissolve", "seconds": 0.5}
    assert by_id["yard-176"]["shake"]["delay"] == 0.5
    stops = [i["id"] for i in manifest["items"]
             if not (i.get("text") or "").strip() and "moveOn" not in i]
    assert stops == ["black-088"]
    assert manifest["items"][ids.index("black-088")]["text"] == " "
    transitions = ledger["transitions"]
    assert transitions["intoDecision"] == 1
    assert transitions["withNoneStarts"] == 1
    assert transitions["coveredUnwaited"] == 2
    small_hours = [r for r in ledger["report"]
                   if int(r["source"].rsplit(":", 1)[1]) > 738]
    assert small_hours == []


def test_fixture_size_budget() -> None:
    # 200 KB until Phase 63's next day (auto-voice files, stall buttons)
    # took the fixture past it; the photo-like texture is half of it.
    # The evening's pictures (Phase 64 item 15) add about 3 KB, the film
    # night's (Phase 65 item 13) about 3 KB more, the late night's clock
    # (Phase 66 item 8) under 2 KB, the small hours' black picture (Phase
    # 67 item 12) about 100 bytes and their yard (item 12b) about 1 KB.
    total = sum(f.stat().st_size for f in FIXTURE.rglob("*") if f.is_file())
    assert total < 256 * 1024, f"fixture is {total} bytes"
