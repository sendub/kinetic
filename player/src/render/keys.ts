// The key map (docs/plan.md Phases 5, 7, 8, 9, 13, 13b). Owns key -> command
// translation and nothing else: commands go to the machine or the shell,
// no state lives here. The wheel is a separate module (render/wheel.ts)
// because a wheel event is not a key. The key help overlay renders this
// module's own table (`keyHelpEntries`), so the listed keys and the
// mapping in force cannot drift apart. The rows' words are the catalogue's
// (`keys.*`, ../i18n/en.ts), read when the rows are built.

import { type MessageKey, t } from "../i18n/catalogue.ts";

/** The commands the shell and machine expose to the key map. */
export interface KeyCommands {
  advance(): void;
  toggleText(): void;
  toggleSkip(): void;
  jumpToEnd(): void;
  /**
   * `u`: go to the next unseen content, wherever it is (docs/plan.md Phase
   * 18, "Reach unseen content from anywhere"; machine `jumpToUnseen`).
   */
  nextUnseen(): void;
  /** `b`: append a bookmark at the current item (Phase 8). */
  bookmark(): void;
  /**
   * `m`: open or close the branch map (docs/plan.md Phase 31): the
   * decision tree with the reader's marks and the bookmarks as cards on
   * it (Phase 35, which retired `t`); a click jumps there.
   */
  toggleMap(): void;
  /**
   * Escape: with an overlay up, close it; otherwise open the Esc screen —
   * the keys and every setting (Phase 13b; Phase 26 moved the settings
   * there and dropped `c`).
   */
  dismissOverlay(): void;
  /**
   * `a`: toggle auto-forward (Phase 13b; docs/player.md, "Auto-forward"). Off is the
   * player's default: items wait for the reader until `a` is pressed.
   */
  toggleAutoForward(): void;
  /**
   * `v`: sound on or off (docs/plan.md Phase 47 item 7), with its pill. A
   * game without audio does nothing with it and lists no row for it
   * (`SOUND_COMMANDS`).
   */
  toggleSound(): void;
  /**
   * `y`: confirm while the reset box is open (Phase 16, "Reset
   * progress"). Inert with no box open. The box shows its own buttons,
   * so the help screen does not list `y`/`n` (`UNLISTED_COMMANDS`).
   */
  confirmReset(): void;
  /** `n`: cancel while the reset box is open; Escape is its synonym. */
  confirmCancel(): void;
  /**
   * Left: the previous camera view of a video item with `segments`
   * (docs/plan.md Phase 49, docs/content-format.md "Video segments"), on
   * the item where Space steps them (machine `segmentBack`). Taken only
   * while the story owns the arrows (`SEGMENT_COMMANDS`).
   */
  segmentBack(): void;
  /** Right: the next view, as Space steps it but never leaving the item. */
  segmentForward(): void;
}

/** A command the key map can issue. */
export type KeyCommand = keyof KeyCommands;

/**
 * The table itself. A `Map`, not an object literal, so a key like
 * `constructor` cannot resolve to something on the prototype. Derived from
 * `KeyCommands`, so a key can only be mapped to a command the shell has —
 * `h`/`H` and `e`/`E` both spellings because a Caps Lock reader exists.
 */
const KEY_TABLE = new Map<string, KeyCommand>([
  [" ", "advance"],
  ["h", "toggleText"],
  ["H", "toggleText"],
  ["Tab", "toggleSkip"],
  ["e", "jumpToEnd"],
  ["E", "jumpToEnd"],
  ["u", "nextUnseen"],
  ["U", "nextUnseen"],
  ["b", "bookmark"],
  ["B", "bookmark"],
  ["m", "toggleMap"],
  ["M", "toggleMap"],
  ["a", "toggleAutoForward"],
  ["A", "toggleAutoForward"],
  ["v", "toggleSound"],
  ["V", "toggleSound"],
  ["Escape", "dismissOverlay"],
  ["y", "confirmReset"],
  ["Y", "confirmReset"],
  ["n", "confirmCancel"],
  ["N", "confirmCancel"],
  ["ArrowLeft", "segmentBack"],
  ["ArrowRight", "segmentForward"],
]);

