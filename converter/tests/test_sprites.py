"""Sprites and `layeredimage` as layers (docs/plan.md Phase 64 item 9;
docs/extracting.md, "Sprites and layered images").

A `show` of a sprite over a scene becomes a layer of each item while it
shows; the scene's picture stays the item's `file`. Each sprite ships
once, trimmed to its visible pixels, its box moved by the trim so the
visible pixels stay where Ren'Py draws them. Every picture here is
generated: a 200x100 scene and 40x60 transparent canvases each holding
one opaque figure.
"""

from __future__ import annotations

import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract import sprites
from kinetic_extract.cli import main as cli_main

STAGE = (200, 100)
CANVAS = (40, 60)
# The opaque figure on each sprite canvas: left, top, right, bottom.
FIGURE = (10, 20, 30, 60)


def figure(colour: tuple[int, int, int], box: tuple[int, int, int, int]
           = FIGURE, size: tuple[int, int] = CANVAS) -> Image.Image:
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    img.paste((*colour, 255), box)
    return img


def project(tmp_path: Path, script: str,
            extra: dict[str, Image.Image] | None = None) -> Path:
    """A game with SCRIPT, the scene `bg room` (200x100, opaque), the
    sprites `eve happy`, `eve sad` and `ann` (figures on 40x60 canvases)
    and the pictures in ``extra`` (path under game/images -> picture)."""
    game = tmp_path / "proj" / "game"
    images = game / "images"
    images.mkdir(parents=True)
    Image.new("RGB", STAGE, (40, 60, 80)).save(images / "bg room.png")
    Image.new("RGB", STAGE, (90, 20, 20)).save(images / "bg hall.png")
    figure((250, 0, 0)).save(images / "eve happy.png")
    figure((0, 250, 0)).save(images / "eve sad.png")
    figure((0, 0, 250)).save(images / "ann.png")
    for rel, img in (extra or {}).items():
        path = images / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        img.save(path)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    return game.parent


