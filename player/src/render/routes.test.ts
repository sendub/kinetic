// The pure half of the route announcements (docs/plan.md Phase 16,
// Branches): the route-start label lookup, and the transition rule for
// which pills a route entry shows. The wiring in routes.ts only observes
// machine transitions and calls the shell's flash; the demo scenario
// (.tmp/repro-playall.mjs) walks the pills themselves.

import { afterEach, describe, expect, it, vi } from "vitest";
import { LOCALES } from "../i18n/locales.generated";
import { createMachine } from "../machine/machine";
import type { Branch, Item, JumpView, Manifest } from "../machine/types";
import { DEFAULT_SETTINGS } from "../machine/types";
import { ROUTE_PILL_MS } from "./app";
import { cutShort, LINE_TIP_LABEL } from "./branchmap";
import {
  createJumpWords,
  jumpMessage,
  jumpPillMs,
  mountRouteAnnouncements,
  routeAnnouncementsFor,
  routeFlashLabel,
  routeStartLabels,
} from "./routes";

function image(id: string): Item {
  return { id, type: "image", file: `${id}.jpg` };
}

// lead | decide | a-1 a-2 | b-1 b-2 | cont-1 | tail
//  0      1       2   3     4   5     6      7
const BRANCHES: readonly Branch[] = [
  {
    id: "d1",
    after: "decide",
    prompt: "Which road?",
    routes: [
      { id: "r-a", label: "Route A", start: "a-1", end: "a-2" },
      { id: "r-b", label: "Turn them down", start: "b-1", end: "b-2" },
      {
        id: "r-c",
        label: "Route C",
        start: "cont-1",
        end: "cont-1",
        result: "return",
      },
    ],
    continuingRoute: "r-c",
    continueAt: "tail",
  },
];

const MANIFEST: Manifest = {
  schemaVersion: 1,
  width: 1280,
  height: 720,
  items: [
    image("lead"),
    image("decide"),
    image("a-1"),
    image("a-2"),
    image("b-1"),
    image("b-2"),
    image("cont-1"),
    image("tail"),
  ],
  branches: BRANCHES,
};

const LABELS = routeStartLabels(MANIFEST);

const frame = (decision: number, route: number) => ({ decision, route });

describe("routeStartLabels (the entry lookup)", () => {
  it("maps every route's first item to its label", () => {
    expect(new Map(LABELS)).toEqual(
      new Map([
        [2, "Route A"],
        [4, "Turn them down"],
        [6, "Route C"],
      ]),
    );
  });

  it("is empty for a linear manifest and skips ids that do not resolve", () => {
    expect(routeStartLabels({ ...MANIFEST, branches: undefined }).size).toBe(0);
    const broken: Manifest = {
      ...MANIFEST,
      branches: [
        {
          id: "d",
          after: "decide",
          prompt: "?",
          routes: [
            { id: "r", label: "Gone", start: "missing", end: "missing" },
            { id: "s", label: "Here", start: "b-1", end: "b-2" },
          ],
        },
      ],
    };
    expect(new Map(routeStartLabels(broken))).toEqual(new Map([[4, "Here"]]));
  });

  it("names each route in the shown language, the manifest's label as the fallback (Phase 56)", () => {
    const shown = routeStartLabels(MANIFEST, (_decision, _route, base) =>
      base === "Route A" ? "Route A, übersetzt" : base,
    );
    expect(shown.get(2)).toBe("Route A, übersetzt");
    expect(shown.get(4)).toBe("Turn them down");
  });

  it("names a route in plain shown text, its tags read, for the pill (Phase 57)", () => {
    const shown = routeStartLabels(MANIFEST, (_decision, _route, base) =>
      base === "Route A" ? "{i}Route{/i} A{w}" : base,
    );
    expect(shown.get(2)).toBe("Route A");
  });
});

