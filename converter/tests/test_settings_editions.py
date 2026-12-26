"""Settings, editions and episodes (docs/plan.md Phase 68 item 12;
kinetic_extract.settings, parser._fold_menu, parser.gallery_labels,
kinetic_extract.hints).

A content toggle takes the hints file's value, else all content on: the
chains and menus on it are read as the story runs them, the arms and
choices it never takes dropped as `setting`; a toggle the story's own
menu sets reads that menu as the content-on choice. A desktop build's
`renpy.variant(...)` holds, an edition flag nothing sets reads as the
fullest edition, and an option marked `(disabled)` is never taken. A
gallery's copy of a scene (one a gallery's screen or its list of scenes
names), and a label only a gallery's `Replay(...)` reaches, is dropped
as `gallery copy`, not unreached; `after_load` as `save migration`.
Several builds converted together carry what the earlier one leaves; a
later build's question about an earlier build's choice follows that
decision when the hints file maps it, else stays a decision; a build
converted alone takes its entry state and its questionnaire's answers
from the hints file. Each case converts a fixture or a synthetic project
end to end and reads the manifest and the build ledger; the walks to the
end are test_settings_walks.py.
"""

from __future__ import annotations

import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from kinetic_extract import coverage
from kinetic_extract.cli import main as cli_main
from test_hubs import FIXTURES, texts

# A content toggle the story's own menu sets (and an options screen),
# read by a chain, a menu skipped when it is off (its first choice taken)
# and a choice it shows.
TOGGLE_MENU = """\
define g = Character("Guide")
default persistent.rough = None
default strength = 0

screen preferences_extra():
    textbutton "Rough options" action ToggleField(persistent, "rough")

label start:
    g "Do you want every option?"
    menu:
        "Every option":
            g "All of it, then."
            $ persistent.rough = True
        "Hide the rough ones":
            g "We will hold back."
            $ persistent.rough = False
    g "A guard blocks the door."
    $ strength = 4
    if persistent.rough == False:
        jump calm
    menu:
        "Talk him down":
            label calm:
                g "You talk him down."
        "Shove him" if persistent.rough == True:
            g "You shove him aside."
        "Throw him" if persistent.rough and strength > 3:
            g "You throw him."
    if persistent.rough:
        g "He will remember that."
    else:
        g "He nods and steps aside."
    g "The end."
    return
"""

# A choice the story keeps in persistent data (no options screen sets
# it): a decision, not a setting.
KEPT_CHOICE = """\
define g = Character("Guide")
default persistent.locked = False

label start:
    g "The bathroom door."
    menu:
        "Lock it":
            $ persistent.locked = True
        "Leave it open":
            $ persistent.locked = False
    if persistent.locked:
        g "Someone rattles the handle."
    else:
        g "Someone walks in."
    g "The end."
    return
"""

# Lines for a phone or a tablet, and a menu only a desktop build offers.
VARIANT = """\
define g = Character("Guide")

label start:
    g "The lights come up."
    if renpy.variant("mobile"):
        g "Tap anywhere to go on."
    else:
        g "Click anywhere to go on."
    if not renpy.variant(["pc", "large"]):
        g "Turn the phone on its side."
    g "The show begins."
    return
"""

# A patron edition's flag nothing in the scripts sets: the public build
# shows a notice in place of the scene.
EDITION = """\
define g = Character("Guide")

label start:
    g "The party starts."
    if not persistent.patron_build:
        g "This scene comes in the next update."
        jump after_party
    g "You dance all night."
    g "The music never stops."

label after_party:
    g "The end."
    return
"""

# A menu whose third option is marked disabled for a later update.
DISABLED = """\
define g = Character("Guide")

label start:
    g "Three doors."
    menu:
        "The red door":
            g "A warm room."
        "The blue door":
            g "A cold room."
        "The gold door (disabled)":
            g "Coming in the next update."
    g "The end."
    return
"""

# A gallery screen (opened from the main menu, never by the story) whose
# buttons replay a copy of the lake scene and a label only the gallery
# reaches; the story's own credits screen jumps to a label that is no
# copy, kept.
GALLERY = """\
define g = Character("Guide")

screen extras():
    vbox:
        textbutton "The lake" action Replay("lake_again")
        textbutton "The cellar" action Replay("cellar_scene")

screen credits():
    textbutton "Thanks" action Jump("thanks")

label start:
    g "We walk down to the water."
    jump lake

label lake:
    g "The lake is still."
    g "The hills are green."
    call screen credits

label thanks:
    g "Thank you for walking with me."
    return

label lake_again:
    g "The lake is still."
    g "The hills are green."
    $ renpy.end_replay()

label cellar_scene:
    g "Down in the cellar, a bonus scene."
    $ renpy.end_replay()

label after_load:
    g "Your save is from an older build; it has been repaired."
    return
"""

