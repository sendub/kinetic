"""A menu's caption as a line: whole, kept when its decision is withdrawn,
and the converter's words that fell back to English named (docs/plan.md
Phase 60 items 9o3d and 9o3e).

A decision's prompt is shorter than 200 characters (the format's limit),
so the converter cuts a longer caption or say menuitem at 199 for the
prompt. The line it lays out for the caption (straight after another
decision's join, item 9o) is a text item, which has no such limit: it
keeps the caption whole, as Ren'Py shows it, and so does its
translation, while the prompt's translation is cut as the prompt is.

A captioned menu that is not straight after a join lays out no line for
its caption, which is only its decision's prompt. When the CLI withdraws
that decision after the walk (cli.withdrawn_candidates: an item of its
span the asset pass dropped; the `follows` rules withdraw chains, which
have no caption, never a menu), its routes are read in a row: the
caption is laid out as a line before its first route, with its speaker
and its translation, as the line straight after a join would be. A
decision kept, or a menu whose caption already has its line, gets no
other.

The converter's own words in a story (a default prompt, a line saying a
choice follows, a conditional choice's label, a chain's words) are
English in a language its catalogue lacks: the ledger's `converterWords`
and `kinetic report` name each place, per language and kind.

The caption laid out for a withdrawn menu is a full say line (item
9o3f): the `voice` statement before the menu plays with it, as with the
line straight after a join, so it is no longer reported "voice before a
menu: not converted" (a decision kept, whose caption is only its prompt,
still reports it); and a say menuitem's image attributes change the
picture there as the same say statement outside a menu would, its line
that picture's item, read on into the first route. A caption cut at 199
characters for the prompt is cut with its tags whole (text_tags.cut):
never inside a tag or a `[var]`, a tag open at the cut closed there, and
its German prompt the same.

Each case is a synthetic project with a language file that translates
every line, name and choice (test_menu_prompts.translated), extracted end
to end: `kinetic validate --strict` prints nothing, `kinetic check
--steps all` walks to the story's end, and so does `kinetic check
--lang`.
"""

from __future__ import annotations

import json
import re
import shutil
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import pytest

import test_menu_prompts
from kinetic_extract import conditions, text_tags, translations
from kinetic_extract.cli import main as cli_main

from test_cues_after_nested_menus import withdrawals
from test_jump_menus import (LEAD, check_folder, ogg, run_kinetic, shape,
                             texts)
from test_say_forms import assets, picture
from test_menu_prompts import (CHOOSE, DE, END, FOLLOWING, FOLLOWS, LONG,
                               MENU, NEXT, PROMPT, check, extract, ident,
                               lang, line_text, prompts)
from test_withdrawn_leads import broken, broken_before

pytestmark = pytest.mark.browser

PROMPT_MAX = 199
# A caption longer than a prompt may be.
WHOLE = ("Which one of these two drinks, " + "after a long, long day, " * 8
         + "will you have?")
assert len(WHOLE) > PROMPT_MAX + 10
CUT = WHOLE[:PROMPT_MAX]
AGAIN = (MENU.replace('"Tea"', '"Tea again"')
         .replace('"Coffee"', '"Coffee again"'))
WHO = 'define e = Character("Eve", color="#ffd080")\n'


def captioned(caption: str, menu: str = MENU) -> str:
    return menu.replace("menu:", f'menu "{caption}":')


def say_menu(caption: str, menu: str = MENU) -> str:
    return menu.replace("menu:\n", f'menu:\n        e "{caption}"\n')


def say_own(caption: str, said: str) -> str:
    """The German dialogue block of the say menuitem ``caption``, which
    says ``said``."""
    code = f'e "{caption}" nointeract'
    return (f'translate de {ident("start", code)}:\n'
            f'    e "{said}" nointeract\n\n')


def caption_notes(ledger: dict) -> list[str]:
    return [n for entry in ledger["items"].values()
            for n in entry["notes"] if "laid out as a line" in n]


# --- 1. a caption over the prompt's limit is a line whole ---------------------

