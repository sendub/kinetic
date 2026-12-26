"""A withdrawn decision drops its lead line (docs/plan.md Phase 60 item
9o3c).

The converter puts a line of its own words before a decision that would
hang off another decision's join, a shared span's end or another
decision's last item with nothing between (items 9o, 9o2, 9o2b): "Another
choice follows." before a choice, "Your earlier choice decides what
follows." before a chain following an earlier decision (item 9o3). The
CLI withdraws a decision after the walk when the asset pass drops an item
of its span, or by the `follows` rules (cli.withdrawn_candidates): its
lines are then read in a row, and its line said a choice follows where
none does. That line now goes with the decision: an earlier decision
that continued at it continues at the next item kept, and a cue on it
moves to that item, as a dropped item's cue does. A decision the CLI
keeps, a pure choice or no longer following, still shows a choice and
keeps its line, which says "Another choice follows." when it no longer
follows.

Each case is a synthetic project with a German language file that
translates every line, name and choice (test_menu_prompts.translated),
extracted end to end: `kinetic validate --strict` prints nothing, `kinetic
check --steps all` walks to the story's end, and so does `kinetic check
--lang de`.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_cues_after_nested_menus import DOOR, audio_of, sounds, withdrawals
from test_jump_menus import LEAD, detection, shape, texts
from test_menu_prompts import (CHOOSE, DE, END, FOLLOWS, LONG, NEXT, check,
                               extract, lang)

pytestmark = pytest.mark.browser


def broken_before(script: str, line: str) -> str:
    """``script`` with a picture the asset pass drops (broken), and the
    line shown on it, before its line ``line``."""
    indent = line[:len(line) - len(line.lstrip())]
    return script.replace(line, f'{indent}scene broken\n'
                                f'{indent}pause\n'
                                f'{indent}scene bg\n' + line, 1)


def broken(tmp_path: Path) -> None:
    """A picture the asset pass drops: not an image."""
    images = tmp_path / "proj" / "game" / "images"
    images.mkdir(parents=True, exist_ok=True)
    (images / "broken.png").write_bytes(b"\x00" * 64)


FIRST = ('    menu:\n'
         '        "A":\n            "Line A."\n'
         '        "B":\n            "Line B."\n')
SECOND = ('    menu:\n'
          '        "C":\n            "Line C."\n'
          '        "D":\n            "Line D."\n')


def lead_entries(out: Path, manifest: dict) -> list[str]:
    """The German file's item entries, which must name kept items only,
    and their texts that are the converter's lead words."""
    items = lang(out, "de").get("items", {})
    assert set(items) <= {i["id"] for i in manifest["items"]}
    words = {DE.say("menu.next"), DE.say("menu.follows")}
    return [e["text"] for e in items.values() if e["text"] in words]


# --- 1. the asset pass drops an item of the decision's span ------------------

def test_an_asset_dropped_decision_drops_its_line(tmp_path: Path) -> None:
    """The second menu, straight after the first one's join, has the
    converter's line before it; the asset pass drops a picture in its
    first route, so it is withdrawn and its choices read in a row. The
    line goes: the first decision continues at the second menu's first
    line, and the sound cued between the menus moves there too."""
    sounds(tmp_path, "door")
    broken(tmp_path)
    script = (LEAD + FIRST + '    play sound "audio/door.ogg"\n'
              + broken_before(SECOND, '            "Line C."\n')
              + END)
    out, manifest, ledger = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "Line A.", "Line B.", "Line C.",
                               "Line D.", "After.", LONG]
    assert shape(manifest) == [{
        "after": "Lead.",
        "routes": [("A", "Line A.", "Line A.", "continue"),
                   ("B", "Line B.", "Line B.", "continue")],
        "continuing": "B", "continueAt": "Line C."}]
    assert any("route item dropped by the asset pass" in r
               for r in withdrawals(ledger))
    assert audio_of(manifest) == {"Line C.": DOOR}
    assert lead_entries(out, manifest) == []
    lead = next(e for e in ledger["items"].values()
                if "dropped with its decision" in " ".join(e["notes"]))
    assert lead["source"].startswith("game/script.rpy:")
    check(tmp_path, out, manifest)


