"""What a menu's routes start with (docs/plan.md Phase 60 items 9o3g,
9o3h and 9o3i).

1. The picture. A say statement's image attributes change the
   character's picture in Ren'Py, and the change stays after the line:
   a say menuitem (`e happy "Which one?"` as a menu's first statement)
   is said, with no interaction, and the choices are shown over its
   picture, which each route then starts from. Temporary (`@`)
   attributes are taken back when the say statement ends, before the
   choices show (renpy/character.py, `restore_say_attributes`), so the
   routes start from the picture without them. The walk laid each
   route out over the picture from before the say menuitem, or, for a
   line with temporary attributes before a menu, over the temporary
   one: each route's first line now shows the picture Ren'Py has on
   screen after the say statement, whether the decision is kept or
   withdrawn (its routes then read in a row after the caption line item
   9o3f lays out).
2. The cut. A choice's text over a route label's 119 characters, and
   the converter's own words over theirs (`conditions.fit`, a
   conditional choice's label, in English and in a game language), are
   cut with their text tags whole (text_tags.cut): never inside a tag,
   a tag open at the cut closed there; a cut with no tags is as before.
3. The cues. The cues read before a menu (a sound, music, ambience, a
   music stop) go on the first item of each of its routes, as each
   route starts from the state before the menu. When the routes are
   read in a row, a decision the CLI withdraws after the walk (an
   asset-pass drop) or a menu the walk keeps linear, they play once, on
   the first route's first item, as item 9o2l plays a nested decision's
   copied cues once; a later route's first item keeps its own cues. A
   transition before the menu is the `after` item's alone: no route's
   first item copies it.

Item 9o3h finishes each part. 1: a line with temporary attributes at a
route's end goes back to the picture without them on the line after
the join too; the next route starts from the menu's picture, as before.
2: a choice over the label's limit is translated by its whole text,
the translation cut as the label is. 3: a route that opens with a
nested menu (one kept linear by a choice rejoining content read
elsewhere takes no route lead line) gives
the cues before the enclosing menu to the nested menu's first items as
copies of the enclosing menu's, played once when its routes read in a
row.

Item 9o3i: a choice over the label's limit laid out as a line (an
empty choice, a route lead, a route reading only a shared span) is the
whole choice, translated by its whole text; its route label stays cut.

Each case is a synthetic project extracted end to end and checked as
test_jump_menus checks its folders: `kinetic validate --strict` prints
nothing and `kinetic check --steps all` walks to the story's end (with
`--lang de` too where there is a German file).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import test_menu_prompts
from kinetic_extract import conditions, text_tags
from test_cues_after_nested_menus import audio_of, sounds, withdrawals
from test_jump_menus import (LEAD, check_folder, extract, menu_reports,
                             shape, texts)
from test_say_forms import assets, picture
from test_withdrawn_leads import broken, broken_before

pytestmark = pytest.mark.browser

LABEL_MAX = 119

# --- 1. the picture after a say statement's image attributes -----------------

SEEN = ('define e = Character("Eve", image="eve")\n' + LEAD
        + '    show eve calm\n    e "Calm."\n')
DRINKS = ('        "Tea":\n            "You drink tea."\n'
          '        "Coffee":\n            "You drink coffee."\n')
END = '    "After."\n    return\n'


def say_menu(attributes: str) -> str:
    """A menu whose say menuitem has ``attributes``."""
    return f'    menu:\n        e {attributes}"Which one?"\n' + DRINKS


def eve(tmp_path: Path, script: str) -> tuple[Path, dict, dict]:
    game = tmp_path / "proj" / "game"
    picture(game, "eve calm", (10, 20, 30))
    picture(game, "eve happy", (200, 20, 30))
    picture(game, "eve sad", (20, 20, 200))
    return extract(tmp_path, script)


def shown(manifest: dict, ledger: dict) -> dict[str | None, str | None]:
    """The picture each line is read over, by its text."""
    return dict(zip(texts(manifest), assets(manifest, ledger)))


def test_a_say_menuitems_attributes_stay_on_every_route(tmp_path: Path
                                                        ) -> None:
    """The decision is kept: each route's first line, and the join after
    them, show Eve happy, as Ren'Py does after the say menuitem; before,
    every route was read over her calm picture."""
    out, manifest, ledger = eve(tmp_path, SEEN + say_menu("happy ") + END)
    assert shape(manifest)[0]["routes"] == [
        ("Tea", "You drink tea.", "You drink tea.", "continue"),
        ("Coffee", "You drink coffee.", "You drink coffee.", "continue")]
    assert assets(manifest, ledger) == ["bg", "eve calm", "eve happy",
                                        "eve happy", "eve happy"]
    check_folder(tmp_path, out, manifest)


def coffee_first(script: str) -> str:
    """``script`` with the asset pass's broken picture in the second
    route after its first line: the first line of each route is read
    in a row."""
    return broken_before(script.replace(
        '            "You drink coffee."\n',
        '            "You drink coffee."\n            "Hot."\n', 1),
        '            "Hot."\n')


def test_a_withdrawn_route_starts_from_the_picture_after_it(
        tmp_path: Path) -> None:
    """The first route changes the picture; the decision is withdrawn and
    the second route, read after it, starts from Eve happy again, where
    it went back to her calm picture from before the say menuitem."""
    broken(tmp_path)
    out, manifest, ledger = eve(tmp_path, SEEN + coffee_first(
        say_menu("happy ").replace(
            '            "You drink tea."\n',
            '            show eve sad\n            "You drink tea."\n'))
        + END)
    assert manifest.get("branches", []) == []
    assert shown(manifest, ledger) == {
        "Lead.": "bg", "Calm.": "eve calm", "Which one?": "eve happy",
        "You drink tea.": "eve sad", "You drink coffee.": "eve happy",
        "Hot.": "bg", "After.": "bg"}
    check_folder(tmp_path, out, manifest)


def test_temporary_attributes_are_gone_on_every_route(tmp_path: Path
                                                      ) -> None:
    """Guard: `@ happy` lasts for the say menuitem alone; the decision is
    kept and its routes show Eve calm, as before."""
    out, manifest, ledger = eve(tmp_path, SEEN + say_menu("@ happy ") + END)
    assert len(manifest["branches"]) == 1
    assert assets(manifest, ledger) == ["bg", "eve calm", "eve calm",
                                        "eve calm", "eve calm"]
    check_folder(tmp_path, out, manifest)


def test_temporary_attributes_are_gone_after_a_withdrawn_caption(
        tmp_path: Path) -> None:
    """The withdrawn menu's caption line shows Eve happy for its one line
    (item 9o3f); the first route's line, read on after it, shows her
    calm again, where it showed her happy before."""
    broken(tmp_path)
    out, manifest, ledger = eve(tmp_path, SEEN + coffee_first(
        say_menu("@ happy ")) + END)
    assert manifest.get("branches", []) == []
    assert shown(manifest, ledger) == {
        "Lead.": "bg", "Calm.": "eve calm", "Which one?": "eve happy",
        "You drink tea.": "eve calm", "You drink coffee.": "eve calm",
        "Hot.": "bg", "After.": "bg"}
    check_folder(tmp_path, out, manifest)


def test_temporary_attributes_on_the_line_before_a_menu(tmp_path: Path
                                                        ) -> None:
    """A line with `@ happy` straight before a menu shows Eve happy; the
    routes after it show her calm, where they showed her happy before."""
    out, manifest, ledger = eve(tmp_path, SEEN.replace(
        'e "Calm."', 'e @ happy "Smiling."') + '    menu:\n' + DRINKS + END)
    assert len(manifest["branches"]) == 1
    assert shown(manifest, ledger) == {
        "Lead.": "bg", "Smiling.": "eve happy",
        "You drink tea.": "eve calm", "You drink coffee.": "eve calm",
        "After.": "eve calm"}
    check_folder(tmp_path, out, manifest)


def test_a_say_menuitem_after_a_join_with_temporary_attributes(
        tmp_path: Path) -> None:
    """Straight after the first decision's join the say menuitem is its
    line (item 9o3b), Eve happy for that line; the second decision's
    routes show her calm, where they showed her happy before."""
    out, manifest, ledger = eve(tmp_path, SEEN + (
        '    menu:\n'
        '        "Left":\n            "Gone left."\n'
        '        "Right":\n            "Gone right."\n') + say_menu(
        "@ happy ") + END)
    assert len(manifest["branches"]) == 2
    assert shown(manifest, ledger) == {
        "Lead.": "bg", "Calm.": "eve calm", "Gone left.": "eve calm",
        "Gone right.": "eve calm", "Which one?": "eve happy",
        "You drink tea.": "eve calm", "You drink coffee.": "eve calm",
        "After.": "eve calm"}
    check_folder(tmp_path, out, manifest)


def test_attributes_on_the_line_before_a_menu_stay(tmp_path: Path) -> None:
    """Guard: a line's lasting attributes before a menu: the routes show
    its picture, as before."""
    out, manifest, ledger = eve(tmp_path, SEEN.replace(
        'e "Calm."', 'e happy "Smiling."') + '    menu:\n' + DRINKS + END)
    assert shown(manifest, ledger) == {
        "Lead.": "bg", "Smiling.": "eve happy",
        "You drink tea.": "eve happy", "You drink coffee.": "eve happy",
        "After.": "eve happy"}
    check_folder(tmp_path, out, manifest)


# --- 2. cuts that keep text tags whole ----------------------------------------

# A choice longer than a route label, a bold run across the cut.
TAGGED = "You take " + "the long road " * 7 + "{b}and never look back{/b}."
assert len(TAGGED) > LABEL_MAX
assert TAGGED.index("{b}") < LABEL_MAX < TAGGED.index("{/b}")
# A conditional choice as long as a route label may be, ending in an
# italic run: its label in the converter's words ("... (...)") is cut
# at 118 characters and an ellipsis, inside the run's closer. Its German
# is as long.
LEANING = "You lean " + "a little closer " * 6 + "{i}and say{/i}"
assert len(LEANING) == LABEL_MAX
GERMAN = LEANING.replace("a little closer", "ein wenig näher")
assert len(GERMAN) == LABEL_MAX


def choices_menu(first: str) -> str:
    return (LEAD + '    menu:\n'
            f'        "{first}":\n            "You go."\n'
            '        "Stay":\n            "You stay."\n' + END)


def labels(manifest: dict) -> list[str]:
    return [r["label"] for b in manifest["branches"] for r in b["routes"]]


def whole_tags(cut: str, whole: str, limit: int = LABEL_MAX) -> None:
    assert len(cut) <= limit
    assert text_tags.parse(cut).problems == ()
    assert text_tags.plain_text(whole).startswith(
        text_tags.plain_text(cut).rstrip("…"))


def test_a_long_choice_label_is_cut_with_its_tags_whole(tmp_path: Path
                                                        ) -> None:
    """The route label is cut at 119 characters with the bold run closed
    there; a plain cut left `{b}` open."""
    out, manifest, _ledger = extract(tmp_path, choices_menu(TAGGED))
    label = labels(manifest)[0]
    assert label == text_tags.cut(TAGGED, LABEL_MAX)
    assert label.endswith("{/b}")
    whole_tags(label, TAGGED)
    check_folder(tmp_path, out, manifest)


def test_a_long_label_with_no_tags_is_cut_as_before(tmp_path: Path) -> None:
    """Guard: a choice with no tags is cut at 119, as before."""
    plain = TAGGED.replace("{b}", "").replace("{/b}", "")
    out, manifest, _ledger = extract(tmp_path, choices_menu(plain))
    assert labels(manifest)[0] == plain[:LABEL_MAX]
    check_folder(tmp_path, out, manifest)


def test_a_conditional_choices_words_are_cut_with_their_tags_whole(
        tmp_path: Path) -> None:
    """The choice's label in the converter's words ("... (...)") runs
    past 119 characters inside its italic run's closer: cut with an
    ellipsis and the run closed, in English and in the German file (its
    choice translated with the tag); a plain cut split `{/i}`."""
    script = ('default close = False\n' + LEAD + '    menu:\n'
              f'        "{LEANING}" if close:\n            "You whisper."\n'
              '        "Stay":\n            $ close = True\n'
              '            "You stay."\n' + END)
    # Every line, name and choice in capitals, its tags as written.
    tl = re.sub(r"\{[^{}]*\}", lambda m: m[0].lower(),
                test_menu_prompts.translated(script, "german"))
    out, manifest, _ledger = extract(tmp_path, script, tl={
        "german": tl.replace(re.sub(r"\{[^{}]*\}", lambda m: m[0].lower(),
                                    LEANING.upper()), GERMAN)})
    label = labels(manifest)[0]
    assert label.endswith("…{/i}")
    whole_tags(label, LEANING)
    (decision,) = manifest["branches"]
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    de_label = de["decisions"][decision["id"]]["routes"][
        decision["routes"][0]["id"]]["text"]
    assert "ein wenig näher" in de_label
    assert de_label.endswith("…{/i}")
    whole_tags(de_label, GERMAN)
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize(("text", "cut"), [
    ("abcdefghijkl", "abcdefghi…"),
    ("abcdef{b}ghijkl{/b}", "abcdef…"),
    ("a{b}bcdefghij{/b}", "a{b}b…{/b}"),
    ("abcdefg[name]hij", "abcdefg…"),
    ("short{b}", "short{b}"),
])
def test_the_words_cut_keeps_tags_whole(text: str, cut: str) -> None:
    """conditions.fit at 10: a tagless text cut as before, at 9 with an
    ellipsis; the ellipsis inside a tag closed at the cut, the cut moved
    back off a tag or a `[var]`; a text that fits is itself."""
    assert conditions.fit(text, 10) == cut


# --- 3. the cues before a menu play once when its routes read in a row ------

DOOR = {"sfx": [{"track": "door", "channel": "sound"}]}
CUES = {
    "sound": ('    play sound "audio/door.ogg"\n', DOOR),
    "music": ('    play music "audio/theme.ogg"\n', {"music": "theme"}),
    "ambience": ('    play audio "audio/rain.ogg" loop\n',
                 {"ambience": ["rain"]}),
    "stop": ('    stop music\n', {"music": None}),
}
TWO = ('    menu:\n'
       '        "Rest":\n            "You rest."\n'
       '        "Wait":\n            "You wait."\n')


def cued(tmp_path: Path, kind: str, menu: str = TWO) -> tuple[Path, dict,
                                                             dict]:
    """``menu`` after the cue ``kind``; music already plays for a stop."""
    sounds(tmp_path, "door", "theme", "rain", "bell")
    cue, _audio = CUES[kind]
    lead = (LEAD.replace('    "Lead."\n', '    play music "audio/theme.ogg"\n'
                         '    "Lead."\n') if kind == "stop" else LEAD)
    return extract(tmp_path, lead + cue + menu + END)


def lead_audio(kind: str) -> dict:
    return {"Lead.": {"music": "theme"}} if kind == "stop" else {}


@pytest.mark.parametrize("kind", sorted(CUES))
def test_a_kept_decisions_routes_each_start_with_the_cues(
        tmp_path: Path, kind: str) -> None:
    """Guard: each route of a decision kept starts from the state before
    the menu, so each first item takes the cue, as before."""
    out, manifest, _ledger = cued(tmp_path, kind)
    assert len(manifest["branches"]) == 1
    audio = CUES[kind][1]
    assert audio_of(manifest) == {**lead_audio(kind), "You rest.": audio,
                                  "You wait.": audio}
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("kind", sorted(CUES))
def test_a_withdrawn_menus_cues_play_once(tmp_path: Path, kind: str) -> None:
    """The asset pass withdraws the decision: its routes read in a row,
    and the cue before the menu plays on the first route's first item
    alone, where each route's first item played it before."""
    broken(tmp_path)
    out, manifest, ledger = cued(tmp_path, kind, broken_before(
        TWO.replace('            "You wait."\n',
                    '            "You wait."\n            "Still."\n'),
        '            "Still."\n'))
    assert manifest.get("branches", []) == []
    assert len(withdrawals(ledger)) == 1
    assert texts(manifest) == ["Lead.", "You rest.", "You wait.", "Still.",
                               "After."]
    assert audio_of(manifest) == {**lead_audio(kind),
                                  "You rest.": CUES[kind][1]}
    check_folder(tmp_path, out, manifest)


