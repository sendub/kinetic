#!/usr/bin/env python3
"""Generate fixtures/demo: the Kinetic feature demo content folder.

Usage (from the repo root, Pillow and jsonschema live in the repo venv):

    .venv/bin/python fixtures/build_demo.py [--out DIR]

`--out` (default fixtures/demo) is deleted and recreated; nothing else is
touched, and a folder holding subfolders (not a demo build) is refused.
External tools: ffmpeg and ffprobe must be on PATH (the video items).

The demo is a guided tour, not a story: one section per content feature,
and every line of text explains what is on screen (docs/plan.md Phase 18).
Sections, in order: intro card; speech / thought / narration / a bare
picture; an animation; a video under a text chain and a chain over a
still; loopCount (MP4) and holdSeconds (WebM); two ranges of one file with
a loop restart point; presentation (a dissolve, a speaker with her own
colours in `characters`, a line with the `{i}` and `{b}` text tags, a
fade, a layered picture whose figures are `layers` over its background,
Phase 65's motion (a sprite over a playing video, a push-in over three
lines, a shake on a line, a wipe, an iris, an image dissolve through a
mask picture and a pixellation), Phase 66's pace (a picture that moves
on by itself, a flip-book played once and a line shown in parts),
Phase 67's shake after a dissolve (a `shake` with a `delay`), and
a chat run in a text box, a
phone's `boxes` entry with bubbles on both sides, ended by a line back
in the usual band); a
minimum-play-time clip; branches (an outer
decision with a continuing route that holds a nested continuing/return
pair, an ending route, shared aftermath). The outer decision's rows show
landscape pictures of where they lead, beside the labels, the nested
continuing route ends on a card that does not carry on (`carries:
false`), so the line after it shows Route 1's picture again, and chapters
(`chapters`) head the sections on the branch map and name the current one
on the Esc screen (docs/plan.md Phase 61 item 16). A third route, Route
3, another ending, holds two doors to open in either order (a pure
choice whose portrait pictures stand the doors side by side, Phase 63
item 12d) with an interlude between
them that never plays after the second (a between-only span, `between`),
the red door opening with a confirmation whose "Choose again" goes back
to the doors (`returnTo`, marked `filler`), and a chapter of its own: chapters as
bookmarks at any item (docs/plan.md Phase 63 item 12). It is a route of
its own so that Route 2 stays the one-line ending the player's scenarios
read.

The output is deterministic: two runs with fixtures/demo deleted in between
produce byte-identical files. Everything is drawn with integer arithmetic in
Pillow (no fonts, no RNG, no timestamps). JPEGs use fixed quality/optimize
settings. Videos are encoded from raw frames piped to ffmpeg with bitexact
flags, stripped metadata and a single thread, so no encoder version string
or timestamps are written.

After generating, the script checks the folder with
tools/validate_content.py (the same rules as any content folder: the
schema, media files, ids, text items, video ranges, branches and the
manifest.js shim) and checks that every image is WIDTH x HEIGHT, and fails
on any validator warning. It exits 1 with one line per problem.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = REPO_ROOT / "fixtures" / "demo"

sys.path.insert(0, str(REPO_ROOT / "tools"))
import validate_content  # noqa: E402

WIDTH = 960
HEIGHT = 540
VIDEO_FPS = 25
JPEG_QUALITY = 82

# --------------------------------------------------------------------------
# Drawing helpers (pure integer arithmetic, fully deterministic)
# --------------------------------------------------------------------------

def new_canvas(top: tuple[int, int, int], bottom: tuple[int, int, int],
               width: int = WIDTH, height: int = HEIGHT):
    """Vertical linear gradient canvas, blended per row with integer math."""
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)
    span = max(height - 1, 1)
    for y in range(height):
        color = tuple(
            (top[c] * (span - y) + bottom[c] * y) // span for c in range(3)
        )
        draw.line([(0, y), (width, y)], fill=color)
    return img


def circle(img, cx: int, cy: int, r: int, color: tuple[int, int, int]) -> None:
    from PIL import ImageDraw

    ImageDraw.Draw(img).ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)


def rect(img, x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int]) -> None:
    from PIL import ImageDraw

    ImageDraw.Draw(img).rectangle([x0, y0, x1, y1], fill=color)


def rgba_canvas(width: int, height: int):
    """A transparent canvas and its drawing context (a layer or a
    bubble picture)."""
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def save_png(img, path: Path) -> None:
    """Pillow writes no timestamps in PNG output either."""
    img.save(path, "PNG", optimize=True)


def save_jpeg(img, path: Path) -> None:
    """Fixed encoder settings; Pillow embeds no timestamps in JPEG output."""
    img.save(path, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=False)


def start_encoder(path: Path) -> subprocess.Popen:
    """ffmpeg reading WIDTH x HEIGHT rgb24 frames from stdin.

    The bitexact flags, single thread and stripped metadata are what make
    the mp4 byte-identical across runs (module docstring).
    """
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}", "-r", str(VIDEO_FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
        "-pix_fmt", "yuv420p", "-threads", "1",
        "-fflags", "+bitexact", "-flags", "+bitexact",
        "-map_metadata", "-1", "-map_chapters", "-1",
        "-movflags", "+faststart",
        str(path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    return proc


def finish_encoder(proc: subprocess.Popen) -> None:
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit(f"ffmpeg failed with exit code {proc.returncode}")


def probe_duration(path: Path) -> float:
    """The encoded file's own duration, seconds, rounded to 3 places."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        check=True, capture_output=True, text=True,
    )
    return round(float(probe.stdout.strip()), 3)


# --------------------------------------------------------------------------
# Item generators
# --------------------------------------------------------------------------


def extract_poster(mp4: Path, seconds: float, poster: Path) -> None:
    """Extract one frame at `seconds` as the poster (deterministic encode).

    The same bitexact discipline as `start_encoder`: fixed decoders/encoders,
    no metadata, so two runs write the same bytes. `-ss` before `-i` is an
    input seek; with the file's GOP the target lands on a keyframe, so the
    decoded frame is exact.
    """
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-ss", f"{seconds:.3f}", "-i", str(mp4), "-frames:v", "1",
         "-fflags", "+bitexact", "-flags", "+bitexact",
         "-map_metadata", "-1", "-map_chapters", "-1", str(poster)],
        check=True,
    )



