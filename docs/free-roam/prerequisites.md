# The two entries named as prerequisites

docs/future.md's "Free-roam stories" entry (now docs/plan.md Phase 68)
pointed at two other entries.

## Shared spans reached through calls or ending in a rejoin

That entry is about today's converter walking Ren'Py label flow: a span
reached from routes inside called labels, and hub labels read past a
callee's `return` that end in several ways or a rejoin. An unfolding
converter places scenes itself, so most of the call and return problems
of the walk do not arise: a scene called from five rooms is placed once,
where the simulation first plays it.

One part of the entry is needed: a span that several routes go on to and
that then goes on in each route's own continuation. It appears when:

- a stance or a global switch makes versions of the story that share most
  of their scenes ([accumulated-values.md](accumulated-values.md),
  [route-switches.md](route-switches.md));
- a choice inside a chain forks briefly and later scenes differ only in a
  few lines.

Without it the converter need not repeat the shared scenes: one merged
layout lays them out once, and each scene only some versions have
becomes a decision that follows the switch (`follows` and `when`), as
linear conversions already gate scattered `if route == ...` chains. The
reading is the same; the span would only let the branch map draw each
version as one lane. So it is not a prerequisite for this work at all
(settled 2026-12-16; [route-switches.md](route-switches.md)).

## Story state

That entry asks for the player to keep story variables, so that
free-roam gates, values that differ by path and conditional menu choices
are designed once.

The survey supports the user's position for free-roam: most gating
variables are the clock, grind-fed resources, progress counters and
settings, and an unfolding converter resolves all of them at conversion
time. `follows` already carries "content an earlier pick chose".

Story state would still be the exact answer for two smaller things:

- values fed by many of the reader's picks, in a handful of games, where
  the alternatives are versions, a policy or a decision at the threshold
  ([accumulated-values.md](accumulated-values.md));
- a menu option the game shows disabled to a reader who cannot afford it,
  which an unfolded story either offers to everyone or hides from
  everyone.

So story state is not a prerequisite. Its entry could be narrowed to
those two, or closed, once the user decides how reader-fed values are
handled.

## What Phase 68 built

The phase needed neither entry. A switch or a meter becomes one merged
layout in today's format ([docs/extracting.md](../extracting.md),
"Decisions in the unfolded story"), and the player keeps no state. Both
stay in docs/future.md, as "Shared spans reached through calls or ending
in a rejoin" and "Story state", narrowed to what is left: one lane per
version on the branch map, values that differ by path, and options the
game shows disabled.
