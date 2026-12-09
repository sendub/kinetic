"""A game's custom text tags through the statement hook's TEXT_TAGS
(docs/plan.md Phase 64 item 13; docs/extracting.md, "Custom text tags").

The game and the hook are synthetic: a few lines, a menu, a creator-
defined statement and a German translation, each holding custom tags.

- A tag rewritten to a Kinetic tag, with an argument of its own and
  keeping the custom tag's; a tag left out keeping its text; a tag left
  out with its text; a self-closing tag left out.
- The table applied in a translated line, a choice label (and its
  translation) and a line the hook returned; a translation's `from`
  follows its rewritten base, so it is not stale.
- A tag no entry names kept as written and counted by name in the
  summary, the ledger and `kinetic report`, with or without a hook.
- A bad table a usage error (exit 2).
"""

from __future__ import annotations

import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract import report
from kinetic_extract.cli import main as cli_main
from kinetic_extract.conditions import LABEL_MAX
from kinetic_extract.custom_text_tags import (TextTagsError, apply,
                                              check_table, rewrite)
from kinetic_extract.language_file import base_hash

from test_jump_menus import run_kinetic
from test_renpy_translations import ident

TABLE = {"shout": "b", "red": "color=#ff0000", "big": "size",
         "shake": None, "aside": "drop", "beep": "drop"}

STOP = 'e "{shout}Stop{/shout} right there."'
SCRIPT = f'''\
define e = Character("Eve")
init python:
    renpy.register_statement("chat", parse=p, execute=x)
label start:
    scene bg
    {STOP}
    e "It is {{red}}red{{/red}} and {{big=40}}big{{/big}}."
    "She {{shake}}trembles{{/shake}}.{{aside}} (an aside){{/aside}}"
    "A beep.{{beep}} Then {{wave}}silence{{/wave}}."
    chat "{{shout}}Ping{{/shout}}"
    menu:
        "{{shout}}Run{{/shout}}":
            "You run."
        "Stay {{shake}}put{{/shake}}":
            "You stay."
    "The end."
    return
'''

TL = f'''\
translate german {ident("start", STOP)}:
    e "{{shout}}Halt{{/shout}} da."

translate german strings:
    old "{{shout}}Run{{/shout}}"
    new "{{shout}}Lauf{{/shout}}"
'''

HOOK = f'''\
"""A synthetic hook: a chat line, and the game's custom tags."""
TEXT_TAGS = {TABLE!r}


def chat(statement):
    return [{{"kind": "line", "text": statement["text"].strip('"')}}]
'''


def project(tmp_path: Path) -> Path:
    game = tmp_path / "proj" / "game"
    (game / "images").mkdir(parents=True)
    Image.new("RGB", (32, 18), (40, 60, 80)).save(game / "images" / "bg.png")
    (game / "script.rpy").write_text(SCRIPT, encoding="utf-8")
    (game / "tl" / "german").mkdir(parents=True)
    (game / "tl" / "german" / "script.rpy").write_text(TL, encoding="utf-8")
    return game.parent


def write_hook(tmp_path: Path, source: str = HOOK) -> Path:
    path = tmp_path / "tags_hook.py"
    path.write_text(source, encoding="utf-8")
    return path


def convert(tmp_path: Path, hook: Path | None
            ) -> tuple[Path, dict, dict, dict, str]:
    """(folder, manifest, de language file, ledger, summary)."""
    out = tmp_path / "out"
    argv = [str(project(tmp_path)), str(out)]
    if hook is not None:
        argv += ["--statement-hook", f"{hook}:chat"]
    buf = StringIO()
    with redirect_stdout(buf):
        assert cli_main(argv) == 0

    def read(name: str) -> dict:
        return json.loads((out / name).read_text("utf-8"))

    return (out, read("manifest.json"), read("lang/de.json"),
            read("build-ledger.json"), buf.getvalue())


