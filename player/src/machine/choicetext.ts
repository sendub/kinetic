// The words a choice screen draws (docs/plan.md Phases 13, 18, 20). The
// `#choice` overlay (render/choice.ts) draws these strings and the machine's
// play-all countdown (`choiceCountdownMs`) counts them, so both read one
// source: a word the reader sees is a word the countdown times, in the UI
// language in force (the catalogue, ../i18n/catalogue.ts). Pure, no DOM.

import { isolated, t } from "../i18n/catalogue.ts";
import { shownText } from "./texttags.ts";
import type { AutoPickView, ChoiceView, MachineSettings } from "./types";

/** The label of the `continueAt` offer row. */
export function continueLabel(): string {
  return t("choice.continue");
}

/** The marker beside a route that has already been played in this save. */
export function seenMarker(): string {
  return t("choice.seen");
}

/** What the auto-pick status line says before the countdown. */
export type AutoPickLead = Pick<AutoPickView, "backFromLabel" | "whole">;

/**
 * The auto-pick status line: the jump back (on a re-offer, its route label
 * quoted so its words read apart from the line's own), then the
 * countdown's whole seconds left. At a choice later scenes depend on
 * (docs/plan.md Phase 69 item 2b) it says so instead, and on coming back
 * how many of its routes are read and which is next. The picked phase shows the same line as
 * the countdown's last frame (docs/progress.md Phase 24: the pick changes
 * only the row highlight), so there is no picked wording.
 */
export function autoPickStatus(
  auto: AutoPickLead,
  secondsLeft: number,
): string {
  if (auto.whole !== undefined) {
    const { read, count, label } = auto.whole;
    return read === 0
      ? t("choice.autoPickWhole", { seconds: secondsLeft })
      : t("choice.autoPickWholeBack", {
          read,
          count,
          label: isolated(shownText(label)),
          seconds: secondsLeft,
        });
  }
  return auto.backFromLabel === undefined
    ? t("choice.autoPick", { seconds: secondsLeft })
    : t("choice.autoPickBack", {
        label: shownText(auto.backFromLabel),
        seconds: secondsLeft,
      });
}

/**
 * Every word a counting-down play-all choice screen shows, space-joined:
 * the prompt, the status line (with its lead, `auto`),
 * each route label with its `seen` marker, and the return row when drawn.
 * Left out: the key hint under the prompt (the same instructions on every
 * choice screen) and the row number badges.
 */
export function choiceScreenText(
  view: Pick<ChoiceView, "prompt" | "routes" | "continueOption">,
  auto: AutoPickLead = {},
): string {
  const status = autoPickStatus(auto, 1);
  // The prompt and labels as shown, their text tags read (docs/plan.md
  // Phase 57 item 2): a tag is not a word the reader reads.
  const rows = view.routes.map((route) =>
    route.seen
      ? `${shownText(route.label)} ${seenMarker()}`
      : shownText(route.label),
  );
  if (view.continueOption === true) rows.push(continueLabel());
  return [shownText(view.prompt), status, ...rows].join(" ");
}

/** The rows a choice screen offers: its routes plus the return row. */
export function choiceRowCount(
  view: Pick<ChoiceView, "routes" | "continueOption">,
): number {
  return view.routes.length + (view.continueOption === true ? 1 : 0);
}

/**
 * Comprehension time a choice screen gets on top of reading its words
 * (docs/plan.md Phase 20): a base for taking in the question, plus a share
 * per row offered for weighing it, both at the reader's speed.
 */
export const CHOICE_BASE_MS = 1500;
export const CHOICE_PER_ROW_MS = 1000;

/**
 * `Play all routes` (docs/plan.md Phase 18): the shortest countdown before
 * a choice is answered — longer when its words need more reading time — and
 * how long the picked row stays highlighted before the route starts.
 */
export const AUTO_PICK_MIN_MS = 2500;
export const AUTO_PICK_SHOW_MS = 700;

/**
 * The play-all countdown on a choice screen: reading time for every word
 * on it (`choiceScreenText`, at `msPerChar` per codepoint) plus the
 * comprehension time for its rows, all divided by the reading speed, never
 * under `AUTO_PICK_MIN_MS`.
 */
export function choiceCountdownMs(
  text: string,
  rows: number,
  settings: Pick<MachineSettings, "msPerChar" | "readingSpeed">,
): number {
  const reading = [...text].length * settings.msPerChar;
  const comprehension = CHOICE_BASE_MS + CHOICE_PER_ROW_MS * rows;
  return Math.max(
    AUTO_PICK_MIN_MS,
    (reading + comprehension) / settings.readingSpeed,
  );
}
