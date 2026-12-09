"""The built-in text boxes (docs/plan.md Phase 64 item 11;
docs/extracting.md, "NVL mode and show text").

The timeline puts a line spoken by an NVL-mode Character in the box
named ``nvl`` and a `show text "..."` line in the box named ``text``
(kinetic_extract.parser's NVL_BOX and TEXT_BOX); this module describes
those boxes for the manifest's `boxes` table (docs/content-format.md,
"Text boxes"), in the stage's coordinates, and counts their lines for the
summary and the build ledger. A box is in the table only when a kept
item names it.

- ``nvl``: Ren'Py's NVL window, the whole stage darkened as Ren'Py's
  translucent full-screen window darkens it (`shadeArea: "stage"`), its
  text inset from the edges (`padding`: a margin top and bottom, and at
  each side the share of the width Ren'Py's default GUI leaves beside
  its NVL text): the run's earlier lines kept above the newest, filling
  from the top, names shown. An ADV line between NVL lines hides it and
  the next NVL line shows the page again with its earlier lines
  (`throughBand`), as in Ren'Py. No text colour of its own, so a
  speaker's `what_color` shows as in Ren'Py, else the player's light
  ink. `config.nvl_list_length`, set to a literal number, is its
  `maxLines`.
- ``text``: Ren'Py's text image, centred on the stage less the margin,
  one line at a time, a little larger than a line in the band.
"""

from __future__ import annotations

from typing import Any

from .parser import NVL_BOX, TEXT_BOX

# The share of the stage's height left clear around a built-in box (the
# `text` box's area, the `nvl` box's padding top and bottom).
MARGIN = 1 / 20
# The share of the stage's width the `nvl` box's text is inset at each
# side: Ren'Py's default GUI starts its NVL text 360 pixels in on a
# 1920-wide screen (gui.nvl_thought_xpos) and gives it 1170 of the rest.
NVL_SIDE = 3 / 16
# Black over the picture while an nvl line shows: Ren'Py's NVL window is
# a translucent dark window over the scene.
NVL_SHADE = 0.6
# A `show text` line's size against a line in the band (the manifest's
# height / 30, the player's default).
TEXT_SCALE = 1.25


def _area(width: int, height: int) -> dict[str, float]:
    margin = round(height * MARGIN)
    return {"x": margin, "y": margin, "width": width - 2 * margin,
            "height": height - 2 * margin}


def nvl_box(width: int, height: int,
            max_lines: int | None = None) -> dict[str, Any]:
    """The `nvl` box on a ``width`` x ``height`` stage: the whole stage,
    shaded, its text inset."""
    side, edge = round(width * NVL_SIDE), round(height * MARGIN)
    box: dict[str, Any] = {"x": 0, "y": 0, "width": width, "height": height,
                           "padding": {"left": side, "top": edge,
                                       "right": side, "bottom": edge},
                           "valign": "top", "names": True, "history": True,
                           "throughBand": True, "shade": NVL_SHADE,
                           "shadeArea": "stage"}
    if max_lines is not None:
        box["maxLines"] = max_lines
    return box


def text_box(width: int, height: int) -> dict[str, Any]:
    """The `text` box on a ``width`` x ``height`` stage."""
    return {**_area(width, height),
            "size": round(height / 30 * TEXT_SCALE, 1),
            "color": "#ffffff", "align": "center", "valign": "center",
            "names": False}


def counts(items: list[dict[str, Any]]) -> dict[str, int]:
    """How many of ``items`` are lines in each built-in box, and how many
    nvl lines start a new run (an `nvl clear`)."""
    found = {"nvl": 0, "nvlClears": 0, "text": 0}
    for item in items:
        if item.get("box") == NVL_BOX:
            found["nvl"] += 1
            found["nvlClears"] += item.get("boxClear") is True
        elif item.get("box") == TEXT_BOX:
            found["text"] += 1
    return found


def boxes(items: list[dict[str, Any]], width: int, height: int,
          max_lines: int | None = None) -> dict[str, Any]:
    """The manifest's `boxes`: each built-in box a kept item names."""
    found = counts(items)
    table: dict[str, Any] = {}
    if found["nvl"]:
        table[NVL_BOX] = nvl_box(width, height, max_lines)
    if found["text"]:
        table[TEXT_BOX] = text_box(width, height)
    return table


def ledger(items: list[dict[str, Any]],
           list_length: tuple[int | None, str] | None) -> dict[str, Any]:
    """The build ledger's `textBoxes`: the lines in each built-in box,
    the nvl runs an `nvl clear` started, and `config.nvl_list_length` as
    read (``maxLines`` and where it is set); empty with no such line."""
    found = counts(items)
    if not found["nvl"] and not found["text"]:
        return {}
    record: dict[str, Any] = {"nvlLines": found["nvl"],
                              "nvlClears": found["nvlClears"],
                              "showTextLines": found["text"]}
    if found["nvl"] and list_length is not None:
        record["nvlListLength"] = {"maxLines": list_length[0],
                                   "source": list_length[1]}
    return record


def summary(items: list[dict[str, Any]],
            list_length: tuple[int | None, str] | None) -> list[str]:
    """The summary's line on the built-in boxes, none with no such
    line."""
    found = counts(items)
    if not found["nvl"] and not found["text"]:
        return []
    def lines(n: int) -> str:
        return f"{n} line{'' if n == 1 else 's'}"

    line = (f"text boxes: nvl {lines(found['nvl'])} "
            f"({found['nvlClears']} after nvl clear")
    if found["nvl"] and list_length is not None \
            and list_length[0] is not None:
        line += f", at most {list_length[0]} shown"
    return [line + f"); show text {lines(found['text'])}"]