describe("routeAnnouncementsFor (the entry rule)", () => {
  it("a route entered going forward flashes its label once", () => {
    expect(
      routeAnnouncementsFor(
        { cursor: 1, frame: null },
        { cursor: 4, frame: frame(0, 1) },
        LABELS,
      ),
    ).toEqual([routeFlashLabel("Turn them down")]);
  });

  it("a route entered by jumping BACK flashes the jump first", () => {
    expect(
      routeAnnouncementsFor(
        { cursor: 5, frame: frame(0, 1) },
        { cursor: 2, frame: frame(0, 0) },
        LABELS,
      ),
    ).toEqual(["Back to try another route", routeFlashLabel("Route A")]);
  });

  it("the same open frame announcing nothing: no re-flash while inside", () => {
    expect(
      routeAnnouncementsFor(
        { cursor: 2, frame: frame(0, 0) },
        { cursor: 3, frame: frame(0, 0) },
        LABELS,
      ),
    ).toEqual([]);
  });

  it("a frame change NOT landing on a route start announces nothing", () => {
    // The continuing route's end pops to `continueAt`, and a bookmark
    // restore lands wherever it was taken — neither is a route entry.
    expect(
      routeAnnouncementsFor(
        { cursor: 6, frame: frame(1, 0) },
        { cursor: 7, frame: frame(0, 2) },
        LABELS,
      ),
    ).toEqual([]);
    expect(
      routeAnnouncementsFor(
        { cursor: 0, frame: null },
        { cursor: 3, frame: frame(0, 0) },
        LABELS,
      ),
    ).toEqual([]);
  });

  it("navigation across a route's first item (no frame change) is silent", () => {
    // `e` and the wheel show route items without entering the route.
    expect(
      routeAnnouncementsFor(
        { cursor: 5, frame: null },
        { cursor: 4, frame: null },
        LABELS,
      ),
    ).toEqual([]);
    expect(
      routeAnnouncementsFor(
        { cursor: 3, frame: frame(0, 0) },
        { cursor: 4, frame: frame(0, 0) },
        LABELS,
      ),
    ).toEqual([]);
  });

  it("a choice screen opening is silent; the pick from it is not", () => {
    // A choice screen (fired, or walked onto by the wheel) has no route
    // frame open over it, so it says nothing — and the row picked from it
    // enters the route exactly like a route-end re-selection, which does.
    expect(
      routeAnnouncementsFor(
        { cursor: 5, frame: null },
        { cursor: 2, frame: null }, // the overlay opens here
        LABELS,
      ),
    ).toEqual([]);
    expect(
      routeAnnouncementsFor(
        { cursor: 2, frame: null },
        { cursor: 2, frame: frame(0, 0) }, // the pick from that view
        LABELS,
      ),
    ).toEqual([routeFlashLabel("Route A")]);
  });
});

describe("route pills after a play-all auto-pick (docs/plan.md Phase 18)", () => {
  it("an entry out of an auto-picked choice shows only the route pill", () => {
    expect(
      routeAnnouncementsFor(
        { cursor: 5, frame: null, autoPick: true },
        { cursor: 2, frame: frame(0, 0) },
        LABELS,
      ),
    ).toEqual([routeFlashLabel("Route A")]);
  });
});

describe("mountRouteAnnouncements: wheel walks are quiet (docs/plan.md Phase 27)", () => {
  it("a wheel walk back into a route announces nothing; a real pick does", () => {
    const machine = createMachine({
      items: MANIFEST.items,
      branches: MANIFEST.branches,
      settings: DEFAULT_SETTINGS,
    }); // manual: one press is one step
    const shown: string[][] = [];
    let walking = false;
    mountRouteAnnouncements({
      machine,
      manifest: MANIFEST,
      flash: (messages) => shown.push([...messages]),
      quiet: () => walking,
    });
    machine.advance(); // lead -> decide
    machine.advance(); // fires the decision
    machine.choose(0); // Route A: announced
    expect(shown).toEqual([[routeFlashLabel("Route A")]]);
    walking = true;
    machine.wheelBack(); // the choice screen
    machine.wheelForward(); // Route A's first item, inside its frame
    walking = false;
    expect(machine.getState().cursor).toBe(2);
    expect(shown).toHaveLength(1); // the walk said nothing
    machine.wheelBack(); // the choice screen again, then a different pick
    machine.choose(1);
    expect(shown[shown.length - 1]).toEqual([
      routeFlashLabel("Turn them down"),
    ]);
    machine.destroy();
  });
});