# A toggle's chain whose arm never taken holds labels the arm taken jumps
# to (a quick-time menu's scenes written under the chain's `else`).
LABEL_IN_ARM = """\
define g = Character("Guide")

screen preferences_extra():
    textbutton "Sharing" action ToggleField(persistent, "share")

label start:
    g "A stranger reaches out."
    if persistent.share:
        g "He grins at you."
        menu:
            "Stop him":
                jump stopped
            "Let him":
                jump touched
    else:
        jump stopped

        label touched:
            g "His hand lands on your shoulder."
        label stopped:
            g "You step back."
    g "The market closes."
    return
"""

# A gallery that lists its scenes as data and calls them by a computed
# name, each copy ending on the gallery's own screen again.
LISTED_GALLERY = """\
define g = Character("Guide")

init python:
    scenes = [("The garden", "gal_garden")]

screen gallery_page():
    for caption, name in scenes:
        textbutton caption action Call(name)
    textbutton "Back" action Return()

label start:
    g "We step into the garden."
    jump garden

label garden:
    g "The roses are in bloom."
    g "A bee drifts past."
    g "The gate creaks behind us."
    g "We sit on the bench."
    return

label gal_garden:
    g "The roses are in bloom."
    g "A bee drifts past."
    g "The gate creaks behind us."
    g "We sit on the bench."
    jump gal_garden_end

label gal_garden_end:
    g "The gallery scene is over."
    call screen gallery_page
    return
"""

# A story label a replay also calls, which the story reaches by falling
# out of the label above, past that label's `if` that ends a replay.
FALLS_PAST_REPLAY_END = """\
define g = Character("Guide")
default replaying = False

screen extras():
    textbutton "Again" action Replay("lake_again")

screen pick_way():
    textbutton "The road" action Jump("road")
    textbutton "The field" action Jump("field")

label start:
    g "We walk down to the water."
    jump lake

label lake:
    g "The lake is still."
    if replaying:
        return

label lake_end:
    g "Which way home?"
    call screen pick_way

label road:
    g "We take the road."
    return

label field:
    g "We cross the field."
    return

label lake_again:
    $ replaying = True
    g "The lake is still."
    call lake_end
    return
"""

# Two builds of one game: the first asks a question, the second asks
# again what was picked (mapped by the hints file) and what came after
# (not mapped), and reads a flag only the first build sets.
FIRST = """\
define g = Character("Guide")
default helped = False
default met_guide = False

label start:
    g "The bridge is out."
    $ met_guide = True
    menu:
        "Help the stranger":
            $ helped = True
            g "You lend a hand."
        "Walk on":
            g "You keep walking."
    g "Night falls."
    return
"""

SECOND = """\
define g = Character("Guide")
default helped = False
default went_north = False

label start:
    g "Last time on the road."
    menu:
        "Did you help the stranger?"
        "Yes, I helped":
            $ helped = True
        "No, I walked on":
            $ helped = False
    menu:
        "Which way did you go after the bridge?"
        "North":
            $ went_north = True
        "South":
            $ went_north = False
    if met_guide:
        g "Good to see you again."
    if helped:
        g "The stranger waves."
    else:
        g "Nobody waves."
    if went_north:
        g "The north road was cold."
    else:
        g "The south road was warm."
    g "The end."
    return
"""

MAPPED = {"entry": {"follows": [{
    "question": "ep2:game/script.rpy:7",
    "decision": "ep1:game/script.rpy:8",
    "choices": {"Yes, I helped": "Help the stranger",
                "No, I walked on": "Walk on"}}]}}

ALONE = {"entry": {"state": {"met_guide": True},
                   "answers": {"game/script.rpy:7": "Yes, I helped"}}}


def project(tmp_path: Path, name: str, script: str) -> Path:
    game = tmp_path / name / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    return game.parent


