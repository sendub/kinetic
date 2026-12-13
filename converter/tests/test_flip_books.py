"""A flip-book drawn in label flow is one animation item (docs/plan.md
Phase 66 item 4; docs/extracting.md, "Colours and transitions").

Two or more pictures in a row, each held only by a timed pause (item 3),
with only `hide`, sounds, `with` and passed-over statements between,
become one animation: its frames the pictures, each shown for its pause
and the `with` before it, a dissolve between pictures its frame
dissolve, a one-shot at a picture its frame sound. It plays once
(`loopCount` 1), moves on when its frames end (`moveOn: "media"`) and
holds its last frame; the line after it is the next item, over that
frame. A run whose pictures change sprites, or one of a single picture,
stays timed picture items.
"""

from __future__ import annotations

import json
import sys
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from PIL import Image

from kinetic_extract.cli import main as cli_main
from kinetic_extract.media_cli import main as media_main
from test_jump_menus import ogg

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import validate_content  # noqa: E402

IMAGES = ('image bg yard = "yard.png"\n'
          'image f1 = "f1.png"\n'
          'image f2 = "f2.png"\n'
          'image f3 = "f3.png"\n'
          'image big = "big.png"\n'
          'image eve = "eve.png"\n'
          'image eve happy = "eve_happy.png"\n')
OPENING = ('label start:\n'
           '    scene bg yard\n'
           '    "The yard."\n')
# Three pictures, each held by a timed pause.
RUN = ('    scene f1\n'
       '    pause 0.04\n'
       '    scene f2\n'
       '    pause 0.1\n'
       '    scene f3\n'
       '    pause 0.04\n')


def make_game(tmp: Path, script: str) -> Path:
    game = tmp / "proj" / "game"
    game.mkdir(parents=True)
    ogg(game / "door.ogg", 440)
    for name, colour in (("yard", "red"), ("f1", "blue"), ("f2", "green"),
                         ("f3", "white")):
        Image.new("RGB", (64, 36), colour).save(game / f"{name}.png")
    Image.new("RGB", (128, 72), "purple").save(game / "big.png")
    Image.new("RGBA", (16, 30), (255, 255, 0, 255)).save(game / "eve.png")
    Image.new("RGBA", (16, 30), (0, 255, 255, 255)).save(
        game / "eve_happy.png")
    (game / "script.rpy").write_text(IMAGES + script, encoding="utf-8")
    return game


def convert(tmp: Path, script: str) -> tuple[dict, dict]:
    """(manifest, ledger) of ``script`` converted, after checking the
    folder validates."""
    make_game(tmp, script)
    out = tmp / "out"
    with redirect_stdout(StringIO()):
        assert cli_main([str(tmp / "proj"), str(out)]) == 0
    assert validate_content.validate_folder(out) == []
    return (json.loads((out / "manifest.json").read_text("utf-8")),
            json.loads((out / "build-ledger.json").read_text("utf-8")))


def outline(manifest: dict) -> list[tuple[str, str | None, object]]:
    """Each item's type, text and `moveOn` (None: a stop)."""
    return [(item["type"], item.get("text"), item.get("moveOn"))
            for item in manifest["items"]]


def frame_assets(ledger: dict, item: dict) -> list[str]:
    return [f["asset"] for f in ledger["items"][item["id"]]["frames"]]


def test_a_run_ending_on_a_line_is_one_animation(tmp_path: Path) -> None:
    """The frames play once for their pauses' times and hold the last;
    the line after is a `text` item over it."""
    manifest, ledger = convert(tmp_path, OPENING + RUN + '    "After."\n')
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("animation", None, "media"),
                                 ("text", "After.", None)]
    book = manifest["items"][1]
    assert frame_assets(ledger, book) == ["game/f1.png", "game/f2.png",
                                          "game/f3.png"]
    assert book["frameSeconds"] == [0.04, 0.1, 0.04]
    assert book["fps"] == 3 / 0.18
    assert book["loopCount"] == 1 and book["holdLastFrame"] is True
    assert "frameDissolveSeconds" not in book
    assert "frameSounds" not in book
    assert book["id"] == "f1-002"
    notes = ledger["items"][book["id"]]["notes"]
    assert notes[0].startswith(
        "a flip-book of 3 pictures, each held by a timed pause "
        "(game/script.rpy:12, game/script.rpy:14, game/script.rpy:16)")
    assert "frame 1: 0.1 s, the timed pause at game/script.rpy:14" in notes
    assert ledger["transitions"]["flipBooks"] == {
        "animations": 1, "pictures": 3, "frameDissolves": 0}
    assert ledger["transitions"]["pauses"]["timed"] == 3