@pytest.mark.parametrize("kind", ["caption", "say"])
def test_a_long_caption_after_a_join_is_a_line_whole(tmp_path: Path,
                                                     kind: str) -> None:
    """Straight after the first decision's join, the second menu's caption
    is its line, whole, and its prompt, cut; the German file has the
    whole translation for the line and the cut one for the prompt."""
    menu = (captioned(WHOLE, AGAIN) if kind == "caption"
            else say_menu(WHOLE, AGAIN))
    own = say_own(WHOLE, WHOLE.upper()) if kind == "say" else ""
    out, manifest, _ledger = extract(
        tmp_path, WHO + LEAD + MENU + menu + END, own=own)
    assert texts(manifest)[3] == WHOLE
    assert shape(manifest)[0]["continueAt"] == WHOLE
    assert shape(manifest)[1]["after"] == WHOLE
    assert manifest["branches"][1]["prompt"] == CUT
    assert line_text(out, manifest, "de", WHOLE) == WHOLE.upper()
    assert prompts(out, manifest, "de") == [DE.say("menu.prompt"),
                                            WHOLE.upper()[:PROMPT_MAX]]
    if kind == "say":
        assert manifest["items"][3]["speaker"] == "Eve"
    check(tmp_path, out, manifest)


def test_a_long_caption_with_no_line_is_its_prompt_cut(tmp_path: Path
                                                       ) -> None:
    """A captioned menu with no line before it keeps the caption as its
    prompt alone, cut; its translation, looked up whole (before, the cut
    English found none), is cut the same."""
    out, manifest, _ledger = extract(tmp_path,
                                     LEAD + captioned(WHOLE) + END)
    assert WHOLE not in texts(manifest)
    assert manifest["branches"][0]["prompt"] == CUT
    assert prompts(out, manifest, "de") == [WHOLE.upper()[:PROMPT_MAX]]
    check(tmp_path, out, manifest)


# --- 2. a withdrawn menu keeps its caption ------------------------------------

MENUS = {
    "caption": (captioned("Which one?"), "", None, "WHICH ONE?"),
    "say": (say_menu("Which one?"), say_own("Which one?", "Welches?"),
            "Eve", "Welches?"),
}


@pytest.mark.parametrize("kind", sorted(MENUS))
def test_an_asset_dropped_menu_keeps_its_caption(tmp_path: Path,
                                                 kind: str) -> None:
    """The asset pass drops a picture in the first route: the decision is
    withdrawn and its choices are read in a row, after its caption, a
    line with its speaker and its German text."""
    menu, own, speaker, german = MENUS[kind]
    broken(tmp_path)
    out, manifest, ledger = extract(
        tmp_path, WHO + LEAD
        + broken_before(menu, '            "You drink tea."\n') + END,
        own=own)
    assert texts(manifest) == ["Lead.", "Which one?", "You drink tea.",
                               "You drink coffee.", "After.", LONG]
    assert manifest.get("branches", []) == []
    assert any("route item dropped by the asset pass" in r
               for r in withdrawals(ledger))
    line = manifest["items"][1]
    assert line["type"] == "text"
    assert line.get("speaker") == speaker
    if speaker is not None:
        assert manifest["characters"] == {"Eve": {"nameColor": "#ffd080"}}
    assert line["id"] == manifest["items"][0]["id"] + "-caption"
    assert line_text(out, manifest, "de", "Which one?") == german
    (note,) = caption_notes(ledger)
    assert "its decision was withdrawn" in note
    check(tmp_path, out, manifest)


def test_menus_nested_and_withdrawn_keep_both_captions(tmp_path: Path
                                                       ) -> None:
    """A picture dropped in the nested menu's route withdraws both
    decisions: each caption is a line before its own first route."""
    broken(tmp_path)
    nested = ('            menu "Which cup?":\n'
              '                "Big":\n'
              '                    scene broken\n'
              '                    "You doze."\n'
              '                    scene bg\n'
              '                    "A big cup."\n'
              '                "Small":\n'
              '                    "A small cup."\n')
    script = LEAD + captioned("Which one?").replace(
        '            "You drink tea."\n',
        '            "You drink tea."\n' + nested) + END
    out, manifest, ledger = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "Which one?", "You drink tea.",
                               "Which cup?", "A big cup.", "A small cup.",
                               "You drink coffee.", "After.", LONG]
    assert manifest.get("branches", []) == []
    assert len(withdrawals(ledger)) == 2
    assert len(caption_notes(ledger)) == 2
    assert line_text(out, manifest, "de", "Which cup?") == "WHICH CUP?"
    check(tmp_path, out, manifest)