def convert(tmp_path: Path, *projects: Path, hints: dict | None = None,
            code: int = 0) -> tuple[dict, dict, str]:
    args = [str(p) for p in projects] + [str(tmp_path / "out")]
    if hints is not None:
        path = tmp_path / "hints.json"
        path.write_text(json.dumps(hints), encoding="utf-8")
        args += ["--hints", str(path)]
    out, err = StringIO(), StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            got = cli_main(args)
        except SystemExit as exc:  # argparse's usage errors
            got = exc.code
    assert got == code, out.getvalue() + err.getvalue()
    if code:
        return {}, {}, err.getvalue()
    folder = tmp_path / "out"
    return (json.loads((folder / "manifest.json").read_text("utf-8")),
            json.loads((folder / "build-ledger.json").read_text("utf-8")),
            out.getvalue())


def dropped(ledger: dict) -> dict:
    return ledger["coverage"]["droppedLines"]


def reasons(ledger: dict) -> list[str]:
    return [r["reason"].split(":")[0] for r in ledger["report"]]


def test_settings_fixture_reads_as_expected(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(tmp_path, FIXTURES / "settings")
    assert texts(manifest)[1:] == [
        "First blood ends it.",
        "His blade opens my sleeve, and the arm under it.",
        "Red runs down to my wrist.", "Yield?", "Never. But I'll stop.",
        "Here. Wash that arm before it stiffens.",
        "You fight like you're angry at the sword.",
        "I am. It was my father's."]
    assert not manifest.get("branches")
    assert dropped(ledger) == {
        coverage.SETTING: {"game/script.rpy": "43"},
        coverage.GALLERY_COPY: {"game/script.rpy": "47,61-63"},
        coverage.SAVE_MIGRATION: {"game/script.rpy": "71"}}
    assert not ledger["coverage"]["unreachedLines"]


def test_a_toggle_its_menu_sets_reads_all_content_on(
        tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "proj", TOGGLE_MENU))
    lines = texts(manifest)
    assert lines[:3] == ["Do you want every option?", "All of it, then.",
                         "A guard blocks the door."]
    assert "We will hold back." not in lines
    assert "He will remember that." in lines
    assert "He nods and steps aside." not in lines
    # The guard's menu offers all three, the third on its own test.
    (decision,) = manifest["branches"]
    assert [r["label"] for r in decision["routes"]][:2] == [
        "Talk him down", "Shove him"]
    assert decision["routes"][2]["label"].startswith("Throw him")
    assert dropped(ledger) == {coverage.SETTING:
                               {"game/script.rpy": "15,32"}}
    assert {"menu read in line", "menu choice never taken",
            "menu choice always shown", "if chain passed over",
            "if chain read in line",
            "menu choice's test read without its settings"} \
        <= set(reasons(ledger))


def test_the_hints_file_turns_a_toggle_off(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "proj", TOGGLE_MENU),
        hints={"settings": {"persistent.rough": False}})
    lines = texts(manifest)
    assert "We will hold back." in lines
    assert "All of it, then." not in lines
    assert "He nods and steps aside." in lines
    # The menu is skipped for its first choice: no decision.
    assert "You talk him down." in lines
    assert "You shove him aside." not in lines
    assert not manifest.get("branches")
    assert coverage.SETTING in dropped(ledger)


def test_a_choice_kept_in_persistent_data_is_no_setting(
        tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "proj", KEPT_CHOICE))
    assert manifest["branches"][0]["routes"][0]["label"] == "Lock it"
    assert coverage.SETTING not in dropped(ledger)


def test_a_desktop_build_reads_its_variant_lines(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "proj", VARIANT))
    assert texts(manifest) == ["The lights come up.",
                               "Click anywhere to go on.",
                               "The show begins."]
    assert dropped(ledger) == {coverage.SETTING:
                               {"game/script.rpy": "6,10"}}


def test_an_edition_flag_nothing_sets_reads_the_fullest_edition(
        tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "proj", EDITION))
    assert texts(manifest) == ["The party starts.", "You dance all night.",
                               "The music never stops.", "The end."]
    assert dropped(ledger) == {coverage.SETTING:
                               {"game/script.rpy": "6"}}


def test_an_option_marked_disabled_is_never_taken(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "proj", DISABLED))
    (decision,) = manifest["branches"]
    assert [r["label"] for r in decision["routes"]] == [
        "The red door", "The blue door"]
    assert "Coming in the next update." not in texts(manifest)
    assert dropped(ledger) == {coverage.SETTING:
                               {"game/script.rpy": "11"}}
    assert "menu choice marked disabled" in reasons(ledger)