def test_a_dropped_first_item_carries_the_cues_once(tmp_path: Path) -> None:
    """The asset pass drops the first route's first item: its cues move
    to the next item kept, the line after it, and the second route's
    first item still has none."""
    broken(tmp_path)
    out, manifest, _ledger = cued(tmp_path, "sound", broken_before(
        TWO, '            "You rest."\n'))
    assert manifest.get("branches", []) == []
    assert texts(manifest) == ["Lead.", "You rest.", "You wait.", "After."]
    assert audio_of(manifest) == {"You rest.": DOOR}
    check_folder(tmp_path, out, manifest)


def test_a_linear_menus_cues_play_once(tmp_path: Path) -> None:
    """A menu the walk keeps linear (a statement between its choices)
    reads its choices' lines in a row: the sound plays once, on the
    first one, where each played it before."""
    out, manifest, ledger = cued(tmp_path, "sound", TWO.replace(
        '        "Wait":\n', '        show bg\n        "Wait":\n'))
    assert manifest.get("branches", []) == []
    assert menu_reports(ledger)[0].startswith(
        "menu unsupported (unsupported line between choices")
    assert audio_of(manifest) == {"You rest.": DOOR}
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("withdrawn", [False, True])
def test_a_later_routes_own_cue_stays(tmp_path: Path, withdrawn: bool
                                      ) -> None:
    """The second route starts with a sound of its own: kept, its first
    item plays both; withdrawn, its own alone."""
    menu = TWO.replace('            "You wait."\n',
                       '            play audio "audio/bell.ogg"\n'
                       '            "You wait."\n            "Still."\n')
    if withdrawn:
        broken(tmp_path)
        menu = broken_before(menu, '            "Still."\n')
    out, manifest, _ledger = cued(tmp_path, "sound", menu)
    assert len(manifest.get("branches", [])) == (0 if withdrawn else 1)
    bell = {"track": "bell"}
    assert audio_of(manifest) == {
        "You rest.": DOOR,
        "You wait.": {"sfx": [bell] if withdrawn
                      else DOOR["sfx"] + [bell]}}
    check_folder(tmp_path, out, manifest)


