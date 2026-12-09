"""The statement hook for fixtures/renpy_demo's phone chat (docs/plan.md
Phase 64 item 15; docs/extracting.md, "Creator-defined statements: the
statement hook").

The demo registers a statement of its own, ``chat WHO "TEXT"``, which
draws a message on the phone. This hook turns each into a line in the
``phone`` text box: Mira's messages in the grey bubble on the left, Ana's
own in the blue one on the right. The box is the phone's screen, which
the script shows as a sprite at the centre (``show phone at
truecenter``, a 100x170 picture on the 320x180 stage). ``TEXT_TAGS``
maps the game's ``{whisper}`` tag to italics.

Convert the demo with it (from the repo root):

    .venv/bin/kinetic extract fixtures/renpy_demo OUT \\
        --statement-hook fixtures/renpy_demo/chat_hook.py:chat
"""

import shlex

EDGE = {"left": 8, "top": 8, "right": 8, "bottom": 8}
PAD = {"left": 5, "top": 3, "right": 5, "bottom": 3}

# The phone's screen, in the stage's 320x180 pixels: the phone's pale
# screen is x 117 to 202, y 23 to 156 once the phone is centred.
BOXES = {
    "phone": {
        "x": 120, "y": 26, "width": 80, "height": 128,
        "size": 7, "color": "#1c1c1e", "nameColor": "#6e6e73",
        "history": True, "gap": 3,
        "bubbles": {
            "in": {"file": "gui/phone/bubble-in.png", "border": EDGE,
                   "padding": PAD},
            "out": {"file": "gui/phone/bubble-out.png", "border": EDGE,
                    "padding": PAD, "color": "#ffffff"},
        },
    },
}

TEXT_TAGS = {"whisper": "i"}

# Each chat name: who the line is by, and the side of the phone.
PEOPLE = {
    "mira": ({"name": "Mira"}, "in"),
    "ana": ({"speaker": "a"}, "out"),
}


def chat(statement):
    if statement["name"] != "chat":
        return None
    who, text = shlex.split(statement["text"])
    if who not in PEOPLE:
        return None
    by, side = PEOPLE[who]
    return [{"kind": "line", "text": text, "box": "phone", "side": side,
             **by}]