# A called label whose captioned menu sets `drink`, three choices; the
# chain after the call follows it and leaves out its absent `else` (Water
# falls to it), so withdrawing the menu withdraws the chain by the
# `follows` rule (the decision it follows was withdrawn).
THREE = (captioned("Which drink?", CHOOSE.replace(
    '    return\n',
    '        "Water":\n'
    '            $ drink = "water"\n            "You drink water."\n'
    '    return\n')))
NO_ELSE = FOLLOWING.replace('    else:\n', '    elif drink == "coffee":\n')


def test_a_menu_withdrawn_with_the_chain_that_follows_it(tmp_path: Path
                                                         ) -> None:
    """The asset pass withdraws the captioned menu, and the `follows` rule
    the chain after the call: the caption is a line before the menu's
    first route, and the chain's line, the converter's words, goes."""
    broken(tmp_path)
    out, manifest, ledger = extract(
        tmp_path, 'default drink = ""\n' + LEAD + '    call drinks\n'
        + NO_ELSE + END
        + broken_before(THREE, '            "You drink tea."\n'))
    assert texts(manifest) == ["Lead.", "Which drink?", "You drink tea.",
                               "You drink coffee.", "You drink water.",
                               "Tea was nice.", "Coffee was strong.",
                               "After.", LONG]
    assert FOLLOWS not in texts(manifest)
    assert manifest.get("branches", []) == []
    reasons = withdrawals(ledger)
    assert any("route item dropped by the asset pass" in r for r in reasons)
    assert any("the decision it follows was withdrawn" in r for r in reasons)
    assert line_text(out, manifest, "de", "Which drink?") == "WHICH DRINK?"
    check(tmp_path, out, manifest)