def test_nested_menus_withdrawn_play_each_cue_once(tmp_path: Path) -> None:
    """A sound before a menu and another before the menu nested in its
    first route: the asset pass drops an item of the nested menu's
    second route, which withdraws both decisions; each sound plays
    once, on its menu's first route's first item."""
    broken(tmp_path)
    out, manifest, ledger = cued(tmp_path, "sound", (
        '    menu:\n'
        '        "Visit":\n'
        '            "You visit."\n'
        '            play sound "audio/bell.ogg"\n'
        '            menu:\n'
        '                "Rest":\n                    "You rest."\n'
        '                "Wait":\n                    "You wait."\n'
        '                    "Still."\n'
        '        "Stay":\n            "You stay."\n').replace(
        '                    "Still."\n',
        '                    scene broken\n                    "You doze."\n'
        '                    scene bg\n                    "Still."\n'))
    assert manifest.get("branches", []) == []
    assert len(withdrawals(ledger)) == 2
    assert audio_of(manifest) == {
        "You visit.": DOOR,
        "You rest.": {"sfx": [{"track": "bell", "channel": "sound"}]}}
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("withdrawn", [False, True])
def test_a_transition_before_a_menu_is_not_copied(tmp_path: Path,
                                                  withdrawn: bool) -> None:
    """Guard: a picture shown with a transition before the menu is the
    decision's `after` item, which alone has the transition; no route's
    first item copies it, kept or withdrawn."""
    menu = TWO
    if withdrawn:
        broken(tmp_path)
        menu = broken_before(TWO.replace(
            '            "You wait."\n',
            '            "You wait."\n            "Still."\n'),
            '            "Still."\n')
    picture(tmp_path / "proj" / "game", "hall", (90, 90, 90))
    out, manifest, _ledger = extract(
        tmp_path, LEAD + '    scene hall with dissolve\n' + menu + END)
    with_transition = [i.get("text") or i["id"] for i in manifest["items"]
                       if "transition" in i]
    assert with_transition == [manifest["items"][1]["id"]]
    assert len(manifest.get("branches", [])) == (0 if withdrawn else 1)
    check_folder(tmp_path, out, manifest)