/**
 * Commands the help screen deliberately leaves out (docs/plan.md Phase 18,
 * "Key help simplified"): the reset box's `y`/`n` belong to that box,
 * which shows its own Reset / Cancel buttons, so the help lists only the
 * main interaction keys.
 */
export const UNLISTED_COMMANDS: ReadonlySet<KeyCommand> = new Set([
  "confirmReset",
  "confirmCancel",
]);

/**
 * Commands that only a game with sound lists (docs/plan.md Phase 47 item
 * 7): a silent game's help has no row for them, and `v` does nothing there.
 */
export const SOUND_COMMANDS: ReadonlySet<KeyCommand> = new Set(["toggleSound"]);

/**
 * Commands whose keys the page's own controls also use (docs/plan.md
 * Phase 49): Left and Right step a focused slider on the Esc screen (the
 * reading speed) and on the Volumes sheet, and the decision list and the
 * branch map have keys of their own. The key map takes them — runs the
 * command and prevents the default — only while `SegmentKeys.taking()`
 * says the story owns the keys, and otherwise leaves them to the page.
 */
export const SEGMENT_COMMANDS: ReadonlySet<KeyCommand> = new Set([
  "segmentBack",
  "segmentForward",
]);

/** Every key the table maps — the key help's coverage guard reads this. */
export function mappedKeys(): string[] {
  return [...KEY_TABLE.keys()];
}

/** The arrow keys as the help draws them: a cap each. */
const ARROW_LABELS = new Map([
  ["ArrowLeft", "←"],
  ["ArrowRight", "→"],
]);

/** A table key as the help overlay lists it: Space, `h`, Tab, Escape, ←… */
function displayKey(key: string): string {
  if (key === " ") return "Space";
  const arrow = ARROW_LABELS.get(key);
  if (arrow !== undefined) return arrow;
  return key.length === 1 ? key.toLowerCase() : key;
}

/**
 * The keys listed for one command, straight from `KEY_TABLE`: a letter's
 * two spellings collapse to one entry (one row, Caps Lock aside). Because
 * the labels come from the table itself, the help screen cannot drift from
 * the mapping in force — that is the single-source rule of docs/plan.md
 * Phase 13b.
 */
export function entryKeysFor(command: KeyCommand): string[] {
  const keys = new Set<string>();
  for (const [key, value] of KEY_TABLE) {
    if (value === command) keys.add(displayKey(key));
  }
  return [...keys];
}

/** One row of the key help screen. */
export interface KeyHelpEntry {
  /**
   * The command the row describes (the first of `commands`); null for the
   * wheel and the decision keys, which are no table command.
   */
  readonly command: KeyCommand | null;
  /**
   * Every command the row describes: one, or a pair drawn as one row
   * (Left and Right, "← →"); none for the wheel and the decision keys.
   */
  readonly commands: readonly KeyCommand[];
  /**
   * Key labels to show, e.g. ["Space"] or ["Tab"]; a pair row has one
   * label of space-separated caps, e.g. ["← →"].
   */
  readonly keys: readonly string[];
  /** One line telling the reader what it does. */
  readonly description: string;
}

/**
 * The rows, one short line per main interaction key (docs/plan.md Phase
 * 18, "Key help simplified"): the cursor first (space, then Left and
 * Right beside it, as they step a video's views where space does — Phase
 * 49 — then wheel, e, u, tab), then the modes, then the screens, then the
 * decision keys. Every command the table maps has a row unless it is in
 * `UNLISTED_COMMANDS`, and a
 * silent game leaves out the `SOUND_COMMANDS` rows — `keys.test.ts`
 * asserts both directions, so adding a key or command without a row fails
 * a test (docs/plan.md Phase 13b).
 */
