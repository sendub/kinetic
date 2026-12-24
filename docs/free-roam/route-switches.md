# Exclusive routes per character and across the game

Some free-roam choices are real forks: a switch the reader sets once that
decides which content plays from then on. Found in about 7 games.

## What the corpus shows

- **A switch per character arc.** Six arcs in one game each have their own
  exclusive switch (two or three ways), local to that arc's scenes.
  Another game swaps a character's whole dialogue tree by a body change
  the reader picks; a theft in another bars a location for good and swaps
  in a different chain.
- **A switch across the game.** One game's loyal or unfaithful switch
  changes scenes everywhere. Another has three factions that exclude each
  other, each owning about 20 events. One series lets the reader pick
  between alternative day schedules early on, then looks the day labels
  up by a computed name.
- **Entry choices.** The hand-converted game starts later episodes from a
  questionnaire or an imported save, with three entries leading to
  different stories.

## How they unfold

- **A local switch** becomes one Kinetic decision where the game sets it,
  and the arc's later scenes follow it (`follows` and `when`). Six local
  switches stay six decisions, not 2^5 x 3 versions, because each arc's
  content follows only its own switch.
- **A global switch** has three possible shapes:
  - one merged layout in today's format: the switch is a decision whose
    routes rejoin at once, scenes every version has are laid out once,
    and each scene or run of scenes only some versions have is a
    decision that follows the switch (`follows` and `when`), the other
    versions passing it at its `continueAt`. A scene two versions place
    in conflicting orders is copied per version. Linear conversions
    already gate scattered `if route == ...` chains this way;
  - whole versions, the shared scenes repeated in each route;
  - whole versions through shared spans that go on in each route
    afterwards, which the format cannot do yet
    ([prerequisites.md](prerequisites.md)). The reading is the same as
    the merged layout's; only the branch map differs, drawing each
    version as one lane instead of one line with many small forks.
- **Factions** are a global switch with three routes, each a story of its
  own past the switch.
- **Entry choices** are a decision at the start, one route per entry.

Settled 2026-12-16: the merged layout in today's format, every version
offered by default, the hints file able to drop versions. Lanes through
shared spans wait for the docs/future.md entry "Shared spans reached
through calls or ending in a rejoin".

## What Phase 68 built

Local and global switches come out as settled, a scene the versions
place in conflicting orders copied into each
([docs/extracting.md](../extracting.md), "Decisions in the unfolded
story"). One world plays at most eight versions, and six values of one
name. The hints file's `versions` drops a side, and its `entry.answers`
settles an entry questionnaire.

Not built: a lane per version on the branch map, which waits as above.
