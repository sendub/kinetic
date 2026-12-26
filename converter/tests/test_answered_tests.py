"""A question answered once (docs/plan.md Phase 69 item 5e;
docs/extracting.md, "Conditions").

A test of a value the converter cannot read asks the reader. A later test
of the same value follows that answer when every way to it passes the first
and nothing on them may set the value (kinetic_extract.answered_tests). Each
shape has its near miss, which asks as before. The rest of the item: a plain
flag every way leaves alike is read in line, and what a `--label` start, a
variable set by its name and one a Python function sets do to a tie. Each
case is a synthetic project extracted end to end; the tied ones are
validated and walked to the end as test_jump_menus does.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_choice_values import TEST, lit, menu, tied
from test_conditions import LEAD, decision_shape, extract
from test_jump_menus import check_folder, texts
from test_value_shapes import DARK, LIT, SUPPER, asks, chain, labels, never

pytestmark = pytest.mark.browser

ROLL = "    $ dice = renpy.random.randint(1, 6)\n"
STATE = ("default dice = 0\ndefault lamp = False\ndefault mood = \"calm\"\n"
         "default jars = []\ndefault count = 0\n")
WALK = '    "You walk on."\n'


def asked(test: str = "dice == 1") -> str:
    """The first test, which asks."""
    return chain((f"if {test}", '"A gull cries."'),
                 ("else", '"The bay is still."')) + WALK


def later(test: str = "dice == 1") -> str:
    return TEST.replace("if lamp:", f"if {test}:")


def story(between: str = "", first: str = "dice == 1",
          second: str = "dice == 1", more: str = "", roll: str = ROLL) -> str:
    """A value the converter cannot read, a test of it, ``between``, and
    the test at supper; ``more`` stands at the script's end."""
    return (STATE + LEAD + roll + asked(first) + between + SUPPER
            + later(second) + more)


def follows_first(manifest: dict) -> bool:
    """Whether the last decision follows the first, route for route."""
    first, last = manifest["branches"][0], manifest["branches"][-1]
    return last.get("follows") == first["id"] and [
        r["when"] for r in last["routes"]] == [
            [r["id"]] for r in first["routes"]]


# --- the same answer -----------------------------------------------------

UNREAD = {
    "a-roll": ROLL,
    "a-function": "    $ dice = throw()\n",
    "python": "    python:\n        dice = throw()\n",
    "typed": '    $ dice = renpy.input("How many?")\n',
}
THROW = ('init python:\n    def throw():\n'
         '        return renpy.random.randint(1, 6)\n')


@pytest.mark.parametrize("shape", list(UNREAD))
def test_a_second_test_of_a_value_follows_the_first(tmp_path: Path,
                                                    shape: str) -> None:
    out, manifest, ledger, _err = extract(
        tmp_path, story(more=THROW, roll=UNREAD[shape]))
    assert follows_first(manifest)
    assert labels(manifest) == labels(manifest, 0)
    first, last = ledger["conditions"]
    assert "readerPicks" in first and first["follows"] is None
    assert last["kind"] == "follows" and "readerPicks" not in last
    check_folder(tmp_path, out, manifest)


QUIET = {
    "a-call": "    call shed\n",
    # A function that sets something else.
    "a-function": "    $ sweep()\n",
    # A screen whose button sets something else.
    "a-screen": "    call screen board\n",
    # A menu of its own, whose choices set something else.
    "a-menu": menu('$ lamp = True\n"You pour."', '"You sit down."'),
    # A name in a line, a test and a function's own.
    "read": '    "The dice show [dice]."\n    $ tally()\n',
}
AROUND = ('label shed:\n    "The shed is damp."\n    $ lamp = True\n'
          '    return\n'
          'init python:\n    def sweep():\n        global count\n'
          '        count += 1\n'
          '    def tally():\n        dice = 3\n        return dice\n'
          'screen board():\n    vbox:\n'
          '        textbutton "Lamp" action SetVariable("lamp", True)\n'
          '        textbutton "Go" action Return()\n')