const HELP_ROWS: ReadonlyArray<{
  command: KeyCommand | null;
  /** A second command drawn on the same row, its caps after the first's. */
  pairedWith?: KeyCommand;
  /**
   * Label for a non-command row: the decision keys' caps, as keyboards
   * print them, or (`wheel`) the catalogue's one cap for the mouse wheel.
   */
  plainLabel?: string;
  description: MessageKey;
}> = [
  { command: "advance", description: "keys.advance" },
  {
    command: "segmentBack",
    pairedWith: "segmentForward",
    description: "keys.segments",
  },
  { command: null, plainLabel: "wheel", description: "keys.wheel" },
  { command: "jumpToEnd", description: "keys.end" },
  { command: "nextUnseen", description: "keys.unseen" },
  { command: "toggleSkip", description: "keys.skip" },
  { command: "toggleAutoForward", description: "keys.autoForward" },
  { command: "toggleText", description: "keys.text" },
  { command: "toggleSound", description: "keys.sound" },
  { command: "bookmark", description: "keys.bookmark" },
  { command: "toggleMap", description: "keys.map" },
  { command: "dismissOverlay", description: "keys.escape" },
  {
    command: null,
    plainLabel: "1-9 0 ↑↓ Enter",
    description: "keys.decision",
  },
];

/**
 * The wheel's cap: the catalogue's word, its spaces made unbreakable so
 * the help draws it as one cap (it splits labels into caps at spaces).
 */
function wheelCap(): string {
  return t("keys.wheel.cap").replace(/ /g, "\u00a0");
}

/**
 * The help screen's content, built FROM the key table (docs/plan.md Phase
 * 13b): each row's keys are the table's own keys for its command. This is
 * the single source the `#help` overlay renders — `render/help.ts` only
 * draws it. `sound` says the game has audio; without it the sound rows
 * are left out.
 */
export function keyHelpEntries(
  options: { sound?: boolean } = {},
): KeyHelpEntry[] {
  const rows = HELP_ROWS.filter(
    (row) =>
      options.sound === true ||
      row.command === null ||
      !SOUND_COMMANDS.has(row.command),
  );
  return rows.map((row) => {
    const commands =
      row.command === null
        ? []
        : row.pairedWith === undefined
          ? [row.command]
          : [row.command, row.pairedWith];
    let keys: string[];
    if (row.command === null)
      keys = [
        row.plainLabel === undefined || row.plainLabel === "wheel"
          ? wheelCap()
          : row.plainLabel,
      ];
    else if (row.pairedWith === undefined) keys = entryKeysFor(row.command);
    else
      keys = [commands.flatMap((command) => entryKeysFor(command)).join(" ")];
    return {
      command: row.command,
      commands,
      keys,
      description: t(row.description),
    };
  });
}

/**
 * The Esc screen rows that act when clicked (or Enter on them): `m` opens
 * the branch map in the screen's place, as its key does over it. The other
 * rows only describe; their keys do the work.
 */
export const CLICKABLE_HELP_COMMANDS: ReadonlySet<KeyCommand> = new Set([
  "toggleMap",
]);

/** What `m` (or a click on its Esc screen row) does in a given state. */
export type MapKeyAction = "open" | "close" | "replaceHelp" | "none";

/**
 * Pure routing for `m` (docs/plan.md Phase 31). The reset box swallows it;
 * over the Esc screen it replaces that screen with the map, so the next
 * Escape returns to the game. It opens over a pending decision too — the
 * map is a way to move, like the wheel, and a click on one of that
 * decision's routes is a pick. Otherwise it toggles the map.
 */
export function mapKeyAction(state: {
  confirmOpen: boolean;
  helpOpen: boolean;
  mapOpen: boolean;
}): MapKeyAction {
  if (state.confirmOpen) return "none";
  if (state.helpOpen) return "replaceHelp";
  return state.mapOpen ? "close" : "open";
}

