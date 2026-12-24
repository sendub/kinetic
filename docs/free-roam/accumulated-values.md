# Money, points and stats

Values that grow or shrink over many small steps and gate scenes, choices
or endings by threshold. Found in about 18 of the 25 free-roam games. This
is where unfolding is hardest, and where the case for story state is made.

## Three kinds, by what feeds them

The kind decides the treatment, so a converter has to tell them apart.

- **Fed by grind.** Money from jobs, research points, energy, skills or
  affection points earned by repeating a visit. The reader can always
  raise them by grinding more, so every threshold is met in the end. One
  game needs about 105 visits for one character's top affection tier;
  another gates story steps on 3,500 to 40,000 points. Found in about 18
  games.
- **Fed by the reader's picks.** A stance or morality meter, corruption,
  kindness: each menu pick adds or subtracts, and later options, line
  variants and endings test the total. Strong in 4 or 5 games: one game
  gates 67 menu options on corruption; the hand-converted game's stance
  meter picks kind or harsh lines and two endings, and 654 of its menu
  options carry conditions on money, corruption, relationship or a
  visit count.
- **Fed by random rolls.** Stats that move by dice on every action, buffs
  bought in a shop, a satisfaction meter with a middle band. Found in 2
  or 3 games; one game makes 1,057 random calls.

Some values mix kinds, and some can fall (anger, decay, a cap), which turns
a threshold into a fork that a reader can cross both ways.

## Why each is hard

- **Grind** is easy to collapse: assume every threshold is met and drop
  the grinding. One game's own "skip this scene" button for its grind
  shows its author agrees. The cost: a scene that is only reachable after
  grinding has no natural place, and repeat-visit text is lost
  ([repeats-and-ladders.md](repeats-and-ladders.md)).
- **Reader picks** cannot be collapsed: the link between an early choice
  and a later option is the story. Unfolding it exactly means one copy of
  the later story per reachable value of the total; with tens of picks
  each moving a meter by 1 to 5, that is hundreds of copies. Kinetic's
  `follows` records the last pick at one decision, not a sum over many.
- **Random rolls** have no reader to ask. A total built from dice cannot
  become a choice without inventing one.

## Candidate solutions

- **Assume met** (grind, and dice-fed values that only rise): show the
  passing variant of every gate, drop refusals ("you need more money") and
  the grind, keep one instance of grind text where it is story.
- **Ascending tiers** (a stat that only rises picks a scene's variant):
  lay the variants out in tier order, low then high
  ([repeats-and-ladders.md](repeats-and-ladders.md)).
- **A persona chosen up front** (reader-fed values): one decision near the
  start ("kind" or "harsh"), each route a whole version of the story with
  every pick made in that stance. Two or three versions, not hundreds.
  Story parts that do not depend on the stance are laid out once, the
  rest following the up-front decision, as for a global switch
  ([route-switches.md](route-switches.md)).
- **A policy, not a choice** (reader-fed values): the converter follows
  one stance throughout, as the hand conversion followed one route with a
  stated rule ("the selected route is the corrupt route"), and offers the
  other stance's lines only where they show something new.
- **A decision at the threshold** (reader-fed values with few gates):
  where a later option or ending depends on the total, ask the reader
  there ("did she stay kind?") instead of tracking the picks. Cheap, but
  it lets the reader contradict the picks they made.
- **Keep the value** (docs/future.md, "Story state" and "Values that
  differ by path"): the player sums the picks and tests the gates. Exact,
  but the player then holds game state, and every control that jumps
  (bookmarks, the branch map, the wheel, `u`) has to rebuild it.

The survey's evidence: grind-fed values, which are most of them, need no
state. Reader-fed values in a handful of games are the only place where
the unfolded story either grows versions, follows a policy, or needs
state.

Settled 2026-12-16: reader-fed values get a decision at each threshold,
worded by its condition, as linear games get now; the hints file names no
policy.

## What Phase 68 built

- **Grind-fed values.** A value spent or raised outside the reader's
  picks is a `resource`. Visits that only raise it are passed, and when
  no grind opens anything more it is taken as met, so every threshold
  comes in ascending order ([docs/extracting.md](../extracting.md), "The
  simulation by story day").
- **Reader-fed values.** A meter the reader's menus move is played once
  per range its tests tell apart, up to six, and what differs is a
  decision worded by the range, such as `trust 4 or more`
  ([docs/extracting.md](../extracting.md), "Decisions in the unfolded
  story").
- **Dice-fed values.** A test that draws holds, and a roll that is
  played again on a loss keeps its winning arm
  ([docs/extracting.md](../extracting.md), "Rolls, pools and
  minigames").

Not built: a persona chosen up front, a policy that follows one stance,
and values kept by the player. A meter whose tests need more than six
ranges, or eight versions in all, leaves its world as the scripts are
written.
