#!/usr/bin/env python3
"""Generate fixtures/island_demo/game/images (small, deterministic).

Usage (from the repo root):

    .venv/bin/python fixtures/island_demo/generate_assets.py

Eleven places, 1280x720, and three figures on transparent canvases, all
flat shapes in a few palette colours drawn with Pillow (no fonts), a few
KB each. The files are committed, so the project converts as it is; run
this after changing a drawing here.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

IMAGES = Path(__file__).resolve().parent / "game" / "images"
SIZE = (1280, 720)

Colour = tuple[int, int, int]

NIGHT: Colour = (22, 28, 52)
DUSK: Colour = (64, 70, 104)
SKY: Colour = (150, 190, 214)
MORNING: Colour = (236, 206, 170)
SEA: Colour = (48, 92, 116)
DARK_SEA: Colour = (18, 40, 62)
FOAM: Colour = (206, 226, 230)
GRASS: Colour = (96, 128, 88)
ROCK: Colour = (92, 92, 98)
WOOD: Colour = (120, 86, 62)
DARK_WOOD: Colour = (70, 50, 42)
WALL: Colour = (214, 196, 168)
WHITE: Colour = (240, 236, 226)
RED: Colour = (176, 72, 62)
LIGHT: Colour = (252, 220, 130)
SKIN: Colour = (232, 196, 160)


def save(img: Image.Image, name: str) -> None:
    IMAGES.mkdir(parents=True, exist_ok=True)
    img.quantize(32, dither=Image.Dither.NONE).save(
        IMAGES / f"{name}.png", format="PNG", optimize=True)


def place(colour: Colour) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", SIZE, colour)
    return img, ImageDraw.Draw(img)


def lighthouse(draw: ImageDraw.ImageDraw, x: int, foot: int, height: int,
               lamp: Colour) -> None:
    """A tapering white tower with two red bands and a lamp room."""
    wide, top = height // 6, foot - height

    def half(y: int) -> float:
        return wide * (0.6 + 0.4 * (y - top) / height)

    draw.polygon([(x - half(top), top), (x + half(top), top),
                  (x + wide, foot), (x - wide, foot)], fill=WHITE)
    for low, high in ((0.2, 0.4), (0.6, 0.8)):
        a, b = round(top + height * low), round(top + height * high)
        draw.polygon([(x - half(a), a), (x + half(a), a),
                      (x + half(b), b), (x - half(b), b)], fill=RED)
    room = round(half(top) * 0.8)
    draw.rectangle([x - room, top - room * 2, x + room, top], fill=lamp)
    draw.polygon([(x - room - 6, top - room * 2), (x, top - room * 3),
                  (x + room + 6, top - room * 2)], fill=RED)


def house(draw: ImageDraw.ImageDraw, x: int, foot: int, colour: Colour,
          window: Colour) -> None:
    draw.rectangle([x, foot - 80, x + 110, foot], fill=colour)
    draw.polygon([(x - 10, foot - 80), (x + 55, foot - 130),
                  (x + 120, foot - 80)], fill=DARK_WOOD)
    draw.rectangle([x + 20, foot - 60, x + 46, foot - 32], fill=window)
    draw.rectangle([x + 68, foot - 60, x + 94, foot - 32], fill=window)


def deck() -> None:
    img, draw = place(SKY)
    draw.rectangle([0, 330, 1280, 720], fill=SEA)
    draw.polygon([(720, 330), (840, 280), (1010, 262), (1160, 330)],
                 fill=GRASS)
    lighthouse(draw, 960, 268, 90, DUSK)
    for x in range(40, 1280, 190):
        draw.rectangle([x, 372, x + 90, 376], fill=FOAM)
    draw.rectangle([0, 560, 1280, 720], fill=WOOD)
    for y in (600, 645, 690):
        draw.rectangle([0, y, 1280, y + 3], fill=DARK_WOOD)
    for x in range(30, 1280, 150):
        draw.rectangle([x, 430, x + 10, 560], fill=WHITE)
    for y in (430, 490):
        draw.rectangle([0, y, 1280, y + 10], fill=WHITE)
    save(img, "deck")


def quay() -> None:
    img, draw = place(MORNING)
    draw.rectangle([0, 300, 1280, 460], fill=GRASS)
    lighthouse(draw, 150, 310, 180, DUSK)
    for n, x in enumerate(range(330, 1200, 150)):
        house(draw, x, 440, (WALL, WHITE, RED)[n % 3], DUSK)
    draw.rectangle([0, 440, 1280, 540], fill=ROCK)
    draw.rectangle([0, 540, 1280, 720], fill=SEA)
    for x in range(60, 1280, 230):
        draw.rectangle([x, 500, x + 26, 580], fill=DARK_WOOD)
    save(img, "quay")


def island() -> None:
    img, draw = place(SEA)
    draw.ellipse([130, 110, 1150, 640], fill=FOAM)
    draw.ellipse([150, 126, 1130, 620], fill=GRASS)
    draw.line([(330, 470), (560, 400), (760, 440), (960, 300)], fill=WALL,
              width=14)
    lighthouse(draw, 980, 300, 130, DUSK)
    house(draw, 270, 500, RED, LIGHT)
    house(draw, 520, 400, WALL, DUSK)
    house(draw, 720, 520, WHITE, DUSK)
    save(img, "island")


def harbour() -> None:
    img, draw = place(SKY)
    draw.rectangle([0, 340, 1280, 720], fill=SEA)
    draw.rectangle([0, 560, 1280, 720], fill=ROCK)
    for x, colour in ((180, RED), (520, WHITE), (830, WOOD)):
        draw.polygon([(x, 430), (x + 230, 430), (x + 190, 500),
                      (x + 40, 500)], fill=colour)
        draw.rectangle([x + 105, 250, x + 113, 430], fill=DARK_WOOD)
        draw.polygon([(x + 116, 260), (x + 116, 410), (x + 210, 410)],
                     fill=FOAM)
    save(img, "harbour")


def cafe() -> None:
    img, draw = place((116, 78, 60))
    draw.rectangle([0, 540, 1280, 720], fill=DARK_WOOD)
    draw.rectangle([120, 120, 420, 330], fill=NIGHT)
    draw.rectangle([264, 120, 276, 330], fill=WALL)
    draw.rectangle([120, 219, 420, 231], fill=WALL)
    draw.rectangle([560, 300, 760, 560], fill=ROCK)
    draw.rectangle([600, 380, 720, 480], fill=LIGHT)
    draw.rectangle([640, 0, 680, 300], fill=ROCK)
    draw.ellipse([200, 480, 520, 540], fill=WOOD)
    draw.rectangle([350, 520, 370, 660], fill=WOOD)
    draw.chord([300, 440, 420, 520], 0, 180, fill=WHITE)
    save(img, "cafe")


def office() -> None:
    img, draw = place(WALL)
    draw.rectangle([0, 520, 1280, 720], fill=WOOD)
    for row in range(4):
        for col in range(9):
            x, y = 100 + col * 86, 80 + row * 86
            draw.rectangle([x, y, x + 76, y + 76], fill=DARK_WOOD)
            if (row * 5 + col) % 3:
                draw.rectangle([x + 14, y + 40, x + 62, y + 70], fill=WHITE)
    draw.rectangle([120, 470, 330, 520], fill=WHITE)
    draw.polygon([(120, 470), (225, 500), (330, 470)], fill=RED)
    save(img, "office")


def night() -> None:
    img, draw = place(NIGHT)
    draw.ellipse([940, 90, 1040, 190], fill=WHITE)
    for n in range(24):
        x, y = (n * 211) % 1280, (n * 97) % 330
        draw.rectangle([x, y, x + 4, y + 4], fill=FOAM)
    draw.rectangle([0, 520, 1280, 720], fill=DARK_SEA)
    draw.polygon([(0, 720), (0, 470), (420, 430), (900, 560), (1000, 720)],
                 fill=(30, 44, 48))
    house(draw, 210, 450, DUSK, LIGHT)
    lighthouse(draw, 640, 500, 190, DARK_SEA)
    save(img, "night")


def door() -> None:
    img, draw = place(WHITE)
    draw.rectangle([0, 0, 1280, 130], fill=RED)
    for y in range(190, 720, 70):
        draw.rectangle([0, y, 1280, y + 4], fill=WALL)
    draw.rectangle([430, 170, 770, 720], fill=ROCK)
    draw.rectangle([460, 200, 740, 720], fill=DARK_WOOD)
    for x in (530, 600, 670):
        draw.rectangle([x, 200, x + 4, 720], fill=WOOD)
    draw.ellipse([688, 470, 716, 498], fill=LIGHT)
    save(img, "door")


def lamp(lit: bool) -> None:
    img, draw = place(DUSK if lit else NIGHT)
    draw.rectangle([0, 450, 1280, 720], fill=SEA if lit else DARK_SEA)
    if lit:
        draw.polygon([(640, 330), (0, 150), (0, 430)], fill=LIGHT)
        draw.polygon([(640, 330), (1280, 150), (1280, 430)], fill=LIGHT)
    draw.ellipse([520, 200, 760, 460], fill=LIGHT if lit else ROCK)
    draw.ellipse([570, 250, 710, 410], fill=WHITE if lit else DUSK)
    draw.rectangle([560, 460, 720, 600], fill=DARK_WOOD)
    draw.rectangle([0, 600, 1280, 720], fill=DARK_WOOD)
    for x in (120, 400, 860, 1140):
        draw.rectangle([x, 0, x + 14, 600], fill=RED)
    save(img, "lamp-lit" if lit else "lamp-dark")


def desk() -> None:
    img, draw = place((104, 122, 132))
    draw.rectangle([740, 70, 1130, 330], fill=SKY)
    draw.rectangle([929, 70, 941, 330], fill=WHITE)
    draw.rectangle([0, 470, 1280, 720], fill=WOOD)
    draw.polygon([(360, 540), (720, 520), (760, 670), (380, 690)],
                 fill=WHITE)
    for n in range(4):
        draw.line([(410, 575 + n * 24), (690, 560 + n * 24)], fill=ROCK,
                  width=4)
    draw.rectangle([130, 390, 220, 500], fill=RED)
    draw.arc([200, 410, 260, 470], 270, 90, fill=RED, width=12)
    save(img, "desk")


def figure(name: str, coat: Colour, hair: Colour, tall: int) -> None:
    """A figure from the knees up on a transparent canvas."""
    img = Image.new("RGBA", (300, tall), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.polygon([(20, tall), (56, 210), (244, 210), (280, tall)], fill=coat)
    draw.rectangle([124, 170, 176, 220], fill=SKIN)
    draw.ellipse([86, 40, 214, 200], fill=SKIN)
    draw.chord([76, 20, 224, 180], 180, 360, fill=hair)
    draw.rectangle([146, 240, 154, tall], fill=DARK_WOOD)
    for x in (124, 168):
        draw.ellipse([x, 112, x + 10, 124], fill=DARK_WOOD)
    draw.arc([124, 130, 178, 168], 20, 160, fill=DARK_WOOD, width=4)
    img.save(IMAGES / f"{name}.png", format="PNG", optimize=True)


def main() -> None:
    for draw_place in (deck, quay, island, harbour, cafe, office, night,
                       door, desk):
        draw_place()
    lamp(lit=False)
    lamp(lit=True)
    figure("ines", RED, DARK_WOOD, 500)
    figure("wil", GRASS, (190, 120, 60), 560)
    figure("tobias", (44, 60, 96), (150, 152, 160), 530)


if __name__ == "__main__":
    main()