def test_a_withdrawn_menu_in_a_second_episode_keeps_its_caption(
        tmp_path: Path) -> None:
    """Two projects as one game: the second one's menu is withdrawn in
    the joined walk, its caption laid out with the episode's source."""
    broken(tmp_path)
    extract(tmp_path, LEAD + broken_before(
        captioned("Which one?"), '            "You drink tea."\n') + END)
    first = tmp_path / "first"
    shutil.copytree(tmp_path / "proj", first)
    shutil.rmtree(first / "game" / "tl")
    (first / "game" / "script.rpy").write_text(
        LEAD + '    "Between."\n    return\n', encoding="utf-8")
    out = tmp_path / "both"
    with redirect_stdout(StringIO()):
        assert cli_main([str(first), str(tmp_path / "proj"), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    assert texts(manifest)[:5] == ["Lead.", "Between.", "Lead.",
                                   "Which one?", "You drink tea."]
    line = manifest["items"][3]
    assert line["id"].startswith("ep2-")
    assert ledger["items"][line["id"]]["source"].startswith("ep2:")


# --- 3. guards: no second line -------------------------------------------------

def test_a_kept_captioned_decision_gets_no_line(tmp_path: Path) -> None:
    out, manifest, ledger = extract(
        tmp_path, LEAD + captioned("Which one?") + END)
    assert texts(manifest) == ["Lead.", "You drink tea.",
                               "You drink coffee.", "After.", LONG]
    assert manifest["branches"][0]["prompt"] == "Which one?"
    assert caption_notes(ledger) == []
    check(tmp_path, out, manifest)


def test_a_withdrawn_menu_after_a_join_keeps_one_line(tmp_path: Path
                                                      ) -> None:
    """The menu straight after the first decision's join has its caption
    as its line already, which stays when it is withdrawn: no second."""
    broken(tmp_path)
    out, manifest, ledger = extract(
        tmp_path, LEAD + MENU + broken_before(
            captioned("Which one?", AGAIN),
            '            "You drink tea."\n') + END)
    assert texts(manifest).count("Which one?") == 1
    assert texts(manifest)[3] == "Which one?"
    assert caption_notes(ledger) == []
    assert len(manifest["branches"]) == 1
    check(tmp_path, out, manifest)


# --- 4. the converter's words in English, named --------------------------------

# A menu with no caption (its prompt the converter's), another straight
# after its join (a line saying a choice follows), a menu with a
# conditional choice (its label in the converter's words), and a chain
# past a call following the called menu (its line saying the earlier
# choice decides, and the chain's own words).
WORDS = ('default drink = ""\ndefault seen = False\n' + LEAD + MENU + AGAIN
         + '    "Between."\n'
         '    menu:\n'
         '        "North" if seen:\n            "North."\n'
         '        "South":\n            "South."\n'
         '    "Later."\n'
         '    call drinks\n' + FOLLOWING + END + CHOOSE)


def words_by_kind(records: list[dict]) -> dict[str, list[list[str]]]:
    out: dict[str, list[list[str]]] = {}
    for r in records:
        out.setdefault(r["kind"], []).append(r["englishFor"])
    return out


def test_the_converters_words_in_english_are_named(tmp_path: Path) -> None:
    assert conditions.match_tag("eo", list(conditions.load_words())) is None
    out, manifest, ledger = extract(tmp_path, WORDS, tag="esperanto")
    assert NEXT in texts(manifest) and FOLLOWS in texts(manifest)
    assert words_by_kind(ledger["converterWords"]) == {
        "prompt": [["eo"]] * 4, "label": [["eo"]], "line": [["eo"], ["eo"]]}
    (labelled,) = [r for r in ledger["converterWords"]
                   if r["kind"] == "label"]
    (chain,) = ledger["conditions"]
    assert chain["englishFor"] == ["eo"]
    proc = run_kinetic("report", str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = proc.stdout
    assert ("Converter words: default prompts 4, choice labels 1, lines 2, "
            "conditions 1") in report
    assert "Converter words in English (the catalogue lacks the language):" \
        in report
    prompted = [r["decision"] for r in ledger["converterWords"]
                if r["kind"] == "prompt"]
    lines = [r["item"] for r in ledger["converterWords"]
             if r["kind"] == "line"]
    assert f"  eo default prompts: {', '.join(prompted)}\n" in report
    assert f"  eo choice labels: {labelled['decision']}\n" in report
    assert f"  eo lines: {', '.join(lines)}\n" in report
    assert f"  eo conditions: {chain['decision']}\n" in report
    data = json.loads(run_kinetic("report", str(out), "--json").stdout)
    assert data["converterWords"] == [
        {key: r[key] for key in ("kind", "decision", "item", "source",
                                 "routes", "text", "englishFor") if key in r}
        for r in ledger["converterWords"]]
    assert {r.get("text") for r in data["converterWords"]
            if r["kind"] == "line"} == {NEXT, FOLLOWS}
    check(tmp_path, out, manifest, "eo")


def test_the_converters_words_in_german_are_not_named(tmp_path: Path
                                                      ) -> None:
    """Guard: German is in the catalogue, so its words are its own and
    the report names no English ones."""
    out, _manifest, ledger = extract(tmp_path, WORDS)
    assert all(r["englishFor"] == [] for r in ledger["converterWords"])
    proc = run_kinetic("report", str(out))
    assert "Converter words: default prompts 4" in proc.stdout
    assert ("Converter words in English (the catalogue lacks the "
            "language): none") in proc.stdout


# --- 5. a withdrawn caption line is a full say line ----------------------------

VOICED = '    voice "eve.ogg"\n'
VOICE_MENU = "voice before a menu: not converted"
# Eve's picture on screen, then a `voice` statement and a menu whose say
# menuitem changes her picture (image attributes, as `show eve happy`).
SEEN = ('define e = Character("Eve", image="eve")\n' + LEAD
        + '    show eve calm\n    e "Calm."\n' + VOICED)
ATTRS_MENU = MENU.replace("menu:\n", 'menu:\n        e happy "Which one?"\n')


def voiced(tmp_path: Path, menu: str) -> tuple[Path, dict, dict]:
    """Extract SEEN, then ``menu``, then END, with the say menuitem's
    German dialogue block, which holds the `voice` statement too (as
    test_menu_prompts.say_menu_extract)."""
    game = tmp_path / "proj" / "game"
    picture(game, "eve calm", (10, 20, 30))
    picture(game, "eve happy", (200, 20, 30))
    ogg(game / "eve.ogg", 440)
    script = SEEN + menu + END
    (group,) = [g for g in translations.source_groups(
        [("game/script.rpy", script)])
        if g.codes[-1].endswith(" nointeract")]
    assert group.codes == ['voice "eve.ogg"',
                           'e happy "Which one?" nointeract']
    own = (f"translate de {group.identifier}:\n"
           '    voice "eve.ogg"\n    e happy "Welches?" nointeract\n\n')
    return extract(tmp_path, script, own=own)


def voice_reports(ledger: dict) -> list[str]:
    return [r["source"] for r in ledger["report"]
            if r["reason"] == VOICE_MENU]


def test_a_withdrawn_say_menuitem_line_takes_its_voice_and_picture(
        tmp_path: Path) -> None:
    """The asset pass drops a picture in the second route: the caption
    line before the first route is Eve's, her changed picture's item, with
    the voice before the menu, which is not reported; the first route's
    line is read on over that picture, as in Ren'Py, whose attributes
    stay. The second route's picture was the one it shows before."""
    broken(tmp_path)
    out, manifest, ledger = voiced(tmp_path, broken_before(
        ATTRS_MENU, '            "You drink coffee."\n'))
    assert texts(manifest) == ["Lead.", "Calm.", "Which one?",
                               "You drink tea.", "You drink coffee.",
                               "After.", LONG]
    assert manifest.get("branches", []) == []
    line = manifest["items"][2]
    assert line["type"] == "image" and line["speaker"] == "Eve"
    assert line["id"] == manifest["items"][1]["id"] + "-caption"
    assert assets(manifest, ledger)[:4] == ["bg", "eve calm", "eve happy",
                                            "eve happy"]
    assert set(line["audio"]) == {"voice"}
    assert list(manifest["audio"]["tracks"]) == [line["audio"]["voice"]]
    assert voice_reports(ledger) == []
    notes = ledger["items"][line["id"]]["notes"]
    assert any("from the image attributes" in n for n in notes)
    assert f"voice at game/script.rpy:{SEEN.count(chr(10))} plays with it" \
        in notes
    assert line_text(out, manifest, "de", "Which one?") == "Welches?"
    check(tmp_path, out, manifest)


def test_a_kept_say_menuitem_menu_still_reports_its_voice(tmp_path: Path
                                                          ) -> None:
    """Guard: the decision is kept, its say menuitem only its prompt,
    with no line to play the voice: reported, as before; no audio
    anywhere. Its image attributes change the picture each route starts
    from (item 9o3g)."""
    out, manifest, ledger = voiced(tmp_path, ATTRS_MENU)
    assert texts(manifest) == ["Lead.", "Calm.", "You drink tea.",
                               "You drink coffee.", "After.", LONG]
    assert manifest["branches"][0]["prompt"] == "Which one?"
    assert voice_reports(ledger) == [f"game/script.rpy:{SEEN.count(chr(10))}"]
    assert assets(manifest, ledger)[:4] == ["bg", "eve calm", "eve happy",
                                            "eve happy"]
    assert "audio" not in manifest
    assert caption_notes(ledger) == []
    check(tmp_path, out, manifest)


# --- 6. a caption cut with its tags whole --------------------------------------

HEAD = "Which one of these two drinks, " + "after a long, long day, " * 6
assert len(HEAD) == 175
TAGGED = {
    # An honoured tag open across the cut: a plain cut leaves it open.
    "open": HEAD + "{b}will you have, after all this time, at last?{/b}",
    # A tag the cut would split: a plain cut leaves a `{` that never ends.
    "split": HEAD + "and so, at last, {color=#ff8000}which{/color} now?",
}


def lower_tags(text: str) -> str:
    """``text`` with its tags in lower case, as written: the German
    file's capitals would make them unknown tags."""
    return re.sub(r"\{[^{}]*\}", lambda m: m[0].lower(), text)


@pytest.mark.parametrize(("shape_", "kind"), [
    (s, k) for s in sorted(TAGGED) for k in ("caption", "say")])
def test_a_caption_is_cut_with_its_tags_whole(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, shape_: str,
        kind: str) -> None:
    """The prompt and the German prompt end on no tag cut through and
    leave none open, within the limit; neither `kinetic report` nor the
    validator, `--strict`, has a text tag problem for either."""
    caption = TAGGED[shape_]
    plain = text_tags.parse(caption[:PROMPT_MAX]).problems
    assert [p.kind for p in plain] == [
        "unclosed" if shape_ == "open" else "unterminated"]
    german = lower_tags(caption.upper())
    real = test_menu_prompts.translated
    monkeypatch.setattr(test_menu_prompts, "translated",
                        lambda *a, **k: lower_tags(real(*a, **k)))
    menu = captioned(caption) if kind == "caption" else say_menu(caption)
    out, manifest, _ledger = extract(
        tmp_path, WHO + LEAD + menu + END,
        own=say_own(caption, german) if kind == "say" else "")
    prompt = manifest["branches"][0]["prompt"]
    (de,) = prompts(out, manifest, "de")
    for cut, whole in ((prompt, caption), (de, german)):
        assert len(cut) <= PROMPT_MAX
        assert text_tags.parse(cut).problems == ()
        assert text_tags.plain_text(whole).startswith(
            text_tags.plain_text(cut))
    if shape_ == "open":
        assert prompt.endswith("{/b}") and len(prompt) == PROMPT_MAX
    else:
        assert prompt == caption[:caption.index("{color")]
    assert de == text_tags.cut(german, PROMPT_MAX)
    report = json.loads(run_kinetic("report", str(out), "--json").stdout)
    assert report["textTags"] == []
    check(tmp_path, out, manifest)


@pytest.mark.parametrize(("text", "cut"), [
    ("abcdefghijkl", "abcdefghij"),
    ("ab{b}cdefgh{/b}ij", "ab{b}c{/b}"),
    ("ab{i}c{b}defghij{/b}{/i}", "ab{i}c{/i}"),
    ("abcdefgh{b}ij{/b}", "abcdefgh"),
    ("abcdef{color=#fff}gh{/color}", "abcdef"),
    ("abcdefg[name]hij", "abcdefg"),
    ("abc[name]defghij", "abc[name]d"),
    ("abcdefghi{{jk", "abcdefghi"),
    ("abcd{w}efghijk", "abcd{w}efg"),
    ("abcdefg{#note}h", "abcdefg"),
    ("short{b}", "short{b}"),
])
def test_the_cut_keeps_tags_whole(text: str, cut: str) -> None:
    """text_tags.cut at 10: a tagless text where a plain cut is, a tag
    open at the cut closed, the cut moved back off a tag, an
    interpolation, a `{{` or a tag opened with nothing of its text; a
    tag the text never closes ({w}) is kept as written; a text that fits
    is itself."""
    assert text_tags.cut(text, 10) == cut


def test_a_caption_picture_that_cannot_ship_leaves_a_text_line(
        tmp_path: Path) -> None:
    """The picture the attributes name is no image: shipped after the
    asset pass, it is dropped, and the caption line stays a text line,
    Eve's, with its voice, over the picture before it. The first route's
    line, which shows that picture after the menu (item 9o3g), goes with
    it, as a line over any picture the asset pass drops."""
    broken(tmp_path)
    game = tmp_path / "proj" / "game"
    out, manifest, ledger = voiced(tmp_path, broken_before(
        ATTRS_MENU, '            "You drink coffee."\n'))
    (game / "images" / "eve happy.png").write_bytes(b"\x00" * 64)
    shutil.rmtree(out)
    with redirect_stdout(StringIO()):
        assert cli_main([str(game.parent), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    line = manifest["items"][2]
    assert line["text"] == "Which one?" and line["type"] == "text"
    assert line["speaker"] == "Eve" and set(line["audio"]) == {"voice"}
    assert assets(manifest, ledger)[:3] == ["bg", "eve calm", "eve calm"]
    assert "You drink tea." not in texts(manifest)
    assert "a text line" in ledger["items"][line["id"]]["notes"][-1]
    check_folder(tmp_path, out, manifest)