/**
 * Pure mapping, so the interesting decisions are testable without a DOM.
 * A held-down key repeats; acting on each repeat would burst through the
 * timeline faster than any reader, so a repeat runs no command (the key
 * map still takes it: `installKeyMap`).
 */
export function commandForKey(key: string, repeat: boolean): KeyCommand | null {
  if (repeat) return null;
  return KEY_TABLE.get(key) ?? null;
}

/**
 * The decision overlay's digit input (docs/content-format.md, "Branches"):
 * `1`..`9` select route indices 0..8. Kept OUT of `KEY_TABLE` deliberately:
 * the table maps keys to zero-argument commands, while a digit carries a
 * parameter and is only meaningful while a choice is open — the shell
 * (main.ts) owns that context and drops the digit when no choice is up.
 * The overlay itself numbers its rows, so the keys are discoverable there;
 * a help row (below) names them for the screen as a whole.
 */
export function routeIndexForKey(key: string, repeat: boolean): number | null {
  if (repeat) return null;
  if (key.length !== 1 || key < "1" || key > "9") return null;
  return key.charCodeAt(0) - "1".charCodeAt(0);
}

/**
 * A decision key: a route digit (`routeIndexForKey`), `0` — the
 * "Return to main route" row's key, drawn as that row's number
 * (docs/plan.md Phase 18, "Key help simplified") — or the row cursor that
 * reaches every row however many there are (a choice can have more routes
 * than the nine digits): ArrowUp / ArrowDown move it (`prev` / `next`) and
 * Enter picks the row under it (`pick`). ArrowLeft / ArrowRight (`left` /
 * `right`) move it from column to column when a pictured choice stands its
 * routes side by side (docs/plan.md Phase 63 item 12d); they reach the
 * decision only while no story or page control takes them (`installKeyMap`).
 * Null for anything else.
 */
export type DecisionKey =
  | number
  | "return"
  | "prev"
  | "next"
  | "left"
  | "right"
  | "pick";

export function decisionKeyFor(
  key: string,
  repeat: boolean,
): DecisionKey | null {
  // A held arrow walks the rows (13 routes are 13 presses otherwise); a
  // held digit or Enter must not pick twice.
  if (key === "ArrowUp") return "prev";
  if (key === "ArrowDown") return "next";
  if (key === "ArrowLeft") return "left";
  if (key === "ArrowRight") return "right";
  if (repeat) return null;
  if (key === "Enter") return "pick";
  if (key === "0") return "return";
  return routeIndexForKey(key, repeat);
}

/**
 * The cursor-moving commands: the key map's advance/toggleSkip/jumpToEnd
 * plus the wheel's two steps. While a full-screen screen (the branch map,
 * the `#help` Esc screen with its settings — Phase 13b, Phase 26 — or the
 * reset confirmation box over it, Phase 16) is open these are suspended —
 * the overlay takes precedence, so no key or wheel notch slides the
 * timeline underneath it (`e` is included for the same reason: jumping
 * behind the panel would move the cursor out of sight). `m` and Escape
 * drive the screens.
 */
export interface TimelineCommands {
  advance(): void;
  toggleSkip(): void;
  jumpToEnd(): void;
  wheelBack(): void;
  wheelForward(): void;
}

/**
 * Pure gate: every command of `commands` runs only while `overlayOpen()`
 * reports false. The state lives with the caller (the overlay component),
 * so the key and wheel wiring stay stateless.
 */
export function suspendTimeline(
  commands: TimelineCommands,
  overlayOpen: () => boolean,
): TimelineCommands {
  const gate = (command: () => void): (() => void) => {
    return () => {
      if (overlayOpen()) return;
      command();
    };
  };
  return {
    advance: gate(commands.advance),
    toggleSkip: gate(commands.toggleSkip),
    jumpToEnd: gate(commands.jumpToEnd),
    wheelBack: gate(commands.wheelBack),
    wheelForward: gate(commands.wheelForward),
  };
}