// A story whose hall tells the doors apart (docs/plan.md Phase 69 item 2),
// so Play all routes goes back to the door and jumps on to the hall:
// lead | door-a | door-b | hall | x1 | y1 | yard | u1 | v1 | end
const HALL: Manifest = {
  ...MANIFEST,
  items: "lead door-a door-b hall x1 y1 yard u1 v1 end".split(" ").map(image),
  branches: [
    {
      id: "door",
      after: "lead",
      prompt: "Which door?",
      routes: [
        {
          id: "a",
          label: "The green door",
          start: "door-a",
          end: "door-a",
          result: "continue",
        },
        { id: "b", label: "The red door", start: "door-b", end: "door-b" },
      ],
      continuingRoute: "b",
      continueAt: "hall",
    },
    {
      id: "hall-after",
      after: "hall",
      prompt: "Which fits your story so far?",
      follows: "door",
      routes: [
        {
          id: "x",
          label: "If you chose: The green door",
          start: "x1",
          end: "x1",
          result: "continue",
          when: ["a"],
        },
        {
          id: "y",
          label: "If you chose: The red door",
          start: "y1",
          end: "y1",
          when: ["b"],
        },
      ],
      continuingRoute: "y",
      continueAt: "yard",
    },
    {
      id: "yard-after",
      after: "yard",
      prompt: "Which fits your story so far?",
      follows: "door",
      routes: [
        {
          id: "u",
          label: "If you chose: The green door",
          start: "u1",
          end: "u1",
          result: "continue",
          when: ["a"],
        },
        {
          id: "v",
          label: "If you chose: The red door",
          start: "v1",
          end: "v1",
          when: ["b"],
        },
      ],
      continuingRoute: "v",
      continueAt: "end",
    },
  ],
};

/** A pill's words without the marks that keep a label's direction its own. */
const plain = (text: string) => text.replace(/[\u2068\u2069]/g, "");

describe("jumpMessage (docs/plan.md Phase 69 item 2b)", () => {
  const words = createJumpWords(HALL);
  const jump = (more: Partial<JumpView>): JumpView => ({
    kind: "route",
    decisionId: "door",
    routeId: "b",
    nth: 2,
    of: 2,
    ...more,
  });
  const said = (more: Partial<JumpView>, from = words) =>
    plain(jumpMessage(jump(more), from));

  it("says what each kind of jump is", () => {
    expect(said({})).toBe("Back to “Which door?”: The red door, 2 of 2");
    expect(said({ kind: "part" })).toBe("Next part of “The red door”");
    expect(said({ kind: "pick" })).toBe("As if you picked “The red door”");
    expect(said({ kind: "test", decisionId: "hall-after", routeId: "x" })).toBe(
      "Another outcome: If you chose: The green door",
    );
    expect(said({ kind: "on" })).toBe("The story goes on");
  });

  it("never quotes the converter's own question, in whichever language it wrote it", () => {
    const later = { decisionId: "hall-after", routeId: "y" };
    const unnamed =
      "Back to an earlier choice: If you chose: The red door, 2 of 2";
    expect(said(later)).toBe(unnamed);
    const [door, hall, yard] = HALL.branches ?? [];
    const inGerman = createJumpWords({
      ...HALL,
      branches: [
        door,
        { ...hall, prompt: "Was passt zu deiner Geschichte bisher?" },
        yard,
      ],
    });
    const stock = LOCALES.de["converter.condition.prompt"];
    const german = createJumpWords({
      ...HALL,
      branches: [door, { ...hall, prompt: String(stock) }, yard],
    });
    expect(said(later, german)).toBe(unnamed);
    // An author's own question near it is the author's.
    expect(said(later, inGerman)).toContain("Back to “");
    const blank = createJumpWords({
      ...HALL,
      branches: [{ ...door, prompt: " " }, hall, yard],
    });
    expect(said({}, blank)).toBe(
      "Back to an earlier choice: The red door, 2 of 2",
    );
  });

  it("shows words in the language on show, their tags read, long ones cut as the map cuts them", () => {
    const long = "The door at the far end of the long upper corridor";
    const shown = createJumpWords(
      HALL,
      (_decision, base) => `${base} {i}Really{/i}?`,
      () => long,
    );
    expect(said({}, shown)).toBe(
      `Back to “Which door? Really?”: ${cutShort(long, LINE_TIP_LABEL)}, 2 of 2`,
    );
    expect(cutShort(long, LINE_TIP_LABEL)).toMatch(/…$/);
  });

  it("holds long enough to read, longer for a slower reader, never under the route pill's time", () => {
    const text = "Back to “Which door?”: The red door, 2 of 2";
    const at = (readingSpeed: number) =>
      jumpPillMs(text, { msPerChar: 60, readingSpeed });
    expect(at(1)).toBeGreaterThan([...text].length * 60);
    expect(at(0.5)).toBe(2 * at(1));
    expect(jumpPillMs("x", { msPerChar: 60, readingSpeed: 3 })).toBe(
      ROUTE_PILL_MS,
    );
  });
});

