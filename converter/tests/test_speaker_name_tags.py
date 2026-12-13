"""Text tags in a Character's name (docs/plan.md Phase 66 item 8b;
docs/extracting.md, "Colours and transitions", "Text tags in a name").

Ren'Py draws a Character's name with its text tags; the player draws an
item's `speaker` as written. The converter reads a name's tags: a
`{color}` over the whole name is the speaker's `nameColor` in
`characters`, over a Character's `who_color` or `color`, and every other
tag is stripped, its text kept, each noted in the build ledger's
`speakerNameTags` and counted on the run summary's `speaker name tags`
line. Names filled from `[name]` fields, given by `--values`, and
translated in a `translate strings` block are read the same. Each case
is a synthetic project extracted end to end, and the folder validates
with no warning.
"""

from __future__ import annotations

import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract import previous_ids, report, validate_content
from kinetic_extract.cli import main as cli_main
from kinetic_extract.presentation import (NAME_COLOR, STRIPPED,
                                          read_name_tags)

START = 'label start:\n    scene bg\n'


def extract(tmp_path: Path, script: str, *args: str,
            tl: dict[str, str] | None = None,
            ) -> tuple[Path, dict, dict, str]:
    """Extract a one-script project; (folder, manifest, ledger, run
    summary), after checking that `kinetic validate --strict` prints
    nothing and exits 0 (with ``tl``, whose lines go untranslated, that
    it warns of nothing but those lines)."""
    game = tmp_path / "proj" / "game"
    (game / "images").mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (32, 18), (40, 60, 80)).save(game / "images" / "bg.png")
    (game / "script.rpy").write_text(script, encoding="utf-8")
    for tag, text in (tl or {}).items():
        (game / "tl" / tag).mkdir(parents=True)
        (game / "tl" / tag / "names.rpy").write_text(text, encoding="utf-8")
    out = tmp_path / "out"
    printed = StringIO()
    with redirect_stdout(printed), redirect_stderr(StringIO()):
        assert cli_main([str(game.parent), str(out), *args]) == 0
    check, check_err = StringIO(), StringIO()
    with redirect_stdout(check), redirect_stderr(check_err):
        status = validate_content.main([str(out), "--strict", "--json"])
    result = json.loads(check.getvalue())
    if tl:
        assert all("no translation" in w
                   for w in result["warnings"].pop("translation"))
    else:
        assert status == 0
    assert result["problems"] == []
    assert not any(result["warnings"].values()), result["warnings"]
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return out, manifest, ledger, printed.getvalue()


def speakers(manifest: dict) -> list[str | None]:
    return [i.get("speaker") for i in manifest["items"] if "text" in i]


def summary_line(printed: str) -> str:
    return next(line for line in printed.splitlines()
                if line.startswith("speaker name tags:"))


def became(entry: dict) -> list[tuple[str, str]]:
    return [(t["tag"], t["became"]) for t in entry["tags"]]


def item_notes(ledger: dict) -> list[str]:
    return [n for item in ledger["items"].values()
            for n in item.get("notes", [])]


def test_a_colour_over_the_whole_name_is_its_name_colour(
        tmp_path: Path) -> None:
    script = ('define e = Character("{color=#f88}Eve{/color}")\n'
              + START + '    e "Hello."\n    e "Again."\n')
    _out, manifest, ledger, printed = extract(tmp_path, script)
    assert speakers(manifest) == ["Eve", "Eve"]
    assert manifest["characters"] == {"Eve": {"nameColor": "#ff8888"}}
    [entry] = ledger["speakerNameTags"]["names"]
    assert entry["name"] == "{color=#f88}Eve{/color}"
    assert (entry["speaker"], entry["lines"], entry["nameColor"]) == \
        ("Eve", 2, "#ff8888")
    assert became(entry) == [("{color=#f88}", NAME_COLOR)]
    assert "speaker name tags: 1 in 1 name (1 a name colour, 0 stripped)" \
        in summary_line(printed)
    assert "speaker colours: 1 of 1 speakers" in printed
    assert any("drawn as 'Eve'" in n for n in item_notes(ledger))


