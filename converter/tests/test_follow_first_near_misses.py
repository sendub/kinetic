"""Near misses of 'which path to follow first' menus (docs/plan.md Phase
63 item 4; kinetic_extract.follow_first, docs/extracting.md, "Which path
to follow first").

A menu that has the shape's mark (each choice passing nothing a reader
sees to a `jump` to its own label, and a storyline ending in an `if`
whose arm goes on to another storyline) but fails a later condition is
read as before, and says so: its `branchDetection` note gains `not a
'which path to follow first' menu: <condition> at <file:line>`, the
ledger's `followFirstNearMisses` lists it and `kinetic report` lists it
under "Which path to follow first". Each case changes the two-storyline
menu of test_follow_first_menus.py one way and names the condition and
the line it failed at; a plain menu whose choices jump to scenes that
rejoin is no near miss.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kinetic_extract import follow_first as ff
from test_follow_first_menus import TWO
from test_jump_menus import LEAD, detection, extract, run_kinetic

pytestmark = pytest.mark.browser

MISS = "not a 'which path to follow first' menu: "


def _swap(script: str, old: str, new: str) -> str:
    assert script.count(old) == 1, old
    return script.replace(old, new)


RIVER_CHAIN = ('    if first == "river":\n        jump hill\n'
               '    else:\n        jump joined\n')
HILL_CHAIN = ('    if first == "hill":\n        jump river\n'
              '    else:\n        jump joined\n')


# The kinds whose hill goes on to no other storyline: with the river alone
# to come to its chain, that chain has one value and is read in line, no
# near miss (docs/plan.md Phase 69 item 8), so a lake goes on to it too.
WITH_LAKE = {"returns", "to-join", "to-menu", "no-chain", "arm-own",
             "no-storyline-arm"}


def _with_lake(script: str) -> str:
    """A third storyline, the lake, which goes on to the river, which goes
    on to the hill: eleven lines before `label hill`."""
    script = _swap(script, '        "The hill":\n',
                   '        "The lake":\n            $ first = "lake"\n'
                   '            jump lake\n        "The hill":\n')
    script = _swap(script, RIVER_CHAIN, RIVER_CHAIN.replace(
        '        jump hill\n', '        jump lake\n'
        '    elif first == "lake":\n        jump hill\n'))
    return _swap(script, 'label hill:\n',
                 'label lake:\n    "Lake one."\n    if first == "lake":\n'
                 '        jump river\n    else:\n        jump joined\n'
                 'label hill:\n')


def _case(kind: str) -> str:
    """TWO changed one way; TWO's lines: the menu at 4, `label river` at
    12, the river's chain at 15, `label hill` at 19, its chain at 22,
    `label joined` at 26; a lake too for the kinds that need one."""
    if kind in WITH_LAKE:
        return _with_lake(_two(kind))
    return _two(kind)


def _two(kind: str) -> str:
    if kind == "arm-elsewhere":
        return _swap(_swap(TWO, HILL_CHAIN, HILL_CHAIN.replace(
            "jump joined", "jump aside")), 'label joined:',
            'label aside:\n    "Aside."\n    jump joined\nlabel joined:')
    if kind == "not-literal":
        return _swap(TWO, '$ first = "hill"',
                     '$ first = renpy.random.choice(["hill", "x"])')
    if kind == "set-elsewhere":
        # The `else` has no colon, so the parser does not convert the `if`.
        return _swap(TWO, '    "Lead."\n',
                     '    "Lead."\n    if met:\n'
                     '        $ first = "hill"\n'
                     '    else\n        "Met before."\n')
    if kind == "set-in-a-chain":
        return _swap(TWO, '    "Lead."\n',
                     '    "Lead."\n    if renpy.seen_label("intro"):\n'
                     '        $ first = "hill"\n'
                     '        "Met before."\n')
    if kind == "augmented":
        return _swap(TWO, '    "Lead."\n',
                     '    "Lead."\n    $ first += "!"\n')
    if kind == "entered":
        return _swap(TWO, '    "Lead."\n', '    "Lead."\n'
                     '    if renpy.seen_label("intro"):\n        jump hill\n')
    if kind == "nested-menu-leaves":
        return _swap(TWO, '    "Hill one."\n',
                     '    "Hill one."\n    menu:\n'
                     '        "Climb":\n            "You climb."\n'
                     '        "Rest":\n            jump joined\n')
    if kind == "nested-if-leaves":
        return _swap(TWO, '    "Hill one."\n',
                     '    "Hill one."\n    if first == "hill":\n'
                     '        "Up close."\n        jump joined\n')
    if kind == "call-meets":
        return _swap(_swap(TWO, '    "Hill two."\n',
                           '    "Hill two."\n    call aside\n'),
                     'label joined:',
                     'label aside:\n    "Aside."\n    return\n'
                     'label joined:')
    if kind == "shows-nothing":
        return _swap(TWO, '    "Hill one."\n    "Hill two."\n', '')
    if kind == "scene-in-one-chain":
        # Only the river's arm going on to the hill shows a scene (Phase
        # 63 item 5): the hill's going on to the river differs.
        return _swap(TWO, RIVER_CHAIN, RIVER_CHAIN.replace(
            '        jump hill\n',
            '        "Time passes."\n        jump hill\n'))
    if kind == "scenes-differ":
        return _swap(_swap(TWO, RIVER_CHAIN, RIVER_CHAIN.replace(
            '        jump hill\n',
            '        "Time passes."\n        jump hill\n')),
            HILL_CHAIN, HILL_CHAIN.replace(
                '        jump river\n',
                '        "Time flies."\n        jump river\n'))
    if kind == "join-arm-content":
        return _swap(TWO, RIVER_CHAIN, RIVER_CHAIN.replace(
            '        jump joined\n',
            '        "Time passes."\n        jump joined\n'))
    if kind == "arm-unread":
        # A head of the hill's chain has no colon, so the parser does not
        # convert it: its scene is not read.
        return _swap(_swap(TWO, RIVER_CHAIN, RIVER_CHAIN.replace(
            '        jump hill\n',
            '        "Time passes."\n        jump hill\n')),
            HILL_CHAIN, HILL_CHAIN.replace(
                '        jump river\n',
                '        "Time passes."\n        jump river\n').replace(
                "    else:\n", "    else\n"))
    if kind == "arm-python":
        return _swap(TWO, RIVER_CHAIN, RIVER_CHAIN.replace(
            '        jump hill\n',
            '        $ waited = True\n        jump hill\n'))
    if kind == "returns":
        return _swap(TWO, HILL_CHAIN, '    return\n')
    if kind == "to-join":
        return _swap(TWO, HILL_CHAIN, '    jump joined\n')
    if kind == "computed":
        return _swap(TWO, HILL_CHAIN, '    jump expression "joined"\n')
    if kind == "to-menu":
        return _swap(_swap(TWO, '    menu:\n', '    menu pick:\n'),
                     HILL_CHAIN, '    jump pick\n')
    if kind == "to-other":
        return _swap(TWO, HILL_CHAIN, '    jump river\n')
    if kind == "no-chain":
        return _swap(TWO, '    "Hill one."\n    "Hill two."\n'
                     + HILL_CHAIN, '')
    if kind == "shared-chain":
        both = '    jump decide\n'
        return _swap(_swap(_swap(TWO, RIVER_CHAIN, both), HILL_CHAIN, both),
                     'label joined:', 'label decide:\n' + HILL_CHAIN
                     + 'label joined:')
    if kind == "arm-own":
        return _swap(TWO, HILL_CHAIN,
                     HILL_CHAIN.replace("jump river", "jump hill"))
    if kind == "no-join-arm":
        return _swap(TWO, HILL_CHAIN,
                     HILL_CHAIN.replace("jump joined", "jump river"))
    if kind == "no-storyline-arm":
        return _swap(TWO, HILL_CHAIN,
                     HILL_CHAIN.replace("jump river", "jump joined"))
    if kind == "join-shows-nothing":
        return _swap(TWO, '    "Together again."\n', '')
    if kind == "unread-value":
        return _swap(TWO, HILL_CHAIN,
                     HILL_CHAIN.replace('first == "hill"', 'mood'))
    if kind == "many-before":
        return _swap(_swap(TWO, '    "Lead."\n',
                           '    "Lead."\n    menu:\n'
                           '        "Early":\n            $ late = 1\n'
                           '            "Early on."\n'
                           '        "Late":\n            $ late = 2\n'
                           '            "Later on."\n'),
                     'if first == "hill":', 'if first == "hill" or late:')
    if kind == "twice":
        return _swap(TWO, '    if first == "hill":\n        jump river\n',
                     '    if first == "river":\n        jump river\n')
    assert kind == "unread"
    return _swap(TWO, RIVER_CHAIN, RIVER_CHAIN.replace(
        'jump hill', 'jump JOINED').replace('jump joined', 'jump hill')
        .replace('JOINED', 'joined'))


# Each case: the condition named, the line it failed at and the menu's
# line (TWO's menu is at 4, later when a case adds lines before it).
CASES = {
    "arm-elsewhere": (ff.ARM_ELSEWHERE, 25, 4),
    "not-literal": (ff.NOT_LITERAL, 10, 4),
    "set-elsewhere": (ff.SET_ELSEWHERE, 5, 8),
    "set-in-a-chain": (ff.MANY_BEFORE, 7, 7),
    "augmented": (ff.NOT_LITERAL, 4, 5),
    "entered": (ff.ENTERED, 5, 6),
    "nested-menu-leaves": (ff.NESTED_MENU_LEAVES, 21, 4),
    "nested-if-leaves": (ff.NESTED_IF_LEAVES, 21, 4),
    "call-meets": (ff.CALL_MEETS, 22, 4),
    "shows-nothing": (ff.SHOWS_NOTHING, 19, 4),
    "scene-in-one-chain": (ff.SCENES_DIFFER, 24, 4),
    "scenes-differ": (ff.SCENES_DIFFER, 24, 4),
    "join-arm-content": (ff.JOIN_ARM_CONTENT, 18, 4),
    "arm-unread": (ff.ARM_UNREAD, 23, 4),
    "arm-python": (ff.ARM_PYTHON, 16, 4),
    "returns": (ff.RETURNS, 33, 4),
    "to-join": (ff.TO_JOIN, 33, 4),
    "computed": (ff.COMPUTED, 22, 4),
    "to-menu": (ff.TO_MENU, 33, 4),
    "to-other": (ff.TO_OTHER, 22, 4),
    "no-chain": (ff.NO_CHAIN, 30, 4),
    "shared-chain": (ff.SHARED_CHAIN, 21, 4),
    "arm-own": (ff.ARM_OWN, 34, 4),
    "no-join-arm": (ff.NO_JOIN_ARM, 22, 4),
    "no-storyline-arm": (ff.NO_STORYLINE_ARM, 33, 4),
    "join-shows-nothing": (ff.JOIN_SHOWS_NOTHING, 27, 4),
    "unread-value": (ff.UNREAD_VALUE, 22, 4),
    "many-before": (ff.MANY_BEFORE, 11, 11),
    "twice": (ff.TWICE, 22, 4),
    "unread": (ff.UNREAD, 15, 4),
}


@pytest.mark.parametrize("kind", list(CASES))
def test_a_near_miss_names_its_condition(tmp_path: Path, kind: str) -> None:
    condition, line, menu_line = CASES[kind]
    out, manifest, ledger = extract(tmp_path, _case(kind))
    source, at = f"game/script.rpy:{menu_line}", f"game/script.rpy:{line}"
    assert "followFirst" not in ledger
    [miss] = ledger["followFirstNearMisses"]
    decisions = {b["id"] for b in manifest.get("branches", [])}
    assert miss["decision"] is None or miss["decision"] in decisions
    assert miss == {"decision": miss["decision"], "source": source,
                    "condition": condition, "at": at}
    # The menu's ledger note says so, whether it became a decision or
    # stayed linear; no other note does.
    words = f"{MISS}{condition} at {at}"
    [note] = [n for n in detection(ledger) if n["source"] == source]
    assert note["result"] == ("skipped" if miss["decision"] is None
                              else "detected")
    assert (note.get("note") or note["reason"]).endswith(words)
    assert not any(MISS in (n.get("note") or n.get("reason") or "")
                   for n in detection(ledger) if n["source"] != source)
    proc = run_kinetic("report", str(out), "--json")
    assert proc.returncode == 0, proc.stderr
    got = json.loads(proc.stdout)
    assert (got["followFirst"], got["followFirstNearMisses"]) == ([], [miss])
    proc = run_kinetic("report", str(out))
    made = (f"decision {miss['decision']}" if miss["decision"]
            else "stays linear")
    assert ("Which path to follow first: none, near misses 1\n"
            f"  near miss at {source} ({made}): {words}\n") in proc.stdout


def test_every_condition_is_named_once_and_documented() -> None:
    """Each condition is its own phrase and docs/extracting.md lists it,
    so a converting agent can look up what a near miss means."""
    assert len(set(ff.CONDITIONS)) == len(ff.CONDITIONS)
    tested = {condition for condition, _line, _menu in CASES.values()}
    # The CLI's own, test_a_menu_the_cli_keeps_is_a_near_miss below, the
    # walk's, test_follow_first_nested.py, and a join decision's way
    # showing nothing, test_follow_first_joins.py.
    tested.update({ff.KEPT, ff.SCENE_NOT_FOUND,
                   ff.JOIN_DECISION_SHOWS_NOTHING})
    # Two are kept from the proof as written but no script reaches them
    # past the conditions before: storylines sharing content (each
    # would first reach the other's chain or start) and a chain taking
    # no arm (an absent `else` is an arm that falls through).
    assert set(ff.CONDITIONS) - tested == {ff.SHARED_CONTENT, ff.NO_ARM}
    docs = (Path(__file__).resolve().parents[2] / "docs"
            / "extracting.md").read_text(encoding="utf-8")
    section = docs.split("### Which path to follow first", 1)[1]
    section = " ".join(section.split("\n### ", 1)[0].split())
    for condition in ff.CONDITIONS:
        assert f"`{condition}`" in section, condition


PLAIN = (LEAD + """\
    menu:
        "Go left":
            $ side = "left"
            jump left
        "Go right":
            $ side = "right"
            jump right
