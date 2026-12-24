# Repeatable scenes, escalation ladders, grind and empty visits

A hub game plays the same place many times. What a visit shows depends on
how often the reader has been there, and much of it carries no story.

## What the corpus shows

- **Escalation ladders.** Visit N of a spot plays step N, up to the last
  step, which then repeats. The dominant shape in one game; found in
  about 8. Steps may carry their own forks.
- **Variants by stat tier.** One scene with variants chosen by an
  affection or corruption level.
- **First-time lines.** A repeatable scene with a longer first visit and a
  short repeat, or a prompt asking whether to replay it.
- **Grind.** Jobs, shifts, chores, training montages and photo shoots
  repeated for money or points. Found in about 18 games. Some grind
  scenes hold real story text (a chore shown once with new pictures).
- **Empty visits and refusals.** "Nobody is here", "the office is closed",
  "I can't do this yet", "I need better sneaking". Found in every
  free-roam game.
- **The heroine as an object.** Clicking the reader's own character for a
  line of monologue, keyed to the current state.
- **Lines shown by a screen.** Flavour lines on hotspots, drawn by a
  screen action rather than a say statement (34 such lines in one game),
  and chat messages built by Python method calls (about 1,000 in
  another).

## Candidate solutions

- **Ladders unfold as steps.** Each step once, in order, placed by the
  simulation where its gate first holds. The repeating last step plays
  once. Forks inside a step stay decisions.
- **Tiers in ascending order**, each variant once, where the value only
  rises.
- **First-time text kept, repeats dropped.** A short repeat that adds
  nothing goes; a repeat with new text is a step of its own.
- **Grind: one instance or none.** Drop it, or keep one instance where it
  carries story text. The hand conversion's rule, from the user: "Omit
  repeated chores, travel, credits, music, sound effects and minor
  state-only variants", and for chores with new pictures, place them "at
  appropriate points on different days in the main plot line".
- **Empty visits and refusals dropped.** They are the hub's furniture.
- **Lines outside say statements** need the converter to read screen
  actions and the game's chat functions, or they are lost silently; the
  report should count them.

## The cost of dropping

Every dropped line is content the reader of the original could have seen.
The converter must report what it dropped and why (grind, empty visit,
repeat), so the user can tell a policy loss from a missed scene
([reader-and-checks.md](reader-and-checks.md)).

Settled 2026-12-16: new content only. Ladder steps and tier variants
once each, in order; first visits and repeats with new text kept; a grind
instance kept only when it shows a line or picture no kept instance
showed, kept chores on different days; empty visits, refusals and plain
repeats dropped. The coverage report counts every dropped line by kind
(grind, empty visit, refusal, repeat, losing outcome), and the hints file
keeps or drops single scenes. Refusals are dropped even when they escalate
with new lines; a kept one is placed after the round in which its gate
first holds.

## What Phase 68 built

Ladders, tiers, first visits, grind and refusals come out as settled
([docs/extracting.md](../extracting.md), "The simulation by story day"
and "Screen hubs"). A passed grind visit shows no line of its own, so
the coverage report counts no `grind` lines; the hub's ledger record
counts the visits. The hints file's `scenes` keeps or drops a single
scene.

Not built: lines a screen draws or a Python function adds to a chat.
They are no say statements, so they are neither converted nor counted
([docs/extracting.md](../extracting.md), "Coverage of the script").