# --------------------------------------------------------------------------
# Demo content: one section per feature, every line explanatory
# --------------------------------------------------------------------------
#
# The demo exists to SHOW the player's features, so no line tells a story:
# each says what is on screen and why (user, docs/plan.md Phase 18). Section
# title cards are plain image items (a dark card plus a line of text) so they
# never join a neighbouring text chain. Item ids name the section they belong
# to; the scenario suite (player/scripts/scenarios/) finds items by id.


def scene(out: Path, name: str, top, bottom, *shapes) -> None:
    """Save `<name>.jpg`: a gradient with circles ("c", (cx, cy, r), color)
    and rectangles ("r", (x0, y0, x1, y1), color) drawn in order."""
    img = new_canvas(top, bottom)
    for kind, args, color in shapes:
        (circle if kind == "c" else rect)(img, *args, color)
    save_jpeg(img, out / f"{name}.jpg")


# A route picture on the doors' choice rows: portrait, so the choice
# screen stands the doors side by side (docs/plan.md Phase 63 item 12d),
# where the outer decision's landscape pictures make rows. Not an item, so
# not WIDTH x HEIGHT.
DOOR_PICTURE_SIZE = (360, 540)


def door_picture(out: Path, name: str, top, bottom, door, knob_x: int) -> None:
    """Save `<name>.jpg`, a door standing in its frame, DOOR_PICTURE_SIZE."""
    width, height = DOOR_PICTURE_SIZE
    img = new_canvas(top, bottom, width, height)
    rect(img, 70, 70, 290, 500, (40, 34, 30))
    rect(img, 84, 84, 276, 500, door)
    circle(img, knob_x, 300, 12, (236, 210, 140))
    rect(img, 0, 500, width, height, (52, 44, 40))
    save_jpeg(img, out / f"{name}.jpg")


