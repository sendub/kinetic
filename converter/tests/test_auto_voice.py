"""Ren'Py auto-voice files (docs/plan.md Phase 63 item 11).

A game's literal `config.auto_voice` pattern, filled with each line's
translation identifier, names the voice file of every line with no
`voice` statement of its own. kinetic-extract ships the files it finds
as the lines' `audio.voice` tracks, a replacement under
`tl/<language>/` as that language file's own recording (`voice`), and
counts matched and missing lines per language in the summary, the build
ledger and `kinetic report`. An explicit `voice` statement wins; a
pattern that is not a literal string is reported and unused;
`--no-auto-voice` turns it off. All sound here is generated.
"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any

import pytest

from kinetic_extract import media_tools
from kinetic_extract import rpa as rpa_mod
from kinetic_extract.cli import main as cli_main
from kinetic_extract.media_cli import main as media_main
from kinetic_extract.report import build_report, format_text
from test_renpy_translations import ident
from test_rpa import tiny_png_bytes, write_rpa

REPO_ROOT = Path(__file__).resolve().parents[2]

SCRIPT = """\
define e = Character(_("Eve"))

label start:
    scene bg
    "One."
    e "Two."
    voice "other.ogg"
    "Three."
    "Four."
    voice sustain
    "Five."
    "Six."
"""

OPTIONS = 'define config.auto_voice = "voice/{id}.ogg"\n'

ONE = ident("start", '"One."')
TWO = ident("start", 'e "Two."')
THREE_PLAIN = ident("start", '"Three."')
FOUR = ident("start", '"Four."')
FIVE = ident("start", "voice sustain", '"Five."')
SIX = ident("start", '"Six."')


@pytest.fixture(autouse=True)
def _caches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rpa_mod.reset_cache()
    monkeypatch.setenv("KINETIC_EXTRACT_CACHE", str(tmp_path / "cache"))


def tone(out: Path, hz: int, seconds: float = 0.6) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [*media_tools.ffmpeg_cmd(), "-y", "-f", "lavfi", "-i",
         f"sine=frequency={hz}:sample_rate=22050:duration={seconds}",
         "-c:a", "libvorbis", str(out)],
        capture_output=True, text=True, check=False)
    assert proc.returncode == 0 and out.is_file(), proc.stderr


def make_project(root: Path, options: str = OPTIONS,
                 tl: bool = True, full: bool = False) -> Path:
    """The synthetic game: auto-voice files for One (in an archive), Two,
    Three (whose own `voice` statement wins), Five and Six (under
    audio/), none for Four; a German translation of One, Two, Four and
    Six, with its own recordings of One and Four (Four's base file is
    missing) and of Five (a line it does not translate). ``full``: it
    translates every line, the title and the speaker too."""
    game = root / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(SCRIPT, encoding="utf-8")
    (game / "options.rpy").write_text(options, encoding="utf-8")
    (game / "bg.png").write_bytes(tiny_png_bytes((20, 40, 60)))
    tone(game / "other.ogg", 300)
    tone(root / "one.ogg", 400)
    write_rpa(game / "voices.rpa", {
        f"voice/{ONE}.ogg": (root / "one.ogg").read_bytes()})
    tone(game / "voice" / f"{TWO}.ogg", 500)
    tone(game / "voice" / f"{THREE_PLAIN}.ogg", 600)
    tone(game / "voice" / f"{FIVE}.ogg", 700)
    tone(game / "audio" / "voice" / f"{SIX}.ogg", 800)
    if tl:
        blocks = "".join(
            f"translate german {ident_}:\n    {line}\n\n"
            for ident_, line in ((ONE, '"Eins."'), (TWO, 'e "Zwei."'),
                                 (FOUR, '"Vier."'), (SIX, '"Sechs."')))
        if full:
            three = ident("start", 'voice "other.ogg"', '"Three."')
            blocks += (f'translate german {three}:\n    voice "other.ogg"\n'
                       f'    "Drei."\n\n'
                       f'translate german {FIVE}:\n    voice sustain\n'
                       f'    "Fünf."\n\n'
                       'translate german strings:\n'
                       '    old "proj"\n    new "Projekt"\n'
                       '    old "Eve"\n    new "Eva"\n')
        tl_dir = game / "tl" / "german"
        tl_dir.mkdir(parents=True)
        (tl_dir / "script.rpy").write_text(blocks, encoding="utf-8")
        tone(tl_dir / "voice" / f"{ONE}.ogg", 410)
        tone(tl_dir / "voice" / f"{FOUR}.ogg", 420)
        tone(tl_dir / "voice" / f"{FIVE}.ogg", 430)
    return game.parent


def extract(project: Path, out: Path, *flags: str) -> str:
    """Run kinetic-extract; its printed summary."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert cli_main([str(project), str(out), "--language-map",
                         "german=de", *flags]) == 0
    return buf.getvalue()


