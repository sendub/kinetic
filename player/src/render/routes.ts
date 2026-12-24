// Route announcements (docs/plan.md Phase 16, Branches): make a branch
// journey legible with the shell's `#flash` pill — "Route: <label>" when a
// route becomes current (a manual pick OR a play-all auto-pick), and, when
// the journey jumped BACK in time to take it, "Back to try another route"
// first. The machine is unchanged: a route entry is observed as a state
// transition — the innermost open route frame appears or changes, and the
// cursor lands on that route's first item, which is exactly what
// `enterRoute` does (`choose`, auto-pick). A bookmark `goTo` changes no
// frame, so it announces nothing; a bookmark restore landing mid-route
// announces nothing either, and one landing exactly on a route's first
// item simply names where the reader now is. The wheel and `e` walk the
// story, opening each screen's frames — walking into a route would look
// like an entry — so the shell marks those moves `quiet` and they announce
// nothing (docs/plan.md Phase 27: a wheel step answers nothing).
//
// Where Play all routes went elsewhere in the story by itself
// (`MachineState.jumped`, docs/plan.md Phase 69 item 2b) one pill says why
// on the item it landed on: `jumpMessage`. It takes the place of the pill of
// a route it names itself; it holds until it has had time to be read
// (`jumpPillMs`) or the next key.

import { everyWording, isolated, t } from "../i18n/catalogue.ts";
import { CHOICE_BASE_MS } from "../machine/choicetext.ts";
import type { Machine } from "../machine/machine";
import { shownText } from "../machine/texttags.ts";
import type {
  ContextFrame,
  JumpView,
  MachineSettings,
  Manifest,
} from "../machine/types";
import { ROUTE_PILL_MS } from "./app.ts";
import { cutShort, LINE_TIP_LABEL, LINE_TIP_PROMPT } from "./branchmap.ts";

/** The pill shown when the journey jumps back to take another route. */
export function backJumpMessage(): string {
  return t("pill.backJump");
}

/** The pill naming the route the reader has just entered. */
export function routeFlashLabel(label: string): string {
  return t("pill.route", { label });
}

/** The game's words a jump's pill quotes, in the language shown. */
export interface JumpWords {
  /** The decision's question, or null when it has none of the game's own. */
  prompt(decisionId: string): string | null;
  label(decisionId: string, routeId: string): string;
}

type PromptIn = (decisionId: string, base: string) => string;
type LabelIn = (decisionId: string, routeId: string, base: string) => string;

/**
 * The words of `manifest` for the pills, shown through `prompt` and `label`
 * (absent: the manifest's own). The question the converter writes where the
 * script tests what happened before is not the author's: none.
 */
export function createJumpWords(
  manifest: Manifest,
  prompt: PromptIn = (_, base) => base,
  label: LabelIn = (_decision, _route, base) => base,
): JumpWords {
  const stock = everyWording("converter.condition.prompt");
  const branch = (id: string) =>
    manifest.branches?.find((other) => other.id === id);
  return {
    prompt(decisionId) {
      const base = branch(decisionId)?.prompt ?? "";
      if (stock.has(base)) return null;
      const shown = shownText(prompt(decisionId, base)).trim();
      return shown === "" ? null : shown;
    },
    label(decisionId, routeId) {
      const base =
        branch(decisionId)?.routes.find(({ id }) => id === routeId)?.label ??
        "";
      return shownText(label(decisionId, routeId, base));
    },
  };
}

/** What the pill says where Play all routes jumped to (`JumpView`). */
export function jumpMessage(jump: JumpView, words: JumpWords): string {
  const label = isolated(
    cutShort(words.label(jump.decisionId, jump.routeId), LINE_TIP_LABEL),
  );
  switch (jump.kind) {
    case "route": {
      const which = { label, nth: jump.nth, total: jump.of };
      const prompt = words.prompt(jump.decisionId);
      if (prompt === null) return t("pill.goBackUnnamed", which);
      const choice = isolated(cutShort(prompt, LINE_TIP_PROMPT));
      return t("pill.goBack", { choice, ...which });
    }
    case "part":
      return t("pill.nextPart", { label });
    case "pick":
      return t("pill.otherPick", { label });
    case "test":
      return t("pill.otherOutcome", { label });
    case "on":
      return t("pill.goOn");
  }
}

/**
 * How long a jump's pill holds: the time to take in a screen that changed
 * and to read `text`, at the reader's speed, never under a route pill's.
 */
export function jumpPillMs(
  text: string,
  settings: Pick<MachineSettings, "msPerChar" | "readingSpeed">,
): number {
  const reading = [...text].length * settings.msPerChar;
  return Math.max(
    ROUTE_PILL_MS,
    (CHOICE_BASE_MS + reading) / settings.readingSpeed,
  );
}

/** What one state snapshot says about the route context. */
export interface RouteObservation {
  readonly cursor: number;
  /** The innermost open frame, or null at the top level. */
  readonly frame: ContextFrame | null;
  /**
   * True while a play-all auto-pick is on the open choice (docs/plan.md
   * Phase 18): an entry that follows one already had its jump back
   * explained on the choice screen, so only the route pill shows.
   */
  readonly autoPick?: boolean;
}