describe("mountRouteAnnouncements: Play all routes' jumps (Phase 69 item 2b)", () => {
  function reading(settings = DEFAULT_SETTINGS) {
    vi.useFakeTimers();
    const machine = createMachine({
      items: HALL.items,
      branches: HALL.branches,
      settings,
      autoAdvance: false,
    });
    const shown: string[] = [];
    const at = () => HALL.items[machine.getState().cursor].id;
    let walking = false;
    const stop = mountRouteAnnouncements({
      machine,
      manifest: HALL,
      flash: (messages) => shown.push(...messages.map((m) => `${at()}: ${m}`)),
      flashJump: (message) => shown.push(`${at()}: [${plain(message)}]`),
      quiet: () => walking,
    });
    const readTo = (id: string) => {
      for (let press = 0; press < 40 && at() !== id; press += 1)
        machine.advance();
      expect(at()).toBe(id);
    };
    const walk = (move: () => void) => {
      walking = true;
      move();
      walking = false;
    };
    return { machine, shown, readTo, walk, stop };
  }
  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows one pill at each landing, in place of the route's own, and none elsewhere", () => {
    const { machine, shown, readTo } = reading();
    readTo("end");
    expect(shown).toEqual([
      "door-a: Route: The green door",
      "x1: Route: If you chose: The green door",
      "u1: Route: If you chose: The green door",
      "door-b: [Back to “Which door?”: The red door, 2 of 2]",
      "hall: [Next part of “The red door”]",
      "y1: Route: If you chose: The red door",
      "yard: [Next part of “The red door”]",
      "v1: Route: If you chose: The red door",
    ]);
    machine.destroy();
  });

  it("says nothing on the wheel's way back over a jump", () => {
    const { machine, shown, readTo, walk } = reading();
    readTo("end");
    const before = shown.length;
    for (let notch = 0; notch < 12; notch += 1) walk(() => machine.wheelBack());
    for (let notch = 0; notch < 12; notch += 1)
      walk(() => machine.wheelForward());
    expect(shown).toHaveLength(before);
    machine.destroy();
  });

  it("says nothing of a landed item the reader reloads on, as no route pill does", () => {
    const first = reading();
    while (first.machine.getState().jumped === undefined)
      first.machine.advance();
    first.machine.advance(); // past door-b, on to the hall it jumps to
    const saved = first.machine.exportContext();
    first.machine.destroy();
    const machine = createMachine({
      items: HALL.items,
      branches: HALL.branches,
      settings: DEFAULT_SETTINGS,
      autoAdvance: false,
      resumeContext: saved,
    });
    const shown: string[] = [];
    mountRouteAnnouncements({
      machine,
      manifest: HALL,
      flash: (messages) => shown.push(...messages),
      flashJump: (message) => shown.push(message),
    });
    expect(HALL.items[machine.getState().cursor].id).toBe("hall");
    machine.setSettings({ ...DEFAULT_SETTINGS, readingSpeed: 2 });
    expect(shown).toEqual([]);
    machine.destroy();
  });

  it("with the setting off, still names the route gone back to, and no part after it", () => {
    const { machine, shown, readTo } = reading({
      ...DEFAULT_SETTINGS,
      skipReadGoingBack: false,
    });
    readTo("end");
    expect(shown.filter((pill) => pill.includes("["))).toEqual([
      "door-b: [Back to “Which door?”: The red door, 2 of 2]",
    ]);
    machine.destroy();
  });
});