def test_the_tag_colour_wins_over_who_color(tmp_path: Path) -> None:
    """Ren'Py draws a text tag's colour over the style's: the tag wins,
    the define's `what_color` still colours the lines."""
    script = ('define e = Character("{color=#f88}Eve{/color}", '
              'who_color="#88f", what_color="#eeeeee")\n'
              'define c = Character("{color=#8f8}Cy{/color}", '
              'color="#8f8")\n'
              + START + '    e "Hello."\n    c "Hi."\n')
    _out, manifest, ledger, _printed = extract(tmp_path, script)
    assert speakers(manifest) == ["Eve", "Cy"]
    assert manifest["characters"] == {
        "Cy": {"nameColor": "#88ff88"},
        "Eve": {"nameColor": "#ff8888", "textColor": "#eeeeee"}}
    eve, cy = ledger["speakerNameTags"]["names"]
    assert "#8888ff" in eve["note"] and "gives way" in eve["note"]
    # The same colour twice: nothing to say.
    assert "note" not in cy


def test_bold_and_other_styles_are_stripped(tmp_path: Path) -> None:
    script = ('define b = Character("{b}{size=+4}Bo{/size}{/b}", '
              'color="#8f8")\n'
              'define f = Character("{font=x.ttf}{i}Fay{/i}{/font}")\n'
              + START + '    b "One."\n    f "Two."\n')
    _out, manifest, ledger, printed = extract(tmp_path, script)
    assert speakers(manifest) == ["Bo", "Fay"]
    # The define's colour moves to the name shown.
    assert manifest["characters"] == {"Bo": {"nameColor": "#88ff88"}}
    bo, fay = ledger["speakerNameTags"]["names"]
    assert became(bo) == [("{b}", STRIPPED), ("{size=+4}", STRIPPED)]
    assert became(fay) == [("{font=x.ttf}", STRIPPED), ("{i}", STRIPPED)]
    assert "carries a name's colour only" in bo["tags"][0]["why"]
    assert "speaker name tags: 4 in 2 names (0 a name colour, 4 stripped)" \
        in summary_line(printed)


def test_a_colour_over_part_of_the_name_is_stripped(tmp_path: Path) -> None:
    script = ('define e = Character("Eve {color=#f88}Jr{/color}")\n'
              + START + '    e "Hello."\n')
    _out, manifest, ledger, _printed = extract(tmp_path, script)
    assert speakers(manifest) == ["Eve Jr"]
    assert "characters" not in manifest
    [entry] = ledger["speakerNameTags"]["names"]
    assert became(entry) == [("{color=#f88}", STRIPPED)]
    assert "over part of the name" in entry["tags"][0]["why"]
    assert "nameColor" not in entry


def test_a_string_speaker_with_tags_is_read_too(tmp_path: Path) -> None:
    script = START + '    "{color=#f88}Stranger{/color}" "Psst."\n'
    _out, manifest, _ledger, _printed = extract(tmp_path, script)
    assert speakers(manifest) == ["Stranger"]
    assert manifest["characters"] == {"Stranger": {"nameColor": "#ff8888"}}


def test_an_interpolated_name_with_tags(tmp_path: Path) -> None:
    """A `[name]` field filled with a value holding tags shows them in
    Ren'Py, as a field's value is read for tags unless `!q` quotes it."""
    script = ('default pname = "{i}{color=#f88}Pat{/color}{/i}"\n'
              'define p = Character("[pname]")\n'
              + START + '    p "Hello."\n')
    _out, manifest, ledger, _printed = extract(tmp_path, script)
    assert speakers(manifest) == ["Pat"]
    assert manifest["characters"] == {"Pat": {"nameColor": "#ff8888"}}
    [entry] = ledger["speakerNameTags"]["names"]
    assert entry["name"] == "{i}{color=#f88}Pat{/color}{/i}"
    assert became(entry) == [("{i}", STRIPPED), ("{color=#f88}", NAME_COLOR)]


def test_a_name_given_by_values_with_tags(tmp_path: Path) -> None:
    script = ('define w = Character("{color=#f88}[who]{/color}")\n'
              + START +
              '    $ who = renpy.input("Your name?")\n'
              '    w "Hello."\n')
    given = tmp_path / "values.json"
    given.write_text(json.dumps({"who": "{b}Sam{/b}"}), encoding="utf-8")
    _out, manifest, ledger, _printed = extract(tmp_path / "run", script,
                                               "--values", str(given))
    assert speakers(manifest) == ["Sam"]
    assert manifest["characters"] == {"Sam": {"nameColor": "#ff8888"}}
    [entry] = ledger["speakerNameTags"]["names"]
    assert became(entry) == [("{color=#f88}", NAME_COLOR), ("{b}", STRIPPED)]