# --------------------------------------------------------------------------
# The rewrite
# --------------------------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("{shout}Hi{/shout}!", "{b}Hi{/b}!"),
    ("{red}Hi{/red}", "{color=#ff0000}Hi{/color}"),
    ("{red=#00ff00}Hi{/red}", "{color=#ff0000}Hi{/color}"),
    ("{big=40}Hi{/big}", "{size=40}Hi{/size}"),
    ("{big}Hi{/big}", "{size}Hi{/size}"),
    ("a {shake=3}b{/shake} c", "a b c"),
    ("a{aside} b{/aside} c", "a c"),
    ("a{aside} {aside}b{/aside} c{/aside} d", "a d"),
    ("a{aside} b", "a b"),
    ("a{beep} b", "a b"),
    ("a{/aside} b", "a b"),
    ("{{shout} {#shout} {wave}x{/wave}", "{{shout} {#shout} {wave}x{/wave}"),
    ("{i}{shout}x{/shout}{/i} {shout", "{i}{b}x{/b}{/i} {shout"),
])
def test_rewrite(text: str, expected: str) -> None:
    assert rewrite(text, TABLE)[0] == expected


def test_rewrite_names_the_tags_it_met() -> None:
    assert rewrite("{shout}a{/shout} {wave}b{/wave} {/aside}", TABLE)[1] \
        == {"shout", "aside"}
    assert rewrite("plain", TABLE) == ("plain", frozenset())


@pytest.mark.parametrize("table, why", [
    ([], "TEXT_TAGS is list, not a dict of tag names"),
    ({"a b": None}, "TEXT_TAGS['a b']: a tag name is letters"),
    ({"/x": None}, "a tag name is letters"),
    ({"b": "i"}, "{b} is one of the tags the player knows"),
    ({"x": 3}, "TEXT_TAGS['x'] is int: give a Kinetic tag"),
    ({"x": "shout"}, "'shout' is not a tag the player knows"),
    ({"x": "color={red}"}, "holds a brace"),
])
def test_a_bad_table_says_what_is_wrong(table, why: str) -> None:
    with pytest.raises(TextTagsError) as raised:
        check_table(table)
    assert why in str(raised.value), str(raised.value)


def test_a_good_table_is_kept() -> None:
    assert check_table(TABLE) is TABLE
    assert check_table({}) == {}


@pytest.mark.parametrize("source, why", [
    ("TEXT_TAGS = {'x': 'nonsense'}\ndef chat(s):\n    return None\n",
     "TEXT_TAGS['x']: 'nonsense' is not a tag the player knows"),
    ("TEXT_TAGS = ['x']\ndef chat(s):\n    return None\n",
     "TEXT_TAGS is list"),
])
def test_a_bad_table_is_a_usage_error(tmp_path: Path, source: str,
                                      why: str) -> None:
    hook = write_hook(tmp_path, source)
    err = StringIO()
    with redirect_stderr(err), pytest.raises(SystemExit) as raised:
        cli_main([str(tmp_path), str(tmp_path / "out"), "--statement-hook",
                  f"{hook}:chat"])
    assert raised.value.code == 2
    assert why in err.getvalue(), err.getvalue()


def test_a_label_made_longer_is_cut_again_and_a_stale_from_stays(
        ) -> None:
    label = "{red}" + "x" * (LABEL_MAX - 12) + "{/red}"
    manifest = {"items": [{"id": "a", "type": "text", "text": "{red}A{/red}"}],
                "branches": [{"id": "d", "prompt": "Go?", "routes": [
                    {"id": "r", "label": label}]}]}
    lang = {"language": "de",
            "items": {"a": {"text": "{red}B{/red}", "from": base_hash("old")}},
            "decisions": {"d": {"routes": {"r": {
                "text": "{red}y{/red}", "from": base_hash(label)}}}}}
    apply(manifest, [lang], TABLE)
    cut = manifest["branches"][0]["routes"][0]["label"]
    assert len(cut) <= LABEL_MAX and cut.startswith("{color=#ff0000}x")
    assert cut.endswith("{/color}")
    assert lang["decisions"]["d"]["routes"]["r"] == {
        "text": "{color=#ff0000}y{/color}", "from": base_hash(cut)}
    # A translation already stale stays so.
    assert lang["items"]["a"] == {"text": "{color=#ff0000}B{/color}",
                                  "from": base_hash("old")}


# --------------------------------------------------------------------------
# Extraction
# --------------------------------------------------------------------------