# --- Item 9o3h, 1. temporary attributes end with their line, at a join -------

TEA_COFFEE = ('    menu:\n'
              '        "Tea":\n            "You drink tea."\n'
              '        "Coffee":\n            "You drink coffee."\n')


def ends_coffee(line: str, menu: str = TEA_COFFEE) -> str:
    """``menu`` with ``line`` last in its "Coffee" route."""
    return menu.replace('            "You drink coffee."\n',
                        '            "You drink coffee."\n'
                        f'            {line}\n')


@pytest.mark.parametrize("withdrawn", [False, True])
def test_temporary_attributes_end_before_a_join(tmp_path: Path,
                                                withdrawn: bool) -> None:
    """The last route ends with an `@ happy` line: Eve is calm again on
    the line after the join, kept or withdrawn, where the join's line
    showed her happy before (docs/plan.md Phase 60 item 9o3h)."""
    menu = ends_coffee('e @ happy "Smiling."')
    if withdrawn:
        broken(tmp_path)
        menu = broken_before(menu, '            "You drink tea."\n')
    out, manifest, ledger = eve(tmp_path, SEEN + menu + END)
    assert len(manifest.get("branches", [])) == (0 if withdrawn else 1)
    seen = shown(manifest, ledger)
    assert seen["Smiling."] == "eve happy"
    assert seen["After."] == "eve calm"
    check_folder(tmp_path, out, manifest)