def card(out: Path, item_id: str, text: str) -> dict:
    """A section title card: near-black canvas with a thin accent rule."""
    img = new_canvas((14, 14, 18), (24, 22, 26))
    rect(img, WIDTH // 2 - 90, HEIGHT // 2 - 2, WIDTH // 2 + 90,
         HEIGHT // 2 + 2, (196, 164, 104))
    save_jpeg(img, out / f"{item_id}.jpg")
    return {"id": item_id, "type": "image", "file": f"{item_id}.jpg",
            "text": text}


def encode(path: Path, frames, codec: str = "h264") -> float:
    """Encode an iterable of canvases; returns the probed duration."""
    if codec == "h264":
        proc = start_encoder(path)
    else:  # VP9 in WebM, with the same bitexact discipline
        proc = subprocess.Popen([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{WIDTH}x{HEIGHT}", "-r", str(VIDEO_FPS), "-i", "-",
            "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "40",
            "-deadline", "good", "-cpu-used", "4", "-row-mt", "0",
            "-pix_fmt", "yuv420p", "-threads", "1",
            "-fflags", "+bitexact", "-flags", "+bitexact",
            "-map_metadata", "-1", "-map_chapters", "-1", str(path),
        ], stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for img in frames:
        proc.stdin.write(img.tobytes())
    finish_encoder(proc)
    return probe_duration(path)


def section_intro(out: Path) -> list[dict]:
    return [card(
        out, "intro-title",
        "Kinetic demo. Every line explains what you are seeing. Space shows "
        "the next item; the mouse wheel scrolls back and forth through what "
        "you have read; Esc shows the keys and settings.",
    )]


def section_text(out: Path) -> list[dict]:
    """Speech, thought, narration, a bare picture, and `h`."""
    img = new_canvas((96, 158, 224), (208, 232, 250))
    circle(img, 760, 120, 70, (255, 244, 200))
    rect(img, 0, 430, WIDTH, HEIGHT, (86, 148, 92))
    save_jpeg(img, out / "text-speech.jpg")

    bare = new_canvas((240, 128, 64), (146, 42, 62))
    circle(bare, WIDTH // 2, HEIGHT // 2, 150, (252, 226, 168))
    circle(bare, WIDTH // 2, HEIGHT // 2, 96, (240, 128, 64))
    save_jpeg(bare, out / "text-bare.jpg")

    return [
        {"id": "text-speech", "type": "image", "file": "text-speech.jpg",
         "speaker": "Mei",
         "text": "Spoken dialogue: the speaker's name, Mei, sits above it."},
        {"id": "text-thought", "type": "text", "speaker": "Mei",
         "thought": True,
         "text": "A thought: unspoken, so it is drawn differently from speech."},
        {"id": "text-narration", "type": "text",
         "text": "Narration has no name. Press h to hide all text; press h "
                 "again to bring it back."},
        {"id": "text-bare", "type": "image", "file": "text-bare.jpg"},
    ]


def section_animation(out: Path) -> list[dict]:
    frames = []
    cx, cy, radius = WIDTH // 2, HEIGHT // 2, 170
    for n in range(4):
        img = new_canvas((18, 18, 30), (46, 30, 30))
        px = cx + [radius, 0, -radius, 0][n]
        py = cy + [0, -radius, 0, radius][n]
        for rr, color in ((34, (255, 200, 80)), (20, (255, 240, 180))):
            circle(img, px, py, rr, color)
        circle(img, cx, cy, 26, (200, 80, 60))
        name = f"anim-orbit.f{n:03d}.jpg"
        save_jpeg(img, out / name)
        frames.append(name)
    return [{
        "id": "anim-orbit", "type": "animation", "frames": frames,
        "fps": 8, "loopCount": 2,
        "text": "An animation: four pictures at 8 per second, shown twice, "
                "then it rests on the last one.",
    }]


def section_video_chain(out: Path) -> list[dict]:
    """A video with a chain of text items over it, then a chain over a still."""
    band_w = 120

    def frame(n: int):
        img = new_canvas((12, 24, 40), (34, 52, 74))
        x = (n * 11) % (WIDTH - band_w)
        rect(img, x, 150, x + band_w, 390, (90, 200, 170))
        return img

    mp4 = out / "video-chain.mp4"
    duration = encode(mp4, (frame(n) for n in range(VIDEO_FPS * 2)))
    save_jpeg(frame(0), out / "video-chain.poster.jpg")

    still = new_canvas((42, 30, 58), (96, 70, 64))
    rect(still, 0, 400, WIDTH, HEIGHT, (30, 24, 34))
    circle(still, 480, 250, 40, (250, 210, 150))
    save_jpeg(still, out / "chain-still.jpg")

    return [
        {"id": "video-chain", "type": "video", "file": "video-chain.mp4",
         "poster": "video-chain.poster.jpg", "durationSeconds": duration,
         "text": "A video. It keeps looping while this line and the next two "
                 "are read."},
        {"id": "video-chain-2", "type": "text", "speaker": "Theo",
         "text": "Second line of the chain: the same clip plays on underneath."},
        {"id": "video-chain-3", "type": "text", "thought": True,
         "text": "Third line, a thought. Scroll back onto the video to see its "
                 "still poster."},
        {"id": "chain-still", "type": "image", "file": "chain-still.jpg"},
        {"id": "chain-still-2", "type": "text", "speaker": "Theo",
         "text": "Lines can chain over a still picture too."},
        {"id": "chain-still-3", "type": "text", "thought": True,
         "text": "A thought over the same still."},
    ]


def section_loops(out: Path) -> list[dict]:
    """`loopCount` on a short MP4, `holdSeconds` on a WebM."""

    def pulse(n: int):
        img = new_canvas((30, 20, 44), (70, 44, 90))
        r = 40 + (n % VIDEO_FPS) * 3
        circle(img, WIDTH // 2, HEIGHT // 2, r, (230, 170, 220))
        return img

    loops = out / "video-loops.mp4"
    loops_duration = encode(loops, (pulse(n) for n in range(VIDEO_FPS)))
    save_jpeg(pulse(0), out / "video-loops.poster.jpg")

    def kettle(n: int):
        img = new_canvas((30, 24, 20), (92, 70, 52))
        rise = (n * 6) % 160
        circle(img, WIDTH // 2, 330, 90, (60, 60, 66))
        circle(img, WIDTH // 2 - 30, 210 - rise, 18, (200, 196, 190))
        circle(img, WIDTH // 2 + 20, 240 - rise, 14, (210, 206, 200))
        return img

    webm = out / "video-hold.webm"
    hold_duration = encode(webm, (kettle(n) for n in range(VIDEO_FPS * 2)),
                           codec="vp9")
    save_jpeg(kettle(0), out / "video-hold.poster.jpg")

    return [
        {"id": "video-loops", "type": "video", "file": "video-loops.mp4",
         "poster": "video-loops.poster.jpg", "durationSeconds": loops_duration,
         "loopCount": 3,
         # Short on purpose: its reading time (1.5 s minimum) must stay
         # under the 3 passes, so the passes are what hold it in auto mode.
         "text": "Loop count 3: three passes."},
        {"id": "video-hold", "type": "video", "file": "video-hold.webm",
         "poster": "video-hold.poster.jpg", "durationSeconds": hold_duration,
         "holdSeconds": 4,
         # Under 4 s of reading time, so holdSeconds is what governs.
         "text": "A WebM clip held 4 s, looping in the background."},
    ]


# One distinct background per quarter of the shared clip, so every range
# boundary and the loop restart point are visible.
CLIP_QUARTERS = [
    ((16, 42, 32), (74, 118, 84)),    # green
    ((42, 22, 52), (96, 58, 110)),    # violet
    ((44, 20, 22), (110, 58, 52)),    # rust
    ((18, 34, 56), (58, 90, 132)),    # blue
]


def section_ranges(out: Path) -> list[dict]:
    """Two items over ONE 2 s file: [0, 1] once, then [1, 2] twice with the
    repeat restarting at 1.5 s. Each has its own poster from its range."""
    frames_total = VIDEO_FPS * 2

    def frame(n: int):
        quarter = (n * 4) // frames_total
        top, bottom = CLIP_QUARTERS[min(quarter, 3)]
        img = new_canvas(top, bottom)
        x = 90 + (n * (WIDTH - 180)) // (frames_total - 1)
        circle(img, x, HEIGHT // 2, 44, (236, 206, 120))
        return img

    mp4 = out / "range-clip.mp4"
    duration = encode(mp4, (frame(n) for n in range(frames_total)))
    extract_poster(mp4, 0.0, out / "range-a.poster.jpg")
    extract_poster(mp4, 1.0, out / "range-b.poster.jpg")
    return [
        {"id": "range-a", "type": "video", "file": "range-clip.mp4",
         "poster": "range-a.poster.jpg", "durationSeconds": duration,
         "startSeconds": 0.0, "endSeconds": 1.0, "loopCount": 1,
         "text": "One video file, first range: seconds 0 to 1 (green, then "
                 "violet)."},
        {"id": "range-b", "type": "video", "file": "range-clip.mp4",
         "poster": "range-b.poster.jpg", "durationSeconds": duration,
         "startSeconds": 1.0, "endSeconds": 2.0, "loopCount": 2,
         "loopStartSeconds": 1.5,
         "text": "Same file, seconds 1 to 2, shown twice. The repeat restarts "
                 "at 1.5 s, so it skips the rust part."},
    ]


# The demo's coloured speaker (docs/content-format.md, Characters): both
# colours read well on the text band, so the validator does not warn.
CHARACTERS = {"Ines": {"nameColor": "#7fd6c2", "textColor": "#f6dca8"}}


def section_presentation(out: Path) -> list[dict]:
    """A dissolve, a speaker with her own colours, a line with {i} and
    {b}, and a fade (docs/plan.md Phase 57). The first item is a picture,
    so range-b before it stays a standalone video and not a chain."""
    scene(out, "look-dissolve", (24, 46, 58), (120, 168, 170),
          ("c", (300, 250, 110), (236, 220, 170)),
          ("r", (0, 400, WIDTH, HEIGHT), (40, 70, 66)))
    scene(out, "look-fade", (60, 28, 44), (176, 112, 96),
          ("r", (560, 150, 820, 400), (240, 206, 160)),
          ("c", (690, 275, 60), (150, 70, 70)))
    return [
        {"id": "look-dissolve", "type": "image", "file": "look-dissolve.jpg",
         "transition": {"kind": "dissolve", "seconds": 1},
         "text": "This picture dissolved in over the one before, in one "
                 "second. A transition never holds up the text."},
        {"id": "look-speaker", "type": "text", "speaker": "Ines",
         "text": "Ines has colours of her own: one for her name, one for "
                 "her lines."},
        {"id": "look-tags", "type": "text", "speaker": "Ines",
         "text": "Ren'Py text tags work too: {i}italic{/i} and "
                 "{b}bold{/b}."},
        {"id": "look-fade", "type": "image", "file": "look-fade.jpg",
         "transition": {"kind": "fade", "out": 0.5, "hold": 0.25,
                        "in": 0.5},
         "text": "A fade: the last picture went to black, the black held a "
                 "moment, then this one came in."},
    ]


# The phone in the chat run: a layer of the item's picture, centred, and
# the text box on its screen, both in the manifest's 960x540 coordinates.
PHONE = (330, 15, 300, 510)          # x, y, width, height
PHONE_SCREEN = (22, 52, 278, 452)    # the screen inside the phone picture
BUBBLE_SIZE = 48
BUBBLE_BORDER = 16


def figure_layer(out: Path, name: str, coat, hair) -> None:
    """Save `<name>.png`: a standing figure on a 180x390 transparent
    canvas, a layer of the layered picture."""
    img, draw = rgba_canvas(180, 390)
    draw.polygon([(36, 389), (56, 150), (124, 150), (144, 389)],
                 fill=(*coat, 255))
    draw.ellipse([52, 40, 128, 136], fill=(232, 196, 160, 255))
    draw.chord([46, 26, 134, 112], 180, 360, fill=(*hair, 255))
    save_png(img, out / f"{name}.png")


def phone_layer(out: Path) -> None:
    """Save `layer-phone.png`: a phone, rounded dark frame (transparent
    outside its corners) round a pale screen."""
    width, height = PHONE[2], PHONE[3]
    img, draw = rgba_canvas(width, height)
    draw.rounded_rectangle([0, 0, width - 1, height - 1], radius=36,
                           fill=(28, 28, 32, 255))
    draw.rectangle(PHONE_SCREEN, fill=(242, 242, 246, 255))
    draw.ellipse([138, 466, 162, 490], fill=(70, 70, 76, 255))
    save_png(img, out / "layer-phone.png")


def bubble(out: Path, name: str, colour) -> None:
    """Save `<name>.png`: a rounded square the box draws nine-slice, its
    corners BUBBLE_BORDER pixels."""
    img, draw = rgba_canvas(BUBBLE_SIZE, BUBBLE_SIZE)
    draw.rounded_rectangle([0, 0, BUBBLE_SIZE - 1, BUBBLE_SIZE - 1],
                           radius=14, fill=(*colour, 255))
    save_png(img, out / f"{name}.png")


def phone_box() -> dict:
    """The phone's text box (docs/content-format.md, "Text boxes"): the
    phone's screen, the run kept, grey bubbles in and blue ones out."""
    x0, y0, x1, y1 = PHONE_SCREEN
    inset = 6
    edge = {side: BUBBLE_BORDER for side in ("left", "top", "right",
                                             "bottom")}
    pad = {"left": 12, "top": 6, "right": 12, "bottom": 6}
    return {
        "x": PHONE[0] + x0 + inset, "y": PHONE[1] + y0 + inset,
        "width": x1 - x0 - 2 * inset, "height": y1 - y0 - 2 * inset,
        "size": 19, "color": "#1c1c1e", "nameColor": "#6e6e73",
        "history": True, "gap": 8,
        "bubbles": {
            "in": {"file": "bubble-in.png", "border": edge, "padding": pad},
            "out": {"file": "bubble-out.png", "border": edge,
                    "padding": pad, "color": "#ffffff"},
        },
    }


def section_layers_and_boxes(out: Path) -> list[dict]:
    """A layered picture (`layers`) and a chat run in the phone's text box
    (`box`, `side`), ended by a line in the usual band (docs/plan.md
    Phase 64 item 15). The band line last keeps a band caption before
    floor-title, which the scenarios wheel back to."""
    scene(out, "look-layers", (70, 60, 52), (150, 128, 104),
          ("r", (0, 440, WIDTH, HEIGHT), (96, 74, 58)),
          ("r", (400, 90, 560, 250), (176, 206, 226)))
    figure_layer(out, "layer-mei", (150, 60, 70), (70, 40, 30))
    figure_layer(out, "layer-theo", (50, 80, 130), (30, 30, 34))
    scene(out, "look-chat", (30, 34, 52), (70, 64, 80),
          ("r", (0, 460, WIDTH, HEIGHT), (40, 36, 44)))
    phone_layer(out)
    bubble(out, "bubble-in", (226, 226, 232))
    bubble(out, "bubble-out", (40, 120, 230))
    x, y, width, height = PHONE
    return [
        {"id": "look-layers", "type": "image", "file": "look-layers.jpg",
         "layers": [
             {"file": "layer-mei.png", "x": 150, "y": 150, "width": 180,
              "height": 390},
             {"file": "layer-theo.png", "x": 630, "y": 150, "width": 180,
              "height": 390}],
         "text": "A layered picture: Mei and Theo are pictures of their "
                 "own, drawn over the room where the manifest places them."},
        {"id": "look-chat", "type": "image", "file": "look-chat.jpg",
         "layers": [{"file": "layer-phone.png", "x": x, "y": y,
                     "width": width, "height": height}],
         "speaker": "Mei", "box": "phone",
         "text": "A chat in a text box: each line in its own bubble, on "
                 "the phone's screen."},
        {"id": "look-chat-2", "type": "text", "speaker": "Theo",
         "box": "phone", "side": "out",
         "text": "Mine sit on the other side, in blue."},
        {"id": "look-chat-3", "type": "text", "speaker": "Mei",
         "box": "phone",
         "text": "Earlier lines stay above. The wheel walks back through "
                 "them."},
        {"id": "look-band", "type": "text",
         "text": "Back in the usual text band: a line outside the box ends "
                 "the chat."},
    ]


# The motion section's mask (docs/content-format.md, "Transitions"): grey,
# stretched over the stage, so a small one does.
MASK_SIZE = (240, 135)


def street_picture(out: Path) -> None:
    """Save `look-street.jpg`: a street at night, houses with lit windows
    under a moon, so a push-in or a pixellation shows."""
    img = new_canvas((14, 18, 44), (40, 36, 70))
    circle(img, 780, 100, 46, (236, 232, 200))
    for n, x in enumerate(range(0, WIDTH, 160)):
        top = 210 + 40 * (n % 3)
        rect(img, x + 10, top, x + 150, 450, (52, 44, 60))
        for wx in (x + 34, x + 96):
            for wy in range(top + 30, 420, 70):
                if (wx + wy + n) % 3:
                    rect(img, wx, wy, wx + 28, wy + 34, (248, 200, 90))
    rect(img, 0, 450, WIDTH, HEIGHT, (40, 40, 44))
    save_jpeg(img, out / "look-street.jpg")


def dusk_picture(out: Path) -> None:
    """Save `look-dusk.jpg`: hills under a low sun, warm where the street
    is cold, so each transition between them is plain to see."""
    img = new_canvas((236, 150, 90), (120, 60, 90))
    circle(img, 300, 330, 90, (252, 226, 150))
    circle(img, 140, 760, 420, (70, 90, 60))
    circle(img, 760, 820, 460, (50, 70, 50))
    save_jpeg(img, out / "look-dusk.jpg")


def mask_picture(out: Path) -> None:
    """Save `look-mask.png`: a grey ImageDissolve mask, white at the
    centre and black at the corners, so the new picture opens out from
    the middle with a soft edge."""
    from PIL import Image

    width, height = MASK_SIZE
    img = Image.new("L", MASK_SIZE)
    far = (width // 2) ** 2 + (height // 2) ** 2
    for y in range(height):
        for x in range(width):
            near = (x - width // 2) ** 2 + (y - height // 2) ** 2
            img.putpixel((x, y), 255 - 255 * near // far)
    save_png(img, out / "look-mask.png")


def section_motion(out: Path) -> list[dict]:
    """Phase 65's presentation (docs/plan.md Phase 65 item 13): a sprite
    over a playing video (`layers` on a video item), a push-in over three
    lines (`motion`), a shake on a line with no picture change (`shake`),
    and four of Ren'Py's other transitions: a wipe, an iris, an image
    dissolve with a mask picture and a pixellation. It sits between the
    layered picture and the chat, so the items the scenarios read beside
    look-fade, look-layers, look-band and floor-title keep their
    neighbours."""
    def snow(n: int):
        """A frame of the video under the sprite: snow falling past a
        window at night, one second that loops without a jump."""
        img = new_canvas((16, 22, 40), (44, 52, 78))
        rect(img, 120, 90, 420, 400, (70, 84, 118))
        for flake in range(24):
            x = (flake * 151) % WIDTH
            y = (flake * 97 + n * HEIGHT // VIDEO_FPS) % HEIGHT
            circle(img, x, y, 4 + flake % 3, (226, 232, 244))
        return img

    mp4 = out / "look-video.mp4"
    duration = encode(mp4, (snow(n) for n in range(VIDEO_FPS)))
    save_jpeg(snow(0), out / "look-video.poster.jpg")
    street_picture(out)
    dusk_picture(out)
    mask_picture(out)
    return [
        {"id": "look-video-sprite", "type": "video",
         "file": "look-video.mp4", "poster": "look-video.poster.jpg",
         "durationSeconds": duration,
         "layers": [{"file": "layer-theo.png", "x": 630, "y": 150,
                     "width": 180, "height": 390}],
         "speaker": "Theo",
         "text": "A picture over a video: I am a layer drawn over the "
                 "playing video, as over a still."},
        {"id": "look-push", "type": "image", "file": "look-street.jpg",
         "motion": {"tracks": {"zoom": {"from": 1, "steps": [
             {"to": 1.2, "seconds": 12, "ease": "linear"}]}}},
         "text": "Motion: a slow push-in. The picture zooms on while this "
                 "line and the next two are read, and never holds up the "
                 "text."},
        {"id": "look-push-2", "type": "text",
         "text": "Each moving property is a track, as in Ren'Py's ATL: "
                 "here the zoom, from 1 to 1.2 over 12 seconds."},
        {"id": "look-push-3", "type": "text",
         "text": "Reading on keeps one clock across these lines; the wheel "
                 "back starts it again. Reduced motion shows its end."},
        {"id": "look-shake", "type": "text",
         "shake": {"axis": "x", "amplitude": 12, "seconds": 0.275,
                   "period": 0.1},
         "text": "A shake, Ren'Py's hpunch: the picture jumps as this line "
                 "comes in, while the text band stays still."},
        {"id": "look-wipe", "type": "image", "file": "look-dusk.jpg",
         "transition": {"kind": "wipe", "direction": "right",
                        "seconds": 1},
         "text": "A wipe: an edge moving right uncovers the new picture, "
                 "Ren'Py's wiperight."},
        {"id": "look-iris", "type": "image", "file": "look-street.jpg",
         "transition": {"kind": "iris", "direction": "out", "seconds": 1},
         "text": "An iris: the new picture opens out from the middle, "
                 "Ren'Py's irisout."},
        {"id": "look-sweep", "type": "image", "file": "look-dusk.jpg",
         "transition": {"kind": "imageDissolve", "mask": "look-mask.png",
                        "seconds": 1.5, "ramp": 64},
         "text": "An image dissolve: a grey mask picture says where the new "
                 "picture comes in first, white before black."},
        {"id": "look-pixellate", "type": "image", "file": "look-street.jpg",
         "transition": {"kind": "pixellate", "seconds": 1, "steps": 5},
         "text": "A pixellation: the old picture breaks into blocks, and "
                 "the new one comes back out of them."},
    ]


def lamp_picture(out: Path) -> None:
    """Save `pace-lamp.jpg`: a room lit by one lamp, the timed item's
    picture."""
    img = new_canvas((44, 30, 24), (92, 62, 40))
    rect(img, 0, 420, WIDTH, HEIGHT, (60, 40, 30))
    rect(img, 466, 250, 494, 420, (40, 30, 24))
    circle(img, 480, 230, 90, (250, 214, 130))
    circle(img, 480, 230, 50, (255, 242, 196))
    save_jpeg(img, out / "pace-lamp.jpg")


# The flip-book's ball, one height per frame: it drops and bounces once.
FLIP_HEIGHTS = (60, 180, 330, 420, 300, 230, 300, 420)
FLIP_FPS = 10


def flip_frames(out: Path) -> list[str]:
    """Save the flip-book's frames, `pace-flip.fNNN.jpg`: a ball falling,
    bouncing and landing, as a game draws one picture per frame."""
    names = []
    for n, y in enumerate(FLIP_HEIGHTS):
        img = new_canvas((180, 210, 236), (236, 240, 244))
        rect(img, 0, 450, WIDTH, HEIGHT, (120, 110, 100))
        circle(img, 300 + 50 * n, y, 30, (200, 70, 60))
        name = f"pace-flip.f{n:03d}.jpg"
        save_jpeg(img, out / name)
        names.append(name)
    return names


def section_pace(out: Path) -> list[dict]:
    """Phase 66's pace (docs/plan.md Phase 66 item 8): items that move on
    by themselves, where a Ren'Py game moves on with no click. A picture
    held 2 seconds with no line (`moveOn` a number, a timed `pause`), a
    flip-book played once that moves on when its frames end (`moveOn:
    "media"`), and a line shown in parts by its pause tags (`{w}`,
    `{w=N}`, `{p}`). Then Phase 67's shake after a dissolve (docs/plan.md
    Phase 67 item 12): the lamp-lit room dissolves in again and shakes
    once its dissolve ends (`shake.delay` the dissolve's seconds), as
    Ren'Py's `with vpunch` after a `with dissolve` does. It follows the
    motion section's last item, so the items the scenarios read beside
    look-fade, look-layers, look-band and floor-title keep their
    neighbours."""
    lamp_picture(out)
    frames = flip_frames(out)
    return [
        {"id": "pace-timed", "type": "image", "file": "pace-lamp.jpg",
         "transition": {"kind": "dissolve", "seconds": 0.5},
         "moveOn": 2.5},
        {"id": "pace-timed-2", "type": "text",
         "text": "That picture moved on by itself, as a game's timed pause "
                 "does. Space ends one early; the wheel passes over it."},
        {"id": "pace-flip", "type": "animation", "frames": frames,
         "fps": FLIP_FPS, "loopCount": 1, "holdLastFrame": True,
         "moveOn": "media"},
        {"id": "pace-flip-2", "type": "text",
         "text": "A flip-book: its pictures played once and moved on by "
                 "themselves. This line waits over the last one."},
        {"id": "pace-parts", "type": "text",
         "text": "A line in parts.{w} Space shows the next part,{w=1.5} "
                 "and this one came by itself.{p}The rest of the line, on a "
                 "line of its own."},
        {"id": "pace-shake", "type": "image", "file": "pace-lamp.jpg",
         "transition": {"kind": "dissolve", "seconds": 0.5},
         "shake": {"axis": "y", "amplitude": 10, "seconds": 0.275,
                   "period": 0.1, "delay": 0.5},
         "text": "The room dissolved in, and only then did it shake: a "
                 "shake can wait for its dissolve to end."},
    ]


FLOOR_SECONDS_COLORS = [
    ((14, 38, 30), (66, 106, 78)),
    ((38, 20, 48), (88, 52, 102)),
    ((40, 18, 20), (104, 52, 46)),
    ((16, 32, 54), (54, 84, 126)),
    ((46, 40, 14), (112, 100, 40)),
    ((22, 20, 44), (64, 62, 112)),
]
FLOOR_MIN_PLAY = 4.5


def section_floor(out: Path) -> list[dict]:
    """`minPlaySeconds` under a chain of deliberately short lines (each hold
    is the minimum, so only the floor can explain the wait in auto mode)."""
    frames_total = VIDEO_FPS * 6

    def frame(n: int):
        second = min((n * 6) // frames_total, 5)
        top, bottom = FLOOR_SECONDS_COLORS[second]
        img = new_canvas(top, bottom)
        x = 100 + (n * (WIDTH - 200)) // (frames_total - 1)
        circle(img, x, HEIGHT // 2 + 60, 36, (232, 200, 120))
        return img

    mp4 = out / "floor-clip.mp4"
    duration = encode(mp4, (frame(n) for n in range(frames_total)))
    save_jpeg(frame(0), out / "floor-clip.poster.jpg")
    return [
        card(out, "floor-title",
             "Next: a clip with a minimum play time of 4.5 s. In auto mode "
             "its three short lines read fast, then the last waits for the "
             "clip. Space and tab never wait."),
        {"id": "floor-clip", "type": "video", "file": "floor-clip.mp4",
         "poster": "floor-clip.poster.jpg", "durationSeconds": duration,
         "minPlaySeconds": FLOOR_MIN_PLAY, "text": "Short line one."},
        {"id": "floor-2", "type": "text", "text": "Short line two."},
        {"id": "floor-3", "type": "text", "text": "Line three waits."},
    ]


def section_branches(out: Path) -> tuple[list[dict], list[dict]]:
    """An outer decision with a continuing route (containing a nested
    continuing/return pair), an ending route and a second ending route
    (containing two doors, a pure choice with a between-only span, the
    red door's confirmation going back to them), then aftermath."""

    scene(out, "branch-lead", (70, 58, 96), (196, 178, 150),
          ("r", (320, 170, 640, 390), (250, 236, 208)),
          ("r", (452, 260, 508, 390), (120, 96, 70)))
    scene(out, "branch-decide", (40, 52, 82), (150, 130, 92),
          ("c", (WIDTH // 2, 280, 120), (232, 204, 150)),
          ("r", (380, 280, 580, 430), (90, 70, 56)))
    scene(out, "route1-start", (58, 70, 48), (178, 190, 150),
          ("r", (250, 240, 710, 300), (226, 214, 190)),
          ("r", (430, 210, 530, 240), (250, 244, 226)))
    scene(out, "route2-start", (52, 40, 40), (158, 120, 108),
          ("r", (0, 380, WIDTH, HEIGHT), (60, 46, 44)),
          ("c", (480, 200, 60), (244, 226, 198)))
    scene(out, "route3-start", (44, 36, 60), (150, 136, 170),
          ("r", (300, 140, 440, 460), (150, 40, 40)),
          ("r", (520, 140, 660, 460), (40, 70, 150)))
    scene(out, "door-red", (90, 30, 34), (196, 120, 96),
          ("r", (400, 120, 560, 470), (150, 40, 40)),
          ("c", (535, 300, 10), (236, 210, 140)))
    scene(out, "door-blue", (26, 40, 86), (110, 150, 196),
          ("r", (400, 120, 560, 470), (40, 70, 150)),
          ("c", (425, 300, 10), (236, 210, 140)))
    door_picture(out, "door-red-row", (90, 30, 34), (196, 120, 96),
                 (150, 40, 40), 250)
    door_picture(out, "door-blue-row", (26, 40, 86), (110, 150, 196),
                 (40, 70, 150), 110)
    scene(out, "after-start", (90, 96, 130), (210, 204, 178),
          ("c", (700, 130, 64), (254, 246, 214)),
          ("r", (0, 420, WIDTH, HEIGHT), (96, 108, 92)))

    items = [
        card(out, "branch-title",
             "Next: a decision. Route 1 continues the story and holds a "
             "nested decision; Routes 2 and 3 are endings. After a route "
             "ends you can pick another."),
        {"id": "branch-lead", "type": "image", "file": "branch-lead.jpg",
         "text": "Shared lead-in: every route starts after this. The decision "
                 "opens when you press Space here."},
        {"id": "branch-decide", "type": "image", "file": "branch-decide.jpg"},
        {"id": "route1-start", "type": "image", "file": "route1-start.jpg",
         "speaker": "Mei",
         "text": "Route 1, first line. A nested decision opens after the next "
                 "line."},
        {"id": "route1-nest", "type": "text", "speaker": "Theo",
         "text": "Route 1, second line: the nested decision hangs off this "
                 "one."},
        {"id": "nest-continue", "type": "text",
         "text": "Nested 1a: when it ends, Route 1 carries on."},
        # A card that does not carry on (docs/content-format.md,
        # "carries"): route1-end, past the join, shows the picture from
        # before it on the reader's path, route1-start's.
        card(out, "nest-card",
             "A card closing 1a, marked carries: false: the line after it "
             "goes back to Route 1's picture.") | {"carries": False},
        {"id": "nest-return", "type": "text",
         "text": "Nested 1b: when it ends, the nested decision is offered "
                 "again."},
        {"id": "route1-end", "type": "text",
         "text": "Route 1 again, after the nested decision. Its end leads to "
                 "the shared ending section."},
        {"id": "route2-start", "type": "image", "file": "route2-start.jpg",
         "speaker": "Mei",
         "text": "Route 2: a separate path that does not rejoin the story."},
        {"id": "route2-end", "type": "text",
         "text": "Route 2 ends here: this is an ending. Space offers the "
                 "routes again."},
        {"id": "route3-start", "type": "image", "file": "route3-start.jpg",
         "speaker": "Theo",
         "text": "Route 3: two doors, to open in either order."},
        # Route 3's doors (docs/plan.md Phase 63 item 12): a pure choice
        # whose routes go on to a between-only span, the red route opening
        # with a confirmation whose second route goes back to the doors.
        {"id": "door-red", "type": "image", "file": "door-red.jpg",
         "text": "The red door. A confirmation opens after this line."},
        {"id": "red-go", "type": "text",
         "text": "Go on: you step into the red room, and the route carries "
                 "on."},
        {"id": "red-back", "type": "text",
         "text": "Choose again: this route goes back to the two doors "
                 "(returnTo)."},
        {"id": "red-end", "type": "text",
         "text": "The red room, done. If the blue door is unread, the "
                 "interlude plays next."},
        {"id": "door-blue", "type": "image", "file": "door-blue.jpg",
         "text": "The blue door: one line, then the interlude, or the end of "
                 "Route 3 once both doors are read."},
        card(out, "door-interlude",
             "Interlude: it plays between the two doors, never after the "
             "second (a between-only span)."),
        {"id": "route3-end", "type": "text",
         "text": "Route 3 ends here, both doors read: another ending."},
        {"id": "after-start", "type": "image", "file": "after-start.jpg",
         "text": "Shared aftermath: reached by finishing Route 1. Return to "
                 "main route jumps here once Route 1 is done."},
        {"id": "after-end", "type": "text",
         "text": "The end. Also try: u for unseen content, e for the end of "
                 "what you have read, b and t for bookmarks, Esc for the keys "
                 "and settings, a for auto-play, tab to skip what you have "
                 "read."},
    ]
    branches = [
        {
            "id": "nested", "after": "route1-nest",
            "prompt": "Nested decision inside Route 1:",
            "routes": [
                {"id": "nest-a", "label": "1a: carries on with Route 1",
                 "start": "nest-continue", "end": "nest-card"},
                {"id": "nest-b", "label": "1b: comes back to this decision",
                 "start": "nest-return", "end": "nest-return",
                 "result": "return"},
            ],
            "continuingRoute": "nest-a", "continueAt": "route1-end",
        },
        {
            "id": "outer", "after": "branch-decide",
            "prompt": "Demo decision: which route?",
            "routes": [
                # Each row shows a picture of where it leads (a route's
                 # `picture`, drawn beside its label).
                {"id": "route1", "label": "Route 1: continues the story",
                 "start": "route1-start", "end": "route1-end",
                 "result": "return", "picture": "route1-start.jpg"},
                {"id": "route2", "label": "Route 2: an ending",
                 "start": "route2-start", "end": "route2-end",
                 "result": "ending", "picture": "route2-start.jpg"},
                {"id": "route3", "label": "Route 3: two doors, an ending",
                 "start": "route3-start", "end": "route3-end",
                 "result": "ending", "picture": "route3-start.jpg"},
            ],
            "continuingRoute": "route1", "continueAt": "after-start",
        },
        {
            "id": "red-confirm", "after": "door-red",
            "prompt": "Open the red door?",
            "routes": [
                {"id": "red-go", "label": "Go on", "start": "red-go",
                 "end": "red-go"},
                # Back to the doors' choice screen (docs/content-format.md,
                # "returnTo"), holding only its choice's text, so marked
                # `filler`: Play all routes never takes it.
                {"id": "red-back", "label": "Choose again",
                 "start": "red-back", "end": "red-back", "result": "return",
                 "returnTo": "doors", "filler": True},
            ],
            "continuingRoute": "red-go", "continueAt": "red-end",
        },
        {
            # A pure choice (no continuing route): both doors play, in the
            # reader's order, then Route 3 goes on at route3-end.
            "id": "doors", "after": "route3-start",
            "prompt": "Route 3: which door first?",
            # Portrait pictures: the doors stand side by side, each
            # label under its door (the outer decision's are rows).
            "routes": [
                {"id": "red", "label": "The red door", "start": "door-red",
                 "end": "red-end", "result": "ending", "then": "interlude",
                 "picture": "door-red-row.jpg"},
                {"id": "blue", "label": "The blue door", "start": "door-blue",
                 "end": "door-blue", "result": "ending",
                 "then": "interlude", "picture": "door-blue-row.jpg"},
            ],
            # Played between one door and the next, never after the last
            # (docs/content-format.md, "between").
            "shared": [{"id": "interlude", "start": "door-interlude",
                        "end": "door-interlude", "result": "ending",
                        "between": True}],
        },
    ]
    return items, branches


# The tour's chapters (docs/content-format.md, "Chapters"): bookmarks at
# any item, the first at the intro card; Route 3 has its own (a heading on
# its line of the branch map), and the aftermath after it, so the Esc
# screen's chapter line, the last chapter at or before the item in story
# order, names the aftermath, not Route 3, past Route 3.
CHAPTERS = [
    {"id": "ch-lines", "label": "Lines and pictures", "start": "intro-title"},
    {"id": "ch-video", "label": "Video", "start": "video-chain"},
    {"id": "ch-look", "label": "Presentation", "start": "look-dissolve"},
    {"id": "ch-decisions", "label": "Decisions", "start": "branch-title"},
    {"id": "ch-doors", "label": "Route 3: two doors", "start": "route3-start"},
    {"id": "ch-after", "label": "Aftermath", "start": "after-start"},
]


# --------------------------------------------------------------------------
# Check: tools/validate_content.py, plus what only the demo promises
# --------------------------------------------------------------------------


def image_paths(item: dict) -> list[str]:
    """The image files an item references (a video's `file` is not one)."""
    if item["type"] == "image":
        return [item["file"]]
    if item["type"] == "animation":
        return item["frames"]
    if item["type"] == "video":
        return [item["poster"]]
    return []


def image_size_problems(out: Path, items: list[dict]) -> list[str]:
    """Every image is WIDTH x HEIGHT, the manifest's size; the content
    format allows any size, so the validator does not check this. A missing
    file is the validator's problem."""
    from PIL import Image

    problems: list[str] = []
    for item in items:
        for name in image_paths(item):
            if not (out / name).is_file():
                continue
            with Image.open(out / name) as im:
                if im.size != (WIDTH, HEIGHT):
                    problems.append(f"{name}: is {im.width}x{im.height}, "
                                    f"expected {WIDTH}x{HEIGHT}")
    return problems


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------


def reset_dir(out: Path) -> None:
    """Delete and recreate `out`. The demo is flat, so a folder that holds
    a subfolder is not a demo build: refuse to delete it."""
    if out.is_dir():
        if any(p.is_dir() for p in out.iterdir()):
            sys.exit(f"{out}: holds subfolders, so it is not a demo build; "
                     "not deleting it")
        shutil.rmtree(out)
    out.mkdir(parents=True)


def write_manifest(out: Path, manifest: dict) -> None:
    """Write manifest.json and its manifest.js shim."""
    manifest_text = json.dumps(manifest, indent=2, ensure_ascii=True)
    (out / "manifest.json").write_text(manifest_text + "\n",
                                       encoding="utf-8")
    (out / "manifest.js").write_text(
        validate_content.SHIM_PREFIX + manifest_text + ";\n",
        encoding="utf-8")


def folder_problems(out: Path, items: list[dict]) -> list[str]:
    """The validator's problems plus any image not WIDTH x HEIGHT."""
    return (validate_content.validate_folder(out)
            + image_size_problems(out, items))


def warning_problems(manifest: dict, out: Path) -> list[str]:
    """The validator's warnings but the translation ones (the demo has no
    language files; build_lang_demo checks its own): the demo means to
    raise none."""
    return (validate_content.reach_warnings(manifest)
            + validate_content.backdrop_warnings(manifest)
            + validate_content.audio_warnings(manifest, out)
            + validate_content.voice_warnings(manifest)
            + validate_content.character_warnings(manifest)
            + validate_content.text_tag_warnings(manifest, out))


def report(out: Path, problems: list[str]) -> None:
    """Exit 1 with one line per problem, else say what was written."""
    if problems:
        for problem in problems:
            print(f"schema check FAIL: {problem}", file=sys.stderr)
        sys.exit(1)

    names = sorted(p.name for p in out.iterdir())
    print(f"wrote {len(names)} files to {out}")
    print("schema check OK")


def demo_manifest(out: Path) -> dict:
    """Draw and encode every section's media into `out` and return the
    demo's manifest; fixtures/build_lang_demo.py builds on it."""
    items: list[dict] = []
    items += section_intro(out)
    items += section_text(out)
    items += section_animation(out)
    items += section_video_chain(out)
    items += section_loops(out)
    items += section_ranges(out)
    items += section_presentation(out)
    layers_and_boxes = section_layers_and_boxes(out)
    items += layers_and_boxes[:1]
    items += section_motion(out)
    items += section_pace(out)
    items += layers_and_boxes[1:]
    items += section_floor(out)
    branch_items, branches = section_branches(out)
    items += branch_items
    manifest = {
        "schemaVersion": 1,
        # The demo's identity for saved progress (docs/plan.md Phase 21):
        # moving or renaming the folder keeps the reader's place.
        "storyId": "kinetic-demo",
        # The game's name atop the Esc help screen and as the page title
        # (docs/plan.md Phase 21, Game name on the Esc screen).
        "title": "Kinetic demo",
        "width": WIDTH,
        "height": HEIGHT,
        "characters": CHARACTERS,
        "boxes": {"phone": phone_box()},
        "items": items,
        "branches": branches,
        "chapters": CHAPTERS,
    }
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate the Kinetic feature demo content folder.")
    parser.add_argument("--out", type=Path, default=DEMO_DIR,
                        help="folder to delete and recreate "
                             f"(default: {DEMO_DIR})")
    out = parser.parse_args().out
    reset_dir(out)
    manifest = demo_manifest(out)
    write_manifest(out, manifest)
    report(out, folder_problems(out, manifest["items"])
           + warning_problems(manifest, out))


if __name__ == "__main__":
    main()
