#!/usr/bin/env python3
"""Generate fixtures/renpy_demo/game/data assets (tiny, deterministic).

Usage (from the repo root):

    .venv/bin/python fixtures/renpy_demo/generate_assets.py

PNGs are drawn with integer arithmetic in Pillow (no fonts). The photo-like
texture adds a dither from random.Random(fixed seed) - still fully
deterministic. The mp4s are encoded from raw frames piped to ffmpeg with
bitexact flags and -threads 1 and no metadata, so bytes and duration are
deterministic for a given ffmpeg build: `clip.mp4` has no audio stream
(`-an`), `talk.mp4` has an audible MP3 soundtrack. ffmpeg must be on PATH.

The sound (docs/plan.md Phase 47, item 9) is one mono file per role, each
a distinct tone made by ffmpeg's lavfi sources: music `audio/theme.mp3`
(440 Hz, 2 s), the ambience loop `audio/rain.webm` (Vorbis pink noise,
1 s), the one-shot `audio/door.wav` (880 Hz, 0.3 s, 8-bit PCM), the voice
line `voice/viktor-01.mp3` (330 Hz, 1.5 s) and the movie's soundtrack
(660 Hz). Every format here ships byte-identical, and the movie's MP3
stream is copied out as raw frames, so the converted bytes and decoded
durations do not depend on the converter's ffmpeg version.

Deliberate mislabels exercise content sniffing (docs/plan.md Phase 10:
corpus files lie): `mislabeled.png` holds BMP bytes and `mislabeled.jpg`
holds PNG bytes. `photo-noise.png` is a 256x256 photo-like texture where
lossless JPEG XL beats PNG; `anim.gif` is an animated image that must stay
byte-identical (never re-encoded). `candle-1.png` to `candle-3.png` are
the frames of the script's ATL frame list (`image candle:`), a few
hundred bytes each. `tl/de/data/bg-room.png` is a
per-language replacement of `bg-room.png` (Ren'Py's `game/tl/<language>/`
file replacement), which the converter ships into the German language
file.

The day's scenes (docs/plan.md Phase 61 item 16) add three files:
`audio/chime.wav` (1320 Hz, 0.25 s, 8-bit PCM), the queued bell, used
nowhere else; and the screen choice's two picture buttons,
`images/walk_lake.png` and `images/walk_woods.png` (96x54, a few colours,
under 1 KB each), found by the bare names the screen writes. German
players get their own lake button, `tl/de/walk_lake.png`, the form of
replacement Ren'Py finds by that bare name.

The next day (docs/plan.md Phase 63 item 12) adds the market's two image
buttons, `images/stall_fish.png` and `images/stall_flowers.png`: canvases
the game's full size, transparent but for one stall each, which the
converter ships trimmed to their visible pixels. And the auto-voice files
(`config.auto_voice = "voice/{id}.ogg"`): Opus tones in Ogg (a Vorbis
setup header alone is about 3 KB), named by the translation identifier of
three lines (`VOICED`; Ren'Py's identifier is the label and the first 8
hex digits of the MD5 of the line's code), and a German recording of the
first under `tl/de/voice/`. The Ogg muxer's stream serial number is fixed
by the bitexact flags.

The evening (docs/plan.md Phase 64 item 15) adds pictures only, each a
few hundred bytes of flat colour on a transparent canvas: two figures
shown as sprites at the left and right (`data/fig-ana.png`,
`data/fig-dmitri.png`, 60x120), the cat's `layeredimage` parts on 80x60
canvases (`data/cat-body.png` and its eyes open and shut), the phone the
chat is read on (`data/phone.png`, 100x170, a dark frame round a pale
screen) and the chat's two bubbles (`gui/phone/bubble-in.png` and
`bubble-out.png`, 24x24 rounded squares the statement hook's box draws
nine-slice). `--evening` makes them alone, leaving the other files as
they are:

    .venv/bin/python fixtures/renpy_demo/generate_assets.py --evening

The film night (docs/plan.md Phase 65 item 13) adds pictures and one
sound, each a few hundred bytes: a street at night for the push-in
and the Ken Burns pan (`data/street.png`, the stage's size, houses
and lit windows, so the motion shows); the note pinned to the door
(`data/note.png`, 120x80, opaque, smaller than the stage) and German
readers' own note (`tl/de/data/note.png`, a translated sprite); a
firefly's two frames (`data/firefly-1.png` and `-2.png`, 24x24 on a
transparent canvas) for the frame list shown in the yard's corner; the
grey mask of the `ImageDissolve` (`data/mask-sweep.png`, 160x90, a
diagonal sweep from white to black); and the firefly's tick
(`audio/tick.wav`, 1760 Hz, 0.06 s, 8-bit PCM), the sound at one of its
frames. The film behind the sprites is `data/clip.mp4` again, as a
looping `Movie` image. `--film-night` makes them alone:

    .venv/bin/python fixtures/renpy_demo/generate_assets.py --film-night

The late night (docs/plan.md Phase 66 item 8) adds the three frames of
a flip-book drawn in label flow (`show`, `pause`, `hide` of each):
`data/clock-1.png` to `-3.png`, the hall clock, opaque and the stage's
size so each covers the room it is drawn over, its hand at three
places, four palette colours, a few hundred bytes each. Its tick at the
second frame is `audio/tick.wav` again. `--late-night` makes them
alone:

    .venv/bin/python fixtures/renpy_demo/generate_assets.py --late-night

The small hours (docs/plan.md Phase 67 item 12) add the game's own
black picture, `data/dark.png`: every pixel opaque black, the stage's
size, as a game's black picture is (Ren'Py's `black` is a colour, not a
file), a few dozen bytes; and the back yard at night the small hours
zoom in on and shake (`data/yard.png`, item 12b, the stage's size, a
shed, a tree and a picket fence with a gate, so the motion shows), a
few hundred bytes. `--small-hours` makes them alone:

    .venv/bin/python fixtures/renpy_demo/generate_assets.py --small-hours
"""