def test_temporary_attributes_end_before_a_nested_join(tmp_path: Path
                                                       ) -> None:
    """A nested menu's last route ends with an `@ happy` line: the
    enclosing route's line after the nested join shows Eve calm, where
    it showed her happy before."""
    out, manifest, ledger = eve(tmp_path, SEEN + (
        '    menu:\n'
        '        "Tea":\n'
        '            "You drink tea."\n'
        '            menu:\n'
        '                "Hot":\n                    "Hot."\n'
        '                "Cold":\n'
        '                    e @ happy "Smiling."\n'
        '            "You sip."\n'
        '        "Coffee":\n            "You drink coffee."\n') + END)
    assert len(manifest["branches"]) == 2
    assert shown(manifest, ledger) == {
        "Lead.": "bg", "Calm.": "eve calm", "You drink tea.": "eve calm",
        "Hot.": "eve calm", "Smiling.": "eve happy", "You sip.": "eve calm",
        "You drink coffee.": "eve calm", "After.": "eve calm"}
    check_folder(tmp_path, out, manifest)


def test_temporary_attributes_end_before_a_menu_after_a_join(
        tmp_path: Path) -> None:
    """A menu straight after the join: its line (the converter's words,
    item 9o) shows Eve calm, where it showed her happy before, and both
    decisions stay: the picture waiting is no visual of the menu's own,
    which would keep the line out."""
    out, manifest, ledger = eve(tmp_path, SEEN + ends_coffee(
        'e @ happy "Smiling."') + (
        '    menu:\n'
        '        "Left":\n            "Gone left."\n'
        '        "Right":\n            "Gone right."\n') + END)
    assert [b["routes"] for b in shape(manifest)] == [
        [("Tea", "You drink tea.", "You drink tea.", "continue"),
         ("Coffee", "You drink coffee.", "Smiling.", "continue")],
        [("Left", "Gone left.", "Gone left.", "continue"),
         ("Right", "Gone right.", "Gone right.", "continue")]]
    assert shown(manifest, ledger)[LEAD_WORDS] == "eve calm"
    check_folder(tmp_path, out, manifest)