def test_even_pauses_give_fps_alone(tmp_path: Path) -> None:
    """As an ATL frame list's even pauses do."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene f1\n    pause 0.04\n'
        '    scene f2\n    pause 0.04\n'
        '    "After."\n'))
    book = manifest["items"][1]
    assert book["fps"] == 25.0 and "frameSeconds" not in book


def test_a_run_ending_on_a_jump(tmp_path: Path) -> None:
    """The jump's target goes on from the held last frame: a line there
    is a `text` item over it; a new scene there is its own picture."""
    manifest, _ = convert(tmp_path, OPENING + RUN + (
        '    jump later\n'
        'label later:\n'
        '    "After."\n'
        '    scene f2\n'
        '    pause 0.1\n'
        '    scene f1\n'
        '    pause 0.1\n'
        '    jump last\n'
        'label last:\n'
        '    scene bg yard\n'
        '    "The yard again."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("animation", None, "media"),
                                 ("text", "After.", None),
                                 ("animation", None, "media"),
                                 ("image", "The yard again.", None)]
    assert manifest["items"][3]["holdLastFrame"] is True


def test_a_sound_at_one_frame_is_its_frame_sound(tmp_path: Path) -> None:
    """A one-shot played before the first picture is the animation's own
    audio; one played at a later picture is that frame's sound, on no
    channel, as frame sounds play. A sound after the last pause goes to
    the line after, as before."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    play sound "door.ogg"\n'
        '    scene f1\n'
        '    pause 0.04\n'
        '    scene f2\n'
        '    play sound "door.ogg"\n'
        '    pause 0.1\n'
        '    scene f3\n'
        '    pause 0.04\n'
        '    play sound "door.ogg"\n'
        '    "After."\n'))
    assert outline(manifest)[1:] == [("animation", None, "media"),
                                     ("text", "After.", None)]
    book, line = manifest["items"][1:]
    assert book["frameSounds"] == [None, ["door"], None]
    assert book["audio"] == {"sfx": [{"track": "door", "channel": "sound"}]}
    assert line["audio"] == {"sfx": [{"track": "door", "channel": "sound"}]}
    assert any(n.startswith("frame 1: its sound plays on no channel")
               for n in ledger["items"][book["id"]]["notes"])


def test_music_at_a_later_picture_ends_the_run(tmp_path: Path) -> None:
    """Music or ambience is no frame sound: the run ends before the
    picture that starts it, which starts a run of its own."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene f1\n    pause 0.04\n'
        '    scene f2\n    pause 0.04\n'
        '    play music "door.ogg"\n'
        '    scene f3\n    pause 0.04\n'
        '    scene f1\n    pause 0.04\n'
        '    "After."\n'))
    assert outline(manifest)[1:] == [("animation", None, "media"),
                                     ("animation", None, "media"),
                                     ("text", "After.", None)]
    assert "music" in manifest["items"][2]["audio"]


def test_dissolves_between_frames_are_frame_dissolves(
        tmp_path: Path) -> None:
    """Each later picture's dissolve, of its own length, dissolves into
    its frame within the frame's time (the `with` and the pause); the
    first picture's transition stays the animation's own."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    scene f1 with dissolve\n'
        '    pause 0.5\n'
        '    scene f2 with Dissolve(0.2)\n'
        '    pause 0.1\n'
        '    scene f3\n'
        '    with Dissolve(0.3)\n'
        '    pause 0.1\n'
        '    "After."\n'))
    book = manifest["items"][1]
    assert book["transition"] == {"kind": "dissolve", "seconds": 0.5}
    assert book["frameSeconds"] == [1.0, 0.3, 0.4]
    assert book["frameDissolveSeconds"] == [0.0, 0.2, 0.3]
    assert ledger["transitions"]["flipBooks"]["frameDissolves"] == 2
    assert ledger["transitions"]["kept"] == {"dissolve": 1}
    assert ledger["transitions"]["noPictureChange"] == 0