def test_gallery_copies_and_migration_are_dropped_not_unreached(
        tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "proj", GALLERY))
    assert texts(manifest) == [
        "We walk down to the water.", "The lake is still.",
        "The hills are green.", "Thank you for walking with me."]
    assert dropped(ledger) == {
        coverage.GALLERY_COPY: {"game/script.rpy": "25-30"},
        coverage.SAVE_MIGRATION: {"game/script.rpy": "34"}}
    assert not ledger["coverage"]["unreachedLines"]


def test_an_arm_holding_a_label_is_never_left_out(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "proj", LABEL_IN_ARM))
    # The chain is read as written: no line under its labels is left out
    # as a setting's (the walk reads such a chain as before).
    assert texts(manifest)[0] == "A stranger reaches out."
    assert coverage.SETTING not in dropped(ledger)


def test_a_scene_a_gallery_lists_as_data_is_a_gallery_copy(
        tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "proj", LISTED_GALLERY))
    assert texts(manifest) == ["We step into the garden.",
                               "The roses are in bloom.", "A bee drifts past.",
                               "The gate creaks behind us.",
                               "We sit on the bench."]
    assert dropped(ledger) == {coverage.GALLERY_COPY:
                               {"game/script.rpy": "23-30"}}
    assert ledger["coverage"]["unreachedBy"] == {}
    assert not ledger.get("hubs")


def test_a_label_the_story_falls_into_is_no_gallery_copy(
        tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "proj", FALLS_PAST_REPLAY_END))
    assert [r["label"] for b in manifest["branches"] for r in b["routes"]] \
        == ["The road", "The field"]
    assert "Which way home?" in texts(manifest)


def test_two_builds_follow_a_mapped_question(tmp_path: Path) -> None:
    first = project(tmp_path, "one", FIRST)
    second = project(tmp_path, "two", SECOND)
    manifest, ledger, _out = convert(tmp_path, first, second, hints=MAPPED)
    by_id = {b["id"]: b for b in manifest["branches"]}
    asked = by_id["ep2-menu-start-7"]
    assert asked["follows"] == "ep1-menu-start-8"
    assert [r["when"] for r in asked["routes"]] == [
        ["Help-the-stranger-1"], ["Walk-on-2"]]
    # The question the file does not map stays a decision.
    assert "follows" not in by_id["ep2-menu-start-13"]
    # What only the first build sets carries over: read in line.
    assert "Good to see you again." in texts(manifest)
    assert not any(b["id"].startswith("ep2-if-start-19")
                   for b in manifest["branches"])
    assert not ledger["coverage"]["unreachedLines"]


def test_two_builds_without_hints_keep_the_question(tmp_path: Path) -> None:
    first = project(tmp_path, "one", FIRST)
    second = project(tmp_path, "two", SECOND)
    manifest, _ledger, _out = convert(tmp_path, first, second)
    by_id = {b["id"]: b for b in manifest["branches"]}
    assert "follows" not in by_id["ep2-menu-start-7"]


def test_a_build_alone_starts_from_the_hints_state(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "two", SECOND), hints=ALONE)
    lines = texts(manifest)
    assert "Did you help the stranger?" not in lines
    assert "Good to see you again." in lines
    assert "The stranger waves." in lines
    assert "Nobody waves." not in lines
    # The question it does not answer stays a decision, the chain on it
    # following it.
    asked, chain = manifest["branches"]
    assert [r["label"] for r in asked["routes"]] == ["North", "South"]
    assert chain["follows"] == asked["id"]
    assert dropped(ledger)[coverage.SETTING] == {"game/script.rpy": "8"}


def test_a_build_alone_without_hints_asks_its_questionnaire(
        tmp_path: Path) -> None:
    manifest, _ledger, _out = convert(
        tmp_path, project(tmp_path, "two", SECOND))
    assert len(manifest["branches"]) >= 2
    # What the build before it left is the reader's to say.
    met = next(b for b in manifest["branches"]
               if b["routes"][0]["label"] == "met_guide is set")
    assert "follows" not in met


def test_an_unknown_hints_key_is_a_usage_error(tmp_path: Path) -> None:
    _m, _l, err = convert(tmp_path, project(tmp_path, "proj", VARIANT),
                          hints={"setting": {}}, code=2)
    assert "--hints" in err and "unknown key 'setting'" in err
