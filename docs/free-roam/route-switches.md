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
- **A global switch** is a decision whose routes are whole versions of
  the rest of the story. Content the versions share is either repeated in
  each route or laid out once in a shared span that goes on in each route
  afterwards, which the format cannot do yet
  ([prerequisites.md](prerequisites.md)).
- **Factions** are a global switch with three routes, each a story of its
  own past the switch.
- **Entry choices** are a decision at the start, one route per entry.

To settle: whether a global switch's versions share their common scenes
(a format change) or repeat them, and whether a converter offers every
version or the hints file picks some.
