"""The coverage report (docs/plan.md Phase 68 item 5; docs/extracting.md,
"Coverage of the script").

Every say line of a project's story code ends the extract run classed in
the build ledger's `coverage`: placed (the ids showing it), dropped (the
kind: dead code, a gallery's copy) or unreached (the label it is in and
why the walk stopped short of it). The summary prints the counts and
`kinetic report` reads them back.
"""

from __future__ import annotations

import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract import coverage, report
from kinetic_extract.cli import main as cli_main
from kinetic_extract.parser import parse_file

FILE = "game/script.rpy"


def project(root: Path, script: str) -> Path:
    game = root / "game"
    (game / "images").mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (32, 18), (40, 60, 80)).save(game / "images" / "bg.png")
    (game / "script.rpy").write_text(script, encoding="utf-8")
    return root


def extract(tmp_path: Path, *scripts: str, args: tuple[str, ...] = ()
            ) -> tuple[Path, dict, dict, str]:
    """Extract one project per script (several make one game); (folder,
    manifest, ledger `coverage`, stdout)."""
    roots = [str(project(tmp_path / f"proj{n}", script))
             for n, script in enumerate(scripts, start=1)]
    out = tmp_path / "out"
    stdout = StringIO()
    with redirect_stdout(stdout), redirect_stderr(StringIO()):
        assert cli_main([*roots, str(out), *args]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return out, manifest, ledger["coverage"], stdout.getvalue()


def item_of(manifest: dict, text: str) -> str:
    return next(i["id"] for i in manifest["items"]
                if i.get("text") == text)


def unreached(cov: dict) -> list[tuple]:
    return [(e["label"], e["reason"], e.get("entry"), e["lines"])
            for e in cov["unreachedLines"]]


# --- placed -----------------------------------------------------------------

def test_placed_lines_name_their_items_and_the_prompt(
        tmp_path: Path) -> None:
    """A line, an `extend` that continues it, and a menu's caption that is
    its decision's prompt."""
    _out, manifest, cov, _stdout = extract(tmp_path, (
        'label start:\n'                   # 1
        '    scene bg\n'                   # 2
        '    "Hello."\n'                   # 3
        '    "Second."\n'                  # 4
        '    extend " And more."\n'        # 5
        '    menu:\n'                      # 6
        '        "Which way?"\n'           # 7
        '        "Left":\n'                # 8
        '            "Went left."\n'       # 9
        '        "Right":\n'               # 10
        '            "Went right."\n'      # 11
        '    "The end."\n'                 # 12
        '    return\n'))
    (decision,) = manifest["branches"]
    hello = manifest["items"][0]["id"]          # the scene's line
    second = item_of(manifest, "Second. And more.")
    assert cov["placedLines"] == {FILE: {
        "3": hello, "4": second, "5": second, "7": decision["id"],
        "9": item_of(manifest, "Went left."),
        "11": item_of(manifest, "Went right."),
        "12": item_of(manifest, "The end.")}}
    assert (cov["sayLines"], cov["placed"], cov["dropped"],
            cov["unreached"]) == (7, 7, 0, 0)
    assert cov["droppedBy"] == {} and cov["unreachedBy"] == {}
    assert cov["droppedLines"] == {} and cov["unreachedLines"] == []


def test_a_line_shown_twice_names_both_ids() -> None:
    """A line two items show (a copy laid out on two routes), the second
    an `extend` of one; a prompt's line; an item with no text."""
    from kinetic_extract.timeline import ItemRecord

    def record(item_id: str, *keys: str) -> ItemRecord:
        return ItemRecord(item={"id": item_id, "type": "text"}, source="s",
                          asset=None, text_source=keys[0] if keys else None,
                          text_parts=[(key, "t") for key in keys])

    placed = coverage.placed_ids(
        [record("a", "f:3"), record("b", "f:3", "f:4"), record("pic")],
        [("f:7", "menu-1")])
    assert placed == {"f:3": ["a", "b"], "f:4": ["b"], "f:7": ["menu-1"]}


# --- dropped ----------------------------------------------------------------

def test_dead_code_and_a_gallery_copy_are_dropped(tmp_path: Path) -> None:
    """A line before the file's first label and lines after a `jump`
    with no label between: dead code; an arm only a gallery's replay
    takes: a gallery copy; an arm no value the script gives takes: dead
    code."""
    _out, _manifest, cov, _stdout = extract(tmp_path, (
        '"Before any label."\n'            # 1
        'default seen = False\n'           # 2
        'label start:\n'                   # 3
        '    scene bg\n'                   # 4
        '    "Kept."\n'                    # 5
        '    if _in_replay:\n'             # 6
        '        "Only in the gallery."\n' # 7
        '        "Also there."\n'          # 8
        '    if seen:\n'                   # 9
        '        "Never seen."\n'          # 10
        '    jump next\n'                  # 11
        '    "After the jump."\n'          # 12
        '    "Still after it."\n'          # 13
        'label next:\n'                    # 14
        '    "Next."\n'                    # 15
        '    return\n'))
    assert cov["droppedBy"] == {"gallery copy": 2, "dead code": 4}
    assert cov["droppedLines"] == {"gallery copy": {FILE: "7-8"},
                                   "dead code": {FILE: "1,10-13"}}
    assert (cov["placed"], cov["dropped"], cov["unreached"]) == (2, 6, 0)


# --- unreached --------------------------------------------------------------

UNREACHED = (
    'define events = [Event("by_object")]\n'
    'label start:\n'                       # 2
    '    scene bg\n'
    '    "Hello."\n'
    '    while looping:\n'                 # 5
    '        "Round again."\n'             # 6
    '    while renpy.seen_label("intro"):\n'  # 7
    '        "Welcome back."\n'            # 8
    '    "Bye."\n'
    '    return\n'
    'screen town():\n'                     # 11
    '    textbutton "Park" action Jump("park")\n'
    'label park:\n'                        # 13
    '    "In the park."\n'                 # 14
    '    jump pond\n'
    'label pond:\n'                        # 16
    '    "At the pond."\n'                 # 17
    '    return\n'
    'label dispatch:\n'                    # 19
    '    jump expression "day_" + str(day)\n'
    'label day_2:\n'                       # 21
    '    "Day two."\n'                     # 22
    '    return\n'
    'label by_object:\n'                   # 24
    '    "An object names me."\n'          # 25
    '    return\n'
    'label hub:\n'                         # 27
    '    "Where to?"\n'                    # 28
    '    jump hub_rooms\n'
    'label hub_rooms:\n'                   # 30
    '    "The rooms."\n'                   # 31
    '    jump hub\n'
    'label splashscreen:\n'                # 33
    '    "A splash."\n'                    # 34
    '    return\n')


def test_unreached_lines_name_their_label_and_why(tmp_path: Path) -> None:
    _out, _manifest, cov, _stdout = extract(tmp_path, UNREACHED)
    assert unreached(cov) == [
        ("start", "block not read", None, "6"),
        ("start", "block not read", None, "8"),
        ("park", "screen action", None, "14"),
        ("pond", "screen action", "park", "17"),
        ("day_2", "computed name", None, "22"),
        ("by_object", "object", None, "25"),
        ("hub", "loop with no literal entry", None, "28"),
        ("hub_rooms", "loop with no literal entry", None, "31"),
        ("splashscreen", "entry label", None, "34"),
    ]
    blocks = [(e["at"], e["statement"]) for e in cov["unreachedLines"]
              if "at" in e]
    assert blocks == [(f"{FILE}:5", "while looping:"),
                      (f"{FILE}:7", "while renpy.seen_label(\"intro\"):")]
    first = cov["unreachedLines"][2]
    assert (first["source"], first["file"], first["count"]) == (
        f"{FILE}:13", FILE, 1)
    assert cov["unreachedBy"] == {
        "screen action": 2, "computed name": 1,
        "loop with no literal entry": 2, "object": 1, "entry label": 1,
        "block not read": 2}
    assert (cov["sayLines"], cov["placed"], cov["unreached"]) == (11, 2, 9)


def test_a_label_nothing_names_and_what_it_leads_to(tmp_path: Path
                                                     ) -> None:
    """The computed jump's own label: nothing names it; a label only it
    falls into takes its reason, named as the entry."""
    _out, _manifest, cov, _stdout = extract(tmp_path, (
        'label start:\n'
        '    scene bg\n'
        '    "Hello."\n'
        '    return\n'
        'label orphan:\n'                  # 5
        '    "Nobody calls."\n'            # 6
        'label orphan_more:\n'             # 7
        '    "Fallen into."\n'             # 8
        '    "And on."\n'                  # 9
        '    return\n'))
    assert unreached(cov) == [
        ("orphan", "nothing jumps to it", None, "6"),
        ("orphan_more", "nothing jumps to it", "orphan", "8-9")]


def test_a_label_inside_a_block_not_read_stays_in_it(tmp_path: Path
                                                     ) -> None:
    """A local label inside a `while` loop, which the converter does not
    read: its lines are in that block, not read, named by the `while`."""
    _out, _manifest, cov, _stdout = extract(tmp_path, (
        'label start:\n'
        '    scene bg\n'
        '    "Hello."\n'
        '    while renpy.seen_label("intro"):\n'  # 4
        '        label .again:\n'
        '            "Inside."\n'             # 6
        '            menu:\n'
        '                "Again":\n'
        '                    "Once more."\n'  # 9
        '                    jump .again\n'
        '                "Stop":\n'
        '                    "Done."\n'       # 12
        '    "Bye."\n'
        '    return\n'))
    assert unreached(cov) == [
        ("start.again", "block not read", None, "6-12")]
    assert [(e["at"], e["statement"]) for e in cov["unreachedLines"]] == [
        (f"{FILE}:4", "while renpy.seen_label(\"intro\"):")]


def test_lines_past_max_items(tmp_path: Path) -> None:
    _out, _manifest, cov, _stdout = extract(tmp_path, (
        'label start:\n'
        '    scene bg\n'
        '    "One."\n'
        '    "Two."\n'
        '    "Three."\n'
        '    "Four."\n'
        '    return\n'), args=("--max-items", "2"))
    assert unreached(cov) == [("start", "past --max-items", None, "5-6")]


def test_lines_of_a_monologue_by_paragraph(tmp_path: Path) -> None:
    _out, _manifest, cov, _stdout = extract(tmp_path, (
        'label start:\n'
        '    scene bg\n'
        '    "Hello."\n'
        '    return\n'
        'label orphan:\n'                  # 5
        '    """\n'                        # 6
        '    First paragraph.\n'
        '\n'
        '    Second paragraph.\n'
        '    """\n'
        '    "After."\n'                   # 11
        '    return\n'))
    assert unreached(cov) == [("orphan", "nothing jumps to it", None,
                               "6-11")]
    assert cov["unreachedLines"][0]["count"] == 3


# --- several projects, the summary ------------------------------------------

def test_several_projects_prefix_their_files(tmp_path: Path) -> None:
    _out, manifest, cov, _stdout = extract(
        tmp_path,
        'label start:\n    scene bg\n    "One."\n    return\n'
        'label lost:\n    "Lost one."\n    return\n',
        'label start:\n    scene bg\n    "Two."\n    return\n')
    assert cov["placedLines"] == {
        f"ep1:{FILE}": {"3": manifest["items"][0]["id"]},
        f"ep2:{FILE}": {"3": manifest["items"][1]["id"]}}
    (entry,) = cov["unreachedLines"]
    assert (entry["label"], entry["source"], entry["file"],
            entry["lines"]) == ("lost", f"ep1:{FILE}:5", f"ep1:{FILE}", "6")


def test_the_summary_prints_the_counts(tmp_path: Path) -> None:
    _out, _manifest, _cov, stdout = extract(tmp_path, UNREACHED)
    lines = [line for line in stdout.splitlines()
             if line.startswith("coverage:")]
    assert lines == [
        "coverage: 11 say lines: placed 2, dropped 0, unreached 9",
        "coverage: dropped 0",
        "coverage: unreached 9 (screen action 2, computed name 1, loop "
        "with no literal entry 2, object 1, entry label 1, block not read "
        "2)"]


# --- the pieces -------------------------------------------------------------

def test_say_lines_leave_out_code_screens_and_choices() -> None:
    parsed = parse_file(
        'init python:\n'
        '    x = "not a line"\n'
        'screen s():\n'
        '    text "Not a line"\n'
        'define e = Character("Eve")\n'
        'label start:\n'                   # 6
        '    e "A line."\n'                # 7
        '    menu:\n'
        '        "A caption."\n'           # 9
        '        "A choice":\n'
        '            pass\n'
        '    $ renpy.say(None, "not a say statement")\n'
        '    e happy "With attributes."\n'  # 13
        '    "{clear}A page."\n', "game/script.rpy")
    assert [(s.key, s.label) for s in parsed.say_lines] == [
        ("game/script.rpy:7", "start"), ("game/script.rpy:9", "start"),
        ("game/script.rpy:13", "start"), ("game/script.rpy:14", "start")]


def test_say_lines_leave_out_the_pictures_an_atl_block_names() -> None:
    """A quoted string inside a `scene x:`, `show x:` or `camera:` block
    names a picture (docs/plan.md Phase 68 item 16f)."""
    parsed = parse_file(
        'label start:\n'                   # 1
        '    scene bg:\n'
        '        "images/bg one.png"\n'
        '        pause 0.5\n'
        '        block:\n'
        '            "images/bg two.png" with dissolve\n'
        '            repeat\n'
        '    show ada at left:\n'
        '        "ada wave"\n'
        '    camera:\n'
        '        "ada wave"\n'
        '    "A line."\n', "game/script.rpy")
    assert [s.key for s in parsed.say_lines] == ["game/script.rpy:12"]


def test_pictures_an_atl_block_names_are_not_counted(tmp_path: Path
                                                     ) -> None:
    """Neither read nor left out: a scene of moving pictures in a label
    nothing reaches adds its one line, not its pictures."""
    _out, _manifest, cov, stdout = extract(tmp_path, (
        'label start:\n'
        '    scene bg\n'
        '    "Hello."\n'
        '    return\n'
        'label spare:\n'                   # 5
        '    scene bg:\n'
        '        "images/bg.png"\n'
        '        0.5\n'
        '        "images/bg.png"\n'
        '        repeat\n'
        '    "Nobody hears this."\n'       # 11
        '    return\n'))
    assert "coverage: 2 say lines: placed 1, " in stdout
    assert [(label, lines) for label, _why, _entry, lines
            in unreached(cov)] == [("spare", "11")]


@pytest.mark.parametrize(("statement", "matches", "misses"), [
    ('jump expression "day_" + str(n)', ["day_1", "day_two"], ["day"]),
    ('call expression "ch%d_end" % n', ["ch3_end"], ["ch3"]),
    ('$ renpy.jump("scene_{}".format(n))', ["scene_4"], ["scenes"]),
    ('jump expression where + "_night"', ["park_night"], ["park"]),
])
def test_computed_patterns(statement: str, matches: list[str],
                           misses: list[str]) -> None:
    from kinetic_extract.flow import computed_pattern
    pattern = computed_pattern(statement)
    assert pattern is not None
    assert all(pattern.fullmatch(m) for m in matches)
    assert not any(pattern.fullmatch(m) for m in misses)


def test_no_pattern_from_too_little_text() -> None:
    from kinetic_extract.flow import computed_pattern
    assert computed_pattern('jump expression "%s_%s" % (a, b)') is None
    assert computed_pattern("jump expression target") is None


def test_line_ranges() -> None:
    keys = [("f:3", 0), ("f:4", 1), ("f:9", 2), ("f:9#1", 3), ("f:12", 5),
            ("f:13#2", 7)]
    assert coverage.line_ranges(keys) == "3-9#1,12,13#2"


# --- kinetic report ---------------------------------------------------------

def test_report_reads_the_coverage_back(tmp_path: Path) -> None:
    out, _manifest, _cov, _stdout = extract(tmp_path, UNREACHED)
    got = report.build_report(out)["scriptCoverage"]
    assert {k: got[k] for k in ("sayLines", "placed", "dropped",
                                "unreached")} == {
        "sayLines": 11, "placed": 2, "dropped": 0, "unreached": 9}
    assert got["droppedBy"] == {}
    assert got["unreachedLabels"][0] == {
        "label": "start", "source": f"{FILE}:2", "reason": "block not read",
        "entry": None, "lines": 2}
    assert {e["label"]: e["lines"] for e in got["unreachedLabels"]} == {
        "start": 2, "park": 1, "pond": 1, "day_2": 1, "by_object": 1,
        "hub": 1, "hub_rooms": 1, "splashscreen": 1}
    text = report.format_text(report.build_report(out))
    assert ("Script coverage: 11 say lines: placed 2 (18.1%), dropped 0, "
            "unreached 9\n") in text
    assert ("  unreached: screen action 2, computed name 1, loop with no "
            "literal entry 2, object 1, entry label 1, block not read 2\n"
            ) in text
    assert (f"  label pond at {FILE}:16: 1 line not reached, screen "
            "action (through label park)\n") in text


def test_report_names_ten_labels(tmp_path: Path) -> None:
    script = 'label start:\n    scene bg\n    "Hi."\n    return\n' + "".join(
        f'label lost_{n}:\n' + f'    "Lost {n}."\n' * (n + 1) + '    return\n'
        for n in range(12))
    out, _manifest, _cov, _stdout = extract(tmp_path, script)
    text = report.format_text(report.build_report(out))
    named = [line for line in text.splitlines()
             if line.startswith("  label lost_")]
    assert len(named) == 10 and named[0].startswith("  label lost_11 ")
    assert "  and 2 labels more (--json lists them all)" in text
    assert "  dropped:" not in text


def test_report_json_and_a_folder_without_coverage(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from kinetic_extract.kinetic_cli import main as kinetic_main
    out, _manifest, _cov, _stdout = extract(tmp_path, UNREACHED)
    assert kinetic_main(["report", str(out), "--json"]) == 0
    got = json.loads(capsys.readouterr().out)["scriptCoverage"]
    assert got["unreachedBy"]["screen action"] == 2
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    del ledger["coverage"]
    (out / "build-ledger.json").write_text(json.dumps(ledger), "utf-8")
    assert report.build_report(out)["scriptCoverage"] is None
    assert "Script coverage" not in report.format_text(
        report.build_report(out))