label left:
    "Left one."
    jump after
label right:
    "Right one."
    if side == "right":
        jump after
    else:
        jump after
label after:
    "After."
    return
""")


@pytest.mark.parametrize("script", ["plain", "two", "chain"])
def test_no_near_miss_without_the_mark(tmp_path: Path, script: str) -> None:
    """A plain menu whose choices jump to scenes that rejoin, one whose
    scene ends in a chain on the choices' variable going on to no other
    scene, and a proven menu: no near miss, in the ledger or the
    report."""
    text = {"plain": PLAIN.replace(
        '    if side == "right":\n        jump after\n'
        '    else:\n        jump after\n', '    jump after\n'),
        "chain": PLAIN, "two": TWO}[script]
    out, _manifest, ledger = extract(tmp_path, text)
    assert "followFirstNearMisses" not in ledger
    assert not any(MISS in (n.get("note") or n.get("reason") or "")
                   for n in detection(ledger))
    proc = run_kinetic("report", str(out), "--json")
    assert json.loads(proc.stdout)["followFirstNearMisses"] == []
    proc = run_kinetic("report", str(out))
    assert "near miss" not in proc.stdout


def test_a_menu_the_cli_keeps_is_a_near_miss(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A menu proven before the walk whose join's first item is not the
    first item past its storylines (and their scene) is kept as the
    walk's decision, a pure choice's close missing it: a near miss of its
    own condition, at that item's line. No script reaches it today, so
    the CLI is handed a join one item later than the walk's."""
    from kinetic_extract import cli

    close = cli._follow_first_close

    def later(rec, cand, continuing, at, spans, result):  # noqa: ANN001
        return close(rec, cand, continuing,
                     None if at is None else at + 1, spans, result)

    monkeypatch.setattr(cli, "_follow_first_close", later)
    script = _swap(TWO, '    "Together again."\n',
                   '    "Together again."\n    "Still together."\n')
    out, manifest, ledger = extract(tmp_path, script)
    [menu] = manifest["branches"]
    assert menu["continuingRoute"] == "The-hill-2"
    assert "followFirst" not in ledger
    at = "game/script.rpy:27"
    miss = {"decision": menu["id"], "source": "game/script.rpy:4",
            "condition": ff.KEPT, "at": at}
    assert ledger["followFirstNearMisses"] == [miss]
    [note] = [n for n in detection(ledger)
              if n["source"] == "game/script.rpy:4"]
    assert note["note"].endswith(f"{MISS}{ff.KEPT} at {at}")
    proc = run_kinetic("report", str(out), "--json")
    assert json.loads(proc.stdout)["followFirstNearMisses"] == [miss]
