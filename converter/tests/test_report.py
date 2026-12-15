"""`kinetic report <folder>` (docs/plan.md Phase 57 items 5 and 11b): the
report on a synthetic folder holding each finding, its text and JSON
output, its exit codes, the translation coverage, and the demos."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from kinetic_extract import (
    kinetic_cli,
    language_file,
    report,
    validate_content,
)
from kinetic_extract.version import version_line

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO = REPO_ROOT / "fixtures" / "demo"


def _image(item_id: str, text: str | None = None, **extra) -> dict:
    item = {"id": item_id, "type": "image", "file": f"{item_id}.jpg", **extra}
    if text is not None:
        item["text"] = text
    return item


def _text(item_id: str, text: str, **extra) -> dict:
    return {"id": item_id, "type": "text", "text": text, **extra}


def _write_folder(folder: Path, manifest: dict, files: list[str]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "manifest.json").write_text(json.dumps(manifest),
                                          encoding="utf-8")
    for name in files:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
    return folder


def synthetic(tmp_path: Path) -> Path:
    """Two routes with known reading times, a look-alike speaker pair, an
    unused file, a long line, a bad tag, a coloured character and a
    dissolve; plus the player's and the tools' own files, which are not
    unused."""
    manifest = {
        "schemaVersion": 1, "title": "Synthetic", "width": 1280,
        "height": 720,
        "characters": {"Mei": {"nameColor": "#e6b566"},
                       "Nobody": {"textColor": "#ffffff"}},
        "audio": {"tracks": {"theme": {"file": "theme.m4a",
                                       "durationSeconds": 2}}},
        "items": [
            # 50 shown code points: 3000 ms.
            _image("intro", "A" * 50, audio={"music": "theme"}),
            # 10: the 1500 ms floor.
            _text("ask", "Which way?", speaker="Mei"),
            # Route left (continuing): 6000 + 2400 ms.
            _text("left-1", "B" * 100, speaker="Mei"),
            _text("left-2", "{i}" + "x" * 40 + "{/i}", speaker="Mai"),
            # Route right (an ending): an unknown tag, 5 shown, 1500 ms.
            _image("right-1", "{foo}Hello", speaker="Guard 1",
                   transition={"kind": "dissolve", "seconds": 1}),
            # The join: 30 shown, 1800 ms.
            _image("end", "C" * 30, speaker="Guard 2"),
        ],
        "branches": [{
            "id": "d1", "after": "ask", "prompt": "Go {b}where{/b}?",
            "routes": [
                {"id": "left", "label": "Left", "start": "left-1",
                 "end": "left-2"},
                {"id": "right", "label": "Right", "start": "right-1",
                 "end": "right-1"},
            ],
            "continuingRoute": "left", "continueAt": "end",
        }],
    }
    return _write_folder(tmp_path / "game", manifest, [
        "intro.jpg", "right-1.jpg", "end.jpg", "theme.m4a", "theme.m4a.js",
        "stray.jpg", "media/ab/old.webm",
        # The player's and the tools' own files.
        "index.html", "app.js", "manifest.js", "manifest.schema.json",
        "build-ledger.json", "LICENSE.txt", "Synthetic.exe",
        "Synthetic.app/Contents/Info.plist", ".DS_Store",
    ])


def run_cli(argv: list[str], capsys: pytest.CaptureFixture[str]
            ) -> tuple[int, str, str]:
    code = kinetic_cli.main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


# ---------------------------------------------------------------------------
# The synthetic folder
# ---------------------------------------------------------------------------

def test_reading_time_per_route_main_line_and_shortest(tmp_path: Path
                                                       ) -> None:
    timing = report.build_report(synthetic(tmp_path))["timing"]
    assert timing["everything"] == {"items": 6, "ms": 16200}
    assert timing["mainLine"] == {"items": 3, "ms": 6300}
    # The quickest ending is route right's end, after intro and ask.
    assert timing["shortestMs"] == 6000
    assert timing["unreachable"] == []
    (decision,) = timing["decisions"]
    assert decision["id"] == "d1" and decision["after"] == "ask"
    assert decision["continueAt"] == "end"
    assert decision["prompt"] == "Go where?"
    left, right = decision["routes"]
    assert left == {"id": "left", "label": "Left", "start": "left-1",
                    "end": "left-2", "result": "continuing", "then": None,
                    "returnTo": None, "filler": False,
                    "picture": None, "nested": [], "items": 2, "ms": 8400}
    assert right["result"] == "ending"
    assert (right["items"], right["ms"]) == (1, 1500)


def test_speakers_and_look_alikes(tmp_path: Path) -> None:
    speakers = report.build_report(synthetic(tmp_path))["speakers"]
    assert speakers["speakers"] == [
        {"name": "Mei", "lines": 2}, {"name": "Guard 1", "lines": 1},
        {"name": "Guard 2", "lines": 1}, {"name": "Mai", "lines": 1}]
    assert speakers["narration"] == 1
    # Guard 1 and Guard 2 differ by a digit: numbered, not flagged.
    assert speakers["lookAlikes"] == [
        {"names": ["Mai", "Mei"], "lines": [1, 2], "differ": "one letter"}]


@pytest.mark.parametrize(("a", "b", "how"), [
    ("Mei", "mei", "case"),
    ("Old Theo", "OldTheo", "spacing"),
    ("Old Theo", "oldtheo", "case and spacing"),
    ("Mei ", "Mei", "spacing"),
    ("Mei", "Meri", "one letter"),
    ("Mei", "Me", "one letter"),
    ("Theo", "Thea", "one letter"),
    ("Guard 1", "Guard 2", None),
    ("Mei", "Theo", None),
    ("Mei", "Mei", None),
    # Phase 66 item 8b: a name's text tags (the player draws them).
    ("{color=#f00}Mei{/color}", "Mei", "text tags"),
    ("{b}mei{/b}", "Mei", "case"),
])
def test_look_alike(a: str, b: str, how: str | None) -> None:
    assert report.look_alike(a, b) == how
    assert report.look_alike(b, a) == how


def test_characters_transitions_and_tags(tmp_path: Path) -> None:
    data = report.build_report(synthetic(tmp_path))
    assert data["characters"] == {
        "entries": 2, "nameColor": 1, "textColor": 1, "unused": ["Nobody"],
        "uncoloured": ["Guard 1", "Guard 2", "Mai"]}
    assert data["transitions"] == {"pictures": 3, "dissolve": 1, "fade": 0,
                                   "other": 0, "cut": 2, "noCarry": 0}
    (problem,) = data["textTags"]
    assert problem["file"] == "manifest.json"
    assert problem["where"] == "item right-1"
    assert problem["kind"] == "unknown" and problem["tag"] == "{foo}"


def test_other_transition_kinds_are_counted(tmp_path: Path) -> None:
    """Phase 65 item 11: a kind since 1.20.0 or an array of transitions
    counts as `other`, named in the text only when there are any."""
    folder = synthetic(tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest["items"][0]["transition"] = {
        "kind": "wipe", "direction": "left", "seconds": 1}
    manifest["items"][5]["transition"] = [
        {"kind": "dissolve", "seconds": 1}]
    (folder / "manifest.json").write_text(json.dumps(manifest))
    data = report.build_report(folder)
    assert data["transitions"] == {"pictures": 3, "dissolve": 1, "fade": 0,
                                   "other": 2, "cut": 0, "noCarry": 0}
    assert ("Transitions: 3 picture items: 1 dissolve, 0 fade, 2 other, "
            "0 cut") in report.format_text(data)
    plain = report.format_text(report.build_report(synthetic(tmp_path)))
    assert "other" not in plain.split("Transitions:")[1].split("\n")[0]


def test_layered_pictures_are_counted(tmp_path: Path) -> None:
    """The `layers` section (docs/plan.md Phase 64 item 9): image items
    with layers, their layers and the files those name."""
    data = report.build_report(synthetic(tmp_path))
    assert data["layers"] == {"items": 0, "lines": 0, "layers": 0,
                              "animated": 0, "holding": 0, "files": 0}
    assert "Layered pictures" not in report.format_text(data)
    sprite = {"x": 1, "y": 2, "width": 3, "height": 4}
    manifest = {"schemaVersion": 1, "width": 1280, "height": 720,
                "items": [
                    _image("a", "One.", layers=[
                        {"file": "eve.png", **sprite},
                        {"file": "ann.png", **sprite}]),
                    _image("b", "Two.", layers=[
                        {"file": "eve.png", **sprite}]),
                    _image("c", "Three.")]}
    folder = _write_folder(tmp_path / "layered", manifest,
                           ["a.jpg", "b.jpg", "c.jpg", "eve.png", "ann.png"])
    data = report.build_report(folder)
    assert data["layers"] == {"items": 2, "lines": 0, "layers": 3,
                              "animated": 0, "holding": 0, "files": 2}
    assert data["unusedFiles"] == []
    assert "Layered pictures: 2 items with 3 layers (2 files)" in \
        report.format_text(data)


def test_layers_on_videos_and_animations_are_counted(tmp_path: Path) -> None:
    """Phase 65 item 2: a video's and an animation's layers count as an
    image's do, and their files are used, never listed as unused."""
    sprite = {"x": 1, "y": 2, "width": 3, "height": 4}
    manifest = {"schemaVersion": 1, "width": 1280, "height": 720,
                "items": [
                    {"id": "v", "type": "video", "file": "v.mp4",
                     "poster": "v.poster.jpg", "durationSeconds": 2,
                     "layers": [{"file": "eve.png", **sprite}]},
                    {"id": "f", "type": "animation",
                     "frames": ["f.f000.jpg", "f.f001.jpg"], "fps": 2,
                     "loopCount": 1,
                     "layers": [{"file": "ann.png", **sprite},
                                {"file": "eve.png", **sprite}]}]}
    folder = _write_folder(tmp_path / "layered", manifest,
                           ["v.mp4", "v.poster.jpg", "f.f000.jpg",
                            "f.f001.jpg", "eve.png", "ann.png", "spare.png"])
    data = report.build_report(folder)
    assert data["layers"] == {"items": 2, "lines": 0, "layers": 3,
                              "animated": 0, "holding": 0, "files": 2}
    assert data["unusedFiles"] == ["spare.png"]