@pytest.mark.parametrize("shape", list(QUIET))
def test_what_sets_something_else_changes_nothing(tmp_path: Path, shape: str
                                                  ) -> None:
    out, manifest, _ledger, _err = extract(
        tmp_path, story(QUIET[shape], more=AROUND))
    assert follows_first(manifest)
    check_folder(tmp_path, out, manifest)


def test_a_test_in_a_scene_called_after_the_first(tmp_path: Path) -> None:
    script = (STATE + LEAD + ROLL + asked() + "    call supper\n"
              '    "The end."\n    return\n' + later())
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert follows_first(manifest)
    check_folder(tmp_path, out, manifest)


def test_a_test_after_a_call_that_held_the_first(tmp_path: Path) -> None:
    script = (STATE + LEAD + "    call bay\n" + WALK + SUPPER + later()
              + "label bay:\n" + ROLL + asked() + "    return\n")
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert follows_first(manifest)
    check_folder(tmp_path, out, manifest)


def test_a_value_rolled_again_before_the_first_is_asked_again(
        tmp_path: Path) -> None:
    """The story comes back to the roll, then to the question: the answer
    is always the last one."""
    script = (STATE + LEAD + "    jump bay\nlabel bay:\n    \"The bay.\"\n"
              + ROLL + asked() + later().replace("label supper:\n", "")
              .replace("    return\n", menu("jump bay", '"You go home."'))
              + "    return\n")
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    first, second = manifest["branches"][:2]
    assert second["follows"] == first["id"]


# --- something may set it between ----------------------------------------

SETS = {
    "label-flow": ROLL,
    "one-arm": chain(("if lamp", "$ dice = throw()\n\"Again.\"")),
    "in-a-call": "    call shed\n",
    "python": "    python:\n        dice = throw()\n",
    "python-hide": "    python hide:\n        store.dice = throw()\n",
    "a-function": "    $ reroll()\n",
    "through-another": "    $ evening()\n",
    "in-a-test": chain(("if reroll()", '"Again."')),
    "in-a-while": "    while count < 3:\n        $ count += reroll()\n",
    "a-method": "    $ helper.turn()\n",
    "a-tuple": "    $ count, dice = 1, throw()\n",
    "a-chain": "    $ count = dice = throw()\n",
    "a-second-statement": "    $ count = 1; dice = throw()\n",
    "by-name": '    $ setattr(store, "dice", throw())\n',
    "by-a-name-handed-on": '    $ put("dice", 4)\n',
    "called-screen": "    call screen board\n",
    "spaced-action": "    call screen spaced\n",
    "shown-screen": "    show screen board\n" + WALK
    + "    hide screen board\n",
    "shown-from-python": '    $ renpy.show_screen("board")\n' + WALK,
    "screen-of-a-screen": "    call screen outer\n",
    "a-screens-function": "    call screen lever\n",
    "handed-on": "    $ config.start_callbacks.append(reroll)\n",
}
SETTERS = ('label shed:\n    "The shed is damp."\n' + ROLL + '    return\n'
           'init python:\n'
           '    def throw():\n        return renpy.random.randint(1, 6)\n'
           '    def reroll():\n        global dice\n        dice = throw()\n'
           '        return 1\n'
           '    def evening():\n        reroll()\n'
           '    def put(name, value):\n        setattr(store, name, value)\n'
           '    class Helper(object):\n        def turn(self):\n'
           '            store.dice = throw()\n'
           '    helper = Helper()\n'
           'screen board():\n    vbox:\n'
           '        textbutton "Turn" action SetVariable("dice", 5)\n'
           '        textbutton "Go" action Return()\n'
           'screen spaced():\n    vbox:\n'
           '        textbutton "Turn" action SetVariable ("dice", 5)\n'
           '        textbutton "Go" action Return()\n'
           'screen outer():\n    use board\n'
           'screen lever():\n    vbox:\n'
           '        textbutton "Pull" action Function(reroll)\n'
           '        textbutton "Go" action Return()\n')