def test_the_table_applies_to_every_text_written(tmp_path: Path) -> None:
    out, manifest, de, ledger, summary = convert(tmp_path,
                                                 write_hook(tmp_path))
    texts = [i["text"] for i in manifest["items"] if i.get("text")]
    assert texts == [
        "{b}Stop{/b} right there.",
        "It is {color=#ff0000}red{/color} and {size=40}big{/size}.",
        "She trembles.",
        "A beep. Then {wave}silence{/wave}.",
        "{b}Ping{/b}",
        "You run.", "You stay.", "The end."]
    (branch,) = manifest["branches"]
    assert [r["label"] for r in branch["routes"]] == ["{b}Run{/b}",
                                                      "Stay put"]
    by_text = {i["text"]: i["id"] for i in manifest["items"]
               if i.get("text")}
    stop = de["items"][by_text["{b}Stop{/b} right there."]]
    # The translation is rewritten, and its `from` is its rewritten
    # base's, so it is not stale.
    assert stop == {"text": "{b}Halt{/b} da.",
                    "from": base_hash("{b}Stop{/b} right there.")}
    run = de["decisions"][branch["id"]]["routes"][branch["routes"][0]["id"]]
    assert run == {"text": "{b}Lauf{/b}", "from": base_hash("{b}Run{/b}")}
    assert ledger["customTextTags"] == {
        "mapped": {
            "aside": {"to": "drop", "texts": 1},
            "beep": {"to": "drop", "texts": 1},
            "big": {"to": "size", "texts": 1},
            "red": {"to": "color=#ff0000", "texts": 1},
            "shake": {"to": None, "texts": 2},
            # Two lines, a label and their two translations.
            "shout": {"to": "b", "texts": 5}},
        "unmapped": {"wave": 1}}
    assert ("custom text tags (TEXT_TAGS): {aside} left out with its "
            "text: 1 text; {beep} left out with its text: 1 text; {big} "
            "{size}: 1 text; {red} {color=#ff0000}: 1 text; {shake} left "
            "out, text kept: 2 texts; {shout} {b}: 5 texts") in summary
    assert ("custom text tags kept as written: 1 name ({wave} 1 text); "
            "the player leaves the tag out and shows its text (TEXT_TAGS "
            "in a statement hook's module maps them)") in summary
    # The folder is valid, warning only of the tag kept.
    proc = run_kinetic("validate", str(out))
    assert (proc.returncode, proc.stdout) == (0, ""), proc.stdout
    assert "{wave}" in proc.stderr and "{shout}" not in proc.stderr
    data = report.build_report(out)
    assert data["unknownTextTags"] == {"wave": 1}


def test_without_a_table_custom_tags_are_kept_and_counted(
        tmp_path: Path) -> None:
    out, manifest, de, ledger, summary = convert(tmp_path, None)
    texts = [i["text"] for i in manifest["items"] if i.get("text")]
    assert texts[0] == "{shout}Stop{/shout} right there."
    # No chat line without a hook: a line, a label and their two
    # translations.
    assert ledger["customTextTags"] == {"unmapped": {
        "shout": 4, "shake": 2, "aside": 1, "beep": 1, "big": 1, "red": 1,
        "wave": 1}}
    assert ("custom text tags kept as written: 7 names ({shout} 4 texts, "
            "{shake} 2 texts, {aside} 1 text, {beep} 1 text, {big} 1 "
            "text, {red} 1 text, {wave} 1 text)") in summary
    data = report.build_report(out)
    assert data["unknownTextTags"] == ledger["customTextTags"]["unmapped"]
    text = report.format_text(data)
    assert "Unknown text tags by name: 7" in text
    assert "  {shout}: 4 texts" in text and "  {wave}: 1 text" in text


def test_a_folder_without_custom_tags_has_no_ledger_entry(
        tmp_path: Path) -> None:
    game = tmp_path / "plain" / "game"
    (game / "images").mkdir(parents=True)
    Image.new("RGB", (32, 18), (40, 60, 80)).save(game / "images" / "bg.png")
    (game / "script.rpy").write_text(
        'label start:\n    scene bg\n    "{i}Plain{/i}."\n    return\n',
        encoding="utf-8")
    out = tmp_path / "out"
    buf = StringIO()
    with redirect_stdout(buf):
        assert cli_main([str(game.parent), str(out)]) == 0
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    assert "customTextTags" not in ledger
    assert "custom text tags" not in buf.getvalue()