/**
 * Every route's FIRST item index mapped to its label. A route entry always
 * lands on its first item, so this is the announcement lookup; an index is
 * at most one route's start (route spans tile their region).
 */
export function routeStartLabels(
  manifest: Manifest,
  label?: (decisionId: string, routeId: string, base: string) => string,
): ReadonlyMap<number, string> {
  const labels = new Map<number, string>();
  const branches = manifest.branches ?? [];
  if (branches.length === 0) return labels;
  const byId = new Map<string, number>();
  manifest.items.forEach((item, index) => {
    if (!byId.has(item.id)) byId.set(item.id, index);
  });
  for (const branch of branches) {
    for (const route of branch.routes) {
      const start = byId.get(route.start);
      if (start === undefined) continue;
      // The label in the shown language (docs/plan.md Phase 56 item 3),
      // as plain shown text: a pill draws no emphasis (Phase 57 item 2).
      labels.set(
        start,
        shownText(
          label === undefined
            ? route.label
            : label(branch.id, route.id, route.label),
        ),
      );
    }
  }
  return labels;
}

function sameFrame(a: ContextFrame | null, b: ContextFrame | null): boolean {
  return (
    a !== null && b !== null && a.decision === b.decision && a.route === b.route
  );
}

/**
 * The pills to show as the route context moves from `prev` to `next`:
 * nothing unless a frame appeared or changed (a route became current) AND
 * the cursor sits on that route's first item — the entry `enterRoute`
 * makes. A backward cursor on such an entry is a jump back in time, so the
 * "Back to try another route" pill comes first; the route pill follows.
 */
export function routeAnnouncementsFor(
  prev: RouteObservation,
  next: RouteObservation,
  labels: ReadonlyMap<number, string>,
): readonly string[] {
  if (next.frame === null || sameFrame(prev.frame, next.frame)) return [];
  const label = labels.get(next.cursor);
  if (label === undefined) return [];
  const route = routeFlashLabel(label);
  if (prev.autoPick === true) return [route];
  return next.cursor < prev.cursor ? [backJumpMessage(), route] : [route];
}

export interface RouteAnnouncementsOptions {
  machine: Machine;
  manifest: Manifest;
  /** Show the pills, in order: the next only after the former has shown. */
  flash(messages: readonly string[]): void;
  /** Show the pill of a jump Play all routes made; absent: none shows. */
  flashJump?(message: string): void;
  /**
   * True while the state change being observed is a timeline move (a
   * wheel step or `e`): the observation moves on, nothing is announced.
   */
  quiet?: () => boolean;
  /**
   * A route's label in the shown language (docs/plan.md Phase 56 item 3);
   * a new function (a new language) re-reads every label. Absent: the
   * manifest's.
   */
  label?: () => LabelIn;
  /** A decision's question in the shown language; absent: the manifest's. */
  prompt?: () => PromptIn;
}

/**
 * Watch the machine for route entries and announce them. Returns the
 * unsubscribe. The observation is seeded at mount, so a load (or a
 * resume) never announces.
 */
export function mountRouteAnnouncements({
  machine,
  manifest,
  flash,
  flashJump,
  quiet,
  label,
  prompt,
}: RouteAnnouncementsOptions): () => void {
  let labelOf = label?.();
  let labels = routeStartLabels(manifest, labelOf);
  /** The labels in the language shown now. */
  function currentLabels(): ReadonlyMap<number, string> {
    const now = label?.();
    if (now !== labelOf) {
      labelOf = now;
      labels = routeStartLabels(manifest, labelOf);
    }
    return labels;
  }

  function observe(): RouteObservation {
    // The place, not the whole context: this runs on every state change,
    // and the seen set is no part of it (docs/plan.md Phase 46).
    // The frames open now: on a timed item past a join the saved place is
    // the stop before it (`Machine.openFrames`).
    const stack = machine.openFrames();
    const top = stack[stack.length - 1];
    const state = machine.getState();
    return {
      cursor: state.cursor,
      frame: top ?? null,
      autoPick: state.choice?.autoPick !== undefined,
    };
  }

  let previous = observe();
  let landed = machine.getState().jumped;
  return machine.subscribe(({ jumped }) => {
    const next = observe();
    const messages = routeAnnouncementsFor(previous, next, currentLabels());
    previous = next;
    const jump = jumped === landed ? undefined : jumped;
    landed = jumped;
    if (quiet?.() === true) return;
    if (jump === undefined || flashJump === undefined) {
      if (messages.length > 0) flash(messages);
      return;
    }
    flashJump(
      jumpMessage(jump, createJumpWords(manifest, prompt?.(), label?.())),
    );
    // It names the route itself, but for a test's route entered at once.
    const entered = messages.slice(-1);
    if (entered.length > 0 && jump.kind !== "route" && jump.kind !== "test")
      flash(entered);
  });
}