def test_a_translated_name_with_tags(tmp_path: Path) -> None:
    """The translation is found by the name as written, and its own tags
    are stripped: a translated name keeps the base name's colours."""
    script = ('define e = Character(_("{color=#f88}Eve{/color}"))\n'
              'define b = Character(_("{b}Bo{/b}"))\n'
              + START + '    e "Hello."\n    b "Hi."\n')
    tl = {"de": ('translate de strings:\n'
                 '    old "{color=#f88}Eve{/color}"\n'
                 '    new "{color=#8f8}Eva{/color}"\n'
                 '    old "{b}Bo{/b}"\n'
                 '    new "{i}Bodo{/i}"\n')}
    out, manifest, ledger, printed = extract(tmp_path, script, tl=tl)
    assert speakers(manifest) == ["Eve", "Bo"]
    assert manifest["characters"] == {"Eve": {"nameColor": "#ff8888"}}
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    assert de["speakers"] == {"Eve": "Eva", "Bo": "Bodo"}
    entries = ledger["speakerNameTags"]["languages"]["de"]
    assert [(e["speaker"], e["name"], e["shown"], became(e))
            for e in entries] == [
        ("Eve", "{color=#8f8}Eva{/color}", "Eva",
         [("{color=#8f8}", STRIPPED)]),
        ("Bo", "{i}Bodo{/i}", "Bodo", [("{i}", STRIPPED)])]
    assert "keeps the base name's colours" in entries[0]["tags"][0]["why"]
    assert "; 2 in translated names, stripped" in summary_line(printed)


def test_untagged_names_change_nothing(tmp_path: Path) -> None:
    script = ('define e = Character("Eve", color="#f88")\n'
              + START + '    e "Hello."\n')
    _out, manifest, ledger, printed = extract(tmp_path, script)
    assert speakers(manifest) == ["Eve"]
    assert "speakerNameTags" not in ledger
    assert "speaker name tags:" not in printed


# --- the reading itself -----------------------------------------------------

@pytest.mark.parametrize(("name", "shown", "color", "tags"), [
    # Spaces outside the colour do not stop it covering the name.
    (" {color=#f88}Eve{/color} ", " Eve ", "#ff8888",
     [("{color=#f88}", NAME_COLOR)]),
    # The innermost colour of a nest covers the whole name.
    ("{color=#f00}{color=#8f8}Eve{/color}{/color}", "Eve", "#88ff88",
     [("{color=#f00}", STRIPPED), ("{color=#8f8}", NAME_COLOR)]),
    # Two colours over the halves: neither is the name's.
    ("{color=#f88}E{/color}{color=#8f8}ve{/color}", "Eve", None,
     [("{color=#f88}", STRIPPED), ("{color=#8f8}", STRIPPED)]),
    # Ren'Py's other colour forms, the alpha dropped.
    ("{color=#ff888880}Eve{/color}", "Eve", "#ff8888",
     [("{color=#ff888880}", NAME_COLOR)]),
    ("{color=red}Eve{/color}", "Eve", None, [("{color=red}", STRIPPED)]),
    # A colour never closed covers the rest.
    ("{color=#f88}Eve", "Eve", "#ff8888", [("{color=#f88}", NAME_COLOR)]),
    ("Eve{w=0.5}", "Eve", None, [("{w=0.5}", STRIPPED)]),
    ("{#a note}Eve", "Eve", None, [("{#a note}", STRIPPED)]),
    ("{{Eve}", "{Eve}", None, []),
])
def test_read_name_tags(name: str, shown: str, color: str | None,
                        tags: list[tuple[str, str]]) -> None:
    read = read_name_tags(name)
    assert read is not None
    assert (read.shown, read.color) == (shown, color)
    assert [(t.tag, t.became) for t in read.tags] == tags


def test_a_name_with_no_tag_reads_as_none() -> None:
    assert read_name_tags("Eve") is None
    assert read_name_tags("Eve }") is None


def test_previous_ids_match_a_tagged_speaker_to_its_shown_name() -> None:
    """A folder converted before 1.21.0 kept the tags in `speaker`: its
    items are the same items as the new folder's (`--previous`)."""
    old = {"type": "text", "speaker": "{color=#f88}Eve{/color}", "text": "Hi"}
    new = {"type": "text", "speaker": "Eve", "text": "Hi"}
    assert previous_ids.item_key(old) == previous_ids.item_key(new)


def test_report_groups_a_tagged_name_with_its_shown_name() -> None:
    assert report.look_alike("{color=#f88}Eve{/color}", "Eve") == "text tags"
    assert report.look_alike("{b}eve{/b}", "Eve") == "case"