LEAD_WORDS = conditions.Words(conditions.ENGLISH).say(conditions.NEXT_MENU)


def test_lasting_attributes_at_a_routes_end_stay(tmp_path: Path) -> None:
    """Guard: `e happy` at the last route's end lasts: the line after the
    join shows Eve happy, as before."""
    out, manifest, ledger = eve(tmp_path, SEEN + ends_coffee(
        'e happy "Smiling."') + END)
    assert shown(manifest, ledger)["After."] == "eve happy"
    check_folder(tmp_path, out, manifest)


def test_the_next_route_starts_from_the_menus_picture(tmp_path: Path
                                                      ) -> None:
    """Guard: the first route ends with an `@ happy` line; the second
    route's first line shows the picture at the menu, Eve calm, as
    before."""
    out, manifest, ledger = eve(tmp_path, SEEN + TEA_COFFEE.replace(
        '            "You drink tea."\n',
        '            show eve sad\n            "You drink tea."\n'
        '            e @ happy "Smiling."\n') + END)
    assert shown(manifest, ledger) == {
        "Lead.": "bg", "Calm.": "eve calm", "You drink tea.": "eve sad",
        "Smiling.": "eve happy", "You drink coffee.": "eve calm",
        "After.": "eve calm"}
    check_folder(tmp_path, out, manifest)


# --- Item 9o3h, 2. long route labels translated ------------------------------

LONG = "You take " + "the long road " * 9 + "home."
assert len(LONG) > LABEL_MAX


def german_labels(out: Path, manifest: dict) -> list[str | None]:
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    return [de.get("decisions", {}).get(b["id"], {}).get("routes", {})
            .get(r["id"], {}).get("text")
            for b in manifest["branches"] for r in b["routes"]]


def test_a_long_route_label_is_translated(tmp_path: Path) -> None:
    """A choice over 119 characters: its route label is its text cut, and
    its German label the German `strings` gives the whole text, cut as
    the label is (tags whole), where it was looked up by the cut English
    and never found."""
    tagged = LONG.replace("home", "{b}home{/b}")
    out, manifest, _ledger = test_menu_prompts.extract(
        tmp_path, choices_menu(tagged))
    assert labels(manifest) == [text_tags.cut(tagged, LABEL_MAX), "Stay"]
    german = text_tags.cut(tagged.upper().replace("{B}", "{b}")
                           .replace("{/B}", "{/b}"), LABEL_MAX)
    assert german_labels(out, manifest) == [german, "STAY"]
    test_menu_prompts.check(tmp_path, out, manifest)


def test_a_long_conditional_choice_is_translated(tmp_path: Path) -> None:
    """A conditional choice over 119 characters: its label in the
    converter's words wraps the whole text, cut, in English and in
    German, where the German was never found."""
    script = ('default close = False\n' + LEAD + '    menu:\n'
              f'        "{LONG}" if close:\n            "You whisper."\n'
              '        "Stay":\n            $ close = True\n'
              '            "You stay."\n' + END)
    out, manifest, _ledger = test_menu_prompts.extract(tmp_path, script)
    english, german = labels(manifest)[0], german_labels(out, manifest)[0]
    assert english == LONG[:LABEL_MAX - 1] + "…"
    assert german == LONG.upper()[:LABEL_MAX - 1] + "…"
    test_menu_prompts.check(tmp_path, out, manifest)


