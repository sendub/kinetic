# Content toggles, persistent data, editions and episode builds

Variables that look like story state to a static walk but are settings, a
build's history or a repair job.

## What the corpus shows

- **Content toggles.** Switches for kinds of content (unfaithful partners,
  gore, sharing, censorship, characters' ages), some changeable mid-game.
  Found in about 10 games. They gate scenes as story flags do.
- **Persistent data.** A scene that plays once per install and then moves
  to a gallery, hints shown only when a persistent toggle is on.
- **Editions and patches.** A patch flag, "soft" versions of files, bonus
  packs, difficulty presets, Patreon-only options, and options marked
  "(disabled)" for a future update.
- **Version select.** A label chosen by the build's version number, or a
  chapter select built by string joining.
- **Save migration.** Blocks that run after a load and set counters and
  flags to repair saves from older versions. Found in about 4 games. They
  read like gates and effects.
- **Episode builds.** The hand-converted game ships each episode as its
  own build, the later ones cumulative, each starting from an imported
  save or a quick-start questionnaire. One linear sequel in another game
  is reachable only through a hub's exit.
- **Questionnaires.** A game asks the reader what happened last season,
  then sets the flags.
- **Gallery copies.** Replay galleries hold a second copy of every scene:
  4,558 lines in one game, 104,000 in another, and one game's gallery is
  a third of its script. They inflate counts of unreached lines and can
  pass as alternative routes.
- **Dead code.** Labels nothing reaches, flags nothing sets, a computed
  label name whose bug makes some targets unreachable in play.

## Candidate solutions

- **Toggles are converter options**, not decisions: the hints file or a
  command option fixes each (all content on by default), and the report
  names what each toggle hid.
- **Persistent data as a first playthrough**: every persistent value at
  its starting value.
- **Editions**: the fullest edition, options marked disabled treated as
  unreachable, as the hand conversion did.
- **Save migration and gallery labels left out of the story graph**: the
  converter finds them by their entry (after-load hooks, replay actions)
  and reports them.
- **Episode builds** converted in order into one story, each build's
  entry state taken from the previous build's simulated end; a
  questionnaire becomes an entry decision or a hints-file answer.

## What Phase 68 built

The candidate solutions were taken as they stand
([docs/extracting.md](../extracting.md), "Settings, galleries and save
migration"): all content on unless the hints file's `settings` says
otherwise, a first playthrough's persistent values, the fullest edition,
and gallery copies and `after_load` out of the story and reported. A
label only the gallery names counts as a copy only when the story
reaches the scene it copies. Episode builds join in order, each starting
where the last ends ([docs/extracting.md](../extracting.md), "Several
episodes, one game").

Not settled by the converter: a persistent value the story itself writes
outside a menu, such as an unlock. Its tests are read as any other test
on persistent data. Save migration is found by `label after_load` alone.