def extract(proj: Path, out: Path, *args: str) -> tuple[dict, dict, str]:
    buf = StringIO()
    with redirect_stdout(buf):
        assert cli_main([str(proj), str(out), *args]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return manifest, ledger, buf.getvalue()


def convert(tmp_path: Path, script: str,
            extra: dict[str, Image.Image] | None = None
            ) -> tuple[dict, dict, str]:
    return extract(project(tmp_path, script, extra), tmp_path / "out")


def by_text(manifest: dict) -> dict[str, dict]:
    """Line text -> the picture item on screen under it (the item itself
    or the last image item before it)."""
    out = {}
    last = None
    for item in manifest["items"]:
        if item["type"] == "image":
            last = item
        if item.get("text"):
            out[item["text"]] = last
    return out


def boxes(item: dict) -> list[tuple]:
    return [(round(layer["x"], 3), round(layer["y"], 3),
             round(layer["width"], 3), round(layer["height"], 3))
            for layer in item.get("layers", [])]


def reasons(ledger: dict) -> list[str]:
    return [r["reason"] for r in ledger["report"]]


def test_a_sprite_over_a_scene_is_a_layer(tmp_path: Path) -> None:
    manifest, ledger, printed = convert(tmp_path, '''\
label start:
    scene bg room
    "Empty room."
    show eve happy
    "Eve arrives."
    hide eve
    "Eve leaves."
''')
    shown = by_text(manifest)
    assert "layers" not in shown["Empty room."]
    eve = shown["Eve arrives."]
    assert eve["file"] == shown["Empty room."]["file"]
    # The default place: centred, standing on the bottom edge. The
    # canvas lies at x 80..120, y 40..100; its figure at 90..110, 60..100.
    assert boxes(eve) == [(90, 60, 20, 40)]
    assert "layers" not in shown["Eve leaves."]
    assert shown["Eve leaves."]["file"] == eve["file"]
    assert "sprites: 1 shown as layers (1 items with layers" in printed
    assert ledger["sprites"]["placed"] == 1


# --------------------------------------------------------------------------
# Placement
# --------------------------------------------------------------------------

# Where each built-in position draws the 40x60 canvas on the 200x100
# stage (its top-left corner), by Ren'Py's definitions: xpos/xanchor and
# ypos/yanchor as fractions (renpy/common/00definitions.rpy).
BUILTIN_CORNERS = {
    "left": (0, 40), "right": (160, 40), "center": (80, 40),
    "default": (80, 40), "truecenter": (80, 20), "topleft": (0, 0),
    "topright": (160, 0), "top": (80, 0), "offscreenleft": (-40, 40),
    "offscreenright": (200, 40)}


def figure_box(corner: tuple[float, float], zoom: tuple[float, float]
               = (1, 1)) -> tuple:
    """The trimmed figure's box for a canvas drawn at ``corner``."""
    x, y = corner
    return (x + FIGURE[0] * zoom[0], y + FIGURE[1] * zoom[1],
            (FIGURE[2] - FIGURE[0]) * zoom[0],
            (FIGURE[3] - FIGURE[1]) * zoom[1])


def test_each_built_in_position(tmp_path: Path) -> None:
    lines = "".join(f'    show eve happy at {name}\n    "At {name}."\n'
                    for name in BUILTIN_CORNERS)
    manifest, ledger, _ = convert(
        tmp_path, f"label start:\n    scene bg room\n{lines}")
    shown = by_text(manifest)
    for name, corner in BUILTIN_CORNERS.items():
        assert boxes(shown[f"At {name}."]) == [figure_box(corner)], name
    # One trimmed sprite file serves every item.
    assert len({shown[f"At {n}."]["layers"][0]["file"]
                for n in BUILTIN_CORNERS}) == 1


def test_int_positions_are_pixels_floats_are_fractions(
        tmp_path: Path) -> None:
    manifest, _ledger, _ = convert(tmp_path, '''\
transform px:
    xpos 100 ypos 90 xanchor 10 yanchor 0
transform frac:
    xpos 0.1 ypos 0.9 xanchor 0.5 yanchor 0.0
transform one_pixel:
    xpos 1 xanchor 0
transform right_edge:
    xpos 1.0 xanchor 1.0
label start:
    scene bg room
    show eve happy at px
    "Pixels."
    show eve happy at frac
    "Fractions."
    show eve happy at one_pixel
    "One pixel."
    show eve happy at right_edge
    "The right edge."
''')
    shown = by_text(manifest)
    # xpos 100 px less an anchor of 10 px of the image; ypos 90 px.
    assert boxes(shown["Pixels."]) == [figure_box((90, 90))]
    # 0.1 of 200 less half of the canvas's 40; 0.9 of 100.
    assert boxes(shown["Fractions."]) == [figure_box((0, 90))]
    # The tag keeps its earlier ypos and yanchor (Ren'Py's transforms
    # take the old one's state): `xpos 1` is one pixel.
    assert boxes(shown["One pixel."]) == [figure_box((1, 90))]
    assert boxes(shown["The right edge."]) == [figure_box((160, 90))]


def test_align_pos_anchor_offset_and_zoom(tmp_path: Path) -> None:
    manifest, _ledger, _ = convert(tmp_path, '''\
define corner = Transform(align=(0.0, 0.0))
define placed = Position(pos=(50, 10), anchor=(0.5, 0))
transform halved:
    zoom 0.5
transform stretched:
    xzoom 2.0 yzoom 0.5
transform nudged:
    xalign 0.0 yalign 0.0
    xoffset 7 yoffset -5
transform centred_on:
    xycenter (100, 50)
label start:
    scene bg room
    show eve happy at corner
    "Corner."
    show eve happy at placed
    "Placed."
    show ann at halved
    "Halved."
    show ann at stretched
    "Stretched."
    show ann at nudged
    "Nudged."
    show ann at centred_on
    "Centred on a point."
    show ann at reset, halved, Transform(xpos=0, ypos=0, xanchor=0, yanchor=0)
    "An at list."
''')
    shown = by_text(manifest)
    assert boxes(shown["Corner."]) == [figure_box((0, 0))]
    assert boxes(shown["Placed."]) == [figure_box((30, 10))]
    # zoom 0.5 at the default place: a 20x30 canvas at 90, 70.
    eve = figure_box((30, 10))
    assert boxes(shown["Halved."]) == [eve, figure_box((90, 70), (.5, .5))]
    # A new transform keeps what it does not set from the tag's earlier
    # one (Ren'Py's transforms take the old state): zoom 0.5 stays, so
    # the canvas is 40x15.
    assert boxes(shown["Stretched."])[1] == figure_box((80, 85), (1, .25))
    assert boxes(shown["Nudged."])[1] == figure_box((7, -5), (1, .25))
    # The offsets stay too.
    assert boxes(shown["Centred on a point."])[1] == \
        figure_box((87, 37.5), (1, .25))
    # An at list: `reset`, then the zoom, then the placement (positions
    # from the last transform that sets them).
    assert boxes(shown["An at list."])[1] == figure_box((0, 0), (.5, .5))


def test_a_transform_with_parameters_given_literals(tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, '''\
transform slot(x=0.5, y=1.0):
    xalign x yalign y
label start:
    scene bg room
    show eve happy at slot(0.0)
    "Slot one."
    show eve happy at slot(x=1.0, y=0.0)
    "Slot two."
    show eve happy at slot(where)
    "Computed."
''')
    shown = by_text(manifest)
    assert boxes(shown["Slot one."]) == [figure_box((0, 40))]
    assert boxes(shown["Slot two."]) == [figure_box((160, 0))]
    # A computed argument: the sprite is left out, reported, and the
    # picture stays as it was.
    assert boxes(shown["Computed."]) == [figure_box((160, 0))]
    assert any(r.startswith("sprite not drawn (placement): `where` is "
                            "computed") for r in reasons(ledger))


def test_an_atl_block_with_no_timing_places_the_sprite(
        tmp_path: Path) -> None:
    manifest, _ledger, _ = convert(tmp_path, '''\
label start:
    scene bg room
    show eve happy:
        xalign 1.0
        yalign 0.0
    "Top right."
''')
    assert boxes(by_text(manifest)["Top right."]) == \
        [figure_box((160, 0))]


@pytest.mark.parametrize("statement, xoffset", [
    ("show eve happy:\n        xalign 0.0\n        linear 1.0 xalign 1.0",
     {"from": -160, "steps": [{"to": 0, "seconds": 1.0}]}),
    ("show eve happy at slide",
     {"from": -160, "steps": [{"to": 0, "seconds": 0.5, "ease": "ease"}]}),
    ("show eve happy:\n        xalign 0.0\n        pause 1.0\n"
     "        xalign 1.0",
     {"from": -160, "steps": [{"seconds": 1.0}, {"to": 0, "seconds": 0.0}]}),
])
def test_timed_atl_is_the_layer_s_motion(tmp_path: Path, statement: str,
                                          xoffset: dict) -> None:
    """Timed ATL on a sprite is its layer's motion (docs/plan.md Phase 65
    item 7), the box where it rests."""
    manifest, ledger, _ = convert(tmp_path, f'''\
transform slide:
    xalign 0.0
    ease 0.5 xalign 1.0
label start:
    scene bg room
    "Before."
    {statement}
    "After."
''')
    (layer,) = by_text(manifest)["After."]["layers"]
    assert boxes(by_text(manifest)["After."]) == [figure_box((160, 40))]
    assert layer["motion"] == {"tracks": {"xoffset": xoffset}}
    assert ledger["sprites"]["leftOut"] == {}


def test_timed_atl_it_cannot_read_is_reported_and_left_out(
        tmp_path: Path) -> None:
    manifest, ledger, printed = convert(tmp_path, '''\
label start:
    scene bg room
    "Before."
    show eve happy:
        parallel:
            linear 1.0 xalign 0.0
        parallel:
            linear 2.0 xalign 1.0
    "After."
''')
    shown = by_text(manifest)
    assert "layers" not in shown["After."]
    assert shown["After."].get("file", shown["Before."]["file"]) == \
        shown["Before."]["file"]
    assert any(r.startswith("sprite not drawn (timed ATL): two `parallel` "
                            "blocks at game/script.rpy:") and
               r.endswith("; left out") for r in reasons(ledger))
    assert ledger["sprites"]["leftOut"] == {"timed ATL": 1}
    assert "1 left out (timed ATL 1;" in printed


def test_behind_and_zorder_order_the_layers(tmp_path: Path) -> None:
    manifest, _ledger, _ = convert(tmp_path, '''\
label start:
    scene bg room
    show eve happy at left
    show ann at right
    "Ann over Eve."
    show ann behind eve
    "Ann behind Eve."
    show eve happy zorder 2
    show ann at center
    "Eve stays on top."
    show bob at left behind bg
    "Bob behind the scene."
''', {"bob.png": figure((9, 9, 9))})
    shown = by_text(manifest)
    eve, ann = figure_box((0, 40)), figure_box((160, 40))
    assert boxes(shown["Ann over Eve."]) == [eve, ann]
    assert boxes(shown["Ann behind Eve."]) == [ann, eve]
    assert boxes(shown["Eve stays on top."]) == [figure_box((80, 40)), eve]
    # Under the scene's picture: hidden, so not drawn.
    assert boxes(shown["Bob behind the scene."]) == \
        [figure_box((80, 40)), eve]


def test_tag_replacement_hide_and_scene(tmp_path: Path) -> None:
    manifest, _ledger, _ = convert(tmp_path, '''\
label start:
    scene bg room
    show eve happy at left
    show ann at right
    "Both."
    show eve sad
    "Eve sad, where she stood."
    hide ann
    "Ann leaves."
    scene bg hall
    "A new scene."
''')
    shown = by_text(manifest)
    both, sad = shown["Both."], shown["Eve sad, where she stood."]
    assert boxes(sad) == boxes(both)
    assert sad["layers"][0]["file"] != both["layers"][0]["file"]
    assert sad["layers"][1]["file"] == both["layers"][1]["file"]
    assert boxes(shown["Ann leaves."]) == [figure_box((0, 40))]
    assert shown["Ann leaves."]["layers"][0]["file"] == \
        sad["layers"][0]["file"]
    assert "layers" not in shown["A new scene."]
    assert shown["A new scene."]["file"] != both["file"]


def test_sprites_shown_together_make_one_item(tmp_path: Path) -> None:
    script = '''\
label start:
    scene bg room
    show eve happy at left
    show ann at right
    with dissolve
    "Both at once."
    show eve sad
    pause
    hide eve
    "Eve gone."
'''
    manifest, _ledger, _ = convert(tmp_path, script)
    images = [i for i in manifest["items"] if i["type"] == "image"]
    # The scene and both sprites show at the dissolve, as one item; the
    # sad face shows at the pause, a bare item, then Eve goes.
    assert [len(i.get("layers", [])) for i in images] == [2, 2, 1]
    assert images[0]["transition"]["kind"] == "dissolve"
    assert "text" not in images[1]
    # With the dissolve a clause of Ann's `show`, its `with None` takes
    # the room with Eve as its start (docs/plan.md Phase 67 item 2): an
    # item moving on at once, then Ann dissolving in.
    manifest, _ledger, _ = convert(tmp_path / "clause", script.replace(
        "show ann at right\n    with dissolve", "show ann at right with "
        "dissolve"))
    images = [i for i in manifest["items"] if i["type"] == "image"]
    assert [len(i.get("layers", [])) for i in images] == [1, 2, 2, 1]
    assert images[0]["moveOn"] == 0 and "transition" not in images[0]
    assert images[1]["transition"]["kind"] == "dissolve"


def test_the_scenes_own_tag_keeps_the_sprites(tmp_path: Path) -> None:
    manifest, _ledger, _ = convert(tmp_path, '''\
label start:
    show bg room
    show eve happy
    "Eve in the room."
    show bg hall
    "Eve in the hall."
''')
    shown = by_text(manifest)
    room, hall = shown["Eve in the room."], shown["Eve in the hall."]
    assert room["file"] != hall["file"]
    assert boxes(room) == boxes(hall) == [figure_box((80, 40))]


def test_an_opaque_picture_covering_the_scene_replaces_it(
        tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, '''\
label start:
    scene bg room
    show eve happy
    "Eve."
    show cg kiss
    "A full picture over everything."
''', {"cg kiss.png": Image.new("RGB", STAGE, (1, 2, 3))})
    shown = by_text(manifest)
    cg = shown["A full picture over everything."]
    assert "layers" not in cg
    assert ledger["items"][cg["id"]]["asset"] == "game/images/cg kiss.png"


def test_a_sprite_before_any_scene_stands_on_black(tmp_path: Path) -> None:
    proj = project(tmp_path, '''\
label start:
    show eve happy
    "Eve in the dark."
''')
    manifest, ledger, _ = extract(proj, tmp_path / "out", "--width", "200",
                                  "--height", "100")
    item = by_text(manifest)["Eve in the dark."]
    assert boxes(item) == [figure_box((80, 40))]
    assert ledger["items"][item["id"]]["decision"] == "generated"


def test_say_attributes_change_the_speakers_sprite(tmp_path: Path) -> None:
    manifest, _ledger, _ = convert(tmp_path, '''\
define e = Character("Eve", image="eve")
label start:
    scene bg room
    show eve happy at left
    e "Happy."
    e sad "Sad now."
    e @ happy "Happy for a moment."
    e "Sad again."
''')
    shown = by_text(manifest)
    files = {text: shown[text]["layers"][0]["file"] for text in
             ("Happy.", "Sad now.", "Happy for a moment.", "Sad again.")}
    assert files["Happy."] == files["Happy for a moment."]
    assert files["Sad now."] == files["Sad again."] != files["Happy."]
    assert {boxes(shown[t])[0] for t in files} == {figure_box((0, 40))}


# --------------------------------------------------------------------------
# Sprites over videos and animations (docs/plan.md Phase 65 item 3)
# --------------------------------------------------------------------------

# A full-stage picture with transparent areas: an opaque strip along the
# bottom of a 200x100 canvas, the rest clear.
STRIP = (0, 70, 200, 100)


def film_project(tmp_path: Path, script: str) -> Path:
    """``project`` with the demo's 1 s clip as game/film.mp4 and the
    full-stage picture `overlay` (STRIP opaque, the rest clear)."""
    demo = Path(__file__).resolve().parents[2] / "fixtures" / "renpy_demo"
    proj = project(tmp_path, script,
                   {"overlay.png": figure((200, 200, 0), STRIP, STAGE)})
    (proj / "game" / "film.mp4").write_bytes(
        (demo / "game" / "data" / "clip.mp4").read_bytes())
    return proj


def extract_stage(proj: Path, out: Path) -> tuple[dict, dict, str]:
    return extract(proj, out, "--width", "200", "--height", "100")


def test_a_full_stage_picture_over_a_looping_movie_is_a_layer(
        tmp_path: Path) -> None:
    proj = film_project(tmp_path, '''\
image film = Movie(play="film.mp4")
label start:
    scene film
    show overlay
    "Over the film."
    "Still over it."
''')
    out = tmp_path / "out"
    manifest, ledger, printed = extract_stage(proj, out)
    video, text = manifest["items"]
    assert (video["type"], text["type"]) == ("video", "text")
    assert "holdLastFrame" not in video
    # The picture ships trimmed to its strip, placed where Ren'Py draws
    # it: the canvas fills the stage.
    assert boxes(video) == [STRIP[:2] + (200, 30)]
    shipped = video["layers"][0]["file"]
    assert ledger["media"][shipped]["steps"][0]["step"] == "trim"
    entry = ledger["items"][video["id"]]
    assert [layer["image"] for layer in entry["layers"]] == ["overlay"]
    # The poster stays the video's own frame; the player draws the
    # layers over it.
    assert ledger["media"][video["poster"]]["kind"] == "poster"
    assert not any("over a video" in r for r in reasons(ledger))
    assert "sprites: 1 shown as layers (1 items with layers, 1 sprite " \
        "files)" in printed
    assert ledger["sprites"]["leftOut"] == {}


def test_a_sprite_over_a_video_scene(tmp_path: Path) -> None:
    proj = film_project(tmp_path, '''\
image film = Movie(play="film.mp4")
label start:
    scene film
    "The film plays."
    show eve happy at left
    "Eve over the film."
    hide eve
    "Eve goes."
''')
    manifest, ledger, printed = extract_stage(proj, tmp_path / "out")
    items = manifest["items"]
    assert [i["type"] for i in items] == ["video", "video", "video"]
    assert {i["file"] for i in items} == {items[0]["file"]}
    assert [boxes(i) for i in items] == [[], [figure_box((0, 40))], []]
    assert items[1]["text"] == "Eve over the film."
    assert "sprites: 1 shown as layers (1 items with layers" in printed
    assert ledger["sprites"]["leftOut"] == {}


def test_a_sprite_after_a_held_videos_lines_is_over_its_last_frame(
        tmp_path: Path) -> None:
    """A video that plays once holds its last frame: a sprite shown after
    its lines stands on that still, as Ren'Py shows it by then; one
    shown with the video, before any line, plays with it."""
    proj = film_project(tmp_path, '''\
image film = Movie(play="film.mp4", loop=False)
label start:
    scene film
    show ann at right
    "Ann with the film."
    show eve happy at left
    "Eve joins."
''')
    manifest, ledger, _ = extract_stage(proj, tmp_path / "out")
    video, still = manifest["items"]
    assert video["type"] == "video" and video["holdLastFrame"] is True
    assert boxes(video) == [figure_box((160, 40))]
    assert still["type"] == "image" and still["file"] == video["lastFrame"]
    assert boxes(still) == [figure_box((160, 40)), figure_box((0, 40))]
    assert ledger["items"][still["id"]]["decision"] == "lastFrame"


def test_a_movie_shown_in_the_scenes_place_keeps_the_sprites(
        tmp_path: Path) -> None:
    proj = film_project(tmp_path, '''\
image bg film = Movie(play="film.mp4")
label start:
    scene bg room
    show eve happy at left
    "Eve in the room."
    show bg film
    "The room becomes the film."
    scene film_two
    "Cleared."
image film_two = Movie(play="film.mp4")
''')
    manifest, _ledger, _ = extract_stage(proj, tmp_path / "out")
    image, video, cleared = manifest["items"]
    assert image["type"] == "image" and video["type"] == "video"
    assert boxes(video) == boxes(image) == [figure_box((0, 40))]
    assert cleared["type"] == "video" and "layers" not in cleared


def test_play_movie_keeps_the_sprites_over_its_movie_image(
        tmp_path: Path) -> None:
    proj = film_project(tmp_path, '''\
image film = Movie()
label start:
    play movie "film.mp4"
    scene film
    show eve happy at left
    "Eve over the film."
    play movie "film2.mp4"
    "Another film, Eve still there."
''')
    game = proj / "game"
    (game / "film2.mp4").write_bytes((game / "film.mp4").read_bytes())
    manifest, ledger, _ = extract_stage(proj, tmp_path / "out")
    first, second = manifest["items"]
    assert (first["type"], second["type"]) == ("video", "video")
    assert boxes(first) == boxes(second) == [figure_box((0, 40))]
    assert ledger["items"][second["id"]]["asset"] == "game/film2.mp4"


def test_a_sprite_over_an_atl_animation(tmp_path: Path) -> None:
    manifest, ledger, printed = convert(tmp_path, '''\
image flicker:
    "bg room"
    pause 0.2
    "bg hall"
    pause 0.2
    repeat
label start:
    scene flicker
    show eve happy at right
    "Eve by the flicker."
''')
    (item,) = manifest["items"]
    assert item["type"] == "animation" and len(item["frames"]) == 2
    assert boxes(item) == [figure_box((160, 40))]
    assert list(item)[:4] == ["id", "type", "frames", "layers"]
    assert ledger["items"][item["id"]]["layers"][0]["image"] == "eve happy"
    assert not any("over an animation" in r for r in reasons(ledger))
    assert "sprites: 1 shown as layers (1 items with layers" in printed


def test_a_sprite_after_a_held_animations_lines_is_over_its_last_frame(
        tmp_path: Path) -> None:
    manifest, _ledger, _ = convert(tmp_path, '''\
image door:
    "bg room"
    pause 0.2
    "bg hall"
label start:
    scene door
    "The door swings."
    show eve happy
    "Eve comes in."
''')
    animation, still = manifest["items"]
    assert animation["type"] == "animation" and "layers" not in animation
    assert animation["holdLastFrame"] is True
    assert still["type"] == "image"
    assert still["file"] == animation["frames"][-1]
    assert boxes(still) == [figure_box((80, 40))]


def test_a_sprite_over_a_video_it_cannot_place_is_reported(
        tmp_path: Path) -> None:
    proj = film_project(tmp_path, '''\
image film = Movie(play="film.mp4")
label start:
    scene film
    show eve happy at Transform(xpos=renpy.random.random())
    "Eve somewhere."
''')
    manifest, ledger, printed = extract_stage(proj, tmp_path / "out")
    (video,) = manifest["items"]
    assert video["type"] == "video" and "layers" not in video
    assert any(r.startswith("sprite not drawn (placement): ")
               for r in reasons(ledger))
    assert "1 left out (placement 1" in printed


def test_sprites_over_videos_rebuild_and_posters_pass(
        tmp_path: Path) -> None:
    from kinetic_extract.media_cli import main as media_main
    from kinetic_extract.validate_content import main as validate_main

    proj = film_project(tmp_path, '''\
image film = Movie(play="film.mp4")
image once = Movie(play="film.mp4", loop=False)
image flicker:
    "bg room"
    pause 0.2
    "bg hall"
    pause 0.2
    repeat
label start:
    scene film
    show overlay
    "Over the film."
    scene once
    show eve happy at left
    "Eve with the film."
    show ann at right
    "Ann over the still."
    scene flicker
    show ann at right
    "Ann by the flicker."
''')
    out = tmp_path / "out"
    manifest, ledger, _ = extract_stage(proj, out)
    layered = [i for i in manifest["items"] if i.get("layers")]
    assert [i["type"] for i in layered] == \
        ["video", "video", "image", "animation"]
    with redirect_stdout(StringIO()) as said:
        assert media_main(["rebuild", str(proj), str(out),
                           "--out", str(tmp_path / "rebuilt")]) == 0
    assert f"{len(ledger['media'])} matched, 0 failed" in said.getvalue()
    for item in layered:
        for layer in item["layers"]:
            assert (tmp_path / "rebuilt" / layer["file"]).read_bytes() == \
                (out / layer["file"]).read_bytes()
    with redirect_stdout(StringIO()):
        assert media_main(["posters", str(proj), str(out)]) == 0
        assert validate_main([str(out), "--strict"]) == 0


# Playing on across a sprite change (docs/plan.md Phase 65 item 3b)


def test_a_sprite_change_over_a_looping_movie_plays_it_on(
        tmp_path: Path) -> None:
    """Each item split from a shown looping video for a sprite change
    after its lines carries `continues`, the expression change and the
    `hide` included; the video's first item does not."""
    proj = film_project(tmp_path, '''\
image film = Movie(play="film.mp4")
label start:
    scene film
    "The film plays."
    show eve happy at left
    "Eve over the film."
    show eve sad
    "Eve frowns."
    hide eve
    "Eve goes."
''')
    out = tmp_path / "out"
    manifest, ledger, _ = extract_stage(proj, out)
    items = manifest["items"]
    assert [i["type"] for i in items] == ["video"] * 4
    assert {(i["file"], i.get("startSeconds"), i.get("endSeconds"))
            for i in items} == {(items[0]["file"], None, None)}
    assert [i.get("continues") for i in items] == [None, True, True, True]
    assert [len(i.get("layers", [])) for i in items] == [0, 1, 1, 0]
    assert any(n.startswith("plays the video on from the item before")
               for n in ledger["items"][items[1]["id"]]["notes"])
    from kinetic_extract.validate_content import main as validate_main
    with redirect_stdout(StringIO()):
        assert validate_main([str(out), "--strict"]) == 0


def test_a_sprite_change_over_an_animation_plays_it_on(
        tmp_path: Path) -> None:
    manifest, _ledger, _ = convert(tmp_path, '''\
image flicker:
    "bg room"
    pause 0.2
    "bg hall"
    pause 0.2
    repeat
label start:
    scene flicker
    "The flicker."
    show eve happy at right
    show ann at left
    "Eve and Ann by the flicker."
''')
    first, second = manifest["items"]
    assert first["type"] == second["type"] == "animation"
    assert second["frames"] == first["frames"]
    assert "continues" not in first
    # Two sprite changes before the line: one item, which plays on.
    assert second["continues"] is True
    assert len(second["layers"]) == 2


def test_say_attributes_over_a_movie_play_it_on(tmp_path: Path) -> None:
    """A say statement's temporary image attributes change the sprite over
    a shown looping video: the item with the changed sprite and the one
    it goes back to after the line both play the video on."""
    proj = film_project(tmp_path, '''\
define e = Character("Eve", image="eve")
image film = Movie(play="film.mp4")
label start:
    scene film
    show eve happy at left
    "Eve with the film."
    e @ sad "Eve frowns a moment."
    "After."
''')
    manifest, _ledger, _ = extract_stage(proj, tmp_path / "out")
    items = manifest["items"]
    assert [i["type"] for i in items] == ["video"] * 3
    assert [i.get("continues") for i in items] == [None, True, True]
    assert items[1]["layers"][0]["file"] != items[0]["layers"][0]["file"]
    assert items[2]["layers"][0]["file"] == items[0]["layers"][0]["file"]


def test_sprites_shown_with_a_movie_or_a_re_shown_movie_do_not_play_on(
        tmp_path: Path) -> None:
    """A sprite shown with the video, before its first line, plays with it
    from its start; a `scene` of the same movie again starts it again; a
    held video's split is a still: none carries `continues`."""
    proj = film_project(tmp_path, '''\
image film = Movie(play="film.mp4")
image once = Movie(play="film.mp4", loop=False)
label start:
    scene film
    show eve happy at left
    "Eve with the film."
    scene film
    "The film again."
    scene once
    "Once."
    show ann at right
    "Ann over the still."
''')
    manifest, _ledger, _ = extract_stage(proj, tmp_path / "out")
    items = manifest["items"]
    assert [i["type"] for i in items] == ["video", "video", "video", "image"]
    assert not any("continues" in i for i in items)


# Sprites under say attributes, `play movie` tags and route repeats
# (docs/plan.md Phase 65 item 3c)


def test_say_attributes_on_the_scenes_picture_keep_its_sprites(
        tmp_path: Path) -> None:
    """A say statement's image attributes that change the scene's own
    picture keep the sprites over it, the temporary ones' picture and the
    one it goes back to included, as Ren'Py keeps them."""
    manifest, _ledger, _ = convert(tmp_path, '''\
define r = Character("Room", image="bg")
label start:
    scene bg room
    show eve happy at left
    "Eve in the room."
    r hall "The room turns into the hall."
    r @ room "The room for a moment."
    "The hall again."
''')
    shown = by_text(manifest)
    eve = [figure_box((0, 40))]
    files = {text: item["file"] for text, item in shown.items()}
    assert files["The room turns into the hall."] != files["Eve in the room."]
    assert files["The room for a moment."] == files["Eve in the room."]
    assert files["The hall again."] == files["The room turns into the hall."]
    assert [boxes(item) for item in shown.values()] == [eve] * 4


def test_say_attributes_naming_the_same_movie_keep_sprites_and_play_on(
        tmp_path: Path) -> None:
    """Attributes that change the scene's Movie to another image of the
    same file keep its sprites and play the video on once a line has
    shown it; to another file they start the new one."""
    proj = film_project(tmp_path, '''\
define r = Character("Room", image="film")
image film = Movie(play="film.mp4")
image film calm = Movie(play="film.mp4")
image film other = Movie(play="film2.mp4")
label start:
    scene film
    show eve happy at left
    "Eve over the film."
    r calm "The same film, calm."
    r other "Another film."
''')
    game = proj / "game"
    (game / "film2.mp4").write_bytes((game / "film.mp4").read_bytes())
    manifest, ledger, _ = extract_stage(proj, tmp_path / "out")
    items = manifest["items"]
    assert [i["type"] for i in items] == ["video"] * 3
    assert [boxes(i) for i in items] == [[figure_box((0, 40))]] * 3
    assert [i.get("continues") for i in items] == [None, True, None]
    assert [ledger["items"][i["id"]]["asset"] for i in items] == [
        "game/film.mp4", "game/film.mp4", "game/film2.mp4"]
    assert any("the image attributes of the say statement" in n
               for n in ledger["items"][items[1]["id"]]["notes"])


def test_play_movie_after_a_fileless_movie_shown_as_a_tag_takes_that_tag(
        tmp_path: Path) -> None:
    """`show film as bg` of a Movie with no file, then `play movie`: the
    video takes the `as` tag, so it replaces the scene's picture under
    its sprites and a later `show bg ...` replaces it."""
    proj = film_project(tmp_path, '''\
image film = Movie()
label start:
    scene bg room
    show eve happy at left
    "Eve in the room."
    show film as bg
    play movie "film.mp4"
    "The film in the room's place."
    show bg hall
    "The hall."
''')
    manifest, ledger, _ = extract_stage(proj, tmp_path / "out")
    items = manifest["items"]
    assert [i["type"] for i in items] == ["image", "video", "image"]
    assert [boxes(i) for i in items] == [[figure_box((0, 40))]] * 3
    assert ledger["items"][items[2]["id"]]["asset"].endswith("bg hall.png")


def test_a_routes_repeat_of_a_looping_movie_plays_it_on(
        tmp_path: Path) -> None:
    """A route's first item repeating the looping video on screen at the
    menu, after an earlier route changed the picture, plays it on: a pick
    reads on from the menu's item, which shows the same video. A route
    start repeating a still or a held video's last frame does not."""
    proj = film_project(tmp_path, '''\
image film = Movie(play="film.mp4")
image once = Movie(play="film.mp4", loop=False)
label start:
    scene film
    "Which way?"
    menu:
        "Hall":
            scene bg hall
            "The hall."
        "Stay":
            "Still the film."
    scene once
    "Once more?"
    menu:
        "Hall":
            scene bg hall
            "The hall again."
        "Stay":
            "The film's last frame."
''')
    out = tmp_path / "out"
    manifest, _ledger, _ = extract_stage(proj, out)
    items = {i.get("text"): i for i in manifest["items"]}
    film, repeat = items["Which way?"], items["Still the film."]
    assert repeat["type"] == "video" and repeat["file"] == film["file"]
    assert repeat["continues"] is True and "continues" not in film
    held = items["The film's last frame."]
    assert held["type"] == "image" and "continues" not in held
    from kinetic_extract.validate_content import main as validate_main
    with redirect_stdout(StringIO()):
        assert validate_main([str(out), "--strict"]) == 0


# Span repeats and say attributes by `as` tag (docs/plan.md Phase 65
# item 3d)

SPAN_SCRIPT = '''\
image film = Movie(play="film.mp4")
label start:
    scene film
    "Lead."
    menu:
        "Fight":
            "You swing."
            jump lose
        "Run":
            "You run."
{run}            jump lose
        "Talk":
            scene bg hall
            "You talk."
            jump after
label lose:
    "You lose."
    "It hurts."
    jump after
label after:
    "After."
    return
'''


def test_a_span_repeat_of_a_movie_every_route_left_plays_it_on(
        tmp_path: Path) -> None:
    """Fight and Run both leave the looping video on screen and go on to
    the span `lose`; Talk changes the picture first, so the span's first
    item repeats the video, and plays it on: every way into it reads on
    from the video."""
    proj = film_project(tmp_path, SPAN_SCRIPT.format(run=""))
    out = tmp_path / "out"
    manifest, ledger, _ = extract_stage(proj, out)
    items = {i.get("text"): i for i in manifest["items"]}
    lose = items["You lose."]
    ((span,),) = [b["shared"] for b in manifest["branches"]]
    assert span["start"] == lose["id"]
    assert lose["type"] == "video" and lose["file"] == items["Lead."]["file"]
    assert lose["continues"] is True
    assert any("a shared span's first item" in n
               for n in ledger["items"][lose["id"]]["notes"])
    from kinetic_extract.validate_content import main as validate_main
    with redirect_stdout(StringIO()):
        assert validate_main([str(out), "--strict"]) == 0


def test_a_span_repeat_one_route_did_not_leave_the_movie_starts_it(
        tmp_path: Path) -> None:
    """Run's nested route Hide shows another picture before going on to
    the span: not every way in reads on from the video, so the span's
    first item repeats nothing, a `text` item over the picture each
    reader's route left (docs/plan.md Phase 65 item 3e), with no
    `continues`."""
    proj = film_project(tmp_path, SPAN_SCRIPT.format(run=(
        '            menu:\n'
        '                "Hide":\n'
        '                    scene bg room\n'
        '                    "You hide."\n'
        '                    jump lose\n'
        '                "Stop":\n'
        '                    "You stop."\n'
        '            jump after\n')).replace(
            '            jump after\n            jump lose\n',
            '            jump after\n'))
    out = tmp_path / "out"
    manifest, _ledger, _ = extract_stage(proj, out)
    items = {i.get("text"): i for i in manifest["items"]}
    lose = items["You lose."]
    assert any(lose["id"] == s["start"] for b in manifest["branches"]
               for s in b.get("shared", []))
    assert lose["type"] == "text"
    assert "continues" not in lose
    from kinetic_extract.validate_content import main as validate_main
    with redirect_stdout(StringIO()):
        assert validate_main([str(out), "--strict"]) == 0


def ignored_attributes(manifest: dict, ledger: dict) -> dict[str, str]:
    """Line text -> its item's note saying its image attributes were
    ignored."""
    return {item["text"]: note for item in manifest["items"]
            for note in ledger["items"][item["id"]]["notes"]
            if note.startswith("image attributes ")}


def test_say_attributes_change_the_scene_picture_shown_as_their_tag(
        tmp_path: Path) -> None:
    """`scene bg room as place`: a speaker whose image tag is `place`
    changes it, picking an image of `place` with the shown attributes
    kept (`place hall`), temporary attributes for one line, as Ren'Py
    does; a speaker of `bg`, the image name's first word, changes
    nothing."""
    manifest, ledger, _ = convert(tmp_path, '''\
define p = Character("Place", image="place")
define b = Character("Back", image="bg")
image place hall = "bg hall.png"
label start:
    scene bg room as place
    "The room."
    b hall "The bg tag changes nothing."
    p room "The picture itself: no change."
    p @ hall "The hall for a moment."
    "The room again."
    p hall "The hall."
''')
    shown = by_text(manifest)
    asset = {text: Path(ledger["items"][item["id"]]["asset"]).stem
             for text, item in shown.items()}
    assert asset == {
        "The room.": "bg room", "The bg tag changes nothing.": "bg room",
        "The picture itself: no change.": "bg room",
        "The hall for a moment.": "bg hall", "The room again.": "bg room",
        "The hall.": "bg hall"}
    # No item for the unchanged lines: they say over the room.
    assert [i["type"] for i in manifest["items"]] == [
        "image", "text", "text", "image", "image", "image"]
    assert ignored_attributes(manifest, ledger) == {
        "The bg tag changes nothing.": "image attributes 'hall' ignored: "
        "no 'bg' picture on screen (Ren'Py then shows them in a side image "
        "only)"}


def test_say_attributes_change_a_sprite_shown_as_their_tag(
        tmp_path: Path) -> None:
    """`show eve happy as twin`: a speaker of `twin` changes the sprite to
    an image of `twin`, temporary attributes going back after their line;
    a speaker of `eve`, the image name's first word, changes nothing. A
    layered image shown as another tag takes that tag's images too."""
    manifest, ledger, _ = convert(tmp_path, LAYERED + '''\
define t = Character("Twin", image="twin")
define e = Character("Eve", image="eve")
define k = Character("Kit", image="kit")
define c = Character("Copy", image="copy")
image twin sad = "eve sad.png"
image copy calm = "ann.png"
label start:
    scene bg room
    show eve happy as twin at left
    "Twin."
    e sad "The eve tag changes nothing."
    t happy "The sprite itself: no change."
    t @ sad "Sad for a moment."
    "Happy again."
    t sad "Sad."
    show kit as copy at right
    "A layered copy."
    k frown "The kit tag changes nothing."
    c calm "Copy calm."
''', kit_pictures())
    shown = by_text(manifest)

    def left(text: str) -> str:
        return Path(ledger["items"][shown[text]["id"]]["layers"][0][
            "asset"]).stem

    assert {text: left(text) for text in (
        "Twin.", "The eve tag changes nothing.",
        "The sprite itself: no change.", "Sad for a moment.",
        "Happy again.", "Sad.")} == {
        "Twin.": "eve happy", "The eve tag changes nothing.": "eve happy",
        "The sprite itself: no change.": "eve happy",
        "Sad for a moment.": "eve sad", "Happy again.": "eve happy",
        "Sad.": "eve sad"}
    copy = layer_assets(ledger, shown["A layered copy."])[1:]
    assert "kit_face_smile" in copy
    assert layer_assets(ledger, shown["The kit tag changes nothing."])[
        1:] == copy
    assert layer_assets(ledger, shown["Copy calm."])[1:] == ["ann"]
    side = "picture on screen (Ren'Py then shows them in a side image only)"
    assert ignored_attributes(manifest, ledger) == {
        "The eve tag changes nothing.":
            f"image attributes 'sad' ignored: no 'eve' {side}",
        "The kit tag changes nothing.":
            f"image attributes 'frown' ignored: no 'kit' {side}"}


def test_show_attributes_keep_those_shown_under_an_as_tag(
        tmp_path: Path) -> None:
    """`show twin calm` after `show eve happy left as twin` keeps the
    attributes shown under the `as` tag, as Ren'Py keeps them: it picks
    `twin calm left`, which only the kept `left` allows."""
    manifest, ledger, _ = convert(tmp_path, '''\
image eve happy left = "eve happy.png"
image twin calm left = "eve sad.png"
image twin calm right = "ann.png"
label start:
    scene bg room
    show eve happy left as twin at left
    "Twin."
    show twin calm
    "Calm, still left."
''')
    shown = by_text(manifest)
    assert Path(ledger["items"][shown["Calm, still left."]["id"]]["layers"][
        0]["asset"]).stem == "eve sad"


# Animated and nested layers (docs/plan.md Phase 65 item 8).

def test_a_frame_list_in_a_corner_is_an_animated_layer_until_its_hide(
        tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, '''\
image eve blink:
    "eve happy"
    pause 0.2
    "eve sad"
    pause 0.4
    repeat
label start:
    scene bg room
    "Before."
    show eve blink at topleft
    "It blinks."
    "Still blinking."
    hide eve
    "Gone."
''')
    shown = by_text(manifest)
    assert "layers" not in shown["Before."]
    (layer,) = shown["It blinks."]["layers"]
    assert "file" not in layer
    assert len(layer["frames"]) == 2
    assert layer["frameSeconds"] == [0.2, 0.4]
    # A bare `repeat`: it loops for as long as it shows.
    assert "loopCount" not in layer
    # Shipped whole, both frames in one box at the top left corner.
    assert boxes(shown["It blinks."]) == [(0, 0, *CANVAS)]
    assert shown["Still blinking."]["layers"] == [layer]
    assert "layers" not in shown["Gone."]
    entry = ledger["items"][shown["It blinks."]["id"]]["layers"][0]
    assert [Path(a).stem for a in entry["assets"]] == ["eve happy",
                                                       "eve sad"]
    assert not any("animated sprite" in r for r in reasons(ledger))
    validates(tmp_path / "out")


def test_a_frame_list_played_once_holds_its_last_frame(
        tmp_path: Path) -> None:
    manifest, _ledger, _ = convert(tmp_path, '''\
image eve wink:
    "eve happy"
    pause 0.3
    "eve sad"
    pause 0.3
label start:
    scene bg room
    show eve wink at right
    "A wink."
''')
    (layer,) = by_text(manifest)["A wink."]["layers"]
    assert layer["fps"] == pytest.approx(1 / 0.3)
    assert layer["loopCount"] == 1
    validates(tmp_path / "out")


def test_an_animated_picture_sprite_is_a_layer_shipped_as_it_is(
        tmp_path: Path) -> None:
    proj = project(tmp_path, '''\
label start:
    scene bg room
    "Before."
    show lamp
    "A lamp flickers."
''')
    frames = [figure((250, 200, 0)).convert("P"),
              figure((200, 150, 0)).convert("P")]
    frames[0].save(proj / "game" / "images" / "lamp.gif", save_all=True,
                   append_images=frames[1:], transparency=0, duration=100)
    manifest, ledger, _ = extract(proj, tmp_path / "out")
    shown = by_text(manifest)
    (layer,) = shown["A lamp flickers."]["layers"]
    assert shown["A lamp flickers."]["file"] == shown["Before."]["file"]
    # Not trimmed: the whole canvas, as the default placement puts it.
    assert boxes(shown["A lamp flickers."]) == [
        (80, 40, *CANVAS)]
    with Image.open(tmp_path / "out" / layer["file"]) as shipped:
        assert getattr(shipped, "n_frames", 1) == 2
    assert not any("animated sprite" in r for r in reasons(ledger))
    validates(tmp_path / "out")


def test_translucent_solid_frames_over_a_picture_are_an_animated_layer(
        tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, '''\
image glow:
    "#ff000080"
    pause 0.5
    "#ff000020"
    pause 0.5
    repeat
label start:
    scene bg room
    "Before."
    show glow
    "It glows."
''')
    shown = by_text(manifest)
    (layer,) = shown["It glows."]["layers"]
    assert shown["It glows."]["file"] == shown["Before."]["file"]
    assert boxes(shown["It glows."]) == [(0, 0, *STAGE)]
    alphas = []
    for file in layer["frames"]:
        with Image.open(tmp_path / "out" / file) as frame:
            assert frame.size == STAGE
            alphas.append(frame.convert("RGBA").getpixel((5, 5))[3])
    assert alphas == [0x80, 0x20]
    sources = {m["source"].get("generated") for m in ledger["media"].values()}
    assert {"#ff000080", "#ff000020"} <= sources
    assert not any("solid colour: 'glow'" in r for r in reasons(ledger))
    validates(tmp_path / "out")


def test_a_contains_scroll_is_a_layer_holding_moving_layers(
        tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, '''\
image clouds:
    contains:
        "eve happy"
        xoffset 0
        linear 10.0 xoffset -40
        repeat
    contains:
        "ann"
        xpos 40
        linear 10.0 xpos 0
        repeat
label start:
    scene bg room
    "Before."
    show clouds
    "The clouds drift."
    hide clouds
    "Clear."
''')
    shown = by_text(manifest)
    (group,) = shown["The clouds drift."]["layers"]
    assert "file" not in group and "frames" not in group
    # The group is the screen's size, covering it.
    assert boxes(shown["The clouds drift."]) == [(0, 0, *STAGE)]
    first, second = group["layers"]
    # Each child from the group's top left corner, trimmed as shipped.
    assert (first["x"], first["y"]) == (FIGURE[0], FIGURE[1])
    assert (second["x"], second["y"]) == (40 + FIGURE[0], FIGURE[1])
    for child in (first, second):
        track = child["motion"]["tracks"]["xoffset"]
        assert track["repeat"] is True
        assert track["steps"][-1]["seconds"] == pytest.approx(10.0)
    assert "layers" not in shown["Clear."]
    entry = ledger["items"][shown["The clouds drift."]["id"]]["layers"][0]
    assert len(entry["layers"]) == 2
    assert not any("contains" in r for r in reasons(ledger))
    validates(tmp_path / "out")


def test_a_contains_block_it_cannot_draw_shows_its_first_picture(
        tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, '''\
image odd:
    contains:
        "eve happy"
        function eve_glow
        linear 1.0 alpha 0.5
    contains:
        "ann"
label start:
    scene bg room
    show odd
    "Odd."
''')
    layers = by_text(manifest)["Odd."].get("layers", [])
    assert all("layers" not in layer for layer in layers)
    assert any(r.startswith("`contains` image 'odd'") and "block 1" in r
               for r in reasons(ledger))


def test_a_sprite_on_another_layer_is_reported(tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, '''\
label start:
    scene bg room
    show eve happy onlayer overlay
    "Eve on the overlay."
''')
    assert "layers" not in by_text(manifest)["Eve on the overlay."]
    assert any(r.startswith("sprite not drawn (other layer): shown on the "
                            "layer 'overlay'") for r in reasons(ledger))


def test_a_hide_of_no_sprite_is_reported_as_before(tmp_path: Path) -> None:
    _manifest, ledger, _ = convert(tmp_path, '''\
label start:
    scene bg room
    hide nobody
    "Nothing changes."
''')
    assert "hide skipped (visual unchanged)" in reasons(ledger)


# --------------------------------------------------------------------------
# A hide of the scene's own tag (docs/plan.md Phase 65 item 4)
# --------------------------------------------------------------------------

# An opaque picture smaller than the stage: 80x40, which the default
# transform stands centred on the bottom edge, at 60..140, 60..100.
NOTE = {"note.png": Image.new("RGB", (80, 40), (220, 220, 200))}


def generated(ledger: dict, item: dict) -> bool:
    return ledger["items"][item["id"]]["decision"] == "generated"


def test_a_hide_of_the_scene_then_a_small_picture_is_a_layer_on_black(
        tmp_path: Path) -> None:
    """`hide bg` takes the room away: `note`, opaque but smaller than
    the stage, stands on black, as Ren'Py draws it. Before, the hide was
    skipped and the note was a layer over the room."""
    manifest, ledger, _ = convert(tmp_path, '''\
label start:
    scene bg room
    "The room."
    hide bg
    show note
    "A note in the dark."
''', NOTE)
    images = [i for i in manifest["items"] if i["type"] == "image"]
    # The black the hide leaves, replaced before any line, is no item.
    assert len(images) == 2
    note = by_text(manifest)["A note in the dark."]
    assert generated(ledger, note)
    assert boxes(note) == [(60, 60, 80, 40)]
    assert "hide skipped (visual unchanged)" not in reasons(ledger)
    assert any("scene's picture 'bg room' hidden" in n
               for n in ledger["items"][note["id"]]["notes"])


def test_sprites_left_after_a_hide_of_the_scene_stand_on_black(
        tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, '''\
label start:
    scene bg room
    show eve happy at left
    "Eve in the room."
    hide bg
    "Eve in the dark."
    show ann at right
    "Ann joins her."
''')
    shown = by_text(manifest)
    dark, both = shown["Eve in the dark."], shown["Ann joins her."]
    assert generated(ledger, dark) and generated(ledger, both)
    assert boxes(dark) == [figure_box((0, 40))]
    assert boxes(both) == [figure_box((0, 40)), figure_box((160, 40))]


def test_a_line_after_a_hide_of_the_scene_is_said_over_black(
        tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, '''\
label start:
    scene bg room
    "The room."
    hide bg
    "Darkness."
    "Still dark."
''')
    room, dark, still = manifest["items"]
    assert (room["type"], dark["type"], still["type"]) == \
        ("image", "image", "text")
    assert generated(ledger, dark) and "layers" not in dark
    assert dark["file"] != room["file"]


def test_a_hide_of_the_scene_then_a_scene_is_no_black_item(
        tmp_path: Path) -> None:
    """Hidden, then replaced before any line: Ren'Py never shows the
    black, so the folder has no item for it, a covering `show` of
    another tag included."""
    manifest, ledger, _ = convert(tmp_path, '''\
label start:
    scene bg room
    "The room."
    hide bg
    scene bg hall
    "The hall."
    hide bg
    show cg kiss
    "The picture."
''', {"cg kiss.png": Image.new("RGB", STAGE, (1, 2, 3))})
    assert [i["type"] for i in manifest["items"]] == ["image"] * 3
    assert not any(generated(ledger, i) for i in manifest["items"])


def test_a_hide_of_the_scene_with_dissolve_dissolves_to_black(
        tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, '''\
label start:
    scene bg room
    show eve happy
    "The room."
    hide bg with dissolve
    "Darkness."
    hide eve
    with dissolve
    show ann
    "Ann alone."
''')
    room, dark, ann = manifest["items"]
    assert generated(ledger, dark)
    assert dark["transition"]["kind"] == "dissolve"
    assert boxes(dark) == [figure_box((80, 40))]
    # The dissolve to the empty black, which only its `with` shows, is the
    # start of Ann's item's fade (docs/plan.md Phase 66 item 2): no black
    # item, Ann cut in.
    assert generated(ledger, ann)
    assert ann["transition"] == {"kind": "fade", "out": 0.5, "hold": 0.0,
                                 "in": 0.0}


def test_a_hide_of_black_or_of_nothing_shown_changes_nothing(
        tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, '''\
label start:
    scene black
    "Dark."
    hide black
    "Still dark."
''')
    assert [i["type"] for i in manifest["items"]] == ["image", "text"]
    assert "hide skipped (visual unchanged)" in reasons(ledger)


def test_a_hide_of_a_scene_video_stops_it(tmp_path: Path) -> None:
    """A hidden looping Movie stops: the sprite over it stands on black,
    nothing plays on, and a `play movie` after it shows nothing."""
    proj = film_project(tmp_path, '''\
image film = Movie(play="film.mp4")
label start:
    scene film
    show eve happy at left
    "Eve over the film."
    hide film
    "Eve in the dark."
    play movie "film.mp4"
    "Still dark."
''')
    out = tmp_path / "out"
    manifest, ledger, _ = extract_stage(proj, out)
    video, dark, still = manifest["items"]
    assert video["type"] == "video"
    assert dark["type"] == "image" and generated(ledger, dark)
    assert "continues" not in dark
    assert boxes(dark) == [figure_box((0, 40))]
    assert still["type"] == "text"
    from kinetic_extract.validate_content import main as validate_main
    with redirect_stdout(StringIO()):
        assert validate_main([str(out), "--strict"]) == 0


# --------------------------------------------------------------------------
# Sprites at a join of different pictures (docs/plan.md Phase 65 item 4b)
# --------------------------------------------------------------------------

def join_script(rooms: str, halls: str, after: str,
                before: str = "") -> str:
    """A menu whose routes meet at a join, Room's lines ``rooms`` and
    Hall's ``halls``, then ``after``."""
    return ('label start:\n'
            '    scene bg room\n'
            f'{before}'
            '    "Pick."\n'
            '    menu:\n'
            '        "Room":\n'
            f'{rooms}'
            '        "Hall":\n'
            f'{halls}'
            f'{after}'
            '    "The end."\n'
            '    return\n')


def item_at(manifest: dict, text: str) -> dict:
    (item,) = [i for i in manifest["items"] if i.get("text") == text]
    return item


def validates(out: Path) -> None:
    from kinetic_extract.validate_content import main as validate_main
    with redirect_stdout(StringIO()):
        assert validate_main([str(out), "--strict"]) == 0


def notes(ledger: dict, item: dict) -> list[str]:
    return ledger["items"][item["id"]]["notes"]


def test_a_sprite_at_a_join_of_different_pictures_goes_over_each(
        tmp_path: Path) -> None:
    """Room stays in the room, Hall goes to the hall: `show eve happy` at
    the join draws Eve over each route's own picture, a text item with
    `layers` that the lines after keep. Before, the line was a generated
    black with Eve as its layer, for every reader."""
    manifest, ledger, printed = convert(tmp_path, join_script(
        '            "Stay."\n',
        '            scene bg hall\n'
        '            "Go."\n',
        '    show eve happy\n'
        '    "Eve arrives."\n'
        '    "She smiles."\n'))
    (decision,) = manifest["branches"]
    eve = item_at(manifest, "Eve arrives.")
    assert decision["continueAt"] == eve["id"]
    assert eve["type"] == "text" and "keepLayers" not in eve
    assert boxes(eve) == [figure_box((80, 40))]
    assert "layers" not in item_at(manifest, "She smiles.")
    assert item_at(manifest, "She smiles.")["type"] == "text"
    assert not any(generated(ledger, i) for i in manifest["items"]
                   if i["type"] != "text")
    assert [entry["tag"] for entry in
            ledger["items"][eve["id"]]["layers"]] == ["eve"]
    assert any("over the picture each reader's route left" in note
               for note in notes(ledger, eve))
    assert "1 over the picture each route left" in printed
    validates(tmp_path / "out")


def test_a_sprite_changed_and_hidden_at_such_a_join(tmp_path: Path) -> None:
    """Room leaves Eve over the room, Hall the bare hall. `show eve sad`
    is Eve sad over each, in Eve's place on Room; `hide eve` then leaves
    each route's picture bare (`layers: []`), Room's own Eve gone too;
    `show ann with dissolve` brings Ann in over each through the
    dissolve."""
    manifest, ledger, _ = convert(tmp_path, join_script(
        '            "Stay."\n',
        '            scene bg hall\n'
        '            "Go."\n',
        '    show eve sad\n'
        '    "Eve frowns."\n'
        '    hide eve\n'
        '    "Eve leaves."\n'
        '    show ann with dissolve\n'
        '    "Ann comes."\n',
        before='    show eve happy\n'))
    sad = item_at(manifest, "Eve frowns.")
    gone = item_at(manifest, "Eve leaves.")
    ann = item_at(manifest, "Ann comes.")
    assert sad["type"] == gone["type"] == ann["type"] == "text"
    assert [Path(e["asset"]).stem for e in
            ledger["items"][sad["id"]]["layers"]] == ["eve sad"]
    assert gone["layers"] == [] and "keepLayers" not in gone
    assert [Path(e["asset"]).stem for e in
            ledger["items"][ann["id"]]["layers"]] == ["ann"]
    assert ann["transition"] == {"kind": "dissolve", "seconds": 0.5}
    assert "hide not applied: the routes meeting here left different " \
        "pictures on screen, which it would change differently" \
        not in reasons(ledger)
    validates(tmp_path / "out")


def test_sprites_kept_by_route_take_one_over_them_and_meet_again(
        tmp_path: Path) -> None:
    """Both routes stay in the room, Eve glad on one and sad on the
    other: Ann at the join goes over each route's own sprites
    (`keepLayers`), and once Eve leaves every route shows the room with
    Ann, an image item again."""
    manifest, ledger, _ = convert(tmp_path, join_script(
        '            "Glad."\n',
        '            show eve sad\n'
        '            "Sad."\n',
        '    show ann at right\n'
        '    "Ann arrives."\n'
        '    hide eve\n'
        '    "Eve leaves."\n',
        before='    show eve happy at left\n'))
    ann = item_at(manifest, "Ann arrives.")
    assert ann["type"] == "text" and ann["keepLayers"] is True
    assert [Path(e["asset"]).stem for e in
            ledger["items"][ann["id"]]["layers"]] == ["ann"]
    room = item_at(manifest, "Eve leaves.")
    assert room["type"] == "image"
    assert layer_assets(ledger, room) == ["ann"]
    validates(tmp_path / "out")


def test_sprites_one_item_cannot_show_are_reported(tmp_path: Path) -> None:
    """Room keeps Eve and Ann, Hall shows Eve sad in the hall: `show eve
    happy` leaves Ann on one route and replaces Eve sad on the other,
    which neither in place nor over each route's sprites can show. It
    goes over them with Eve happy, reported."""
    manifest, ledger, _ = convert(tmp_path, join_script(
        '            "Stay."\n',
        '            scene bg hall\n'
        '            show eve sad at left\n'
        '            "Go."\n',
        '    show eve happy\n'
        '    "Eve again."\n',
        before='    show eve happy at left\n    show ann at right\n'))
    again = item_at(manifest, "Eve again.")
    assert again["type"] == "text" and again["keepLayers"] is True
    assert [Path(e["asset"]).stem for e in
            ledger["items"][again["id"]]["layers"]] == ["eve happy"]
    assert any(r.startswith("sprites at a join of different pictures not "
                            "shown exactly") for r in reasons(ledger))
    validates(tmp_path / "out")


def test_a_sprite_at_a_join_of_one_picture_is_an_image_item(
        tmp_path: Path) -> None:
    """Guard: both routes leave the room, so the picture is known at the
    join and `show eve happy` there is an image item with Eve as its
    layer, as before."""
    manifest, ledger, _ = convert(tmp_path, join_script(
        '            "Stay."\n',
        '            "Wait."\n',
        '    show eve happy\n'
        '    "Eve arrives."\n'))
    eve = item_at(manifest, "Eve arrives.")
    assert eve["type"] == "image"
    assert layer_assets(ledger, eve) == ["eve happy"]
    assert not any(i["type"] == "text" and "layers" in i
                   for i in manifest["items"])
    validates(tmp_path / "out")


def test_a_layered_image_at_such_a_join_keeps_each_routes_attributes(
        tmp_path: Path) -> None:
    """A layered image's attributes follow each route's own sprite: kit
    in her coat on Room, in her dress on Hall; `show kit frown` at the
    join keeps each outfit, so the routes show kit differently, which one
    item cannot show: every route gets the last route's kit in place of
    its own, reported, rather than two of her."""
    manifest, ledger, _ = convert(tmp_path, LAYERED + join_script(
        '            show kit coat\n'
        '            "Stay."\n',
        '            scene bg hall\n'
        '            show kit\n'
        '            "Go."\n',
        '    show kit frown\n'
        '    "Kit frowns."\n'), kit_pictures())
    frown = item_at(manifest, "Kit frowns.")
    assert frown["type"] == "text" and "keepLayers" not in frown
    assert [Path(e["asset"]).stem for e in
            ledger["items"][frown["id"]]["layers"]] == [
        "kit_base", "kit_outfit_dress", "kit_face_frown", "kit_hat",
        "kit_mark_calm"]
    assert any(r.startswith("sprites at a join of different pictures not "
                            "shown exactly: the routes show the same "
                            "sprites differently") for r in reasons(ledger))
    validates(tmp_path / "out")


# --------------------------------------------------------------------------
# Say attributes at a join of different pictures (docs/plan.md Phase 65
# item 4c)
# --------------------------------------------------------------------------

EVE = 'define e = Character("Eve", image="eve")\n'

ATTRIBUTE_REPORT = "image attributes at a join of different pictures not " \
    "applied"


def say_join(hall_eve: str | None, after: str) -> str:
    """Eve sad over the room before the menu; Room stays there, Hall goes
    to the hall and shows Eve as ``hall_eve`` (None: no Eve), then
    ``after`` at the join."""
    halls = '            scene bg hall\n'
    if hall_eve is not None:
        halls += f'            show {hall_eve}\n'
    return EVE + join_script('            "Stay."\n',
                             halls + '            "Go."\n', after,
                             before='    show eve sad\n')


def test_say_attributes_at_a_join_change_eve_over_each_routes_picture(
        tmp_path: Path) -> None:
    """Both routes leave Eve sad, over the room and over the hall: `e
    happy` at the join is Eve happy over each route's own picture, a text
    item with `layers` in place of each picture's own Eve, which the line
    after keeps. Before, the attributes were ignored with a ledger note."""
    manifest, ledger, _ = convert(tmp_path, say_join(
        "eve sad", '    e happy "Hello."\n    "After."\n'))
    hello = item_at(manifest, "Hello.")
    assert hello["type"] == "text" and "keepLayers" not in hello
    assert layer_assets(ledger, hello) == ["eve happy"]
    assert boxes(hello) == [figure_box((80, 40))]
    after = item_at(manifest, "After.")
    assert after["type"] == "text" and "layers" not in after
    assert not any("ignored" in note for note in notes(ledger, hello))
    assert any("changed by the image attributes of the say statement"
               in note for note in notes(ledger, hello))
    assert ATTRIBUTE_REPORT not in " ".join(reasons(ledger))
    validates(tmp_path / "out")


def test_temporary_say_attributes_at_a_join_go_back_on_each_route(
        tmp_path: Path) -> None:
    """Room leaves Eve sad, Hall Eve happy: `e @ happy` at the join shows
    Eve happy over each route's picture for its line, and after it each
    route's own Eve again, sad over the room and happy over the hall: an
    empty `layers` with `keepLayers`, the picture as its route left it."""
    manifest, ledger, _ = convert(tmp_path, say_join(
        "eve happy", '    e @ happy "Hello."\n    "After."\n'
                     '    "Later."\n'))
    hello = item_at(manifest, "Hello.")
    assert hello["type"] == "text" and "keepLayers" not in hello
    assert layer_assets(ledger, hello) == ["eve happy"]
    after = item_at(manifest, "After.")
    assert after["type"] == "text"
    assert after["layers"] == [] and after["keepLayers"] is True
    assert any("back after the temporary attributes" in note
               for note in notes(ledger, after))
    later = item_at(manifest, "Later.")
    assert later["type"] == "text" and "layers" not in later
    validates(tmp_path / "out")


def test_say_attributes_at_a_join_with_eve_on_one_route_are_reported(
        tmp_path: Path) -> None:
    """Room leaves Eve sad over the room, Hall the bare hall. Ren'Py
    changes Eve on Room only; one item over each route's picture cannot
    do that without drawing her over the hall too, so the attributes are
    not applied, reported, and the line is a plain line over each
    route's picture."""
    manifest, ledger, _ = convert(tmp_path, say_join(
        None, '    e happy "Hello."\n'))
    hello = item_at(manifest, "Hello.")
    assert hello["type"] == "text" and "layers" not in hello
    assert any(r.startswith(ATTRIBUTE_REPORT + ": 'eve' is shown on some "
                            "of the routes") for r in reasons(ledger))
    assert any("image attributes 'happy' ignored" in note
               for note in notes(ledger, hello))
    validates(tmp_path / "out")


def test_say_attributes_giving_every_route_one_picture_are_an_image(
        tmp_path: Path) -> None:
    """Both routes stay in the room, Eve sad on Room and happy on the
    other: `e sad` at the join leaves the room with Eve sad on every
    route, so the picture is known again and the line an image item."""
    manifest, ledger, _ = convert(tmp_path, EVE + join_script(
        '            "Stay."\n',
        '            show eve happy\n'
        '            "Smile."\n',
        '    e sad "Hello."\n'
        '    "After."\n',
        before='    show eve sad\n'))
    hello = item_at(manifest, "Hello.")
    assert hello["type"] == "image"
    assert hello["file"] == item_at(manifest, "Pick.")["file"]
    assert layer_assets(ledger, hello) == ["eve sad"]
    assert not any(i["type"] == "text" and "layers" in i
                   for i in manifest["items"])
    assert item_at(manifest, "After.")["type"] == "text"
    validates(tmp_path / "out")


def test_temporary_say_attributes_giving_one_picture_stay_a_text_item(
        tmp_path: Path) -> None:
    """Both routes in the room, Eve sad on Room and happy on the other:
    `e @ happy` gives every route the room with Eve happy for the line,
    but after it each route's own Eve again, which a known picture on the
    line would hide from the reader's path: the line stays a text item
    with Eve happy in place of each route's Eve, and the line after it
    shows each route's picture as it left it."""
    manifest, ledger, _ = convert(tmp_path, EVE + join_script(
        '            "Stay."\n',
        '            show eve happy\n'
        '            "Smile."\n',
        '    e @ happy "Hello."\n'
        '    "After."\n',
        before='    show eve sad\n'))
    hello = item_at(manifest, "Hello.")
    assert hello["type"] == "text" and "keepLayers" not in hello
    assert layer_assets(ledger, hello) == ["eve happy"]
    after = item_at(manifest, "After.")
    assert after["type"] == "text"
    assert after["layers"] == [] and after["keepLayers"] is True
    validates(tmp_path / "out")


def test_temporary_say_attributes_at_a_join_before_a_menu(
        tmp_path: Path) -> None:
    """`e @ happy` at the join right before a menu: each route's first
    line shows the routes' own Eve again (Ren'Py takes the attributes
    back before the menu), and Ann shown later on route A goes over each
    route's own sprites, the picture still unknown there."""
    manifest, ledger, _ = convert(tmp_path, say_join(
        "eve happy", '    e @ happy "Hello."\n'
                     '    menu:\n'
                     '        "A":\n'
                     '            "In A."\n'
                     '            show ann at right\n'
                     '            "Ann in A."\n'
                     '        "B":\n'
                     '            "In B."\n'))
    assert layer_assets(ledger, item_at(manifest, "Hello.")) == ["eve happy"]
    for text in ("In A.", "In B."):
        first = item_at(manifest, text)
        assert first["type"] == "text"
        assert first["layers"] == [] and first["keepLayers"] is True
    ann = item_at(manifest, "Ann in A.")
    assert ann["type"] == "text" and ann["keepLayers"] is True
    assert layer_assets(ledger, ann) == ["ann"]
    validates(tmp_path / "out")


def test_say_attributes_at_a_join_where_other_sprites_differ_reported(
        tmp_path: Path) -> None:
    """Room keeps Ann beside Eve, Hall shows Eve alone: Eve's change
    would replace her among Ann on one route and alone on the other,
    which neither in place of nor over each route's sprites can show
    without dropping Ann or drawing Eve twice: not applied, reported."""
    manifest, ledger, _ = convert(tmp_path, EVE + join_script(
        '            "Stay."\n',
        '            scene bg hall\n'
        '            show eve sad\n'
        '            "Go."\n',
        '    e happy "Hello."\n',
        before='    show eve sad\n    show ann at right\n'))
    hello = item_at(manifest, "Hello.")
    assert hello["type"] == "text" and "layers" not in hello
    assert any(r.startswith(ATTRIBUTE_REPORT + ": the routes show other "
                            "sprites") for r in reasons(ledger))
    validates(tmp_path / "out")


# --------------------------------------------------------------------------
# Temporary attributes at a route's end (docs/plan.md Phase 65 item 4d)
# --------------------------------------------------------------------------

WAY_BACK_REPORT = "temporary image attributes at a route's end not shown"


def way_back(xs: str, ys: str, nested: str = "") -> str:
    """Eve sad over the room; route X's lines ``xs``, Y's ``ys`` and,
    with ``nested``, a third route Z first going into a menu of its own
    whose routes' lines are ``nested`` (Z1, then Z2 saying "Z2."); all
    meet at "The end."."""
    zs = ('        "Z":\n'
          '            "In Z."\n'
          '            menu:\n'
          '                "Z1":\n'
          f'{nested}'
          '                "Z2":\n'
          '                    "Z2."\n') if nested else ""
    return (EVE + 'label start:\n'
            '    scene bg room\n'
            '    show eve sad\n'
            '    "Start."\n'
            '    menu:\n'
            '        "X":\n'
            f'{xs}'
            '        "Y":\n'
            f'{ys}'
            f'{zs}'
            '    "The end."\n'
            '    return\n')


def test_temporary_attributes_ending_the_first_route_go_back_at_the_join(
        tmp_path: Path) -> None:
    """X ends on `e @ happy "X."`, Y on a plain line: Ren'Py takes the
    attributes back after X's line, so the join's line shows Eve sad on
    both routes, an image item. Before, the way back was dropped at Y's
    start and the join's line was a line over each route's picture, Eve
    happy for a reader through X."""
    manifest, ledger, _ = convert(tmp_path, way_back(
        '            e @ happy "X."\n', '            "Y."\n'))
    assert layer_assets(ledger, item_at(manifest, "X.")) == ["eve happy"]
    end = item_at(manifest, "The end.")
    assert end["type"] == "image"
    assert end["file"] == item_at(manifest, "Start.")["file"]
    assert layer_assets(ledger, end) == ["eve sad"]
    assert any("temporary image attributes at" in note
               and "no item on that route shows" in note
               for note in notes(ledger, end))
    assert not any(r.startswith(WAY_BACK_REPORT) for r in reasons(ledger))
    validates(tmp_path / "out")


def test_temporary_attributes_ending_every_route_go_back_at_the_join(
        tmp_path: Path) -> None:
    """Both routes end on `e @ happy`: the join's line shows Eve sad, an
    image item."""
    manifest, ledger, _ = convert(tmp_path, way_back(
        '            e @ happy "X."\n', '            e @ happy "Y."\n'))
    end = item_at(manifest, "The end.")
    assert end["type"] == "image"
    assert layer_assets(ledger, end) == ["eve sad"]
    validates(tmp_path / "out")


def test_temporary_attributes_ending_the_last_route_still_go_back(
        tmp_path: Path) -> None:
    """Guard: only the last route ends on `e @ happy`, whose way back
    already waited for the join's line: Eve sad there, as before."""
    manifest, ledger, _ = convert(tmp_path, way_back(
        '            "X."\n', '            e @ happy "Y."\n'))
    assert item_at(manifest, "X.")["type"] == "text"
    end = item_at(manifest, "The end.")
    assert end["type"] == "image"
    assert layer_assets(ledger, end) == ["eve sad"]
    validates(tmp_path / "out")


def test_a_way_back_at_a_join_of_different_pictures_is_a_text_item(
        tmp_path: Path) -> None:
    """X ends on `e @ happy` in the room, Y shows Eve sad in the hall: the
    join's line draws Eve sad in place of each route's own sprites, a
    text item with `layers`, so a reader through X sees her sad again."""
    manifest, ledger, _ = convert(tmp_path, way_back(
        '            e @ happy "X."\n',
        '            scene bg hall\n'
        '            show eve sad\n'
        '            "Y."\n'))
    end = item_at(manifest, "The end.")
    assert end["type"] == "text" and "keepLayers" not in end
    assert layer_assets(ledger, end) == ["eve sad"]
    assert boxes(end) == [figure_box((80, 40))]
    assert any("went back at its end" in note for note in notes(ledger, end))
    validates(tmp_path / "out")


def test_a_way_back_one_item_cannot_show_is_reported(tmp_path: Path) -> None:
    """X ends on `e @ happy` in the room, Y in the bare hall: Eve sad in
    place of X's sprites would stand in the hall too, so the join's line
    stays a line over each route's picture, reported."""
    manifest, ledger, _ = convert(tmp_path, way_back(
        '            e @ happy "X."\n',
        '            scene bg hall\n'
        '            "Y."\n'))
    end = item_at(manifest, "The end.")
    assert end["type"] == "text" and "layers" not in end
    assert any(r.startswith(WAY_BACK_REPORT) for r in reasons(ledger))
    validates(tmp_path / "out")


def test_a_way_back_in_a_nested_decision_reaches_the_outer_join(
        tmp_path: Path) -> None:
    """Z's nested route Z1 ends on `e @ happy` with no line before the
    outer join; Z's other routes and the outer ones leave Eve sad in the
    room: the outer join's line shows her sad, an image item, on every
    path."""
    manifest, ledger, _ = convert(tmp_path, way_back(
        '            "X."\n',
        '            scene bg hall\n'
        '            show eve sad\n'
        '            "Y."\n'
        '            scene bg room\n'
        '            show eve sad\n'
        '            "Back in the room."\n',
        nested='                    e @ happy "Z1."\n'))
    assert layer_assets(ledger, item_at(manifest, "Z1.")) == ["eve happy"]
    end = item_at(manifest, "The end.")
    assert end["type"] == "image"
    assert layer_assets(ledger, end) == ["eve sad"]
    validates(tmp_path / "out")


def span_way_back(xs: str, ys: str) -> str:
    """Eve sad over the room; X (lines ``xs``) and Y (``ys``) go on to the
    shared label `tail`, Z shows Eve happy and goes on to the join."""
    return (EVE + 'label start:\n'
            '    scene bg room\n'
            '    show eve sad\n'
            '    "Start."\n'
            '    menu:\n'
            '        "X":\n'
            f'{xs}'
            '            jump tail\n'
            '        "Y":\n'
            f'{ys}'
            '            jump tail\n'
            '        "Z":\n'
            '            show eve happy\n'
            '            "Z."\n'
            '            jump after\n'
            'label tail:\n'
            '    "The end."\n'
            '    "More."\n'
            '    jump after\n'
            'label after:\n'
            '    "After."\n'
            '    return\n')


def test_a_way_back_before_a_shared_span_shows_at_its_first_line(
        tmp_path: Path) -> None:
    """X ends on `e @ happy` in the room and goes on to the span `tail`,
    Y shows Eve sad in the hall and goes there too: the span's first line
    draws Eve sad in place of each way in's sprites. Before, it was a
    line over each way in's picture, Eve happy for a reader through X.
    The join after the span is a line again, each reader's picture as
    the span left it or Z's."""
    manifest, ledger, _ = convert(tmp_path, span_way_back(
        '            e @ happy "X."\n',
        '            scene bg hall\n'
        '            show eve sad\n'
        '            "Y."\n'))
    (decision,) = manifest["branches"]
    (span,) = decision["shared"]
    end = item_at(manifest, "The end.")
    assert span["start"] == end["id"]
    assert end["type"] == "text" and "keepLayers" not in end
    assert layer_assets(ledger, end) == ["eve sad"]
    after = item_at(manifest, "After.")
    assert after["type"] == "text" and "layers" not in after
    assert not any(r.startswith(("sprites at a join", WAY_BACK_REPORT))
                   for r in reasons(ledger))
    validates(tmp_path / "out")


def test_a_way_back_before_a_shared_span_of_one_picture_is_an_image(
        tmp_path: Path) -> None:
    """X ends on `e @ happy` and Y on a plain line, both in the room,
    before the span: its first line shows Eve sad, an image item."""
    manifest, ledger, _ = convert(tmp_path, span_way_back(
        '            e @ happy "X."\n', '            "Y."\n'))
    end = item_at(manifest, "The end.")
    assert end["type"] == "image"
    assert layer_assets(ledger, end) == ["eve sad"]
    validates(tmp_path / "out")


# The last route's way back at a join of different pictures (docs/plan.md
# Phase 65 item 4e): X stays in the room with Eve sad; Y goes to the hall
# with Eve sad and ends on `e @ happy "Y."`.
LAST_HALL = ('            scene bg hall\n'
             '            show eve sad\n'
             '            e @ happy "Y."\n')


def test_the_last_routes_way_back_at_a_join_of_different_pictures(
        tmp_path: Path) -> None:
    """The join's line draws Eve sad in place of each route's own
    sprites, a text item with `layers`: a reader through X sees the room,
    one through Y the hall, Eve sad on both. Before, it was an image item
    of the hall with Eve sad, which a reader through X saw too."""
    manifest, ledger, _ = convert(tmp_path, way_back(
        '            "X."\n', LAST_HALL))
    assert layer_assets(ledger, item_at(manifest, "Y.")) == ["eve happy"]
    end = item_at(manifest, "The end.")
    assert end["type"] == "text" and "keepLayers" not in end
    assert "file" not in end
    assert layer_assets(ledger, end) == ["eve sad"]
    assert boxes(end) == [figure_box((80, 40))]
    assert any("went back at its end" in note for note in notes(ledger, end))
    assert not any(r.startswith(("sprites at a join", WAY_BACK_REPORT))
                   for r in reasons(ledger))
    validates(tmp_path / "out")


def test_every_routes_way_back_at_a_join_of_different_pictures(
        tmp_path: Path) -> None:
    """X ends on `e @ happy "X."` in the room, Y on `e @ happy "Y."` in
    the hall: the join's line draws Eve sad over each route's picture.
    Before, the last route's picture, the hall, stood for both."""
    manifest, ledger, _ = convert(tmp_path, way_back(
        '            e @ happy "X."\n', LAST_HALL))
    end = item_at(manifest, "The end.")
    assert end["type"] == "text" and "keepLayers" not in end
    assert layer_assets(ledger, end) == ["eve sad"]
    assert not any(r.startswith(("sprites at a join", WAY_BACK_REPORT))
                   for r in reasons(ledger))
    validates(tmp_path / "out")


def test_the_last_routes_way_back_withdrawn_shows_the_last_routes_picture(
        tmp_path: Path) -> None:
    """The same decision, withdrawn by the asset pass (a broken picture
    at Y's start): its routes read in a row, the join's text item
    resolves to the item before it, Y's line over the hall with Eve
    happy, and draws Eve sad in its place: the hall with Eve sad, the
    picture Ren'Py shows reading Y last, as before."""
    proj = project(tmp_path, way_back(
        '            "X."\n',
        '            scene broken\n'
        '            "You doze."\n' + LAST_HALL))
    (proj / "game" / "images" / "broken.png").write_bytes(b"\x00" * 64)
    manifest, ledger, _ = extract(proj, tmp_path / "out")
    assert manifest.get("branches", []) == []
    assert any("decision withdrawn, linear flow kept" in r
               for r in reasons(ledger))
    texts = [i.get("text") for i in manifest["items"]]
    assert texts[-2:] == ["Y.", "The end."]
    y_line, end = manifest["items"][-2:]
    assert y_line["type"] == "image"
    assert Path(ledger["items"][y_line["id"]]["asset"]).stem == "bg hall"
    assert layer_assets(ledger, y_line) == ["eve happy"]
    assert end["type"] == "text" and "keepLayers" not in end
    assert layer_assets(ledger, end) == ["eve sad"]
    validates(tmp_path / "out")


def test_the_last_routes_way_back_one_item_cannot_show_stays_its_picture(
        tmp_path: Path) -> None:
    """X goes to the bare hall; Y stays in the room and ends on `e @
    happy`: Eve sad in place of each route's sprites would stand in the
    hall too, so the join's line keeps the picture Y's attributes went
    back to, the room with Eve sad, which a withdrawn decision's reader
    sees, reported."""
    manifest, ledger, _ = convert(tmp_path, way_back(
        '            scene bg hall\n'
        '            "X."\n',
        '            e @ happy "Y."\n'))
    end = item_at(manifest, "The end.")
    assert end["type"] == "image"
    assert end["file"] == item_at(manifest, "Start.")["file"]
    assert layer_assets(ledger, end) == ["eve sad"]
    assert any(r.startswith(WAY_BACK_REPORT)
               and "the last route's temporary image attributes went back"
               in r for r in reasons(ledger))
    validates(tmp_path / "out")


# --------------------------------------------------------------------------
# Layered images
# --------------------------------------------------------------------------

LAYERED = '''\
default mood = "calm"
layeredimage kit:
    always:
        "kit_base"
    group outfit:
        attribute dress default
        attribute coat
    group face:
        attribute smile default "kit_face_smile"
        attribute frown "kit_face_frown"
    attribute blush if_any "smile"
    always:
        "kit_hat"
        if_not ["coat"]
    if mood == "angry":
        "kit_mark_angry"
    else:
        "kit_mark_calm"
'''

# Each of kit's pictures: a figure in its own part of one 40x60 canvas.
KIT = {"kit_base.png": (0, 0, 40, 60), "kit_outfit_dress.png": (5, 30, 35, 60),
       "kit_outfit_coat.png": (2, 28, 38, 60),
       "kit_face_smile.png": (15, 10, 25, 15),
       "kit_face_frown.png": (15, 12, 25, 16), "kit_blush.png": (12, 8, 28, 9),
       "kit_hat.png": (10, 0, 30, 5), "kit_mark_angry.png": (0, 0, 2, 2),
       "kit_mark_calm.png": (38, 0, 40, 2)}


def kit_pictures() -> dict[str, Image.Image]:
    return {name: figure((30 * k % 256, 90, 160), box)
            for k, (name, box) in enumerate(KIT.items())}


def layer_assets(ledger: dict, item: dict) -> list[str]:
    return [Path(entry["asset"]).stem
            for entry in ledger["items"][item["id"]]["layers"]]


def test_a_layered_image_draws_its_chosen_layers(tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, LAYERED + '''\
label start:
    scene bg room
    show kit at left
    "Defaults."
    show kit coat frown
    "Coat and frown."
    show kit -coat
    "Back to the dress, still frowning."
    show kit blush
    "A blush only shows with a smile."
    $ mood = "angry"
    show kit smile
    "Smiling, blushing, angry mark."
''', kit_pictures())
    shown = by_text(manifest)
    assert layer_assets(ledger, shown["Defaults."]) == [
        "kit_base", "kit_outfit_dress", "kit_face_smile", "kit_hat",
        "kit_mark_calm"]
    assert layer_assets(ledger, shown["Coat and frown."]) == [
        "kit_base", "kit_outfit_coat", "kit_face_frown", "kit_mark_calm"]
    frowning = ["kit_base", "kit_outfit_dress", "kit_face_frown", "kit_hat",
                "kit_mark_calm"]
    assert layer_assets(
        ledger, shown["Back to the dress, still frowning."]) == frowning
    assert layer_assets(
        ledger, shown["A blush only shows with a smile."]) == frowning
    assert layer_assets(ledger, shown["Smiling, blushing, angry mark."]) == [
        "kit_base", "kit_outfit_dress", "kit_face_smile", "kit_blush",
        "kit_hat", "kit_mark_angry"]
    # Each layer is its own picture trimmed, its box where its pixels lie
    # in the sprite drawn at the left.
    hat = shown["Defaults."]["layers"][3]
    left, top, right, bottom = KIT["kit_hat.png"]
    assert (hat["x"], hat["y"], hat["width"], hat["height"]) == \
        (left, 40 + top, right - left, bottom - top)


def test_layered_image_attributes_from_say_statements(tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, LAYERED + '''\
define k = Character("Kit", image="kit")
label start:
    scene bg room
    show kit
    k frown "Frowning."
    k @ coat "In a coat for a moment."
    k "Frowning in the dress."
''', kit_pictures())
    shown = by_text(manifest)
    assert "kit_face_frown" in layer_assets(ledger, shown["Frowning."])
    assert "kit_outfit_coat" in layer_assets(
        ledger, shown["In a coat for a moment."])
    assert layer_assets(ledger, shown["Frowning in the dress."]) == \
        layer_assets(ledger, shown["Frowning."])


def test_a_layered_images_animated_layer_plays(tmp_path: Path) -> None:
    pictures = {"pip_base.png": figure((1, 1, 1)),
                "pip_open.png": figure((2, 2, 2), (10, 10, 20, 12)),
                "pip_shut.png": figure((3, 3, 3), (10, 11, 20, 12))}
    manifest, ledger, _ = convert(tmp_path, '''\
image pip blink:
    "pip_open"
    pause 2.0
    "pip_shut"
    pause 0.1
    repeat
layeredimage pip:
    always "pip_base"
    always "pip blink"
label start:
    scene bg room
    show pip
    "Pip blinks."
''', pictures)
    item = by_text(manifest)["Pip blinks."]
    base, blink = ledger["items"][item["id"]]["layers"]
    assert Path(base["asset"]).stem == "pip_base"
    # An animated layer (docs/plan.md Phase 65 item 8): both frames,
    # shipped whole, at its pace.
    assert [Path(a).stem for a in blink["assets"]] == ["pip_open",
                                                       "pip_shut"]
    assert item["layers"][1]["frameSeconds"] == [2.0, 0.1]
    assert not any("first frame" in r for r in reasons(ledger))
    validates(tmp_path / "out")


def test_sprites_carry_into_a_menus_ways(tmp_path: Path) -> None:
    manifest, _ledger, _ = convert(tmp_path, '''\
label start:
    scene bg room
    show eve happy at left
    "Which way?"
    menu:
        "Stay":
            "Eve stays."
        "Ann comes":
            show ann at right
            "Ann comes in."
    "Together again."
''')
    shown = by_text(manifest)
    eve = figure_box((0, 40))
    assert boxes(shown["Eve stays."]) == [eve]
    assert boxes(shown["Ann comes in."]) == [eve, figure_box((160, 40))]


def test_an_auto_group_and_a_multiple_group(tmp_path: Path) -> None:
    pictures = {"pip_base.png": figure((1, 1, 1)),
                "pip_eyes_open.png": figure((2, 2, 2), (10, 10, 20, 12)),
                "pip_eyes_shut.png": figure((3, 3, 3), (10, 11, 20, 12)),
                "pip_extra_bow.png": figure((4, 4, 4), (0, 0, 5, 5)),
                "pip_extra_pin.png": figure((5, 5, 5), (35, 0, 40, 5))}
    manifest, ledger, _ = convert(tmp_path, '''\
layeredimage pip:
    always "pip_base"
    group eyes auto:
        attribute open default
    group extra multiple:
        attribute bow
        attribute pin
label start:
    scene bg room
    show pip
    "Eyes open."
    show pip shut bow pin
    "Eyes shut, bow and pin."
''', pictures)
    shown = by_text(manifest)
    assert layer_assets(ledger, shown["Eyes open."]) == \
        ["pip_base", "pip_eyes_open"]
    assert layer_assets(ledger, shown["Eyes shut, bow and pin."]) == \
        ["pip_base", "pip_extra_bow", "pip_extra_pin", "pip_eyes_shut"]


def test_layered_image_problems_are_reported(tmp_path: Path) -> None:
    manifest, ledger, printed = convert(tmp_path, LAYERED.replace(
        'if mood == "angry":', 'if unknown_flag:') + '''\
label start:
    scene bg room
    show kit
    "An unknown condition."
    show kit wings
    "No such attribute."
''', kit_pictures())
    shown = by_text(manifest)
    assert "layers" not in shown["An unknown condition."]
    assert "layers" not in shown["No such attribute."]
    found = reasons(ledger)
    assert any(r.startswith("sprite not drawn (layered image): "
                            "layeredimage 'kit': condition `unknown_flag`")
               for r in found)
    assert any("layeredimage 'kit' has no attribute 'wings'" in r
               for r in found)
    assert ledger["sprites"]["leftOut"] == {"layered image": 2}


# --------------------------------------------------------------------------
# Trimmed sprites ship once and rebuild
# --------------------------------------------------------------------------

def test_sprites_ship_once_trimmed_and_rebuild(tmp_path: Path) -> None:
    from kinetic_extract.media_cli import main as media_main
    from kinetic_extract.validate_content import main as validate_main

    proj = project(tmp_path, '''\
define e = Character("Eve", image="eve")
label start:
    scene bg room
    show eve happy at left
    e "One."
    show ann at right
    e "Two."
    e sad "Three."
    e happy "Four."
''')
    out = tmp_path / "out"
    manifest, ledger, _ = extract(proj, out)
    files = [layer["file"] for item in manifest["items"]
             for layer in item.get("layers", [])]
    assert len(files) == 7 and len(set(files)) == 3
    for shipped in set(files):
        entry = ledger["media"][shipped]
        assert entry["steps"][0] == {
            "step": "trim", "box": list(FIGURE), "mode": "RGBA",
            "format": "png", "params": {"optimize": True}}
    with redirect_stdout(StringIO()):
        assert media_main(["rebuild", str(proj), str(out)]) == 0
        assert validate_main([str(out), "--strict"]) == 0


def test_layers_survive_previous_ids(tmp_path: Path) -> None:
    script = '''\
label start:
    scene bg room
    show eve happy at left
    "Eve."
'''
    proj = project(tmp_path, script)
    first, _l, _ = extract(proj, tmp_path / "one")
    again, _l, _ = extract(proj, tmp_path / "two", "--previous",
                           str(tmp_path / "one"))
    assert [i["id"] for i in again["items"]] == \
        [i["id"] for i in first["items"]]
    assert again["items"][0]["layers"] == first["items"][0]["layers"]


def test_screen_size_counts_int_positions(tmp_path: Path) -> None:
    """With `gui.init`, int positions count in the game's pixels, scaled
    to the stage when `--width`/`--height` make it another size."""
    proj = project(tmp_path, '''\
init python:
    gui.init(200, 100)
transform px:
    xpos 100 xanchor 0 ypos 100 yanchor 1.0
label start:
    scene bg room
    show eve happy at px
    "Half way."
''')
    manifest, _l, _ = extract(proj, tmp_path / "out", "--width", "400",
                              "--height", "200")
    assert boxes(manifest["items"][0]) == \
        [tuple(v * 2 for v in figure_box((100, 40)))]


# --------------------------------------------------------------------------
# Units
# --------------------------------------------------------------------------

@pytest.mark.parametrize(("name", "value", "state"), [
    ("xpos", "100", {"xpos": (100.0, False)}),
    ("xpos", "0.5", {"xpos": (0.5, True)}),
    ("xpos", "absolute(12.5)", {"xpos": (12.5, False)}),
    ("xanchor", "-3", {"xanchor": (-3.0, False)}),
    ("xalign", "1", {"xpos": (1.0, True), "xanchor": (1.0, True)}),
    ("align", "(0.0, 1.0)", {"xpos": (0.0, True), "xanchor": (0.0, True),
                             "ypos": (1.0, True), "yanchor": (1.0, True)}),
    ("pos", "(10, 0.5)", {"xpos": (10.0, False), "ypos": (0.5, True)}),
    ("xcenter", "0.25", {"xpos": (0.25, True), "xanchor": (0.5, True)}),
    ("offset", "(3, -4)", {"xoffset": 3.0, "yoffset": -4.0}),
    ("zoom", "0.5", {"zoom": 0.5}),
])
def test_property_values(name: str, value: str, state: dict) -> None:
    assert sprites.property_values(name, sprites.literal(value)) == state


@pytest.mark.parametrize(("name", "value"), [
    ("xzoom", "-1.0"), ("zoom", "0"), ("rotate", "45"), ("xpos", "x")])
def test_properties_not_placed(name: str, value: str) -> None:
    with pytest.raises(sprites.Unplaced):
        sprites.property_values(name, sprites.literal(value))


def test_show_clauses() -> None:
    from kinetic_extract.parser import parse_file

    parsed = parse_file(
        'label start:\n'
        '    show eve happy at left, Transform(zoom=0.5) as e2 behind ann, '
        'bob zorder 3 with dissolve\n'
        '    show eve onlayer overlay\n'
        '    hide eve with dissolve\n', "game/x.rpy")
    show, other, *rest = [e for e in parsed.events
                          if e.kind in ("visual", "hide", "with")]
    assert (show.name, show.at, show.tag, show.behind, show.zorder,
            show.transition) == ("eve happy", ("left", "Transform(zoom=0.5)"),
                                 "e2", ("ann", "bob"), "3", "dissolve")
    assert other.onlayer == "overlay"
    assert [e.kind for e in rest] == ["hide", "with"]