def test_animated_and_nested_layers_are_counted(tmp_path: Path) -> None:
    """Phase 65 item 8: every layer at any depth counts, the animated and
    holding ones on their own too, and every frame and inner layer's
    file is used."""
    box = {"x": 1, "y": 2, "width": 3, "height": 4}
    manifest = {"schemaVersion": 1, "width": 1280, "height": 720,
                "items": [
                    _image("a", "One.", layers=[
                        {"frames": ["f0.png", "f1.png"], "fps": 2, **box},
                        {**box, "layers": [
                            {"file": "eve.png", **box},
                            {"frames": ["f1.png", "f2.png"], "fps": 1,
                             **box}]}])]}
    folder = _write_folder(tmp_path / "nested", manifest,
                           ["a.jpg", "f0.png", "f1.png", "f2.png", "eve.png",
                            "spare.png"])
    data = report.build_report(folder)
    assert data["layers"] == {"items": 1, "lines": 0, "layers": 4,
                              "animated": 2, "holding": 1, "files": 4}
    assert data["unusedFiles"] == ["spare.png"]
    assert ("Layered pictures: 1 items with 4 layers (4 files, 2 animated, "
            "1 holding layers)") in report.format_text(data)


def test_sprites_over_the_readers_picture_are_counted(tmp_path: Path
                                                      ) -> None:
    """Phase 65 item 4b: a text item's sprites count as lines with sprites
    over the reader's picture, their files used; an empty list shows
    none and is not counted."""
    sprite = {"x": 1, "y": 2, "width": 3, "height": 4}
    manifest = {"schemaVersion": 1, "width": 1280, "height": 720,
                "items": [
                    _image("a", "One."),
                    {"id": "b", "type": "text", "text": "Eve.",
                     "layers": [{"file": "eve.png", **sprite}]},
                    {"id": "c", "type": "text", "text": "Gone.",
                     "layers": []}]}
    folder = _write_folder(tmp_path / "over", manifest,
                           ["a.jpg", "eve.png", "spare.png"])
    data = report.build_report(folder)
    assert data["layers"] == {"items": 0, "lines": 1, "layers": 1,
                              "animated": 0, "holding": 0, "files": 1}
    assert data["unusedFiles"] == ["spare.png"]
    assert "; 1 line with sprites over the reader's picture" in \
        report.format_text(data)


PUSH = {"tracks": {"zoom": {"from": 1, "steps": [
    {"to": 1.2, "seconds": 25}]}}}
LOOP = {"tracks": {"xalign": {"from": 0, "steps": [
    {"to": 1, "seconds": 8}], "repeat": True}},
    "leave": {"tracks": {"alpha": {"from": 1, "steps": [
        {"to": 0, "seconds": 1}]}}}}


def test_motion_is_counted(tmp_path: Path) -> None:
    """Phase 65 item 6: picture items and layers with a `motion` (a text
    item's sprites too), those going on for ever and those with a
    leave; no `Motion:` line without any."""
    data = report.build_report(synthetic(tmp_path))
    assert data["motion"] == {"items": 0, "layers": 0, "forever": 0,
                              "leave": 0}
    assert "Motion:" not in report.format_text(data)
    sprite = {"x": 1, "y": 2, "width": 3, "height": 4}
    manifest = {"schemaVersion": 1, "width": 1280, "height": 720,
                "items": [
                    _image("a", "One.", motion=PUSH, layers=[
                        {"file": "eve.png", **sprite, "motion": LOOP}]),
                    _image("b", "Two.", motion=LOOP),
                    {"id": "c", "type": "text", "text": "Eve.",
                     "layers": [{"file": "eve.png", **sprite,
                                 "motion": PUSH}]}]}
    folder = _write_folder(tmp_path / "moving", manifest,
                           ["a.jpg", "b.jpg", "eve.png"])
    data = report.build_report(folder)
    assert data["motion"] == {"items": 2, "layers": 2, "forever": 2,
                              "leave": 2}
    assert "Motion: 2 items, 2 layers (2 for ever, 2 with a leave)" in \
        report.format_text(data)


def test_bubble_files_are_referenced(tmp_path: Path) -> None:
    """A text box's bubble pictures (docs/plan.md Phase 64 item 10) are
    files the folder uses, never listed as unused."""
    border = {"left": 8, "top": 8, "right": 8, "bottom": 8}
    manifest = {"schemaVersion": 1, "width": 1280, "height": 720,
                "boxes": {"phone": {
                    "x": 10, "y": 10, "width": 300, "height": 400,
                    "bubbles": {"in": {"file": "in.png", "border": border},
                                "out": {"file": "out.png",
                                        "border": border}}}},
                "items": [_image("a", "One."),
                          _text("b", "Hi.", box="phone")]}
    folder = _write_folder(tmp_path / "boxed", manifest,
                           ["a.jpg", "in.png", "out.png", "spare.png"])
    data = report.build_report(folder)
    assert data["unusedFiles"] == ["spare.png"]


def test_unused_files_leave_out_the_players_own(tmp_path: Path) -> None:
    data = report.build_report(synthetic(tmp_path))
    assert data["unusedFiles"] == ["media/ab/old.webm", "stray.jpg"]