from __future__ import annotations

import hashlib
import math
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

GAME_DIR = Path(__file__).resolve().parent / "game"
DATA_DIR = GAME_DIR / "data"
WIDTH, HEIGHT = 320, 180
FPS = 10
SECONDS = 1
RATE = 22050
MP3 = ["-c:a", "libmp3lame", "-b:a", "24k"]
BITEXACT = ["-fflags", "+bitexact", "-flags", "+bitexact",
            "-map_metadata", "-1"]


def gradient(name: str, top: tuple[int, int, int],
             bottom: tuple[int, int, int], folder: Path = DATA_DIR) -> None:
    img = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        r = (top[0] * (HEIGHT - y) + bottom[0] * y) // HEIGHT
        g = (top[1] * (HEIGHT - y) + bottom[1] * y) // HEIGHT
        b = (top[2] * (HEIGHT - y) + bottom[2] * y) // HEIGHT
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b))
    folder.mkdir(parents=True, exist_ok=True)
    img.save(folder / name, format="PNG", optimize=True)


def movie(name: str, frames: bytes, sound: list[str]) -> None:
    """H.264 MP4 from raw RGB frames; `sound` adds the audio input and
    codec, or is ``["-an"]``."""
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo",
         "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
         "-i", "-", *sound, "-c:v", "libx264", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", "-g", str(FPS), *BITEXACT,
         "-threads", "1", "-movflags", "+faststart",
         str(DATA_DIR / name)],
        input=frames, check=True)