def test_a_short_labels_translation_is_unchanged(tmp_path: Path) -> None:
    """Guard: a choice under the limit is translated by its label, as
    before."""
    short = LONG[:LABEL_MAX]
    out, manifest, _ledger = test_menu_prompts.extract(
        tmp_path, choices_menu(short))
    assert labels(manifest) == [short, "Stay"]
    assert german_labels(out, manifest) == [short.upper(), "STAY"]
    test_menu_prompts.check(tmp_path, out, manifest)


# --- Item 9o3h, 3. cues before a menu whose route opens with a nested one ----

def nested_first(route: int, own: str = "") -> str:
    """A menu whose ``route`` (0 or 1) opens with a nested menu whose
    second choice jumps back to the label holding the enclosing menu,
    after ``own`` (lines of the route before it): linear where the
    enclosing menu is (withdrawn, or kept linear by the parser), else a
    decision whose second route goes back to it (docs/plan.md Phase 63
    item 9)."""
    nested = (own + '            menu:\n'
              '                "Rest":\n                    "You rest."\n'
              '                "Wait":\n                    jump again\n')
    plain = '            "You visit."\n'
    first, second = (nested, plain) if route == 0 else (plain, nested)
    return ('    menu:\n        "Visit":\n' + first
            + '        "Stay":\n' + second)


def looped(tmp_path: Path, menu: str) -> tuple[Path, dict, dict]:
    """``menu`` after a sound, with the label the nested menu's second
    choice jumps back to before them."""
    sounds(tmp_path, "door", "bell")
    return extract(tmp_path, LEAD + 'label again:\n    "Again."\n'
                   '    play sound "audio/door.ogg"\n' + menu + END)


def withdraw_first(menu: str) -> str:
    """``menu`` with the asset pass's broken picture after its first
    route's first line, which withdraws its decision."""
    return broken_before(menu.replace(
        '            "You visit."\n',
        '            "You visit."\n            "Still."\n', 1),
        '            "Still."\n')


@pytest.mark.parametrize("how", ["withdrawn", "linear"])
def test_a_route_opening_with_a_nested_menu_plays_the_cues_once(
        tmp_path: Path, how: str) -> None:
    """The second route opens with a nested menu, no item before it: its
    first item, the nested menu's first line, took the sound before the
    enclosing menu as its own, so the routes read in a row played it
    twice; it plays once, on the first route's first item."""
    menu = nested_first(1)
    if how == "withdrawn":
        broken(tmp_path)
        menu = withdraw_first(menu)
    else:
        menu = menu.replace('        "Stay":\n',
                            '        show bg\n        "Stay":\n')
    out, manifest, _ledger = looped(tmp_path, menu)
    assert manifest.get("branches", []) == []
    assert audio_of(manifest) == {"You visit.": DOOR}
    check_folder(tmp_path, out, manifest)


def test_a_first_route_opening_with_a_nested_menu_plays_the_cues_once(
        tmp_path: Path) -> None:
    """The first route opens with the nested menu, whose first line takes
    the sound; the second route's first item, read after it in a row,
    took it again as the first to take it."""
    out, manifest, _ledger = looped(tmp_path, nested_first(0).replace(
        '        "Stay":\n', '        show bg\n        "Stay":\n'))
    assert manifest.get("branches", []) == []
    assert audio_of(manifest) == {"You rest.": DOOR}
    check_folder(tmp_path, out, manifest)


def test_a_kept_decisions_nested_opening_takes_the_cues(tmp_path: Path
                                                        ) -> None:
    """Guard: the decision kept, the second route's first item plays the
    sound: the nested menu a decision too (it goes back: Phase 63 item
    9), that item is the route's lead line, its choice's text."""
    out, manifest, _ledger = looped(tmp_path, nested_first(1))
    assert len(manifest["branches"]) == 2
    assert audio_of(manifest) == {"You visit.": DOOR, "Stay": DOOR}
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("withdrawn", [False, True])
def test_an_item_before_the_nested_menu_takes_the_cues(tmp_path: Path,
                                                       withdrawn: bool
                                                       ) -> None:
    """Guard: the second route says a line before its nested menu, with a
    sound of its own: that line takes the cues as before, kept both,
    withdrawn its own alone."""
    menu = nested_first(1, '            play audio "audio/bell.ogg"\n'
                        '            "You sit."\n')
    if withdrawn:
        broken(tmp_path)
        menu = withdraw_first(menu)
    out, manifest, _ledger = looped(tmp_path, menu)
    assert len(manifest.get("branches", [])) == (0 if withdrawn else 2)
    bell = {"track": "bell"}
    assert audio_of(manifest) == {
        "You visit.": DOOR,
        "You sit.": {"sfx": [bell] if withdrawn else DOOR["sfx"] + [bell]}}
    check_folder(tmp_path, out, manifest)


