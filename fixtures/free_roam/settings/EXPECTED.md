# settings: a content toggle, a save-migration block and a gallery replay

Settings that look like story (docs/free-roam/settings-and-editions.md):

- a content toggle, `persistent.show_blood`, set in `screen
  content_options` (`ToggleField`), that picks the duel's lines;
- `label after_load`, Ren'Py's hook after a load, repairing saves older
  than `save_version` 2 and saying so;
- `screen extras_gallery`, whose "The duel" replays the story's own
  `duel` (its `if _in_replay:` line only the replay shows) and "The
  lake" replays `lake_replay`, a copy of the lake scene kept for the
  gallery.

The settled answer: content toggles take their hints value, else all
content on; save migration blocks and gallery replay labels are left out
of the story and reported, a gallery's copy of a scene counting as
dropped (`gallery copy`), not unreached (docs/plan.md Phase 68 item 12).

## The story as it reads

1. `start`: Vale's opening line.
2. `duel`, with the blood shown: "First blood ends it.", the two blood
   lines, "Yield?", "Never. But I'll stop."
3. `lake`: three lines, and the story ends.

## Decisions

None.

## Dropped

- `setting`: line 43, the duel's line with the blood hidden.
- `gallery copy`: line 47, the duel's `if _in_replay:` line, and lines
  61 to 63, `lake_replay`.
- `save migration`: line 71, `after_load`'s line.

## Coverage once converted

```text
say lines: 15
placed: 9
dropped: setting 43; gallery copy 47,61-63; save migration 71
unreached: none
```