# --- 2. the decision a chain follows is withdrawn, the chain with it ----------

# A called label whose first menu sets `drink` and whose second menu is
# an ordinary decision. The chain after the call follows the first one;
# Water falls to its absent `else`, which it leaves out when following
# (the choice passes it at its `continueAt`).
TWO_IN_A_CALL = ('label drinks:\n'
                 '    menu:\n'
                 '        "Tea":\n'
                 '            $ drink = "tea"\n'
                 '            "You drink tea."\n'
                 '        "Coffee":\n'
                 '            $ drink = "coffee"\n'
                 '            "You drink coffee."\n'
                 '        "Water":\n'
                 '            $ drink = "water"\n'
                 '            "You drink water."\n'
                 '    "You sit down."\n'
                 + SECOND + '    return\n')
NO_ELSE = ('    if drink == "tea":\n        "Tea was nice."\n'
           '    elif drink == "coffee":\n        "Coffee was strong."\n')


def test_a_chain_withdrawn_with_the_decision_it_follows(tmp_path: Path
                                                        ) -> None:
    """The asset pass withdraws the menu the chain follows, so the chain,
    which left out its absent `else`, is withdrawn too: its line goes,
    and the second menu's decision, which continued at it, continues at
    the chain's first line."""
    broken(tmp_path)
    script = ('default drink = ""\n' + LEAD + '    call drinks\n' + NO_ELSE
              + END + broken_before(TWO_IN_A_CALL,
                                    '            "You drink tea."\n'))
    out, manifest, ledger = extract(tmp_path, script)
    assert FOLLOWS not in texts(manifest)
    assert NEXT not in texts(manifest)
    assert texts(manifest) == ["Lead.", "You drink tea.",
                               "You drink coffee.", "You drink water.",
                               "You sit down.", "Line C.", "Line D.",
                               "Tea was nice.", "Coffee was strong.",
                               "After.", LONG]
    assert shape(manifest) == [{
        "after": "You sit down.",
        "routes": [("C", "Line C.", "Line C.", "continue"),
                   ("D", "Line D.", "Line D.", "continue")],
        "continuing": "D", "continueAt": "Tea was nice."}]
    assert any("the decision it follows was withdrawn" in r
               for r in withdrawals(ledger))
    assert lead_entries(out, manifest) == []
    check(tmp_path, out, manifest)


# --- 3. a choice the chain follows takes no route, with no join --------------

THREE = ('label drinks:\n'
         '    menu:\n'
         '        "Tea":\n'
         '            $ drink = "tea"\n            "You drink tea."\n'
         '        "Coffee":\n'
         '            $ drink = "coffee"\n            "You drink coffee."\n'
         '        "Water":\n'
         '            $ drink = "water"\n            "You drink water."\n'
         '    return\n')


# No shorter than the German of the converter's own lines, which validate
# would warn of.
JUG = "water from the tall blue jug on the shelf."


def test_a_chain_with_no_join_to_pass_on_to_keeps_the_case(tmp_path: Path
                                                           ) -> None:
    """The chain has no arm for Water and ends the story, so it has no
    join to pass Water on to: Water is a route of its own, which ends the
    story too (docs/plan.md Phase 69 item 6; before, the chain was
    withdrawn and its arms read in a row)."""
    script = ('default drink = ""\n' + LEAD + '    call drinks\n' + NO_ELSE
              + '    return\n' + THREE.replace("water.", JUG))
    out, manifest, ledger = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "You drink tea.",
                               "You drink coffee.", "You drink " + JUG,
                               FOLLOWS, "Tea was nice.",
                               "Coffee was strong.",
                               "(If you chose: Water)"]
    menu, chain = shape(manifest)
    assert menu["continueAt"] == FOLLOWS
    assert [r[0] for r in chain["routes"]] == [
        "If you chose: Tea", "If you chose: Coffee", "If you chose: Water"]
    assert {r[3] for r in chain["routes"]} == {"ending"}
    assert withdrawals(ledger) == []
    check(tmp_path, out, manifest)