/**
 * The decision overlay's side of the key map. The shell (main.ts) owns the
 * context: whether a choice is open and nothing is over it.
 */
export interface DecisionInput {
  /** Whether a choice takes its keys now. */
  taking(): boolean;
  /** One decision key; called only while `taking()`. */
  take(key: DecisionKey): void;
}

/**
 * The segment arrows' context (`SEGMENT_COMMANDS`): the shell (main.ts)
 * says whether the story owns the keys now — no panel, choice or confirm
 * box up — so Left and Right are the story's, not a focused control's.
 */
export interface SegmentKeys {
  taking(): boolean;
}

/**
 * Whether a keydown is held with ⌘, Ctrl or Alt (Option): a shortcut of
 * the browser's or the host's (⌘R reloads a tab or the macOS app, ⌘Q
 * quits the app), never one of the player's keys. Shift is not among them:
 * Shift+h is `H`, one of the table's Caps Lock spellings, and Shift+Tab is
 * still Tab.
 */
export function isShortcut(event: {
  metaKey?: boolean;
  ctrlKey?: boolean;
  altKey?: boolean;
}): boolean {
  return (
    event.metaKey === true || event.ctrlKey === true || event.altKey === true
  );
}

/**
 * Installs the key map; returns a function that removes it. `preventDefault`
 * covers every mapped key: space would otherwise scroll the document behind
 * the player, and Tab would otherwise move focus out of it.
 *
 * A key held with ⌘, Ctrl or Alt (`isShortcut`) is not the player's: it
 * runs no command, takes no decision and keeps its default, so the browser
 * or the host acts on it. In the macOS app the web view offers a key
 * equivalent to the page first and hands it to the main menu only when the
 * page leaves it, so a shortcut the page took would never reach the menu
 * (⌘H once toggled the text there).
 *
 * `decisions`, when given, receives decision keys (`decisionKeyFor`) for
 * keys no mapped command claims: the decision overlay's 1..9, 0, the arrows
 * and Enter. Only while it is `taking()` is a decision key's default
 * prevented, so Enter still activates a focused control on the Esc screen
 * when no choice is open.
 *
 * `segments` decides the `SEGMENT_COMMANDS` keys (Left and Right): only
 * while it is `taking()` does such a key run its command and lose its
 * default; otherwise it goes to `decisions` as `left` / `right` when that
 * is taking (a choice is open), and else, or with neither given, it is left
 * to the page, so a focused slider still steps on it.
 *
 * A held key's repeats run no command (`commandForKey`, `decisionKeyFor`),
 * but each has its default prevented whenever the key's first press would:
 * the page has taken the key. A repeat left to the browser would scroll or
 * move focus (Tab), and the macOS app's web view hands a key the page did
 * not take back to AppKit, where a held Esc could take the window out of
 * fullscreen.
 */
export function installKeyMap(
  target: EventTarget,
  commands: KeyCommands,
  decisions?: DecisionInput,
  segments?: SegmentKeys,
): () => void {
  const onKeyDown = (event: Event): void => {
    const keydown = event as KeyboardEvent;
    if (typeof keydown.key !== "string") return;
    if (isShortcut(keydown)) return;
    const repeat = keydown.repeat === true;
    const mapped = commandForKey(keydown.key, false);
    const segmentUntaken =
      mapped !== null &&
      SEGMENT_COMMANDS.has(mapped) &&
      segments?.taking() !== true;
    if (mapped !== null && !segmentUntaken) {
      keydown.preventDefault();
      const command = commandForKey(keydown.key, repeat);
      if (command !== null) commands[command]();
      return;
    }
    if (decisions === undefined) return;
    if (decisionKeyFor(keydown.key, false) === null) return;
    if (!decisions.taking()) return;
    keydown.preventDefault();
    const decision = decisionKeyFor(keydown.key, repeat);
    if (decision !== null) decisions.take(decision);
  };
  target.addEventListener("keydown", onKeyDown);
  return () => target.removeEventListener("keydown", onKeyDown);
}