def clip() -> None:
    frames = bytearray()
    for f in range(FPS * SECONDS):
        for y in range(HEIGHT):
            for x in range(WIDTH):
                band = ((x * 8 // WIDTH) + f) % 8 < 4
                frames.extend((60 + 20 * f, 40, 120 + 30 * band)
                              if y % 3 else (30, 30, 90))
    movie("clip.mp4", bytes(frames), ["-an"])


def talk() -> None:
    """A warm striped picture with a 660 Hz soundtrack, cut to the
    picture's 1 s (``-shortest``)."""
    frames = bytearray()
    for f in range(FPS * SECONDS):
        for y in range(HEIGHT):
            for x in range(WIDTH):
                band = ((x * 8 // WIDTH) + f) % 8 < 4
                frames.extend((200 - 10 * f, 120, 40 + 60 * band)
                              if y % 4 else (90, 40, 20))
    movie("talk.mp4", bytes(frames),
          ["-f", "lavfi", "-i", f"sine=frequency=660:sample_rate={RATE}"
           ":duration=1.2", "-map", "0:v", "-map", "1:a", *MP3, "-ac", "1",
           "-shortest"])


def tone(rel: str, source: str, codec: list[str]) -> None:
    """A mono audio file under game/ from an ffmpeg lavfi `source`."""
    out = GAME_DIR / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", source,
         "-ac", "1", *codec, *BITEXACT, "-threads", "1", str(out)],
        check=True)


def sounds() -> None:
    tone("audio/theme.mp3",
         f"sine=frequency=440:sample_rate={RATE}:duration=2", MP3)
    tone("audio/rain.webm",
         "anoisesrc=color=pink:amplitude=0.1:sample_rate=11025:duration=1"
         ":seed=7", ["-c:a", "libvorbis", "-q:a", "0"])
    tone("audio/door.wav",
         "sine=frequency=880:sample_rate=11025:duration=0.3",
         ["-c:a", "pcm_u8"])
    tone("voice/viktor-01.mp3",
         f"sine=frequency=330:sample_rate={RATE}:duration=1.5", MP3)


def mislabeled() -> None:
    """BMP bytes under a .png name; PNG bytes under a .jpg name."""
    img = Image.new("RGB", (48, 36))
    draw = ImageDraw.Draw(img)
    for y in range(36):
        draw.line([(0, y), (48, y)],
                  fill=(200 - 4 * y, 90 + 2 * y, 40 + 5 * y))
    img.save(DATA_DIR / "mislabeled.png", format="BMP")
    img.convert("P", palette=Image.ADAPTIVE, colors=24).save(
        DATA_DIR / "mislabeled.jpg", format="PNG", optimize=True)


def photo_noise() -> None:
    """256x256 photo-like texture: ring/sine/checker fields plus dither.

    The dither comes from random.Random(fixed seed). Lossless JXL beats
    PNG on this content by ~12 percent (about 107 KB vs 121 KB with
    cjxl -d 0); pure uniform noise would not, so the dither rides smooth
    channels rather than replacing them.
    """
    rnd = random.Random(20251101)
    size = 256
    data = bytearray()
    for y in range(size):
        for x in range(size):
            ring = 127 + 120 * (((x - 128) ** 2 + (y - 128) ** 2) ** 0.5
                                / 32 % 2)
            data += bytes([
                max(0, min(255, int(ring + 40 * math.sin(x / 17.3 + y / 9.1))
                           + rnd.randrange(-9, 10))),
                max(0, min(255, int(ring * 0.6
                                    + 60 * math.sin(x / 7.7 + y / 13.3))
                           + rnd.randrange(-9, 10))),
                max(0, min(255, int(127 + 90 * math.sin((x + y) / 11.7)
                                    + 30 * ((x // 32 + y // 32) % 2))
                           + rnd.randrange(-9, 10))),
            ])
    Image.frombytes("RGB", (size, size), bytes(data)).save(
        DATA_DIR / "photo-noise.png", format="PNG", optimize=True)


def tiny_gif() -> None:
    """Two-frame animated GIF: compatible AND animated => always preserved.

    Frames go through distinct RGB sources converted to P: two plain
    P-mode solids collapse to one frame in the GIF encoder.
    """
    f1 = Image.new("RGB", (16, 9), (220, 60, 40)).convert(
        "P", palette=Image.ADAPTIVE)
    f2 = Image.new("RGB", (16, 9), (40, 200, 90)).convert(
        "P", palette=Image.ADAPTIVE)
    f1.save(DATA_DIR / "anim.gif", save_all=True, append_images=[f2],
            duration=200, loop=0)


def candle() -> None:
    """Three frames of a candle flame for the script's ATL frame list
    (`image candle:`, Phase 60 item 9): one dark room, the flame drawn
    at three heights. Few colours, so each PNG stays well under 1 KB."""
    for n, height in enumerate((26, 40, 32), start=1):
        img = Image.new("P", (WIDTH, HEIGHT))
        img.putpalette([12, 10, 20, 90, 70, 50, 250, 190, 60, 255, 240, 170])
        draw = ImageDraw.Draw(img)
        draw.rectangle([150, 120, 170, 170], fill=1)
        draw.ellipse([148, 118 - height, 172, 122], fill=2)
        draw.ellipse([155, 120 - height // 2, 165, 121], fill=3)
        img.save(DATA_DIR / f"candle-{n}.png", format="PNG", optimize=True)


def button(path: Path, sky: tuple[int, int, int],
           ground: tuple[int, int, int], shape: str) -> None:
    """A 96x54 picture button: sky, ground and one shape (a lake's
    ellipse or a row of pine trees), four palette colours."""
    img = Image.new("P", (96, 54))
    img.putpalette([*sky, *ground, 230, 236, 240, 30, 60, 40])
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 30, 95, 53], fill=1)
    if shape == "lake":
        draw.ellipse([18, 34, 78, 50], fill=2)
    else:
        for x in range(8, 96, 20):
            draw.polygon([(x, 44), (x + 8, 14), (x + 16, 44)], fill=3)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG", optimize=True)


def day() -> None:
    """The day's files (Phase 61 item 16): the queued bell and the
    screen choice's buttons, with a German lake button."""
    tone("audio/chime.wav",
         "sine=frequency=1320:sample_rate=11025:duration=0.25",
         ["-c:a", "pcm_u8"])
    button(GAME_DIR / "images" / "walk_lake.png", (120, 170, 220),
           (60, 110, 60), "lake")
    button(GAME_DIR / "images" / "walk_woods.png", (150, 180, 200),
           (70, 90, 50), "woods")
    button(GAME_DIR / "tl" / "de" / "walk_lake.png", (220, 170, 120),
           (110, 90, 50), "lake")


# Auto-voice lines (Phase 63): (label, the line's code as written, tone).
VOICED = [
    ("next_day", 'a "Next morning, the whole street is awake."', 370),
    ("baker", 'd "The baker slides a warm loaf across the counter."', 410),
    ("market", 'g "The market square is loud with voices."', 450),
]


def identifier(label: str, code: str) -> str:
    """Ren'Py's translation identifier of a one-statement block."""
    digest = hashlib.md5((code + "\r\n").encode("utf-8")).hexdigest()[:8]
    return f"{label}_{digest}"


def stall(path: Path, colour: tuple[int, int, int], shape: str) -> None:
    """A full-size transparent canvas holding one market stall: an
    awning over a counter, with a fish or three flowers on top."""
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    left = 40 if shape == "fish" else 190
    draw.rectangle([left, 70, left + 90, 84], fill=(*colour, 255))
    draw.rectangle([left + 6, 84, left + 84, 130], fill=(120, 80, 50, 255))
    if shape == "fish":
        draw.ellipse([left + 22, 92, left + 58, 108],
                     fill=(170, 190, 200, 255))
        draw.polygon([(left + 58, 100), (left + 70, 92), (left + 70, 108)],
                     fill=(170, 190, 200, 255))
    else:
        for n, x in enumerate((left + 24, left + 44, left + 64)):
            draw.line([(x, 94), (x, 112)], fill=(40, 120, 40, 255), width=2)
            draw.ellipse([x - 5, 86 + 2 * n, x + 5, 96 + 2 * n],
                         fill=(240, 210, 40, 255))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG", optimize=True)


def next_day() -> None:
    """The next day's files (Phase 63 item 12): the market's stall
    buttons and the auto-voice files, with one German recording."""
    stall(GAME_DIR / "images" / "stall_fish.png", (60, 110, 170), "fish")
    stall(GAME_DIR / "images" / "stall_flowers.png", (200, 80, 90),
          "flowers")
    opus = ["-c:a", "libopus", "-b:a", "12k"]
    for label, code, hz in VOICED:
        tone(f"voice/{identifier(label, code)}.ogg",
             f"sine=frequency={hz}:sample_rate=48000:duration=0.8", opus)
    label, code, _ = VOICED[0]
    tone(f"tl/de/voice/{identifier(label, code)}.ogg",
         "sine=frequency=390:sample_rate=48000:duration=0.9", opus)


def rgba(size: tuple[int, int]) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def save(img: Image.Image, rel: str) -> None:
    path = GAME_DIR / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG", optimize=True)


def figure(rel: str, coat: tuple[int, int, int],
           hair: tuple[int, int, int]) -> None:
    """A standing figure on a 60x120 canvas: a coat, a face, hair."""
    img, draw = rgba((60, 120))
    draw.polygon([(14, 119), (20, 44), (40, 44), (46, 119)],
                 fill=(*coat, 255))
    draw.ellipse([18, 10, 42, 40], fill=(232, 196, 160, 255))
    draw.chord([16, 6, 44, 34], 180, 360, fill=(*hair, 255))
    save(img, rel)


def cat() -> None:
    """The cat's layered image: a body, and its eyes open or shut, each
    on an 80x60 canvas the same size so the parts line up."""
    img, draw = rgba((80, 60))
    draw.ellipse([10, 26, 70, 58], fill=(60, 56, 54, 255))
    draw.ellipse([22, 8, 50, 34], fill=(60, 56, 54, 255))
    draw.polygon([(24, 14), (26, 2), (34, 10)], fill=(60, 56, 54, 255))
    draw.polygon([(38, 10), (46, 2), (48, 14)], fill=(60, 56, 54, 255))
    save(img, "data/cat-body.png")
    img, draw = rgba((80, 60))
    for x in (29, 39):
        draw.ellipse([x, 17, x + 5, 22], fill=(230, 200, 60, 255))
    save(img, "data/cat-eyes-open.png")
    img, draw = rgba((80, 60))
    for x in (29, 39):
        draw.line([(x, 20), (x + 5, 20)], fill=(20, 18, 18, 255))
    save(img, "data/cat-eyes-shut.png")


def phone() -> None:
    """A phone held up to the screen: a dark frame with rounded
    corners (transparent outside them) around a pale screen."""
    img, draw = rgba((100, 170))
    draw.rounded_rectangle([0, 0, 99, 169], radius=12,
                           fill=(28, 28, 32, 255))
    draw.rectangle([7, 18, 92, 151], fill=(242, 242, 246, 255))
    draw.ellipse([46, 156, 54, 164], fill=(70, 70, 76, 255))
    save(img, "data/phone.png")


def bubble(rel: str, colour: tuple[int, int, int]) -> None:
    """A 24x24 rounded square, drawn nine-slice with 8-pixel borders."""
    img, draw = rgba((24, 24))
    draw.rounded_rectangle([0, 0, 23, 23], radius=7, fill=(*colour, 255))
    save(img, rel)


def evening() -> None:
    """The evening's pictures (Phase 64 item 15): two sprites, the
    cat's layered image, the phone and the chat's bubbles."""
    figure("data/fig-ana.png", (150, 60, 70), (70, 40, 30))
    figure("data/fig-dmitri.png", (50, 80, 130), (30, 30, 34))
    cat()
    phone()
    bubble("gui/phone/bubble-in.png", (226, 226, 232))
    bubble("gui/phone/bubble-out.png", (40, 120, 230))


def note(rel: str, paper: tuple[int, int, int],
         ink: tuple[int, int, int], lines: int) -> None:
    """A note pinned to a door: opaque paper, a pin and a few ruled
    strokes of writing (no fonts), on a 120x80 canvas."""
    img = Image.new("RGB", (120, 80), paper)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 119, 79], outline=(150, 130, 100))
    draw.ellipse([55, 4, 64, 13], fill=(190, 40, 40))
    for n in range(lines):
        y = 24 + 12 * n
        draw.line([(14, y), (104 - 14 * (n % 2), y)], fill=ink, width=2)
    save(img, rel)


def firefly(rel: str, glow: int) -> None:
    """One frame of a firefly: a yellow glow of radius `glow` round a
    dark body, on a 24x24 transparent canvas."""
    img, draw = rgba((24, 24))
    draw.ellipse([12 - glow, 12 - glow, 12 + glow, 12 + glow],
                 fill=(250, 230, 90, 160))
    draw.ellipse([9, 9, 15, 15], fill=(255, 250, 200, 255))
    save(img, rel)


def mask_sweep() -> None:
    """An ImageDissolve mask: grey, white at the top left, black at the
    bottom right, so the new picture sweeps in diagonally."""
    width, height = 160, 90
    img = Image.new("L", (width, height))
    for y in range(height):
        for x in range(width):
            img.putpixel((x, y), 255 - (x * height + y * width) * 255
                         // (2 * width * height))
    save(img, "data/mask-sweep.png")


def street() -> None:
    """A street at night, the stage's size: a sky, a moon, a row of
    houses with lit windows and a road, six palette colours."""
    img = Image.new("P", (WIDTH, HEIGHT))
    img.putpalette([18, 22, 48, 236, 232, 200, 52, 44, 60, 248, 200, 90,
                    40, 40, 44, 90, 84, 96])
    draw = ImageDraw.Draw(img)
    draw.ellipse([250, 18, 280, 48], fill=1)
    for n, x in enumerate(range(0, WIDTH, 64)):
        top = 70 + 14 * (n % 3)
        draw.rectangle([x + 4, top, x + 58, 150], fill=2)
        draw.polygon([(x, top), (x + 31, top - 24), (x + 62, top)], fill=5)
        for wx in (x + 12, x + 36):
            for wy in range(top + 12, 140, 26):
                if (wx + wy + n) % 3:
                    draw.rectangle([wx, wy, wx + 10, wy + 12], fill=3)
    draw.rectangle([0, 150, WIDTH, HEIGHT], fill=4)
    save(img, "data/street.png")


def film_night() -> None:
    """The film night's files (Phase 65 item 13): the note and its German
    copy, the firefly's frames, the mask and the firefly's tick."""
    street()
    note("data/note.png", (240, 232, 200), (60, 60, 90), 4)
    note("tl/de/data/note.png", (210, 232, 240), (90, 40, 40), 3)
    firefly("data/firefly-1.png", 6)
    firefly("data/firefly-2.png", 11)
    mask_sweep()
    tone("audio/tick.wav",
         "sine=frequency=1760:sample_rate=11025:duration=0.06",
         ["-c:a", "pcm_u8"])


def late_night() -> None:
    """The late night's flip-book (Phase 66 item 8): the hall clock,
    opaque and the stage's size, its hand at three places. Integer
    arithmetic only, so the bytes are the same everywhere."""
    hands = ((160, 40), (196, 60), (214, 96))
    for n, (hx, hy) in enumerate(hands, start=1):
        img = Image.new("P", (WIDTH, HEIGHT))
        img.putpalette([34, 24, 20, 120, 80, 44, 236, 226, 196, 20, 18, 16])
        draw = ImageDraw.Draw(img)
        draw.rectangle([110, 10, 210, 179], fill=1)
        draw.ellipse([116, 46, 204, 134], fill=2)
        draw.line([(160, 90), (hx, hy)], fill=3, width=4)
        draw.ellipse([155, 85, 165, 95], fill=3)
        save(img, f"data/clock-{n}.png")


def yard() -> None:
    """The back yard at night, the stage's size (Phase 67 item 12b): a
    sky and a moon, a tree, a shed with a lit window, a picket fence
    with a gate and the grass, six palette colours, so a zoom or a shake
    shows."""
    img = Image.new("P", (WIDTH, HEIGHT))
    img.putpalette([14, 24, 40, 236, 232, 200, 30, 54, 36, 70, 60, 52,
                    150, 140, 120, 248, 200, 90])
    draw = ImageDraw.Draw(img)
    draw.ellipse([36, 16, 62, 42], fill=1)
    draw.rectangle([0, 132, WIDTH, HEIGHT], fill=2)
    draw.rectangle([226, 70, 236, 132], fill=3)
    draw.ellipse([196, 24, 266, 86], fill=2)
    draw.rectangle([92, 84, 170, 132], fill=3)
    draw.polygon([(84, 86), (131, 56), (178, 86)], fill=4)
    draw.rectangle([112, 98, 130, 114], fill=5)
    for x in range(4, WIDTH, 16):
        if not 276 <= x < 308:
            draw.rectangle([x, 112, x + 8, 150], fill=4)
            draw.polygon([(x, 112), (x + 4, 106), (x + 8, 112)], fill=4)
    for y in (120, 140):
        draw.rectangle([0, y, 274, y + 3], fill=4)
    draw.rectangle([280, 108, 304, 150], outline=4, width=3)
    draw.line([(280, 150), (304, 108)], fill=4, width=3)
    save(img, "data/yard.png")


def small_hours() -> None:
    """The small hours' pictures (Phase 67 item 12): the game's black
    picture, opaque black, the stage's size, one palette colour; and the
    back yard (item 12b)."""
    img = Image.new("P", (WIDTH, HEIGHT))
    img.putpalette([0, 0, 0])
    save(img, "data/dark.png")
    yard()


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    gradient("bg-room.png", (40, 60, 90), (10, 14, 24))
    gradient("bg-yard.png", (30, 90, 50), (8, 20, 12))
    # Ren'Py's per-language file replacement: German players see this
    # room instead; the converter ships it into the German language file.
    gradient("bg-room.png", (90, 60, 40), (24, 14, 10),
             GAME_DIR / "tl" / "de" / "data")
    mislabeled()
    photo_noise()
    tiny_gif()
    candle()
    clip()
    talk()
    sounds()
    day()
    next_day()
    evening()
    film_night()
    late_night()
    small_hours()
    for path in sorted(p for p in GAME_DIR.rglob("*")
                       if p.is_file() and p.suffix != ".rpy"):
        print(f"{path.relative_to(GAME_DIR.parent)}: "
              f"{path.stat().st_size} bytes")


if __name__ == "__main__":
    if sys.argv[1:] == ["--evening"]:
        evening()
    elif sys.argv[1:] == ["--film-night"]:
        film_night()
    elif sys.argv[1:] == ["--late-night"]:
        late_night()
    elif sys.argv[1:] == ["--small-hours"]:
        small_hours()
    else:
        main()