def read(out: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return manifest, ledger


def voices(manifest: dict[str, Any]) -> dict[str, str | None]:
    """Each line's text -> the asset its voice track was shipped from."""
    return {item["text"]: (item.get("audio") or {}).get("voice")
            for item in manifest["items"] if "text" in item}


def validate(out: Path, *flags: str) -> str:
    """The validator's stderr; it must pass."""
    proc = subprocess.run(
        [sys.executable, "-m", "kinetic_extract.kinetic_cli", "validate",
         str(out), *flags], capture_output=True, text=True,
        check=False, cwd=REPO_ROOT)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc.stderr


def only_coverage_warnings(stderr: str) -> None:
    """The partial translation's own warnings, nothing about voices."""
    lines = [line for line in stderr.splitlines()
             if line.startswith("warning:")]
    assert lines and all("no translation" in line for line in lines), \
        stderr


def test_auto_voice_files_become_the_lines_voices(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    out = tmp_path / "out"
    printed = extract(project, out)
    manifest, ledger = read(out)
    tracks = manifest["audio"]["tracks"]
    by_text = voices(manifest)
    sources = {track_id: ledger["audioTracks"][track_id]["asset"]
               for track_id in tracks}
    assert {text: sources.get(track) for text, track in by_text.items()} \
        == {
        "One.": f"game/voices.rpa!voice/{ONE}.ogg",
        "Two.": f"game/voice/{TWO}.ogg",
        # The line's own voice statement wins.
        "Three.": "game/other.ogg",
        "Four.": None,
        # voice sustain plays no file: the line takes its own.
        "Five.": f"game/voice/{FIVE}.ogg",
        "Six.": f"game/audio/voice/{SIX}.ogg",
    }
    # Voice tracks play once, as a voice statement's do.
    assert all("loop" not in tracks[t] for t in by_text.values() if t)

    # German: its own recordings of One and Four; Five's is of a line
    # it does not translate; Two and Six play the base files.
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    assert de["keepOriginalVoice"] is True
    items = {item["text"]: item["id"] for item in manifest["items"]
             if "text" in item}
    assert set(de["voice"]["items"]) == {items["One."], items["Four."]}
    de_tracks = de["voice"]["tracks"]
    de_sources = {track_id: entry["asset"] for track_id, entry
                  in ledger["autoVoice"]["languages"]["de"]["tracks"]
                  .items()}
    assert {track: de_sources[track]
            for track in de["voice"]["items"].values()} == {
        de["voice"]["items"][items["One."]]:
            f"game/tl/german/voice/{ONE}.ogg",
        de["voice"]["items"][items["Four."]]:
            f"game/tl/german/voice/{FOUR}.ogg"}
    for track in de_tracks.values():
        assert (out / track["file"]).is_file()
        assert track["file"].startswith("media/")
        assert track["durationSeconds"] > 0.5

    auto = ledger["autoVoice"]
    assert auto["pattern"] == "voice/{id}.ogg"
    assert auto["source"] == "game/options.rpy:1"
    assert auto["used"] is True
    assert auto["base"] == {
        "lines": 5, "matched": 4, "missing": 1, "notShipped": 0,
        "explicit": 1, "noIdentifier": 0,
        "missingExamples": [f"voice/{FOUR}.ogg ({items['Four.']})"]}
    assert {k: v for k, v in auto["languages"]["de"].items()
            if k != "tracks"} == {
        "lines": 5, "matched": 5, "own": 2, "missing": 0, "notShipped": 0,
        "untranslated": 1, "missingExamples": []}
    # The shipped recordings are no longer counted as sounds not shipped.
    de_stats = ledger["translations"]["languages"]["de"]
    assert de_stats["voices_shipped"] == 2
    assert de_stats["not_shipped"] == {
        "sounds": [f"game/tl/german/voice/{FIVE}.ogg"]}

    lines = printed.splitlines()
    assert (f'auto-voice: "voice/{{id}}.ogg" (game/options.rpy:1): 4 of 5 '
            "lines matched, 1 missing; lines with a voice statement of "
            "their own 1") in lines
    assert ("  de: 5 of 5 lines matched (2 own recordings), 0 missing, "
            "own recordings of untranslated lines 1") in lines

    only_coverage_warnings(validate(out))

    report = build_report(out)
    assert report["autoVoice"]["base"]["matched"] == 4
    assert report["autoVoice"]["languages"]["de"]["own"] == 2
    text = format_text(report)
    assert ('Auto-voice files ("voice/{id}.ogg", game/options.rpy:1): '
            "base 4 of 5 lines matched, 1 missing") in text
    assert "  de: 5 of 5 lines matched (2 own recordings), 0 missing" in text
    assert not report["unusedFiles"]

    # rebuild makes every shipped voice file again from its source.
    assert media_main(["rebuild", str(project), str(out)]) == 0
    redo = tmp_path / "redo"
    assert media_main(["rebuild", str(project), str(out), "--out",
                       str(redo)]) == 0
    for file in [t["file"] for t in tracks.values()] + \
            [t["file"] for t in de_tracks.values()]:
        assert (redo / file).read_bytes() == (out / file).read_bytes()


def test_no_auto_voice_ships_none(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    out = tmp_path / "out"
    printed = extract(project, out, "--no-auto-voice")
    manifest, ledger = read(out)
    assert voices(manifest) == {"One.": None, "Two.": None,
                                "Three.": "other", "Four.": None,
                                "Five.": None, "Six.": None}
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    assert "voice" not in de
    assert ledger["autoVoice"] == {
        "pattern": "voice/{id}.ogg", "source": "game/options.rpy:1",
        "statement": 'define config.auto_voice = "voice/{id}.ogg"',
        "used": "off"}
    assert ("auto-voice: config.auto_voice at game/options.rpy:1: off "
            "(--no-auto-voice)") in printed.splitlines()
    assert "Auto-voice files: off (--no-auto-voice)" in format_text(
        build_report(out))
    only_coverage_warnings(validate(out))


def test_a_complete_translation_validates_strictly(tmp_path: Path) -> None:
    """Every line translated: Five's own recording is used too, and
    the folder passes `kinetic validate --strict`."""
    project = make_project(tmp_path, full=True)
    out = tmp_path / "out"
    extract(project, out)
    manifest, ledger = read(out)
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    items = {item["text"]: item["id"] for item in manifest["items"]
             if "text" in item}
    assert set(de["voice"]["items"]) == {items["One."], items["Four."],
                                        items["Five."]}
    counts = ledger["autoVoice"]["languages"]["de"]
    assert (counts["matched"], counts["own"], counts["untranslated"]) == \
        (5, 3, 0)
    assert validate(out, "--strict") == ""


def test_a_computed_pattern_is_reported_and_unused(tmp_path: Path) -> None:
    project = make_project(tmp_path, options=textwrap.dedent("""\
        init python:
            def voice_name(identifier):
                return "voice/" + identifier + ".ogg"
            config.auto_voice = voice_name
        """), tl=False)
    out = tmp_path / "out"
    printed = extract(project, out)
    manifest, ledger = read(out)
    assert [t for t in voices(manifest).values() if t] == ["other"]
    assert ledger["autoVoice"]["used"] == "notLiteral"
    assert ledger["autoVoice"]["pattern"] is None
    assert any(r["source"] == "game/options.rpy:4"
               and "not a literal string" in r["reason"]
               for r in ledger["report"])
    assert ("auto-voice: config.auto_voice at game/options.rpy:4: not "
            "used (see the report below)") in printed.splitlines()


def test_a_pattern_with_another_field_is_reported(tmp_path: Path) -> None:
    project = make_project(
        tmp_path, options='define config.auto_voice = "{lang}/{id}.ogg"\n',
        tl=False)
    out = tmp_path / "out"
    extract(project, out)
    manifest, ledger = read(out)
    assert [t for t in voices(manifest).values() if t] == ["other"]
    assert ledger["autoVoice"]["used"] == "notFilled"
    assert any("cannot be filled" in r["reason"] for r in ledger["report"])


def test_a_game_without_auto_voice_has_no_section(tmp_path: Path) -> None:
    project = make_project(tmp_path, options="define config.name = 'X'\n",
                           tl=False)
    out = tmp_path / "out"
    printed = extract(project, out)
    _manifest, ledger = read(out)
    assert "autoVoice" not in ledger
    assert "auto-voice" not in printed
    report = build_report(out)
    assert report["autoVoice"] is None
    assert "Auto-voice" not in format_text(report)


def test_the_last_assignment_wins_and_none_turns_it_off(
        tmp_path: Path) -> None:
    project = make_project(tmp_path, options=textwrap.dedent("""\
        define config.auto_voice = "voice/{id}.ogg"
        init python:
            config.auto_voice = None
        """), tl=False)
    out = tmp_path / "out"
    printed = extract(project, out)
    manifest, ledger = read(out)
    assert [t for t in voices(manifest).values() if t] == ["other"]
    assert "autoVoice" not in ledger
    assert "auto-voice" not in printed


MENU_SCRIPT = """\
define e = Character("Eve")

label start:
    scene bg
    "Before."
    menu:
        e "Which way?"
        "Left":
            "Went left."
        "Right":
            "Went right."
    "After."
"""


def test_lines_in_routes_take_their_files(tmp_path: Path) -> None:
    """Route lines take their auto-voice files as any line does; the
    menu's caption, the decision's prompt, is no line and not counted."""
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(MENU_SCRIPT, encoding="utf-8")
    (game / "options.rpy").write_text(OPTIONS, encoding="utf-8")
    (game / "bg.png").write_bytes(tiny_png_bytes((20, 40, 60)))
    for k, code in enumerate(('"Before."', 'e "Which way?"',
                              '"Went left."', '"After."')):
        tone(game / "voice" / f"{ident('start', code)}.ogg", 300 + 50 * k)
    out = tmp_path / "out"
    extract(game.parent, out)
    manifest, ledger = read(out)
    assert {text: bool(track) for text, track in voices(manifest).items()} \
        == {"Before.": True, "Went left.": True, "Went right.": False,
            "After.": True}
    assert manifest["branches"][0]["prompt"] == "Which way?"
    base = ledger["autoVoice"]["base"]
    assert (base["lines"], base["matched"], base["missing"]) == (4, 3, 1)
    assert validate(out, "--strict") == ""


def test_episodes_each_use_their_own_files(tmp_path: Path) -> None:
    """Two projects in one game: each line takes its own project's file,
    and the counts cover both."""
    first = make_project(tmp_path / "a")
    second = make_project(tmp_path / "b")
    out = tmp_path / "out"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert cli_main([str(first), str(second), str(out),
                         "--language-map", "german=de"]) == 0
    manifest, ledger = read(out)
    voiced = [item for item in manifest["items"]
              if (item.get("audio") or {}).get("voice")]
    assert len(voiced) == 10
    assert {ledger["audioTracks"][i["audio"]["voice"]]["asset"]
            for i in voiced if i["id"].startswith("ep2-")} >= {
        f"game/voice/{TWO}.ogg"}
    assert ledger["autoVoice"]["base"]["matched"] == 8
    de = ledger["autoVoice"]["languages"]["de"]
    assert (de["lines"], de["own"]) == (10, 4)
    assert sorted(entry["asset"] for entry in de["tracks"].values()) == [
        f"ep1:game/tl/german/voice/{FOUR}.ogg",
        f"ep1:game/tl/german/voice/{ONE}.ogg",
        f"ep2:game/tl/german/voice/{FOUR}.ogg",
        f"ep2:game/tl/german/voice/{ONE}.ogg"]
    assert media_main(["rebuild", str(first), str(second), str(out)]) == 0


def test_a_group_of_the_games_own_say_lines_shares_its_file(
        tmp_path: Path) -> None:
    """A game that registers its own say statement `translatable=True`
    groups its say lines into one translation block (docs/plan.md Phase
    64 item 12b): Ren'Py plays the block's file at each of them."""
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(
        'define e = Character("Eve")\n'
        'init python:\n'
        '    renpy.register_statement("", parse=p, execute=x,\n'
        '                             translatable=True)\n'
        'label start:\n'
        '    scene bg\n'
        '    "One."\n'
        '    e "Two."\n'
        '    return\n', encoding="utf-8")
    (game / "options.rpy").write_text(OPTIONS, encoding="utf-8")
    (game / "bg.png").write_bytes(tiny_png_bytes((20, 40, 60)))
    # md5('"One."\r\ne "Two."\r\n'), first 8 hex digits.
    tone(game / "voice" / "start_932d2ea9.ogg", 500)
    out = tmp_path / "out"
    extract(game.parent, out)
    manifest, ledger = read(out)
    sources = {track: ledger["audioTracks"][track]["asset"]
               for track in manifest["audio"]["tracks"]}
    assert {text: sources.get(track)
            for text, track in voices(manifest).items()} == {
        "One.": "game/voice/start_932d2ea9.ogg",
        "Two.": "game/voice/start_932d2ea9.ogg"}