def test_a_long_choice_named_in_a_chains_words_is_translated(
        tmp_path: Path) -> None:
    """An `if` chain on what the menu's choices set is labelled with the
    choice it follows ("If you chose: ..."): the long choice is cut there
    as its own label is, in English as before and now in German from its
    whole text, where the German words held the English."""
    script = ('default pick = 0\n' + LEAD + '    menu:\n'
              f'        "{LONG}":\n            $ pick = 1\n'
              '            "You go."\n'
              '        "Stay":\n            $ pick = 2\n'
              '            "You stay."\n'
              '    "Between."\n'
              '    if pick == 1:\n        "Far."\n'
              '    else:\n        "Near."\n' + END)
    out, manifest, _ledger = test_menu_prompts.extract(tmp_path, script)
    chain = labels(manifest)[2]
    assert LONG[:60] in chain and LONG not in chain
    german = german_labels(out, manifest)[2]
    assert LONG.upper()[:60] in german and LONG[:60] not in german
    test_menu_prompts.check(tmp_path, out, manifest)


# --- Item 9o3i. a long choice laid out as a line -----------------------------

# Each way a choice's text is laid out as a line of its route: an empty
# choice's line (a stat choice, item 9o), the route lead line before a
# nested menu the route opens with (item 8c), the line of a route that
# reads only a shared span (item 9i), and an empty choice's line in a
# story read in file order (no `label start`).
AS_LINE = {
    "empty": ('default pick = 0\n' + LEAD + '    menu:\n'
              '        "{choice}":\n            $ pick = 1\n'
              '        "Stay":\n            $ pick = 2\n' + END),
    "route lead": (LEAD + '    menu:\n'
                   '        "{choice}":\n'
                   '            menu "Inner?":\n'
                   '                "X":\n                    "X1."\n'
                   '                "Y":\n                    "Y1."\n'
                   '        "Stay":\n            "You stay."\n' + END),
    "shared span": (LEAD + '    menu:\n'
                    '        "{choice}":\n            jump lose\n'
                    '        "Stay":\n            "You stay."\n'
                    '            jump lose\n'
                    '        "Talk":\n            "You talk."\n'
                    '            jump done\n'
                    'label lose:\n    "You lose."\n    "It hurts."\n'
                    '    jump done\n'
                    'label done:\n    "Done."\n    return\n'),
    "file order": ('label other:\n    scene bg\n    "Lead."\n    menu:\n'
                   '        "{choice}":\n            $ pick = 1\n'
                   '        "Stay":\n            "You stay."\n' + END),
}


@pytest.mark.parametrize("how", list(AS_LINE))
def test_a_long_choice_laid_out_as_a_line_is_whole(tmp_path: Path, how: str
                                                   ) -> None:
    """A choice over 119 characters laid out as a line: the line is the
    whole choice, as Ren'Py shows it, and its German the `strings` entry
    for the whole text, where the line was cut and its German, looked up
    by the cut English, never found. The route label stays cut, in
    English and German."""
    out, manifest, _ledger = test_menu_prompts.extract(
        tmp_path, AS_LINE[how].replace("{choice}", LONG))
    assert LONG in texts(manifest)
    assert not any(t != LONG and t.startswith(LONG[:LABEL_MAX])
                   for t in texts(manifest) if t)
    assert test_menu_prompts.line_text(out, manifest, "de", LONG) \
        == LONG.upper()
    assert LONG[:LABEL_MAX] in labels(manifest)
    assert LONG.upper()[:LABEL_MAX] in german_labels(out, manifest)
    test_menu_prompts.check(tmp_path, out, manifest)


def test_a_short_choice_laid_out_as_a_line_is_unchanged(tmp_path: Path
                                                        ) -> None:
    """Guard: a choice under the limit is its line and its label, in
    English and German, as before."""
    short = LONG[:LABEL_MAX]
    out, manifest, _ledger = test_menu_prompts.extract(
        tmp_path, AS_LINE["empty"].replace("{choice}", short))
    assert texts(manifest) == ["Lead.", short, "Stay", "After."]
    assert test_menu_prompts.line_text(out, manifest, "de", short) \
        == short.upper()
    assert labels(manifest) == [short, "Stay"]
    assert german_labels(out, manifest) == [short.upper(), "STAY"]
    test_menu_prompts.check(tmp_path, out, manifest)