def test_a_fade_between_frames_goes_through_a_black_frame(
        tmp_path: Path) -> None:
    """Ren'Py's `fade` (out 0.5, hold 0, in 0.5) between two pictures: a
    generated black frame dissolving in over the fade's out, then the
    picture dissolving in from it over its in, for the rest of its time."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    scene f1\n    pause 0.1\n'
        '    scene f2\n    pause 0.1\n'
        '    scene f3 with fade\n    pause 0.1\n'
        '    "After."\n'))
    assert outline(manifest)[1:] == [("animation", None, "media"),
                                     ("text", "After.", None)]
    book = manifest["items"][1]
    assert book["frameSeconds"] == [0.1, 0.1, 0.5, 0.6]
    assert book["frameDissolveSeconds"] == [0.0, 0.0, 0.5, 0.5]
    frames = ledger["items"][book["id"]]["frames"]
    assert [f.get("decision") for f in frames][2] == "generated"
    assert [f["asset"] for f in frames] == [
        "game/f1.png", "game/f2.png", None, "game/f3.png"]
    assert ledger["transitions"]["flipBooks"] == {
        "animations": 1, "pictures": 3, "frameDissolves": 1}
    assert ledger["transitions"]["noPictureChange"] == 0


def test_another_transition_between_frames_ends_the_run(
        tmp_path: Path) -> None:
    """A wipe or a coloured fade is no frame dissolve: the picture it
    shows starts a run of its own, its transition kept."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene f1\n    pause 0.1\n'
        '    scene f2\n    pause 0.1\n'
        '    scene f3 with wiperight\n    pause 0.1\n'
        '    scene f1 with Fade(0.2, 0.0, 0.2, color="#fff")\n'
        '    pause 0.1\n'
        '    "After."\n'))
    assert outline(manifest)[1:] == [("animation", None, "media"),
                                     ("image", None, 1.1),
                                     ("image", None, 0.5),
                                     ("text", "After.", None)]
    assert manifest["items"][2]["transition"]["kind"] == "wipe"
    assert manifest["items"][3]["transition"]["kind"] == "fade"


def test_hides_between_pictures_and_after_the_last(tmp_path: Path) -> None:
    """`show` of each frame, `pause`, `hide`: one animation. The line
    after the last `hide` shows the yard again, its own item, as Ren'Py
    shows the picture each frame covered once it is hidden (docs/plan.md
    Phase 66 item 4b; before, black)."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show f1\n    pause 0.04\n    hide f1\n'
        '    show f2\n    pause 0.04\n    hide f2\n'
        '    show f3\n    pause 0.04\n    hide f3\n'
        '    "After."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("animation", None, "media"),
                                 ("image", "After.", None)]
    assert len(manifest["items"][1]["frames"]) == 3
    assert ledger["items"][manifest["items"][2]["id"]]["asset"] \
        == "game/yard.png"


def test_a_timed_pause_over_no_change_holds_the_frame_longer(
        tmp_path: Path) -> None:
    """A second pause over the same picture adds to its frame's time."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene f1\n    pause 0.1\n    pause 0.2\n'
        '    scene f2\n    pause 0.1\n'
        '    "After."\n'))
    assert outline(manifest)[1:] == [("animation", None, "media"),
                                     ("text", "After.", None)]
    assert manifest["items"][1]["frameSeconds"] == [0.3, 0.1]