def test_language_files_and_their_lines_are_referenced(tmp_path: Path
                                                       ) -> None:
    folder = synthetic(tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest["languages"] = ["de"]
    (folder / "manifest.json").write_text(json.dumps(manifest))
    lang = {"language": "de",
            "items": {"ask": {"text": "Wohin{bad}?"}},
            "voice": {"tracks": {"r1": {"file": "lang/de/lines/r1.webm",
                                        "durationSeconds": 1}},
                      "items": {"ask": "r1"}}}
    (folder / "lang").mkdir()
    (folder / "lang" / "de.json").write_text(json.dumps(lang))
    for name in ("lang/de.js", "lang/de/lines/r1.webm.js", "lang/fr.json"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text("x")
    data = report.build_report(folder)
    # The unlisted fr.json is not the player's: no manifest lists it.
    assert data["unusedFiles"] == ["lang/fr.json", "media/ab/old.webm",
                                   "stray.jpg"]
    assert [(p["file"], p["where"], p["tag"]) for p in data["textTags"]] \
        == [("manifest.json", "item right-1", "{foo}"),
            ("lang/de.json", "item ask", "{bad}")]


def test_per_language_pictures_count_and_are_referenced(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A language file's `files` (Phase 61 item 6): the replacements are
    referenced files, and the report counts how many of the manifest's
    pictures each language replaces."""
    folder = with_languages(tmp_path)
    lang = json.loads((folder / "lang" / "de.json").read_text())
    lang["files"] = {"intro.jpg": "lang/de/media/intro.jpg",
                     "end.jpg": "lang/de/media/end.jpg",
                     "nowhere.jpg": "lang/de/media/nowhere.jpg"}
    language_file.write_language_file(folder, lang)
    for name in ("intro.jpg", "end.jpg", "spare.jpg"):
        (folder / "lang" / "de" / "media").mkdir(parents=True,
                                                 exist_ok=True)
        (folder / "lang" / "de" / "media" / name).write_text("x")
    data = report.build_report(folder)
    # intro, right-1 and end are the pictures; de replaces two of them.
    assert data["pictures"] == {"de": {"replaced": 2, "pictures": 3}}
    assert data["unusedFiles"] == ["lang/de/media/spare.jpg",
                                   "media/ab/old.webm", "stray.jpg"]
    _code, out, _err = run_cli(["report", str(folder)], capsys)
    assert out.splitlines()[-3:] == [
        "  de: 5 of 14 strings (35.7%); 9 missing, 1 stale, 1 unchecked, "
        "1 long",
        "    pictures replaced: 2 of 3",
        "  fr: no readable lang/fr.json"]


def test_route_pictures_are_counted_named_and_referenced(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Pictures on choice rows (Phase 61 item 7): the report counts the
    decisions with a pictured route, names each route's picture, and a
    route picture is a referenced file and a picture a language may
    replace."""
    folder = synthetic(tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest["branches"][0]["routes"][1]["picture"] = "stray.jpg"
    (folder / "manifest.json").write_text(json.dumps(manifest))
    data = report.build_report(folder)
    assert data["picturedDecisions"] == 1
    left, right = data["timing"]["decisions"][0]["routes"]
    assert (left["picture"], right["picture"]) == (None, "stray.jpg")
    assert data["unusedFiles"] == ["media/ab/old.webm"]
    _code, out, _err = run_cli(["report", str(folder)], capsys)
    lines = out.splitlines()
    assert lines[1] == ("Synthetic: 6 items, 1 decision (1 with route "
                        "pictures), 1280 x 720")
    assert ('    route right "Right" (right-1..right-1, ending, picture '
            'stray.jpg): 2 s, 1 item') in lines
    assert '    route left "Left" (left-1..left-2, continuing): 8 s, ' \
        '2 items' in lines


def test_no_pictures_line_without_replacements(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = with_languages(tmp_path)
    assert report.build_report(folder)["pictures"] == {
        "de": {"replaced": 0, "pictures": 3}}
    _code, out, _err = run_cli(["report", str(folder)], capsys)
    assert "pictures replaced" not in out


def with_languages(tmp_path: Path) -> Path:
    """The synthetic folder listing de, partly translated, and fr, whose
    file is missing."""
    folder = synthetic(tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest["languages"] = ["de", "fr"]
    (folder / "manifest.json").write_text(json.dumps(manifest))
    sha = language_file.base_hash
    lang = {"language": "de",
            "title": {"text": "Synthetisch", "from": sha("Synthetic")},
            "speakers": {"Mei": "Mei"},
            "items": {
                # Long: over 1.5 times its base and the longest base text.
                "intro": {"text": "Z" * 200, "from": sha("A" * 50)},
                "ask": {"text": "Wohin?", "from": "00000000"},  # stale
                "left-1": {"text": "b" * 10},  # unchecked
            }}
    language_file.write_language_file(folder, lang)
    return folder


def test_coverage_per_language(tmp_path: Path) -> None:
    """14 base strings: the title, 4 speakers, 6 item texts, the prompt
    and 2 labels; de translates 5. The validator's own counts."""
    folder = with_languages(tmp_path)
    data = report.build_report(folder)
    assert data["language"] == "en"
    assert data["languages"] == ["de", "fr"]
    assert data["coverage"] == {"de": {
        "strings": 14, "translated": 5, "missing": 9, "stale": 1,
        "unchecked": 1, "long": 1, "percent": 35.7}}
    manifest = json.loads((folder / "manifest.json").read_text())
    assert data["coverage"] == validate_content.language_coverage(
        manifest, folder)


def test_coverage_text(tmp_path: Path,
                       capsys: pytest.CaptureFixture[str]) -> None:
    folder = with_languages(tmp_path)
    code, out, err = run_cli(["report", str(folder)], capsys)
    assert code == 0 and err == ""
    assert out.splitlines()[-4:] == [
        "",
        "Translation coverage: 2 languages, base en",
        "  de: 5 of 14 strings (35.7%); 9 missing, 1 stale, 1 unchecked, "
        "1 long",
        "  fr: no readable lang/fr.json",
    ]
    code, out, _err = run_cli(["report", str(folder), "--json"], capsys)
    assert json.loads(out)["coverage"]["de"]["translated"] == 5


def test_no_coverage_section_without_languages(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = synthetic(tmp_path)
    assert report.build_report(folder)["coverage"] == {}
    _code, out, _err = run_cli(["report", str(folder)], capsys)
    assert "Translation coverage" not in out


def test_longest_lines(tmp_path: Path) -> None:
    longest = report.build_report(synthetic(tmp_path))["longestLines"]
    assert [line["id"] for line in longest] == [
        "left-1", "intro", "left-2", "end", "ask", "right-1"]
    first = longest[0]
    assert first == {"id": "left-1", "speaker": "Mei", "length": 100,
                     "start": "B" * 60, "cut": True}
    # Shown code points: the tags are not counted.
    assert longest[2]["length"] == 40 and not longest[2]["cut"]
    assert longest[1]["speaker"] is None


def test_longest_lines_stop_at_twenty(tmp_path: Path) -> None:
    items = [_image("pic", "start")] + [
        _text(f"line-{n:02d}", "w" * (n + 1)) for n in range(30)]
    folder = _write_folder(tmp_path / "many", {
        "schemaVersion": 1, "width": 10, "height": 10, "items": items},
        ["pic.jpg"])
    longest = report.build_report(folder)["longestLines"]
    assert len(longest) == 20
    assert longest[0]["id"] == "line-29" and longest[-1]["id"] == "line-10"


# ---------------------------------------------------------------------------
# The hold rule
# ---------------------------------------------------------------------------

def holds(items: list[dict], **top) -> list[float]:
    return report.item_holds({"items": items, **top})


def test_animation_and_video_hold_for_their_loops_unless_a_line_follows(
) -> None:
    animation = {"id": "a", "type": "animation", "fps": 8, "loopCount": 10,
                 "frames": ["f0.jpg", "f1.jpg", "f2.jpg", "f3.jpg"]}
    video = {"id": "v", "type": "video", "file": "v.mp4",
             "poster": "v.jpg", "durationSeconds": 10, "startSeconds": 2,
             "endSeconds": 6, "loopStartSeconds": 4, "loopCount": 3}
    # 4 frames * 10 loops / 8 fps = 5 s; the video's passes 4 + 2 * 2 s.
    assert holds([animation, video]) == [5000, 8000]
    assert holds([{**video, "holdSeconds": 2.5}]) == [2500]
    # In a chain, the line's hold alone.
    assert holds([animation, _text("t", "x")]) == [1500, 1500]


def test_a_line_in_parts_holds_each_part() -> None:
    """Phase 66 item 6 (docs/content-format.md, "Text tags" and "Timing"):
    each part its text hold, of the code points no hold before it
    counted, and a timed part its seconds; a {nw} line its hold, and with
    a timed pause at its end those seconds."""
    long = "x" * 50
    assert holds([_text("three", "One,{w} two,{w} three.")]) == [4500]
    # 0.2 s, then the hold of the 53 code points shown since the line began.
    assert holds([_text("timed", f"{long}{{w=0.2}} y.")]) == [200 + 53 * 60]
    assert holds([_text("gone", "Gone.{nw}")]) == [1500]
    assert holds([_text("gone", "Gone.{w=0.4}{nw}")]) == [400]
    assert report.part_holds("A{w=1}B{w}C") == (2500, 1500)


def test_a_line_in_parts_holds_its_media_and_voice_on_its_last_part(
) -> None:
    """The voice started with the first part: the last part holds for what
    is left of it; a picture's loops hold the last part too."""
    tracks = {"long": {"file": "long.mp3", "durationSeconds": 5}}
    voiced = _text("v", "A{w}B.")
    voiced["audio"] = {"voice": "long"}
    assert report.item_holds({"items": [voiced],
                              "audio": {"tracks": tracks}}) == [5000]
    animation = {"id": "a", "type": "animation", "fps": 1, "loopCount": 4,
                 "frames": ["f0.jpg"], "text": "A{w}B."}
    assert holds([animation]) == [1500 + 4000]


def test_a_picture_that_does_not_carry_on_starts_no_chain() -> None:
    """Phase 61 item 2: with `carries: false` the line after a picture
    shows another one, so the picture holds for its loops or passes as
    with no line after it, and its minPlaySeconds floor binds no line."""
    animation = {"id": "a", "type": "animation", "fps": 8, "loopCount": 10,
                 "frames": ["f0.jpg", "f1.jpg", "f2.jpg", "f3.jpg"],
                 "carries": False}
    assert holds([_image("p"), animation, _text("t", "x")]) \
        == [1500, 5000, 1500]
    video = {"id": "v", "type": "video", "file": "v.mp4",
             "poster": "v.jpg", "durationSeconds": 3, "minPlaySeconds": 10,
             "carries": False}
    assert holds([_image("p"), video, _text("t1", "x")]) \
        == [1500, 3000, 1500]


def test_pictures_that_do_not_carry_on_are_counted(tmp_path: Path) -> None:
    manifest = {"schemaVersion": 1, "width": 1280, "height": 720,
                "items": [_image("p"), _image("card", carries=False),
                          _text("t", "x"), _image("q", carries=True)]}
    folder = _write_folder(tmp_path / "game", manifest,
                           ["p.jpg", "card.jpg", "q.jpg"])
    data = report.build_report(folder)
    assert data["transitions"] == {"pictures": 3, "dissolve": 0, "fade": 0,
                                   "other": 0, "cut": 3, "noCarry": 1}
    assert ("Transitions: 3 picture items: 0 dissolve, 0 fade, 3 cut; 1 "
            "does not carry on") in report.format_text(data)


def test_animation_frame_seconds_set_its_loop_time() -> None:
    """Phase 60 item 7: a loop is the sum of `frameSeconds`, not
    len(frames) / fps (docs/content-format.md, "Timing")."""
    animation = {"id": "a", "type": "animation", "fps": 8, "loopCount": 3,
                 "frames": ["f0.jpg", "f1.jpg", "f2.jpg"],
                 "frameSeconds": [0.5, 1.25, 0.25], "holdLastFrame": True}
    # (0.5 + 1.25 + 0.25) s * 3 loops = 6 s; fps alone would give 1.125 s.
    assert holds([animation]) == [6000]
    assert report.animation_loop_ms(animation) == 6000
    # Followed by a line, the line's hold alone, held frame or not.
    assert holds([animation, _text("t", "x")]) == [1500, 1500]
    # frameSeconds that do not fit the frames are ignored, as the player
    # ignores them: 3 frames * 3 loops / 8 fps = 1.125 s, floored.
    assert holds([{**animation, "frameSeconds": [9.0]}]) == [1500]
    long = {**animation, "fps": 1, "frameSeconds": [9.0]}
    assert holds([long]) == [9000]


def test_chain_exit_floor_and_voice_lines() -> None:
    video = {"id": "v", "type": "video", "file": "v.mp4",
             "poster": "v.jpg", "durationSeconds": 1, "minPlaySeconds": 10}
    # The last line waits until 10 s have passed since the video showed.
    assert holds([video, _text("t1", "x"), _text("t2", "y")]) \
        == [1500, 1500, 7000]
    tracks = {"tracks": {"v1": {"file": "v1.m4a", "durationSeconds": 4,
                                "startSeconds": 1}}}
    assert holds([_image("p", "short", audio={"voice": "v1"})],
                 audio=tracks) == [3000]


def test_language_factor() -> None:
    line = _image("p", "x" * 20)
    assert holds([line]) == [1500]
    assert holds([line], language="ja") == [pytest.approx(2604)]
    assert report.reading_factor("zh-TW") == 2.82
    assert report.reading_factor("zh") == 2.85
    assert report.reading_factor("de") == 1


def test_shortest_reading_plays_every_route_of_a_pure_choice(
        tmp_path: Path) -> None:
    items = [_image("a", "x"), _text("b", "x"), _text("c", "x"),
             _text("d", "x")]
    branches = [{"id": "d", "after": "a", "prompt": "?", "routes": [
        {"id": "r1", "label": "1", "start": "b", "end": "b",
         "result": "return"},
        {"id": "r2", "label": "2", "start": "c", "end": "c",
         "result": "return"}]}]
    folder = _write_folder(tmp_path / "pure", {
        "schemaVersion": 1, "width": 10, "height": 10, "items": items,
        "branches": branches}, ["a.jpg"])
    timing = report.build_report(folder)["timing"]
    assert timing["shortestMs"] == 4 * 1500
    assert timing["decisions"][0]["continueAt"] is None
    # With an ending route, the reading may stop at its end.
    branches[0]["routes"][1]["result"] = "ending"
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 10, "height": 10, "items": items,
        "branches": branches}))
    assert report.build_report(folder)["timing"]["shortestMs"] == 2 * 1500


def test_a_span_holding_a_decision_and_a_span_then(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A route with `then` counts its span and every span read after it
    through a span's `then`; a span lists the decisions it holds and its
    own `then`, and the routes reaching it through a chain; the shortest
    reading walks a span as a route (fixtures/route-shapes.json, "a span
    holding a decision, and a span's then"; every item 1.5 s)."""
    shapes = json.loads((REPO_ROOT / "fixtures" / "route-shapes.json")
                        .read_text(encoding="utf-8"))["cases"]
    shape = next(c for c in shapes if c["name"]
                 == "a span holding a decision, and a span's then")
    items = [_image(shape["items"][0], "x")] + [
        _text(i, "x") for i in shape["items"][1:]]
    folder = _write_folder(tmp_path / "holding", {
        "schemaVersion": 1, "width": 10, "height": 10, "items": items,
        "branches": shape["branches"]}, ["i0.jpg"])
    timing = report.build_report(folder)["timing"]
    assert timing["unreachable"] == []
    # i0, c0, j0, e0.
    assert timing["shortestMs"] == 4 * 1500
    fork, inside = timing["decisions"]
    a = fork["routes"][0]
    # a0, then scene (s0, n0, x0, y0, s1) and coda (k0).
    assert (a["then"], a["items"]) == ("scene", 7)
    coda, scene = fork["shared"]  # `shared`'s, then `sharedHolding`'s
    assert (scene["then"], scene["nested"]) == ("coda", ["inside"])
    assert coda["reachedFrom"] == ["fork/a", "fork/b", "inside/x"]
    x = inside["routes"][0]
    assert (x["then"], x["items"]) == ("coda", 2)
    code, out, _err = run_cli(["report", str(folder)], capsys)
    assert code == 0
    assert ("    shared span scene (s0..s1, ending, then coda): 8 s, 5 "
            "items; reached from routes fork/a, fork/b; holds decision "
            "inside") in out.splitlines()


def test_the_shortest_reading_ends_inside_a_held_route(
        tmp_path: Path) -> None:
    """An ending route of a decision a span holds is the quickest way to
    an ending: i0, a0, s0, n0, x0 (no `then` on x now)."""
    shapes = json.loads((REPO_ROOT / "fixtures" / "route-shapes.json")
                        .read_text(encoding="utf-8"))["cases"]
    shape = json.loads(json.dumps(next(
        c for c in shapes
        if c["name"] == "a span holding a decision, and a span's then")))
    del shape["branches"][1]["routes"][0]["then"]
    items = [_image(shape["items"][0], "x")] + [
        _text(i, "x") for i in shape["items"][1:]]
    folder = _write_folder(tmp_path / "holding", {
        "schemaVersion": 1, "width": 10, "height": 10, "items": items,
        "branches": shape["branches"]}, ["i0.jpg"])
    timing = report.build_report(folder)["timing"]
    # c0 stays the quickest way on: i0, c0, j0, e0 (4) against i0, a0,
    # s0, n0, x0 (5).
    assert timing["shortestMs"] == 4 * 1500
    folder2 = _write_folder(tmp_path / "longer", {
        "schemaVersion": 1, "width": 10, "height": 10,
        "items": items + [_text(f"z{k}", "x") for k in range(3)],
        "branches": shape["branches"]}, ["i0.jpg"])
    # The story's tail is 3 items longer, so the held ending wins: 5.
    assert report.build_report(folder2)["timing"]["shortestMs"] == \
        5 * 1500


def test_shared_spans_count_once_and_per_route_with_then(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A shared span's items count once in the story's total and not in
    the main line; a route with `then` counts its span, which is listed
    after its decision's routes; the shortest reading goes through a
    route's span, a nested route's to an enclosing decision included
    (fixtures/route-shapes.json, "shared spans"; every item 1.5 s)."""
    shapes = json.loads((REPO_ROOT / "fixtures" / "route-shapes.json")
                        .read_text(encoding="utf-8"))["cases"]
    shape = next(c for c in shapes if c["name"] == "shared spans")
    items = [_image(shape["items"][0], "x")] + [
        _text(i, "x") for i in shape["items"][1:]]
    folder = _write_folder(tmp_path / "spans", {
        "schemaVersion": 1, "width": 10, "height": 10, "items": items,
        "branches": shape["branches"]}, ["s0.jpg"])
    timing = report.build_report(folder)["timing"]
    # Every item is shown: the end of fight's span after sneak/x offers
    # sneak again (Phase 60 item 9i2), as `kinetic routes` says.
    assert timing["unreachable"] == []
    assert timing["everything"] == {"items": 17, "ms": 17 * 1500}
    assert timing["mainLine"] == {"items": 3, "ms": 3 * 1500}
    # fight/a then fail: s0, a0, a1, f0, f1.
    assert timing["shortestMs"] == 5 * 1500
    fight, sneak, look = timing["decisions"]
    a, b, _c = fight["routes"]
    assert (a["then"], a["items"], a["ms"]) == ("fail", 4, 4 * 1500)
    # b0, sneak's routes x0, y0, w0, k0 nested in it, and b2.
    assert (b["then"], b["items"]) == (None, 6)
    assert fight["shared"] == [{
        "id": "fail", "start": "f0", "end": "f1", "result": "ending",
        "between": False, "then": None, "nested": [],
        "reachedFrom": ["fight/a", "sneak/x"], "items": 2, "ms": 3000}]
    x = sneak["routes"][0]
    assert (x["then"], x["items"]) == ("fail", 3)
    u1 = look["routes"][0]
    assert (u1["then"], u1["items"]) == ("tail", 2)
    code, out, _err = run_cli(["report", str(folder)], capsys)
    assert code == 0
    lines = out.splitlines()
    for expected in [
        '    route a "Attack" (a0..a1, ending, then fail): 6 s, 4 items',
        '    route b "Sneak" (b0..b2, continue): 9 s, 6 items; holds '
        'decision sneak',
        "    shared span fail (f0..f1, ending): 3 s, 2 items; reached from "
        "routes fight/a, sneak/x",
        '    route x "Run" (x0..x0, ending, then fail): 4 s, 3 items',
    ]:
        assert expected in lines, (expected, out)


def test_shortest_reading_through_a_continuing_shared_span(
        tmp_path: Path) -> None:
    """A route whose span continues is a way on through its decision,
    timed with its span."""
    items = [_image("a", "x"), _text("b", "x"), _text("c", "x"),
             _text("k", "x"), _text("k2", "x"), _text("j", "x")]
    branches = [{"id": "d", "after": "a", "prompt": "?",
                 "continuingRoute": "r2", "continueAt": "j",
                 "routes": [
                     {"id": "r1", "label": "1", "start": "b", "end": "b",
                      "result": "continue", "then": "s"},
                     {"id": "r2", "label": "2", "start": "c", "end": "c",
                      "then": "s"}],
                 "shared": [{"id": "s", "start": "k", "end": "k2",
                             "result": "continue"}]}]
    folder = _write_folder(tmp_path / "cont", {
        "schemaVersion": 1, "width": 10, "height": 10, "items": items,
        "branches": branches}, ["a.jpg"])
    timing = report.build_report(folder)["timing"]
    # a, a route, its span's two items, j.
    assert timing["shortestMs"] == 5 * 1500
    assert timing["everything"] == {"items": 6, "ms": 6 * 1500}
    assert timing["mainLine"] == {"items": 2, "ms": 2 * 1500}


@pytest.mark.parametrize("routes", [2, 3])
def test_shortest_reading_plays_a_between_span_between_routes(
        tmp_path: Path, routes: int,
        capsys: pytest.CaptureFixture[str]) -> None:
    """A pure choice's between-only span plays between each two of its
    routes, not after the last: one time fewer than it has routes
    (docs/content-format.md, "Branches", `between`; every item 1.5 s)."""
    names = ["b", "c", "e"][:routes]
    items = [_image("a", "x")] + [_text(n, "x") for n in names] + [
        _text("g", "x"), _text("g2", "x"), _text("j", "x")]
    branches = [{"id": "d", "after": "a", "prompt": "?", "routes": [
        {"id": f"r{n}", "label": str(n), "start": at, "end": at,
         "then": "gap"} for n, at in enumerate(names)],
        "shared": [{"id": "gap", "start": "g", "end": "g2",
                    "between": True}]}]
    folder = _write_folder(tmp_path / "between", {
        "schemaVersion": 1, "width": 10, "height": 10, "items": items,
        "branches": branches}, ["a.jpg"])
    timing = report.build_report(folder)["timing"]
    # a, every route, the span's two items between each two, j.
    assert timing["shortestMs"] == (2 + routes + 2 * (routes - 1)) * 1500
    assert timing["decisions"][0]["shared"][0]["between"] is True
    code, out, _err = run_cli(["report", str(folder)], capsys)
    assert code == 0
    assert "    shared span gap (g..g2, ending, between routes, not after " \
        "the last): 3 s, 2 items; reached from routes " in out, out


def test_unreachable_items_are_counted_apart(tmp_path: Path) -> None:
    # `lost` lies between the last route's end and the join: in no route.
    items = [_image("a", "x"), _text("b", "x"), _text("b2", "x"),
             _text("lost", "x"), _text("c", "x")]
    branches = [{"id": "d", "after": "a", "prompt": "?",
                 "continuingRoute": "r1", "continueAt": "c", "routes": [
                     {"id": "r1", "label": "1", "start": "b", "end": "b"},
                     {"id": "r2", "label": "2", "start": "b2",
                      "end": "b2"}]}]
    folder = _write_folder(tmp_path / "lost", {
        "schemaVersion": 1, "width": 10, "height": 10, "items": items,
        "branches": branches}, ["a.jpg"])
    timing = report.build_report(folder)["timing"]
    assert timing["unreachable"] == ["lost"]
    assert timing["everything"] == {"items": 4, "ms": 4 * 1500}
    assert timing["mainLine"] == {"items": 2, "ms": 2 * 1500}


# ---------------------------------------------------------------------------
# Output and exit codes
# ---------------------------------------------------------------------------

def test_text_output(tmp_path: Path, capsys: pytest.CaptureFixture[str]
                     ) -> None:
    folder = synthetic(tmp_path)
    code, out, err = run_cli(["report", str(folder)], capsys)
    assert code == 0 and err == ""
    lines = out.splitlines()
    assert lines[0] == f"kinetic report: {folder} (Kinetic " \
                       f"{version_line().split()[1]})"
    assert lines[1] == "Synthetic: 6 items, 1 decision, 1280 x 720"
    for expected in [
        "  every item once (what Play all routes reads): 16 s, 6 items",
        "  shortest reading to an ending: 6 s",
        "  main line (in no route): 6 s, 3 items",
        '  decision d1 after ask, joins at end: "Go where?"',
        '    route left "Left" (left-1..left-2, continuing): 8 s, 2 items',
        '    route right "Right" (right-1..right-1, ending): 2 s, 1 item',
        "Speakers: 4 speakers, 5 lines; narration 1 line",
        '    "Mai" (1) and "Mei" (2): differ by one letter',
        "Characters: 2 entries (1 with nameColor, 1 with textColor)",
        "  no speaker uses: Nobody",
        "Transitions: 3 picture items: 1 dissolve, 0 fade, 2 cut",
        "Text tag problems: 1",
        "  manifest.json: item right-1: unknown text tag '{foo}': the "
        "player leaves out the tag and shows its text",
        "Unused files (nothing references them): 2",
        "  media/ab/old.webm",
        "  stray.jpg",
        "Longest lines (shown code points): top 6",
    ]:
        assert expected in lines, expected
    assert any(line.startswith("    100  left-1   Mei      \"BBB")
               and line.endswith('..."') for line in lines), lines[-7:]


def test_json_output_is_the_same_report(tmp_path: Path,
                                        capsys: pytest.CaptureFixture[str]
                                        ) -> None:
    folder = synthetic(tmp_path)
    code, out, _err = run_cli(["report", str(folder), "--json"], capsys)
    assert code == 0
    assert json.loads(out) == report.build_report(folder)


def test_exit_2_for_an_unreadable_folder(tmp_path: Path,
                                         capsys: pytest.CaptureFixture[str]
                                         ) -> None:
    code, out, err = run_cli(["report", str(tmp_path / "missing")], capsys)
    assert (code, out) == (2, "")
    assert "is not a folder" in err
    (tmp_path / "empty").mkdir()
    code, _out, err = run_cli(["report", str(tmp_path / "empty")], capsys)
    assert code == 2 and "has no manifest.json or manifest.js" in err
    (tmp_path / "bad").mkdir()
    (tmp_path / "bad" / "manifest.json").write_text("{not json")
    code, _out, err = run_cli(["report", str(tmp_path / "bad")], capsys)
    assert code == 2 and "cannot read the manifest" in err


def test_a_shim_alone_reads(tmp_path: Path,
                            capsys: pytest.CaptureFixture[str]) -> None:
    folder = synthetic(tmp_path)
    text = (folder / "manifest.json").read_text()
    (folder / "manifest.json").unlink()
    (folder / "manifest.js").write_text(
        f"window.KINETIC_MANIFEST = {text};\n")
    code, out, _err = run_cli(["report", str(folder)], capsys)
    assert code == 0 and "Synthetic: 6 items" in out


def test_exit_2_for_bad_arguments(capsys: pytest.CaptureFixture[str]
                                  ) -> None:
    for argv in (["report"], ["report", "a", "--bogus"], ["nonsense"], []):
        with pytest.raises(SystemExit) as stop:
            kinetic_cli.main(argv)
        assert stop.value.code == 2, argv
    capsys.readouterr()


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        kinetic_cli.main(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out == version_line() + "\n"


def test_installed_command(tmp_path: Path) -> None:
    """The console script runs the same report (the editable install)."""
    kinetic = Path(sys.executable).parent / "kinetic"
    if not kinetic.exists():
        pytest.skip("no kinetic console script in this venv")
    run = subprocess.run([str(kinetic), "report", str(synthetic(tmp_path))],
                         capture_output=True, text=True, check=False)
    assert run.returncode == 0 and "Synthetic: 6 items" in run.stdout


@pytest.mark.skipif(not (DEMO / "manifest.json").is_file(),
                    reason="fixtures/demo not built (fixtures/build_demo.py)")
def test_the_demo_reports(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run_cli(["report", str(DEMO)], capsys)
    assert code == 0 and err == ""
    assert "every item once (what Play all routes reads):" in out
    data = report.build_report(DEMO)
    manifest = json.loads((DEMO / "manifest.json").read_text())
    assert data["items"] == len(manifest["items"])
    assert data["timing"]["unreachable"] == []
    # Every item but the red door's "Choose again", a route going back
    # (`returnTo`), which Play all routes never reads (Phase 63 item 12).
    assert data["timing"]["everything"]["items"] == \
        len(manifest["items"]) - 1
    assert data["unusedFiles"] == []
    assert data["textTags"] == []
    assert data["transitions"]["dissolve"] >= 1
    assert data["transitions"]["fade"] >= 1
    assert data["characters"]["entries"] >= 1
    assert data["coverage"] == {}


LANG_DEMO = REPO_ROOT / "fixtures" / "lang-demo"


@pytest.mark.skipif(not (LANG_DEMO / "manifest.json").is_file(),
                    reason="fixtures/lang-demo not built "
                           "(fixtures/build_lang_demo.py)")
def test_the_lang_demo_reports_its_coverage(
        capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _err = run_cli(["report", str(LANG_DEMO)], capsys)
    assert code == 0
    assert out.splitlines()[-4:] == [
        "Translation coverage: 3 languages, base en",
        "  de: 83 of 84 strings (98.8%); 1 missing, 1 stale, 0 unchecked, "
        "0 long",
        "  ja: 84 of 84 strings (100%); 0 missing, 0 stale, 0 unchecked, "
        "0 long",
        "  ar: 84 of 84 strings (100%); 0 missing, 0 stale, 0 unchecked, "
        "0 long",
    ]


# ---------------------------------------------------------------------------
# Chapters (docs/plan.md Phase 61 item 3): each chapter's reading time, the
# items a reading from the opening shows from its start to the next one's
# in array order, wherever it starts
# ---------------------------------------------------------------------------

def chaptered(tmp_path: Path, chapters: list) -> Path:
    folder = synthetic(tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest["chapters"] = chapters
    (folder / "manifest.json").write_text(json.dumps(manifest))
    return folder


def test_reading_time_per_chapter(tmp_path: Path) -> None:
    folder = chaptered(tmp_path, [
        {"id": "c1", "label": "The Start", "start": "intro"},
        {"id": "c2", "label": "The {i}End{/i}", "start": "end"}])
    timing = report.build_report(folder)["timing"]
    # c1 holds intro, ask and both routes: 3000 + 1500 + 8400 + 1500.
    assert timing["chapters"] == [
        {"id": "c1", "label": "The Start", "start": "intro", "items": 5,
         "ms": 14400},
        {"id": "c2", "label": "The {i}End{/i}", "start": "end", "items": 1,
         "ms": 1800}]
    assert timing["beforeChapters"] == {"items": 0, "ms": 0}
    lines = report.format_text(report.build_report(folder)).splitlines()
    assert "  chapters:" in lines
    assert '    chapter c1 "The Start" (from intro): 14 s, 5 items' in lines
    assert '    chapter c2 "The {i}End{/i}" (from end): 2 s, 1 item' in lines
    assert not any("before the first chapter" in line for line in lines)


def test_items_before_the_first_chapter_count_apart(tmp_path: Path) -> None:
    folder = chaptered(tmp_path, [
        # In a route (docs/plan.md Phase 63 item 1): it runs on in array
        # order, over the other route and the join too.
        {"id": "c2", "label": "Left", "start": "left-1"},
        {"id": "c1", "label": "Asking", "start": "ask"}])
    data = report.build_report(folder)
    assert data["timing"]["beforeChapters"] == {"items": 1, "ms": 3000}
    assert data["timing"]["chapters"] == [
        {"id": "c1", "label": "Asking", "start": "ask", "items": 1,
         "ms": 1500},
        {"id": "c2", "label": "Left", "start": "left-1", "items": 4,
         "ms": 11700}]
    assert "    before the first chapter: 3 s, 1 item" in \
        report.format_text(data).splitlines()


def test_no_chapters_print_nothing(tmp_path: Path) -> None:
    data = report.build_report(synthetic(tmp_path))
    assert data["timing"]["chapters"] == []
    assert data["timing"]["beforeChapters"] is None
    assert "chapters:" not in report.format_text(data)


def test_chapters_with_malformed_branches_have_no_figures(tmp_path: Path
                                                          ) -> None:
    folder = chaptered(tmp_path, [
        {"id": "c1", "label": "The Start", "start": "intro"}])
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest["branches"][0]["routes"][1]["start"] = "left-2"
    (folder / "manifest.json").write_text(json.dumps(manifest))
    data = report.build_report(folder)
    assert data["timing"]["chapters"] == [
        {"id": "c1", "label": "The Start", "start": "intro", "items": None,
         "ms": None}]
    assert '    chapter c1 "The Start" (from intro)' in \
        report.format_text(data).splitlines()


# ---------------------------------------------------------------------------
# Timed items (moveOn, docs/plan.md Phase 66 item 1)
# ---------------------------------------------------------------------------

def test_a_timed_item_holds_its_own_time() -> None:
    """No text hold and no chain: its seconds, or its loops or passes."""
    flip = {"id": "f", "type": "animation", "fps": 25, "loopCount": 2,
            "frames": ["f0.jpg", "f1.jpg"], "moveOn": "media"}
    clip = {"id": "v", "type": "video", "file": "v.mp4", "poster": "v.jpg",
            "durationSeconds": 3, "moveOn": "media"}
    assert holds([_image("t", moveOn=0.04), flip, clip, _text("l", "x")]) \
        == [40, 160, 3000, 1500]
    assert holds([{"id": "p", "type": "text", "moveOn": 0}]) == [0]
    # A line with text waits for the reader, whatever its moveOn says.
    assert holds([_image("w", "Words.", moveOn=0.5)]) == [1500]


def test_timed_items_and_their_time_per_route(tmp_path: Path) -> None:
    manifest = {
        "schemaVersion": 1, "width": 1280, "height": 720,
        "items": [
            _image("intro", "A" * 50),
            _image("black", moveOn=0.5),
            _text("ask", "Which way?"),
            _image("left-1", moveOn=0.04),
            _image("left-2", moveOn=0.04),
            _text("left-3", "Left."),
            _image("right-1", "Right."),
            _image("end", "The end."),
        ],
        "branches": [{
            "id": "d1", "after": "ask", "prompt": "Where?",
            "routes": [
                {"id": "left", "label": "Left", "start": "left-1",
                 "end": "left-3"},
                {"id": "right", "label": "Right", "start": "right-1",
                 "end": "right-1"},
            ],
            "continuingRoute": "left", "continueAt": "end",
        }],
    }
    folder = _write_folder(tmp_path / "game", manifest, [
        "intro.jpg", "black.jpg", "left-1.jpg", "left-2.jpg", "right-1.jpg",
        "end.jpg"])
    built = report.build_report(folder)
    timing = built["timing"]
    assert timing["mainLine"] == {"items": 4, "ms": 3000 + 500 + 1500 + 1500,
                                  "timedItems": 1, "timedMs": 500}
    left, right = timing["decisions"][0]["routes"]
    assert (left["timedItems"], left["timedMs"]) == (2, 80)
    assert left["ms"] == 80 + 1500
    assert "timedItems" not in right
    text = report.format_text(built)
    assert "route left \"Left\"" in text
    assert "2 s, 3 items (2 timed, 0.1 s)" in text


PART_HOLDS = json.loads(
    (REPO_ROOT / "docs" / "part-holds.json")
    .read_text(encoding="utf-8"))


def test_part_holds_settings_are_the_reports() -> None:
    """docs/part-holds.json's cases hold at the settings report uses."""
    assert PART_HOLDS["settings"] == {
        "minHoldMs": report.MIN_HOLD_MS, "msPerChar": report.MS_PER_CHAR,
        "readingSpeed": report.READING_SPEED}


@pytest.mark.parametrize("case", PART_HOLDS["cases"],
                         ids=[c["name"] for c in PART_HOLDS["cases"]])
def test_part_holds_shared_case(case: dict) -> None:
    """Phase 66 item 8: `kinetic report` holds a line in parts as the
    player's machine does, part by part (the machine passes the same
    cases in player/src/machine/partholds.test.ts)."""
    assert report.part_hold_list(case["text"]) == case["holds"]
    before, last = report.part_holds(case["text"])
    assert (before, last) == (sum(case["holds"][:-1]), case["holds"][-1])
    assert report.text_hold_ms(case["text"]) == sum(case["holds"])


def test_a_pause_tag_in_a_prompt_or_label_is_a_tag_problem(
        tmp_path: Path) -> None:
    """Phase 66 item 8: a prompt or a route label shows whole, so a tag
    that paces a line there is listed with the tag problems, as the
    validator warns of it; one in an item's text is not."""
    folder = synthetic(tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text())
    branch = manifest["branches"][0]
    branch["prompt"] = "Go{w} where?"
    branch["routes"][0]["label"] = "Left{p}now"
    (folder / "manifest.json").write_text(json.dumps(manifest))
    data = report.build_report(folder)
    assert [(p["where"], p["kind"], p["tag"]) for p in data["textTags"]
            if p["kind"] == report.WHOLE_PAUSE] == [
        ("decision d1 prompt", "whole-pause", "{w}"),
        ("decision d1 route left label", "whole-pause", "{p}")]
    assert data["textTags"][-1]["message"] == (
        "'{p}' paces only an item's line: a prompt or a route label shows "
        "whole, so the player shows it as a line break")


# ---------------------------------------------------------------------------
# Stops with no line (docs/plan.md Phase 67 item 11)
# ---------------------------------------------------------------------------

def _clip(item_id: str, **extra) -> dict:
    return {"id": item_id, "type": "video", "file": f"{item_id}.mp4",
            "poster": f"{item_id}.poster.jpg", "durationSeconds": 2,
            **extra}


def _flip(item_id: str, **extra) -> dict:
    return {"id": item_id, "type": "animation", "fps": 10, "loopCount": 1,
            "frames": [f"{item_id}.f000.jpg", f"{item_id}.f001.jpg"], **extra}


def stops_folder(tmp_path: Path) -> Path:
    """Each kind of stop with no line, on the main line, in a route, in a
    nested route and in a shared span, beside items that are no such
    stop: a line, a timed picture, a timed video."""
    items = [
        _image("opening"),                            # stop: main line
        _text("hello", "Good morning.", speaker="Mei"),
        _image("wait", moveOn=0.5),                   # timed: no stop
        _text("ask", "Which way?"),                   # d1's after item
        _flip("left-pic"),                            # stop: d1/left
        _text("left-line", "The left path."),
        _text("left-ask", "Run or hide?"),            # d2's after item
        _text("hide-line", "You hide."),
        _clip("run-clip"),                            # stop: d2/run
        _image("left-end"),                           # stop: d2's join
        {"id": "right-line", "type": "text", "text": "  "},  # stop: d1/right
        _text("right-end", "The right path."),
        _image("caught-pic"),                         # stop: span caught
        _text("caught-line", "Caught!"),
        _image("join", "Home again."),                # d1's join
        _clip("clip", moveOn="media"),                # timed: no stop
        _image("last", ""),                           # stop: main line
    ]
    branches = [
        {"id": "d1", "after": "ask", "prompt": "Where?",
         "routes": [
             {"id": "left", "label": "Left", "start": "left-pic",
              "end": "left-end"},
             {"id": "right", "label": "Right", "start": "right-line",
              "end": "right-end"},
         ],
         "continuingRoute": "right", "continueAt": "join",
         "shared": [{"id": "caught", "start": "caught-pic",
                     "end": "caught-line"}]},
        {"id": "d2", "after": "left-ask", "prompt": "Run?",
         "routes": [
             {"id": "hide", "label": "Hide", "start": "hide-line",
              "end": "hide-line"},
             {"id": "run", "label": "Run", "start": "run-clip",
              "end": "run-clip", "then": "caught"},
         ],
         "continuingRoute": "hide", "continueAt": "left-end"},
    ]
    files = ["opening.jpg", "wait.jpg", "left-pic.f000.jpg",
             "left-pic.f001.jpg",
             "run-clip.mp4", "run-clip.poster.jpg", "left-end.jpg",
             "caught-pic.jpg", "join.jpg", "clip.mp4", "clip.poster.jpg",
             "last.jpg"]
    return _write_folder(tmp_path / "stops", {
        "schemaVersion": 1, "title": "Stops", "width": 10, "height": 10,
        "items": items, "branches": branches}, files)


def _stop(item_id: str, kind: str, before: dict | None,
          decision: str | None = None, route: str | None = None,
          span: str | None = None) -> dict:
    return {"id": item_id, "type": kind, "decision": decision,
            "route": route, "span": span, "lineBefore": before}


def _before(item_id: str, text: str, speaker: str | None = None) -> dict:
    return {"id": item_id, "speaker": speaker, "text": text}


def test_stops_with_no_line_by_type_route_and_line_before(
        tmp_path: Path) -> None:
    """Each item with no non-empty `text` and no `moveOn`, whatever its
    type, in item order, with the route or shared span holding it (the
    narrowest) and the nearest line on the path back: a route's first
    item goes back to its decision's `after` item, a shared span's to the
    end of the first route going on to it, a join to its continuing
    route's end, any other item to the item before it."""
    data = report.build_report(stops_folder(tmp_path))
    assert data["timing"]["branchProblems"] == []
    stops = data["stopsWithNoLine"]
    assert stops["counts"] == {"image": 4, "animation": 1, "video": 1,
                               "text": 1}
    ask = _before("ask", "Which way?")
    run_or_hide = _before("left-ask", "Run or hide?")
    assert stops["stops"] == [
        _stop("opening", "image", None),
        _stop("left-pic", "animation", ask, "d1", "left"),
        _stop("run-clip", "video", run_or_hide, "d2", "run"),
        _stop("left-end", "image", _before("hide-line", "You hide."),
              "d1", "left"),
        _stop("right-line", "text", ask, "d1", "right"),
        _stop("caught-pic", "image", run_or_hide, "d1", span="caught"),
        _stop("last", "image", _before("join", "Home again.")),
    ]


def test_stops_with_no_line_text_and_json(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = stops_folder(tmp_path)
    code, out, err = run_cli(["report", str(folder)], capsys)
    assert code == 0 and err == ""
    lines = out.splitlines()
    head = lines.index("Stops with no line (no text, no moveOn): 7 "
                       "(image 4, animation 1, video 1, text 1)")
    assert lines[head + 1:head + 8] == [
        "  opening (image, main line); line before: none",
        '  left-pic (animation, route d1/left); line before: ask, '
        '"Which way?"',
        '  run-clip (video, route d2/run); line before: left-ask, '
        '"Run or hide?"',
        '  left-end (image, route d1/left); line before: hide-line, '
        '"You hide."',
        '  right-line (text, route d1/right); line before: ask, '
        '"Which way?"',
        '  caught-pic (image, shared span d1/caught); line before: '
        'left-ask, "Run or hide?"',
        '  last (image, main line); line before: join, "Home again."',
    ]
    code, out, _err = run_cli(["report", str(folder), "--json"], capsys)
    assert code == 0
    assert json.loads(out)["stopsWithNoLine"] == \
        report.build_report(folder)["stopsWithNoLine"]


def test_a_folder_with_no_stop_with_no_line(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = synthetic(tmp_path)
    assert report.build_report(folder)["stopsWithNoLine"] == {
        "counts": {"image": 0, "animation": 0, "video": 0, "text": 0},
        "stops": []}
    code, out, _err = run_cli(["report", str(folder)], capsys)
    assert code == 0
    assert "Stops with no line (no text, no moveOn): none" in \
        out.splitlines()
    code, out, _err = run_cli(["report", str(folder), "--json"], capsys)
    assert json.loads(out)["stopsWithNoLine"]["stops"] == []


def test_stops_with_no_line_name_twenty_and_cut_long_lines(
        tmp_path: Path) -> None:
    """The text names the first 20 and counts the rest, which the JSON
    lists; the line before shows its speaker and its first 60 shown
    characters, as the longest lines do."""
    items = [_image("pic", "{b}" + "w" * 70 + "{/b}", speaker="Ana")] + [
        _image(f"still-{n:02d}") for n in range(25)]
    folder = _write_folder(tmp_path / "many", {
        "schemaVersion": 1, "width": 10, "height": 10, "items": items},
        ["pic.jpg"] + [f"still-{n:02d}.jpg" for n in range(25)])
    data = report.build_report(folder)
    stops = data["stopsWithNoLine"]
    assert stops["counts"]["image"] == 25 and len(stops["stops"]) == 25
    assert stops["stops"][-1]["lineBefore"] == _before("pic", "w" * 70,
                                                       "Ana")
    lines = report.format_text(data).splitlines()
    head = lines.index("Stops with no line (no text, no moveOn): 25 "
                       "(image 25)")
    assert lines[head + 1] == ("  still-00 (image, main line); line before: "
                               f'pic, Ana: "{"w" * 60}..."')
    assert lines[head + 20].startswith("  still-19 ")
    assert lines[head + 21] == "  and 5 more stops (--json lists them all)"