@pytest.mark.parametrize("shape", list(SETS))
def test_a_value_something_may_set_between_asks_again(tmp_path: Path,
                                                      shape: str) -> None:
    # Only the piece the shape needs stands in the script, as a screen
    # shown at any time or a function handed on counts wherever it stands.
    more = SETTERS
    if shape not in ("called-screen", "shown-screen", "shown-from-python",
                     "screen-of-a-screen"):
        more = more.replace('action SetVariable("dice", 5)',
                            "action NullAction()")
    if shape != "spaced-action":
        more = more.replace('action SetVariable ("dice", 5)',
                            "action NullAction()")
    if shape != "a-screens-function":
        more = more.replace("Function(reroll)", "NullAction()")
    if shape != "by-a-name-handed-on":
        more = more.replace("setattr(store, name, value)", "return value")
    _out, manifest, _ledger, _err = extract(tmp_path,
                                            story(SETS[shape], more=more))
    last = manifest["branches"][-1]
    assert "follows" not in last
    assert [r[1] for r in decision_shape(manifest)["routes"]] == [LIT, DARK]


def test_a_way_that_misses_the_first_asks(tmp_path: Path) -> None:
    script = (STATE + LEAD + ROLL
              + menu('"You look out."', "jump supper", "The window?",
                     ("Look", "Eat"))
              + asked() + SUPPER + later())
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert "follows" not in manifest["branches"][-1]


def test_a_label_the_game_may_go_to_at_any_time_asks(tmp_path: Path
                                                     ) -> None:
    """A screen of its own may call the scene that rolls again."""
    script = story("    show screen bell\n" + WALK, more=(
        'screen bell():\n    textbutton "Ring" action Call("ring")\n'
        'label ring:\n    "The bell."\n' + ROLL + "    return\n"))
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert "follows" not in manifest["branches"][-1]