def test_pictures_of_different_sizes_and_a_colour_fold(
        tmp_path: Path) -> None:
    """Each frame is fitted to the screen as an image item is, so
    pictures of another size fold too; a solid colour is a generated
    frame, as in an ATL frame list."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    scene f1\n    pause 0.1\n'
        '    scene big\n    pause 0.1\n'
        '    scene white\n    pause 0.05\n'
        '    "After."\n'))
    book = manifest["items"][1]
    assert outline(manifest)[1] == ("animation", None, "media")
    assert len(book["frames"]) == 3
    assert ledger["items"][book["id"]]["frames"][2]["decision"] \
        == "generated"


def test_a_run_with_a_sprite_change_stays_timed_items(
        tmp_path: Path) -> None:
    """Pictures that change sprites over the scene are no frames of one
    animation: each stays the timed item it was."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show eve\n    pause 0.1\n'
        '    show eve happy\n    pause 0.1\n'
        '    hide eve\n    pause 0.1\n'
        '    "After."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("image", None, 0.1),
                                 ("image", None, 0.1),
                                 ("image", None, 0.1),
                                 ("text", "After.", None)]
    assert all(manifest["items"][k].get("layers") for k in (1, 2))
    assert "flipBooks" not in convert(tmp_path / "again", OPENING + (
        '    show eve\n    pause 0.1\n'
        '    scene f1\n    pause 0.1\n'
        '    "After."\n'))[1]["transitions"]


def test_a_run_of_one_stays_a_timed_item(tmp_path: Path) -> None:
    manifest, ledger = convert(tmp_path, OPENING + (
        '    scene f1\n    pause 0.1\n'
        '    "After."\n'
        '    scene f2\n    pause 0.1\n'
        '    scene bg yard\n'
        '    "Back."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("image", None, 0.1),
                                 ("text", "After.", None),
                                 ("image", None, 0.1),
                                 ("image", "Back.", None)]
    assert "flipBooks" not in ledger["transitions"]


def test_a_menu_breaks_a_run(tmp_path: Path) -> None:
    """A run never crosses a decision's edges: its routes' pictures and
    the join's are runs of their own, each renumbered with its decision."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene f1\n    pause 0.1\n'
        '    scene f2\n    pause 0.1\n'
        '    menu:\n'
        '        "Left":\n'
        '            scene f3\n            pause 0.1\n'
        '            scene f1\n            pause 0.1\n'
        '        "Right":\n'
        '            scene f2\n            pause 0.1\n'
        '    scene f3\n    pause 0.1\n'
        '    scene f1\n    pause 0.1\n'
        '    "After."\n'))
    items = manifest["items"]
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("animation", None, "media"),
                                 ("animation", None, "media"),
                                 ("image", None, 0.1),
                                 ("animation", None, "media"),
                                 ("text", "After.", None)]
    (branch,) = manifest["branches"]
    assert branch["after"] == items[1]["id"]
    assert [(r["start"], r["end"]) for r in branch["routes"]] == [
        (items[2]["id"], items[2]["id"]), (items[3]["id"], items[3]["id"])]
    assert branch["continueAt"] == items[4]["id"]


def test_a_flip_book_rebuilds_from_the_ledger(tmp_path: Path) -> None:
    """`kinetic media rebuild` makes every frame again, a generated one
    too."""
    make_game(tmp_path, OPENING + RUN + (
        '    scene white\n    pause 0.05\n'
        '    "After."\n'))
    proj, out = tmp_path / "proj", tmp_path / "out"
    with redirect_stdout(StringIO()):
        assert cli_main([str(proj), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    book = manifest["items"][1]
    assert book["type"] == "animation" and len(book["frames"]) == 4
    rebuilt = tmp_path / "rebuilt"
    with redirect_stdout(StringIO()) as said:
        assert media_main(["rebuild", str(proj), str(out),
                           "--out", str(rebuilt)]) == 0
    assert f"{len(ledger['media'])} matched, 0 failed" in said.getvalue()
    for ref in book["frames"]:
        assert (rebuilt / ref).read_bytes() == (out / ref).read_bytes()


def test_a_zero_pause_ends_the_run(tmp_path: Path) -> None:
    """`pause 0` shows its picture for one frame, which `frameSeconds`
    cannot hold: that picture stays a timed item between two runs."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene f1\n    pause 0.1\n'
        '    scene f2\n    pause 0.1\n'
        '    scene f3\n    pause 0\n'
        '    scene f1\n    pause 0.1\n'
        '    scene f2\n    pause 0.1\n'
        '    "After."\n'))
    assert outline(manifest)[1:] == [("animation", None, "media"),
                                     ("image", None, 0.0),
                                     ("animation", None, "media"),
                                     ("text", "After.", None)]