# --- 4. guards: a decision kept, still shown, keeps its line -----------------

def test_a_kept_decision_keeps_its_line(tmp_path: Path) -> None:
    """Guard: nothing is withdrawn, and the line stays, in German too."""
    out, manifest, _ledger = extract(tmp_path, LEAD + FIRST + SECOND + END)
    assert texts(manifest)[3] == NEXT
    assert [d["continueAt"] for d in shape(manifest)] == [NEXT, "After."]
    assert lead_entries(out, manifest) == [DE.say("menu.next")]
    check(tmp_path, out, manifest)


def test_a_decision_turned_pure_choice_keeps_its_line(tmp_path: Path
                                                      ) -> None:
    """Guard: the asset pass drops the second decision's join item, the
    story's last line, so it becomes a pure choice; it still shows a
    choice, so its line stays."""
    broken(tmp_path)
    out, manifest, _ledger = extract(
        tmp_path, LEAD + f'    "{LONG}"\n' + FIRST + SECOND
        + '    scene broken\n    pause\n    return\n')
    assert texts(manifest) == ["Lead.", LONG, "Line A.", "Line B.", NEXT,
                               "Line C.", "Line D."]
    got = shape(manifest)
    assert got[0]["continueAt"] == NEXT
    assert got[1]["after"] == NEXT and got[1]["continueAt"] is None
    assert lead_entries(out, manifest) == [DE.say("menu.next")]
    check(tmp_path, out, manifest)


def test_a_chain_no_longer_following_says_a_choice_follows(tmp_path: Path
                                                           ) -> None:
    """The asset pass withdraws the menu the chain follows; the chain has
    an `else`, so it stays a decision, an ordinary one the player shows
    as a choice: its line stays, saying a choice follows, in German
    too."""
    broken(tmp_path)
    following = ('    if drink == "tea":\n        "Tea was nice."\n'
                 '    else:\n        "Coffee was strong."\n')
    script = ('default drink = ""\n' + LEAD + '    call drinks\n'
              + following + END
              + broken_before(CHOOSE, '            "You drink tea."\n'))
    out, manifest, ledger = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "You drink tea.",
                               "You drink coffee.", NEXT,
                               "Tea was nice.", "Coffee was strong.",
                               "After.", LONG]
    (chain,) = manifest["branches"]
    assert "follows" not in chain
    assert shape(manifest)[0]["after"] == NEXT
    assert lead_entries(out, manifest) == [DE.say("menu.next")]
    note = next(n["note"] for n in detection(ledger)
                if n["note"].startswith(f"decision {chain['id']}"))
    assert "a line before it, the converter's words" in note
    check(tmp_path, out, manifest)


def test_a_chain_whose_join_item_is_dropped_says_a_choice_follows(
        tmp_path: Path) -> None:
    """The asset pass drops the chain's join item, the story's last line,
    so the chain cannot pass Water on at its `continueAt`: it no longer
    follows the menu, an ordinary decision the player shows as a choice,
    and its line says a choice follows."""
    broken(tmp_path)
    script = ('default drink = ""\n' + LEAD + f'    "{LONG}"\n'
              '    call drinks\n' + NO_ELSE
              + '    scene broken\n    pause\n    return\n' + THREE)
    out, manifest, _ledger = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", LONG, "You drink tea.",
                               "You drink coffee.", "You drink water.",
                               NEXT, "Tea was nice.", "Coffee was strong."]
    first, chain = manifest["branches"]
    assert "follows" not in chain
    assert all("when" not in r for r in chain["routes"])
    assert [d["after"] for d in shape(manifest)] == [LONG, NEXT]
    assert lead_entries(out, manifest) == [DE.say("menu.next")]
    check(tmp_path, out, manifest)