@pytest.mark.parametrize("roll", [True, False])
def test_a_scene_a_screen_may_go_to_from_anywhere(tmp_path: Path, roll: bool
                                                  ) -> None:
    """A shown screen's button jumps to the landing, past the first test:
    the answer to that says nothing of the landing's, unless the landing
    asks it itself."""
    landing = "label landing:\n" + (ROLL if roll else "") + (
        asked() if roll else '    "The boards creak."\n') + "    jump supper\n"
    script = (STATE + LEAD + "    show screen bell\n" + WALK + ROLL + asked()
              + SUPPER + later() + landing
              + 'screen bell():\n    textbutton "Down" action '
                'Jump("landing")\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert "follows" not in manifest["branches"][-1]
    assert "follows" not in manifest["branches"][0]


def test_a_labels_parameter_is_the_calls_own(tmp_path: Path) -> None:
    """Inside one call the answer holds; past it the variable is the
    caller's again."""
    scene = ("label shed(dice):\n" + asked() + '    if dice == 1:\n'
             '        "A gull again."\n    else:\n        "Quiet again."\n'
             '    "The shed is damp."\n    return\n')
    script = (STATE + LEAD + ROLL
              + "    call shed(renpy.random.randint(1, 6))\n" + SUPPER
              + later() + scene)
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    first, second, last = manifest["branches"]
    assert second["follows"] == first["id"]
    assert "follows" not in last


@pytest.mark.parametrize("known", [False, True])
def test_a_scene_a_loop_reads_again_asks(tmp_path: Path, known: bool
                                         ) -> None:
    """The `while` block calls the shed again after the roll at its end; so
    too for a flag a choice there sets, which has its default the first
    time only."""
    sets = menu('$ lamp = True\n"You pour."', '"You sit down."') if known \
        else ROLL
    test = chain(("if lamp" if known else "if dice == 1", f'"{LIT}"'),
                 ("else", f'"{DARK}"'))
    script = (STATE + LEAD + ROLL + asked()
              + '    while lucky():\n        call shed\n    "Good night."\n'
                '    return\nlabel shed:\n    "The shed."\n'
              + test + WALK + sets + "    return\n")
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert {LIT, DARK} <= set(texts(manifest))
    assert not any("follows" in b for b in manifest["branches"])


# --- what an answer decides ----------------------------------------------

DECIDES = {
    "negation": ("dice == 1", "dice != 1", [1, 0]),
    "not": ("lamp", "not lamp", [1, 0]),
    "is-true": ("lamp == True", "lamp != True", [1, 0]),
    "size-negation": ("dice > 3", "dice <= 3", [1, 0]),
    "flipped": ("dice > 3", "3 >= dice", [1, 0]),
}


@pytest.mark.parametrize("shape", list(DECIDES))
def test_an_answer_that_decides_another_test(tmp_path: Path, shape: str
                                             ) -> None:
    first, second, order = DECIDES[shape]
    roll = ROLL + "    $ lamp = renpy.random.choice([True, False])\n"
    out, manifest, _ledger, _err = extract(
        tmp_path, story(first=first, second=second, roll=roll))
    a, b = manifest["branches"][0], manifest["branches"][-1]
    assert b["follows"] == a["id"]
    assert [r["when"] for r in b["routes"]] == [
        [a["routes"][k]["id"]] for k in order]
    check_folder(tmp_path, out, manifest)


def of_three(*heads: str) -> str:
    said = ('"A gull cries."', '"The bay is still."', '"Rain falls."')
    return chain(*zip(heads, said)) + WALK


@pytest.mark.parametrize(("heads", "second", "when"), [
    # A range inside a range.
    (("if dice >= 5", "elif dice >= 3", "else"), "dice >= 3", [[0, 1], [2]]),
    # An `==` against other literals.
    (('if mood == "glad"', 'elif mood == "cross"', "else"),
     'mood == "cross"', [[1], [0, 2]]),
    (('if mood == "glad"', 'elif mood == "cross"', "else"),
     'mood in ("cross", "glad")', [[0, 1], [2]])])
def test_an_answer_of_three_decides_a_test_of_two(
        tmp_path: Path, heads: tuple[str, ...], second: str,
        when: list[list[int]]) -> None:
    script = (STATE + LEAD + ROLL + "    $ mood = feel()\n"
              + of_three(*heads) + SUPPER + later(second)
              + "init python:\n    def feel():\n"
                '        return renpy.random.choice(["glad", "cross"])\n')
    out, manifest, _ledger, _err = extract(tmp_path, script)
    a, b = manifest["branches"]
    assert b["follows"] == a["id"]
    assert [r["when"] for r in b["routes"]] == [
        [a["routes"][k]["id"] for k in ks] for ks in when]
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize(("first", "second"), [
    ("dice >= 3", "dice >= 5"), ("dice == 1", "dice == 2"),
    # A value between two whole numbers would part these.
    ("dice > 3", "dice >= 4")])
def test_an_answer_that_leaves_two_arms_open_asks(
        tmp_path: Path, first: str, second: str) -> None:
    _out, manifest, _ledger, _err = extract(
        tmp_path, story(first=first, second=second,
                        roll="    $ dice = throw()\n", more=THROW))
    assert "follows" not in manifest["branches"][-1]
    assert len(manifest["branches"][-1]["routes"]) == 2


def test_a_question_that_stays_offers_only_what_may_still_be(
        tmp_path: Path) -> None:
    """Who saw a one has gone home: supper cannot ask for it."""
    script = (STATE + LEAD + ROLL
              + chain(("if dice == 1", '"You go home."\nreturn'),
                      ("else", '"The bay is still."')) + WALK
              + "label supper:\n"
              + chain(("if dice == 1", '"Not here."'),
                      ("elif dice == 2", f'"{LIT}"'), ("else", f'"{DARK}"'))
              + '    "Good night."\n    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert "follows" not in manifest["branches"][-1]
    assert [r[1] for r in decision_shape(manifest)["routes"]] == [LIT, DARK]
    assert "Not here." not in texts(manifest)
    assert never(ledger) == [
        "no answer to the test of dice at game/script.rpy:10, which every "
        "way to it passes, leaves it a value that takes it"]


@pytest.mark.parametrize("shape", ["inside", "past-an-ending"])
def test_a_test_one_answer_comes_to_is_read_in_line(tmp_path: Path,
                                                    shape: str) -> None:
    again = '    if dice == 1:\n        "Not here."\n    else:\n' \
            '        "Quiet again."\n'
    script = STATE + LEAD + ROLL + (
        chain(("if dice == 1", '"A gull cries."'),
              ("else", '"The bay is still."\n' + "\n".join(
                  line[4:] for line in again.splitlines())
               + '\n"You wait."'))
        if shape == "inside" else
        chain(("if dice == 1", '"You go home."\nreturn'),
              ("else", '"The bay is still."')) + WALK + again) \
        + '    "Good night."\n    return\n'
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert len(manifest["branches"]) == 1
    assert "Quiet again." in texts(manifest)
    assert "Not here." not in texts(manifest)
    assert len(never(ledger)) == 1
    check_folder(tmp_path, out, manifest)


WEATHER = ("default weather = \"none\"\n"
           "default card = 0\n")


def test_a_test_of_what_a_reduced_chains_arms_set_keeps_to_its_routes(
        tmp_path: Path) -> None:
    """The second chain loses its middle arm to the first one's answer: a
    test of what its arms set follows the two that are left."""
    pick = chain(("if dice == 1", '$ weather = "fair"\n"Fair."'),
                 ("elif dice == 5", '$ weather = "foul"\n"Foul."'),
                 ("else", '$ weather = "grey"\n"Grey."'))
    inside = "\n".join("    " + line for line in pick.splitlines())
    script = (STATE + WEATHER + LEAD + ROLL
              + "    if dice >= 3:\n        jump supper\n    else:\n"
                '        "A low roll."\n' + inside + "\n" + WALK
              + chain(('if weather == "fair"', '"The sun is out."'),
                      ('elif weather == "foul"', '"The rain beats."'),
                      ("else", '"The sky is grey."'))
              + "    jump supper\nlabel supper:\n"
                '    "Supper."\n    return\n')
    out, manifest, _ledger, _err = extract(tmp_path, script)
    picked, sky, _low = manifest["branches"]
    assert [r["when"] for r in sky["routes"]] == [
        [r["id"]] for r in picked["routes"]]
    assert "The rain beats." not in texts(manifest)
    assert [r[1] for r in decision_shape(manifest, 1)["routes"]] == [
        "The sun is out.", "The sky is grey."]


@pytest.mark.parametrize("menus", ["menu", "chain", "label"])
def test_a_test_of_what_only_a_part_left_out_sets_reads_its_default(
        tmp_path: Path, menus: str) -> None:
    """An answer leaves the scene that would set the lamp no reader: a test
    of it is no question."""
    scene = menu('$ lamp = True\n"You pour."', '"You sit down."') \
        if menus != "chain" else chain(
            ("if card == 2", '$ lamp = True\n"You pour."'),
            ("else", '"You sit down."'))
    script = (STATE + "default card = 0\n" + LEAD + ROLL
              + "    $ card = renpy.random.randint(1, 6)\n"
              + chain(("if dice == 1", '"A gull cries."\njump attic'),
                      ("else", '"The bay is still."')) + WALK
              + SUPPER + TEST
              + 'label attic:\n    "The attic."\n'
              + "    if dice == 1:\n"
                '        "One lamp."\n    else:\n'
              + ("        jump loft\n    jump supper\nlabel loft:\n" + scene
                 if menus == "label" else
                 "\n".join("    " + line for line in scene.splitlines()))
              + "\n    jump supper\n")
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert len(manifest["branches"]) == 1
    assert DARK in texts(manifest) and LIT not in texts(manifest)


def test_a_test_that_follows_one_later_read_in_line_goes_with_it(
        tmp_path: Path) -> None:
    """The third test of the count follows the second until a scene no
    answer leads to is left out, and with it the only line that set the
    count otherwise: both are then read in line."""
    test = chain(("if count >= 3", '"Many."'), ("else", '"Few."'))
    script = (STATE + LEAD + ROLL
              + chain(("if dice == 1", '"A gull cries."\njump attic'),
                      ("else", '"The bay is still."')) + WALK
              + "    jump supper\nlabel supper:\n" + test + WALK
              + test.replace("Many", "Still many").replace("Few", "Still few")
              + "    return\n"
              + 'label attic:\n    "The attic."\n    if dice == 1:\n'
                '        "One lamp."\n    else:\n        "Two."\n'
                "        $ count = 4\n    jump supper\n")
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert len(manifest["branches"]) == 1
    assert "Many." not in texts(manifest)
    assert "Still many." not in texts(manifest)
    assert {"Few.", "Still few."} <= set(texts(manifest))


# --- tests named whole ---------------------------------------------------

WHOLE = {
    "joined": ("dice > 3 and lamp", "dice > 3 and lamp"),
    "other-order": ("dice > 3 and lamp", "lamp and dice > 3"),
    "negated": ("dice > 3 and lamp", "not (dice <= 3 or not lamp)"),
    "compared": ("dice > count", "count < dice"),
    "length": ("len(jars) > 2", "len(jars) > 2"),
    "holds": ('"salt" in jars', '"salt" in jars'),
    "attribute": ("helper.oil > 3", "helper.oil > 3"),
}
OIL = ('init python:\n    class Helper(object):\n'
       '        def __init__(self):\n            self.oil = 4\n'
       '        def pour(self):\n            self.oil -= 1\n'
       'default helper = Helper()\n')
# What the values start as is the reader's to say: jars and the counters
# are filled where the two ways of the start may miss it.
FILL = (chain(("if lucky()",
               '$ count += 1\n$ jars.append("salt")\n$ lamp = True')))


@pytest.mark.parametrize("shape", list(WHOLE))
def test_a_test_named_whole_follows_its_first(tmp_path: Path, shape: str
                                              ) -> None:
    first, second = WHOLE[shape]
    out, manifest, _ledger, _err = extract(tmp_path, OIL + story(
        first=first, second=second, roll="    $ dice = 4\n" + FILL))
    a, b = manifest["branches"][-2:]
    assert b["follows"] == a["id"]
    assert [r["when"] for r in b["routes"]] in (
        [[a["routes"][0]["id"]], [a["routes"][1]["id"]]],
        [[a["routes"][1]["id"]], [a["routes"][0]["id"]]])
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize(("shape", "between"), [
    ("joined", "    $ lamp = False\n"),
    ("compared", "    $ count += 1\n"),
    ("length", '    $ jars.append("oil")\n'),
    ("holds", '    $ jars.remove("salt")\n'),
    ("holds", "    $ shelf = jars\n    $ shelf.pop()\n"),
    ("length", "    $ renpy.random.shuffle(jars)\n"),
    ("attribute", "    $ helper.pour()\n"),
    ("attribute", "    $ helper = Helper()\n"),
    ("attribute", '    $ setattr(helper, "oil", 1)\n')])
def test_a_part_of_a_whole_test_set_between_asks(
        tmp_path: Path, shape: str, between: str) -> None:
    first, second = WHOLE[shape]
    _out, manifest, _ledger, _err = extract(tmp_path, OIL + story(
        between, first=first, second=second, roll="    $ dice = 4\n" + FILL))
    assert "follows" not in manifest["branches"][-1]


def test_an_attribute_worked_out_each_time_asks(tmp_path: Path) -> None:
    script = story(first="helper.oil > 3", second="helper.oil > 3",
                   roll="    $ dice = 4\n") + (
        'init python:\n    class Helper(object):\n        @property\n'
        '        def oil(self):\n'
        '            return renpy.random.randint(1, 6)\n'
        'default helper = Helper()\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert not any("follows" in b for b in manifest["branches"])


# --- a plain flag every way leaves alike ---------------------------------

def test_a_flag_every_way_sets_alike_is_read_in_line(tmp_path: Path
                                                     ) -> None:
    script = (STATE + LEAD + menu('$ lamp = True\n"You pour."',
                                  '"You sit down."')
              + '    "Dusk."\n    $ lamp = True\n' + SUPPER + TEST)
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert len(manifest["branches"]) == 1
    assert LIT in texts(manifest) and DARK not in texts(manifest)
    assert never(ledger) == [
        "no value lamp has on a way to the test takes it"]
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("shape", ["unreached", "by-name", "python"])
def test_a_flag_a_line_off_the_ways_may_set_asks(tmp_path: Path, shape: str
                                                 ) -> None:
    """A scene the converter finds no way to, a name and a function: each
    may be a way to the other arm that it missed."""
    more = {"unreached": 'label attic:\n    "The attic."\n'
                         '    $ lamp = False\n    jump supper\n',
            "by-name": 'init python:\n    def out():\n'
                       '        globals()["lamp"] = False\n',
            "python": "init python:\n    def out():\n"
                      "        global lamp\n        lamp = False\n"}[shape]
    script = (STATE + LEAD + '    "Dusk."\n    $ lamp = True\n' + SUPPER
              + TEST + more)
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert asks(manifest)


@pytest.mark.parametrize("block", [
    "if out_late():\n            lamp = True\n        else:\n"
    "            lamp = False",
    "lamp = False\n        if out_late():\n            lamp = True"])
def test_a_block_of_python_that_may_leave_a_flag_either_way_asks(
        tmp_path: Path, block: str) -> None:
    script = (STATE + LEAD + f"    python:\n        {block}\n" + SUPPER
              + TEST)
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert asks(manifest)


# --- a story begun at a `--label` ----------------------------------------

def test_a_tie_on_a_value_set_before_the_label_asks(tmp_path: Path) -> None:
    """The choice that sets nothing keeps what the lines before the porch
    left, which the converter does not know."""
    script = (STATE + LEAD + '    $ lamp = True\n    jump porch\n'
              'label porch:\n    "The porch is dry."\n'
              + menu('$ lamp = True\n"You pour."', '"You sit down."')
              + SUPPER + TEST)
    _out, manifest, _ledger, _err = extract(tmp_path, script,
                                            "--label", "porch")
    assert "follows" not in manifest["branches"][-1]
    assert {LIT, DARK} <= set(texts(manifest))


def test_a_line_before_the_label_that_the_story_comes_to_again(
        tmp_path: Path) -> None:
    """The game's start calls the shed on its way to the porch, and the
    supper leads to it again: read from the porch, it is no way to the
    test, yet what it set may still stand."""
    script = (STATE + LEAD + "    call shed\n    jump porch\n"
              'label porch:\n    "The porch is dry."\n'
              + menu('$ lamp = True\n"You pour."', '"You sit down."')
              + SUPPER + TEST.replace("    return\n", "    jump shed\n")
              + 'label shed:\n    "The shed."\n    $ lamp = True\n'
                "    return\n")
    _out, manifest, _ledger, _err = extract(tmp_path, script,
                                            "--label", "porch")
    assert "follows" not in manifest["branches"][-1]
    assert {LIT, DARK} <= set(texts(manifest))


def test_a_tie_whose_choices_all_set_it_stays(tmp_path: Path) -> None:
    script = (STATE + LEAD + '    $ lamp = True\n    jump porch\n'
              'label porch:\n    "The porch is dry."\n'
              + menu('$ lamp = True\n"You pour."',
                     '$ lamp = False\n"You sit down."') + SUPPER + TEST)
    out, manifest, _ledger, _err = extract(tmp_path, script,
                                           "--label", "porch")
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])
    check_folder(tmp_path, out, manifest)


# --- a variable set by its name ------------------------------------------

@pytest.mark.parametrize("where", ["block", "scene"])
@pytest.mark.parametrize("line", [
    'globals()["lamp"] = True', 'setattr(store, "lamp", True)',
    'put("lamp", True)', None])
def test_a_variable_set_by_its_name_is_not_tied(
        tmp_path: Path, line: str | None, where: str) -> None:
    """Item 5's tie and the older rule's, by where the choice sets it."""
    fill = "$ lamp = True" if where == "block" else "jump shed"
    script = (STATE + LEAD + menu(f'{fill}\n"You pour."', '"You sit down."')
              + "    call screen wall\n" + SUPPER + TEST
              + 'label shed:\n    "The shed."\n    $ lamp = True\n'
                "    jump supper\n"
              + 'init python:\n    def put(name, value):\n'
                "        setattr(store, name, value)\n"
                "    def light():\n        " + (line or "pass") + "\n"
              + 'screen wall():\n    vbox:\n        textbutton "Wall" action '
              + ("Function(light)" if line else 'SetVariable ("lamp", True)')
              + '\n        textbutton "Go" action Return()\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert "follows" not in manifest["branches"][-1]
    assert ledger["conditions"][-1]["readerPicks"].startswith("lamp ")


@pytest.mark.parametrize("listed", [True, False])
def test_only_a_name_handed_on_is_set_by_it(tmp_path: Path, listed: bool
                                            ) -> None:
    """A debug screen sets each variable of its list by its name; one that
    it only reads by name, as is a label's, is not in it."""
    script = (STATE + LEAD + menu('$ lamp = True\n"You pour."',
                                  '$ lamp = False\n"You sit down."')
              + SUPPER + TEST
              + "define shown = "
              + ('["count", "lamp"]\n' if listed else '["count"]\n')
              + 'screen board():\n    vbox:\n        for one in shown:\n'
                '            textbutton one action SetVariable(one, 1)\n'
                '        if getattr(store, "lamp"):\n'
                '            text "Lit"\n'
                '        textbutton "Lamp" action Jump("lamp")\n'
                'label lamp:\n    "The lamp room."\n    jump supper\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert ("follows" in manifest["branches"][-1]) is not listed


# --- the plays that check a tie ------------------------------------------

def test_a_play_takes_a_variable_a_function_sets_for_unknown(
        tmp_path: Path) -> None:
    """The function may close the gate, so no reader need come back to the
    lamp with it lit: read as open for good, a play would take the tie
    away."""
    script = (STATE + "default gate = True\n" + LEAD + "    jump evening\n"
              'label evening:\n    "Evening."\n'
              + menu('$ lamp = True\n"You pour."', '"You sit down."')
              + "    $ shut()\n"
              + chain(("if gate", '"The gate stands open."\njump evening'))
              + SUPPER + TEST
              + "init python:\n    def shut():\n        global gate\n"
                "        gate = False\n")
    from kinetic_extract import tie_checks
    seen: list[object] = []
    real = tie_checks.TieChecks._value

    def value(self: object, values: dict, name: str) -> object:
        got = real(self, values, name)   # type: ignore[arg-type]
        if name == "gate":
            seen.append(got)
        return got

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tie_checks.TieChecks, "_value", value)
        extract(tmp_path, script)
    assert seen and True not in seen
