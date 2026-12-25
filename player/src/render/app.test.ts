// The pill-over-choice rule (render/app.ts `createPillGate`): the `#flash`
// pill never covers a choice screen with news the reader did not ask for;
// the mode pills (docs/plan.md Phase 43) may. The DOM half (app.ts's shell
// drops the pill element and its queued messages) is checked in the
// browser by scripts/scenarios/choicelist.scenario.mjs. The pill queue
// (`createPillQueue`) is checked here with its timers injected. The stage's
// `data-item` (docs/plan.md Phase 46, item 2) is checked here on the real
// shell over a small fake document; scripts/scenarios/creator.scenario.mjs
// checks it in both browsers, frame by frame.

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createMachine, visualIndexFor } from "../machine/machine";
import type { Branch, Item, MachineState, Manifest } from "../machine/types";
import { DEFAULT_SETTINGS } from "../machine/types";
import {
  type Box,
  createPillGate,
  createPillQueue,
  mountShell,
  NOTICE_LONG_MS,
  PILL_TOP,
  type PillMessage,
  type PillOptions,
  pillClearOf,
  pillTop,
  ROUTE_PILL_MS,
} from "./app";
import { STACK_WAIT_MS } from "./visual";

describe("createPillGate (no pill over a choice screen)", () => {
  it("lets pills show while no choice is open", () => {
    const gate = createPillGate();
    expect(gate.choiceChanged(false)).toBe(false);
    expect(gate.mayShow()).toBe(true);
  });

  it("drops the pill when a choice opens, once, and blocks pills while it stays open", () => {
    const gate = createPillGate();
    expect(gate.choiceChanged(true)).toBe(true);
    expect(gate.mayShow()).toBe(false);
    // later state changes on the same open choice (countdown ticks, cursor
    // moves) drop nothing more: nothing can have shown since
    expect(gate.choiceChanged(true)).toBe(false);
    expect(gate.mayShow()).toBe(false);
  });

  it("lets the route pill show once the pick closes the choice, and drops again at the re-offer", () => {
    const gate = createPillGate();
    gate.choiceChanged(true);
    expect(gate.choiceChanged(false)).toBe(false); // the pick: no drop
    expect(gate.mayShow()).toBe(true); // "Route: <label>" may show
    expect(gate.choiceChanged(true)).toBe(true); // short route ends: re-offer
    expect(gate.mayShow()).toBe(false);
  });

  it("lets a mode pill show over an open choice (docs/plan.md Phase 43)", () => {
    const gate = createPillGate();
    gate.choiceChanged(true);
    expect(gate.mayShow(true)).toBe(true); // "Skip on" from Tab on the choice
    expect(gate.mayShow(false)).toBe(false);
  });
});

describe("createPillGate (no pill over the branch map)", () => {
  it("drops the pill when the map opens, blocks pills while it is up, and lets them show once it closes", () => {
    const gate = createPillGate();
    expect(gate.coverChanged(true)).toBe(true); // a pill still holding goes
    expect(gate.mayShow()).toBe(false);
    expect(gate.coverChanged(true)).toBe(false);
    // a map jump closes the map before the route pill shows
    expect(gate.coverChanged(false)).toBe(false);
    expect(gate.mayShow()).toBe(true);
  });

  it("a choice under the map still blocks pills after the map closes", () => {
    const gate = createPillGate();
    gate.choiceChanged(true);
    gate.coverChanged(true);
    gate.coverChanged(false);
    expect(gate.mayShow()).toBe(false);
  });

  it("blocks mode pills too while the map is up", () => {
    const gate = createPillGate();
    gate.coverChanged(true);
    expect(gate.mayShow(true)).toBe(false);
  });
});

describe("createPillQueue (docs/plan.md Phase 43: one task, one sequence)", () => {
  const HOLD = 1600;

  /** A queue on a hand-driven clock: `flush()` ends the task, `tick(ms)` runs timers. */
  function harness() {
    let now = 0;
    let deferred: (() => void)[] = [];
    let timers: { at: number; fn: () => void; id: number }[] = [];
    let ids = 0;
    const shown: [number, string, boolean][] = [];
    const queue = createPillQueue(
      {
        defer: (fn) => deferred.push(fn),
        setTimer: (fn, ms) => {
          ids += 1;
          timers.push({ at: now + ms, fn, id: ids });
          return ids;
        },
        clearTimer: (handle) => {
          timers = timers.filter((timer) => timer.id !== handle);
        },
        show: (message: PillMessage) =>
          shown.push([now, message.text, message.mode]),
      },
      HOLD,
    );
    const flush = () => {
      const run = deferred;
      deferred = [];
      for (const fn of run) fn();
    };
    const tick = (ms: number) => {
      const until = now + ms;
      for (;;) {
        const due = timers
          .filter((timer) => timer.at <= until)
          .sort((a, b) => a.at - b.at)[0];
        if (due === undefined) break;
        timers = timers.filter((timer) => timer !== due);
        now = due.at;
        due.fn();
      }
      now = until;
    };
    return { queue, shown, flush, tick };
  }

  it("announcements made in one task show one after another, in order", () => {
    const { queue, shown, flush, tick } = harness();
    queue.add(["Skip off"], true);
    queue.add(["Auto-forward off"], true);
    flush();
    tick(HOLD * 3);
    expect(shown).toEqual([
      [0, "Skip off", true],
      [HOLD, "Auto-forward off", true],
    ]);
  });

  it("a later task's announcement wins over what is still queued", () => {
    const { queue, shown, flush, tick } = harness();
    queue.add(["Back to try another route", "Route: A"], false);
    flush();
    tick(10); // the first shows
    queue.add(["Route: B"], false);
    flush();
    tick(HOLD * 3);
    expect(shown.map(([, text]) => text)).toEqual([
      "Back to try another route",
      "Route: B",
    ]);
  });

  it("a task's mode pills lead its route pills: a pick whose skip cannot run says Skip off first", () => {
    const { queue, shown, flush, tick } = harness();
    queue.add(["Back to try another route", "Route: A"], false);
    queue.add(["Skip off"], true);
    flush();
    tick(HOLD * 4);
    expect(shown).toEqual([
      [0, "Skip off", true],
      [HOLD, "Back to try another route", false],
      [HOLD * 2, "Route: A", false],
    ]);
  });

  it("a choice opening drops the queued route pills but keeps the mode pill", () => {
    const { queue, shown, flush, tick } = harness();
    queue.add(["Route: A"], false);
    queue.add(["Skip off"], true);
    queue.dropGated(); // in the same task, before the sequence starts
    flush();
    tick(HOLD * 3);
    expect(shown).toEqual([[0, "Skip off", true]]);

    const later = harness();
    later.queue.add(["Skip on"], true);
    later.queue.add(["Back to try another route", "Route: A"], false);
    later.flush();
    later.tick(10); // the mode pill shows; the route pills wait their turn
    later.queue.dropGated(); // a choice opens while it holds
    later.tick(HOLD * 3);
    expect(later.shown.map(([, text]) => text)).toEqual(["Skip on"]);
  });

  it("a message with its own hold keeps the next one waiting that long (a notice held to be read)", () => {
    const { queue, shown, flush, tick } = harness();
    queue.add(["That file could not be read."], true, { holdMs: HOLD * 2.5 });
    queue.add(["Route: A"], false);
    flush();
    tick(HOLD * 5);
    expect(shown).toEqual([
      [0, "That file could not be read.", true],
      [HOLD * 2.5, "Route: A", false],
    ]);
  });

  it("hands each message's own hold to the pill, and none for the default", () => {
    const held: (number | undefined)[] = [];
    let deferred: (() => void) | null = null;
    const timers: (() => void)[] = [];
    const queue = createPillQueue(
      {
        defer: (fn) => {
          deferred = fn;
        },
        setTimer: (fn) => timers.push(fn),
        clearTimer: () => {},
        show: (message) => held.push(message.holdMs),
      },
      HOLD,
    );
    queue.add(["Progress exported"], true);
    queue.add(["This browser keeps the tab open."], true, {
      holdMs: NOTICE_LONG_MS,
    });
    (deferred as (() => void) | null)?.();
    for (const fn of timers) fn();
    expect(held).toEqual([undefined, NOTICE_LONG_MS]);
    expect(NOTICE_LONG_MS).toBeGreaterThan(ROUTE_PILL_MS);
  });

  it("dropAll drops everything queued, mode pills too", () => {
    const { queue, shown, flush, tick } = harness();
    queue.add(["Skip on"], true);
    queue.dropAll();
    flush();
    queue.add(["Route: A", "Skip off"], true);
    flush();
    queue.dropAll();
    tick(HOLD * 3);
    expect(shown).toEqual([]);
  });
});

// --------------------------------------------------------------------------
// The item on screen, on the page (docs/plan.md Phase 46, item 2).
// --------------------------------------------------------------------------

/** Just enough of an element for mountShell, its overlay and an image visual. */
class FakeElement {
  [field: string]: unknown;
  id = "";
  className = "";
  hidden = false;
  style: Record<string, string> = {};
  children: FakeElement[] = [];
  private attributes = new Map<string, string>();
  private ownText = "";
  constructor(readonly ownerDocument: FakeDocument) {}
  get textContent(): string {
    return this.children.length > 0
      ? this.children.map((child) => child.textContent).join("")
      : this.ownText;
  }
  set textContent(text: string) {
    this.children = [];
    this.ownText = text;
  }
  setAttribute(name: string, value: string): void {
    this.attributes.set(name, String(value));
  }
  getAttribute(name: string): string | null {
    return this.attributes.get(name) ?? null;
  }
  hasAttribute(name: string): boolean {
    return this.attributes.has(name);
  }
  removeAttribute(name: string): void {
    this.attributes.delete(name);
  }
  /** A string becomes a text node, as the DOM's `append` makes one. */
  private nodes(nodes: (FakeElement | string)[]): FakeElement[] {
    return nodes.map((node) => {
      if (typeof node !== "string") return node;
      const text = new FakeElement(this.ownerDocument);
      text.textContent = node;
      return text;
    });
  }
  append(...nodes: (FakeElement | string)[]): void {
    this.children.push(...this.nodes(nodes));
  }
  appendChild(node: FakeElement): FakeElement {
    this.children.push(node);
    return node;
  }
  replaceChildren(...nodes: (FakeElement | string)[]): void {
    this.children = this.nodes(nodes);
  }
  removed = false;
  remove(): void {
    this.removed = true;
  }
  /** Its box, as a test sets it: its bottom edge (the end card's), or all. */
  bottom = 0;
  box: Partial<Box> = {};
  getBoundingClientRect(): Partial<Box> {
    return { bottom: this.bottom, ...this.box };
  }
}

class FakeDocument {
  createElement(): FakeElement {
    return new FakeElement(this);
  }
  private listeners = new Set<{
    type: string;
    run: (event: unknown) => void;
  }>();
  addEventListener(type: string, run: (event: unknown) => void): void {
    this.listeners.add({ type, run });
  }
  removeEventListener(type: string, run: (event: unknown) => void): void {
    for (const one of this.listeners)
      if (one.type === type && one.run === run) this.listeners.delete(one);
  }
  fire(type: string, event: object = {}): void {
    for (const one of [...this.listeners])
      if (one.type === type) one.run({ type, ...event });
  }
}

/** The attached element with `id` under `root`, as getElementById finds it. */
function byId(root: FakeElement, id: string): FakeElement | null {
  for (const child of root.children) {
    if (child.id === id) return child;
    const found = byId(child, id);
    if (found !== null) return found;
  }
  return null;
}

const picture = (id: string, text?: string): Item =>
  text === undefined
    ? { id, type: "image", file: `${id}.jpg` }
    : { id, type: "image", file: `${id}.jpg`, text };

/**
 * One decision off a picture with no line, two routes that each come back
 * to it (the second play closes it), then the aftermath:
 * open said | decide | r1 | r2 | after
 */
const ITEMS: readonly Item[] = [
  picture("open", "The opening line."),
  {
    id: "said",
    type: "text",
    text: "A line over the same picture.",
    speaker: "Mei",
  },
  picture("decide"),
  picture("r1", "Route one."),
  picture("r2", "Route two."),
  picture("after", "The aftermath."),
];
const BRANCHES: readonly Branch[] = [
  {
    id: "d",
    after: "decide",
    prompt: "Which route?",
    routes: [
      { id: "one", label: "One", start: "r1", end: "r1", result: "return" },
      { id: "two", label: "Two", start: "r2", end: "r2", result: "return" },
    ],
  },
];

/** What the page shows at one moment: the stage's id, the line, the picture. */
interface Seen {
  dataItem: string | null;
  text: string;
  file: string | null;
}

function mountOver(
  items: readonly Item[],
  branches?: readonly Branch[],
  doc: FakeDocument = new FakeDocument(),
) {
  const root = doc.createElement();
  const manifest = {
    schemaVersion: 1,
    width: 1280,
    height: 720,
    items,
    ...(branches === undefined ? {} : { branches }),
  } as Manifest;
  const machine = createMachine({
    items,
    branches,
    settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
    autoAdvance: false,
  });
  const shell = mountShell({
    root: root as unknown as HTMLElement,
    manifest,
    machine,
  });
  const stage = byId(root, "stage") as FakeElement;
  const overlay = byId(root, "overlay") as FakeElement;
  const seen = (): Seen => ({
    dataItem: stage.getAttribute("data-item"),
    text: byId(overlay, "overlay-text")?.textContent ?? "",
    file: (byId(stage, "visual-image")?.src as string | undefined) ?? null,
  });
  /** What a state of the machine must put on the page. */
  const wanted = (state: MachineState): Seen => {
    const item = items[state.cursor];
    const visual = items[visualIndexFor(items, state.cursor)];
    return {
      dataItem: item.id,
      text: item.text ?? "",
      file: visual !== undefined && "file" in visual ? visual.file : null,
    };
  };
  // Subscribed after the shell, so it runs as soon as the shell has
  // rendered each state change, before anything the render deferred.
  const rendered: { state: MachineState; seen: Seen }[] = [];
  machine.subscribe((state) => rendered.push({ state, seen: seen() }));
  return { machine, shell, root, stage, seen, wanted, rendered };
}

describe("mountShell: the stage names the item on screen (data-item)", () => {
  it("names the first item at mount, before any state change", () => {
    const { machine, seen, wanted, shell } = mountOver(ITEMS, BRANCHES);
    expect(seen()).toEqual(wanted(machine.getState()));
    expect(seen().dataItem).toBe("open");
    shell.unmount();
  });

  it("changes in the same render as the line and the picture, at every step of a walk", () => {
    const { machine, seen, wanted, rendered, shell } = mountOver(
      ITEMS,
      BRANCHES,
    );
    const at: (string | null)[] = [];
    const step = (act: () => void) => {
      act();
      at.push(seen().dataItem);
    };
    step(() => machine.advance()); // open -> said: a line over the same picture
    step(() => machine.advance()); // said -> decide: a picture with no line
    step(() => machine.advance()); // the decision opens over decide
    step(() => machine.choose(0)); // route one
    // Its end: the choice again, drawn as first offered over decide (a
    // "return" route, docs/plan.md Phase 63 item 12b).
    step(() => machine.advance());
    step(() => machine.choose(1)); // route two
    step(() => machine.advance()); // its end closes the decision: the aftermath
    expect(at).toEqual([
      "said",
      "decide",
      "decide",
      "r1",
      "decide",
      "r2",
      "after",
    ]);
    expect(rendered.length).toBeGreaterThanOrEqual(at.length);
    for (const { state, seen: shown } of rendered) {
      expect(shown).toEqual(wanted(state));
    }
    shell.unmount();
  });

  it("under an open choice names the item the choice is drawn over", () => {
    const { machine, seen, shell } = mountOver(ITEMS, BRANCHES);
    machine.advance();
    machine.advance();
    machine.advance(); // fires the decision off `decide`
    expect(machine.getState().choice?.decisionId).toBe("d");
    expect(seen()).toEqual({
      dataItem: "decide",
      text: "",
      file: "decide.jpg",
    });
    machine.choose(0);
    // Route one's end offers the choice again, drawn as first offered (a
    // "return" route, docs/plan.md Phase 63 item 12b).
    machine.advance();
    expect(machine.getState().choice?.decisionId).toBe("d");
    expect(seen()).toEqual({
      dataItem: "decide",
      text: "",
      file: "decide.jpg",
    });
    shell.unmount();
  });

  it("names no item when there is none to show (an empty manifest)", () => {
    const { seen, stage, shell } = mountOver([]);
    expect(seen().dataItem).toBeNull();
    expect(stage.hasAttribute("data-item")).toBe(false);
    shell.unmount();
  });
});

// --------------------------------------------------------------------------
// A layered picture keeps the one-item frame rule (docs/plan.md Phase 64,
// item 15b): its stack decodes off the page, and its line and id go in
// with it, in the task that draws it, as a plain picture's go in with it.
// --------------------------------------------------------------------------

/** An element that leaves its parent on `remove()`, as a DOM node does. */
class TrackedElement extends FakeElement {
  parent: TrackedElement | null = null;
  private adopt(nodes: (FakeElement | string)[]): void {
    for (const node of nodes) {
      if (node instanceof TrackedElement) node.remove();
    }
  }
  private own(): void {
    for (const child of this.children) {
      if (child instanceof TrackedElement) child.parent = this;
    }
  }
  append(...nodes: (FakeElement | string)[]): void {
    this.adopt(nodes);
    super.append(...nodes);
    this.own();
  }
  appendChild(node: FakeElement): FakeElement {
    this.adopt([node]);
    super.appendChild(node);
    this.own();
    return node;
  }
  replaceChildren(...nodes: (FakeElement | string)[]): void {
    this.adopt(nodes);
    super.replaceChildren(...nodes);
    this.own();
  }
  remove(): void {
    const parent = this.parent;
    if (parent === null) return;
    parent.children = parent.children.filter((child) => child !== this);
    this.parent = null;
  }
}

/**
 * A page whose pictures decode only when the test says (`settle`, by
 * file): every `<img>`, the stage's and the preloader's, starts unloaded.
 */
class DecodingDocument extends FakeDocument {
  private decodes: {
    img: FakeElement;
    resolve: () => void;
    reject: () => void;
  }[] = [];
  createElement(): FakeElement {
    const el = new TrackedElement(this);
    // The stack's box takes its stage size as CSS properties.
    Object.defineProperty(el.style, "setProperty", {
      value: (name: string, value: string) => {
        el.style[name] = value;
      },
    });
    el.complete = false;
    el.naturalWidth = 0;
    el.decode = () =>
      new Promise<void>((resolve, reject) => {
        this.decodes.push({
          img: el,
          resolve: () => {
            el.complete = true;
            el.naturalWidth = 10;
            resolve();
          },
          reject: () => {
            el.complete = true;
            reject(new Error("broken"));
          },
        });
      });
    return el;
  }
  /** The files whose decodes are under way. */
  asked(): string[] {
    return this.decodes.map((d) => String(d.img.src));
  }
  /** Settles every decode under way of `file`: loaded, or failed. */
  settle(file: string, ok = true): void {
    const now = this.decodes.filter((d) => d.img.src === file);
    this.decodes = this.decodes.filter((d) => d.img.src !== file);
    for (const d of now) (ok ? d.resolve : d.reject)();
  }
}

describe("mountShell: a layered picture goes in with its line and id", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  const LAYERED: readonly Item[] = [
    picture("open", "The opening line."),
    {
      id: "garden",
      type: "image",
      file: "garden.jpg",
      text: "In the garden.",
      layers: [{ file: "ana.png", x: 10, y: 20, width: 300, height: 480 }],
    },
    { id: "wave", type: "text", text: "Ana waves." },
    picture("last", "The last line."),
  ];
  const OPEN: Seen = {
    dataItem: "open",
    text: "The opening line.",
    file: "open.jpg",
  };
  const GARDEN: Seen = {
    dataItem: "garden",
    text: "In the garden.",
    file: "garden.jpg",
  };
  const pause = () => new Promise((resolve) => setTimeout(resolve, 0));

  function mountLayered() {
    const doc = new DecodingDocument();
    const mounted = mountOver(LAYERED, undefined, doc);
    // What the page shows at each moment the stage's id is set.
    const atIdSet: Seen[] = [];
    const set = mounted.stage.setAttribute.bind(mounted.stage);
    mounted.stage.setAttribute = (name: string, value: string) => {
      set(name, value);
      if (name === "data-item") atIdSet.push(mounted.seen());
    };
    return { doc, atIdSet, ...mounted };
  }

  it("keeps the previous item's id, line and picture until every picture of the stack has decoded, then puts in all three in one task", async () => {
    const { doc, machine, seen, atIdSet, stage, shell } = mountLayered();
    expect(seen()).toEqual(OPEN);
    expect(stage.hasAttribute("aria-busy")).toBe(false);
    machine.advance(); // the layered item: its stack decodes off the page
    expect(seen()).toEqual(OPEN);
    // Busy meanwhile, for a test reading the screen to wait out.
    expect(stage.getAttribute("aria-busy")).toBe("true");
    doc.settle("garden.jpg");
    await pause();
    expect(seen()).toEqual(OPEN); // one layer still to come
    doc.settle("ana.png");
    await pause();
    expect(seen()).toEqual(GARDEN);
    expect(stage.hasAttribute("aria-busy")).toBe(false);
    // The id never named the garden over another picture or line.
    expect(atIdSet.filter((s) => s.dataItem === "garden")).toEqual([GARDEN]);
    shell.unmount();
  });

  it("a line read on over the stack still decoding waits with it", async () => {
    const { doc, machine, seen, shell } = mountLayered();
    machine.advance();
    machine.advance(); // `wave`, over the same stack
    expect(seen()).toEqual(OPEN);
    doc.settle("garden.jpg");
    doc.settle("ana.png");
    await pause();
    expect(seen()).toEqual({
      dataItem: "wave",
      text: "Ana waves.",
      file: "garden.jpg",
    });
    shell.unmount();
  });

  it("a layer that fails to load holds nothing back: the item goes in without it", async () => {
    const { doc, machine, seen, root, shell } = mountLayered();
    machine.advance();
    doc.settle("garden.jpg");
    doc.settle("ana.png", false);
    await pause();
    expect(seen()).toEqual(GARDEN);
    const ana = byId(root, "visual-layers")?.children[0]?.children[1];
    expect(ana?.src).toBe("ana.png");
    expect(ana?.style.visibility).toBe("hidden");
    shell.unmount();
  });

  it("a layer still loading after STACK_WAIT_MS holds it back no longer", async () => {
    vi.useFakeTimers();
    const { doc, machine, seen, shell } = mountLayered();
    machine.advance();
    doc.settle("garden.jpg");
    await vi.advanceTimersByTimeAsync(STACK_WAIT_MS - 1);
    expect(seen()).toEqual(OPEN);
    await vi.advanceTimersByTimeAsync(1);
    expect(seen()).toEqual(GARDEN);
    shell.unmount();
  });

  it("moving on to a plain picture gives the stack up for it, and the wheel back waits for the stack again", async () => {
    const { doc, machine, seen, shell } = mountLayered();
    machine.advance();
    machine.advance();
    machine.advance(); // `last`, a plain picture, before the stack decoded
    const last: Seen = {
      dataItem: "last",
      text: "The last line.",
      file: "last.jpg",
    };
    doc.settle("garden.jpg");
    doc.settle("ana.png");
    await pause();
    expect(seen()).toEqual(OPEN); // the forgotten stack never goes in
    doc.settle("last.jpg");
    await pause();
    expect(seen()).toEqual(last);
    machine.wheelBack(); // `wave`, over the stack, built afresh
    expect(seen()).toEqual(last);
    doc.settle("garden.jpg");
    doc.settle("ana.png");
    await pause();
    expect(seen()).toEqual({
      dataItem: "wave",
      text: "Ana waves.",
      file: "garden.jpg",
    });
    shell.unmount();
  });

  it("the next pictures decode ahead as soon as an item shows; one not decoded yet waits with its line", async () => {
    const doc = new DecodingDocument();
    const { machine, seen, stage, shell } = mountOver(
      [
        picture("open", "The opening line."),
        picture("quay", "On the quay."),
        picture("boat", "In the boat."),
      ],
      undefined,
      doc,
    );
    await pause();
    expect(machine.getState().settled).toBe(false);
    expect(doc.asked()).toContain("quay.jpg");
    expect(doc.asked()).toContain("boat.jpg");
    machine.advance();
    expect(seen()).toEqual(OPEN);
    expect(stage.getAttribute("aria-busy")).toBe("true");
    doc.settle("quay.jpg");
    await pause();
    expect(seen()).toEqual({
      dataItem: "quay",
      text: "On the quay.",
      file: "quay.jpg",
    });
    expect(stage.hasAttribute("aria-busy")).toBe(false);
    shell.unmount();
  });
});

// --------------------------------------------------------------------------
// Video segments (docs/plan.md Phase 49, item 3): the shell gives the
// machine the stage video's clock, so Space after the item's lines steps
// its segments, and the stage seeks to each.
// --------------------------------------------------------------------------

/** A `<video>` as the visual layer drives it: a time, play and pause. */
class FakeVideoElement extends FakeElement {
  currentTime = 0;
  paused = true;
  addEventListener(): void {}
  removeEventListener(): void {}
  load(): void {}
  pause(): void {
    this.paused = true;
  }
  play(): Promise<void> {
    this.paused = false;
    return Promise.resolve();
  }
}

class FakeVideoDocument extends FakeDocument {
  videos: FakeVideoElement[] = [];
  createElement(tag?: string): FakeElement {
    if (tag !== "video") return new FakeElement(this);
    const video = new FakeVideoElement(this);
    this.videos.push(video);
    return video;
  }
}

describe("mountShell: the stage video's clock steps segments (Phase 49)", () => {
  it("Space on a video item with no lines steps the segments after the video's time, the stage seeking to each, then leaves", () => {
    const items: readonly Item[] = [
      {
        id: "views",
        type: "video",
        file: "views.mp4",
        poster: "views.jpg",
        durationSeconds: 6,
        segments: [
          { startSeconds: 0, endSeconds: 2 },
          { startSeconds: 2, endSeconds: 4 },
          { startSeconds: 4, endSeconds: 6 },
        ],
      },
      picture("after", "The aftermath."),
    ];
    const doc = new FakeVideoDocument();
    const root = doc.createElement();
    const machine = createMachine({
      items,
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
      autoAdvance: false,
    });
    const shell = mountShell({
      root: root as unknown as HTMLElement,
      manifest: { schemaVersion: 1, width: 1280, height: 720, items },
      machine,
    });
    const [video] = doc.videos;
    expect(video.paused).toBe(false);
    video.currentTime = 1.2; // in the first view
    machine.advance();
    expect(machine.getState().segment).toEqual({ index: 1, count: 3 });
    expect(video.currentTime).toBe(2);
    machine.advance();
    expect(machine.getState().segment).toEqual({ index: 2, count: 3 });
    expect(video.currentTime).toBe(4);
    machine.advance(); // no later view: it leaves
    expect(machine.getState().cursor).toBe(1);
    expect(machine.getState().segment).toBeUndefined();
    shell.unmount();
  });
  it("the stage names the active segment as data-segment, `n/m` counting from 1, in the render of each step, and drops it on leaving (for check-game, docs/plan.md Phase 49 item 4)", () => {
    const items: readonly Item[] = [
      {
        id: "views",
        type: "video",
        file: "views.mp4",
        poster: "views.jpg",
        durationSeconds: 6,
        segments: [
          { startSeconds: 1, endSeconds: 2 },
          { startSeconds: 2, endSeconds: 4 },
        ],
      },
      picture("after", "The aftermath."),
    ];
    const doc = new FakeVideoDocument();
    const root = doc.createElement();
    const machine = createMachine({
      items,
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
      autoAdvance: false,
    });
    const shell = mountShell({
      root: root as unknown as HTMLElement,
      manifest: { schemaVersion: 1, width: 1280, height: 720, items },
      machine,
    });
    const stage = byId(root, "stage") as FakeElement;
    const rendered: (string | null)[] = [];
    machine.subscribe(() => rendered.push(stage.getAttribute("data-segment")));
    expect(stage.hasAttribute("data-segment")).toBe(false);
    machine.advance();
    expect(stage.getAttribute("data-segment")).toBe("1/2");
    machine.advance();
    expect(stage.getAttribute("data-segment")).toBe("2/2");
    machine.advance(); // leaves the item
    expect(stage.getAttribute("data-item")).toBe("after");
    expect(stage.hasAttribute("data-segment")).toBe(false);
    expect(rendered).toEqual(["1/2", "2/2", null]);
    shell.unmount();
  });
});

// --------------------------------------------------------------------------
// The pill clear of the end card (docs/plan.md Phase 56 item 5b): while the
// card shows, the #flash pill stands under it; otherwise at its 8%.
// scripts/scenarios/branches.scenario.mjs and rtl.scenario.mjs measure it
// in both browsers.
// --------------------------------------------------------------------------

describe("pillTop (the pill under the end card)", () => {
  it("is the usual 8% with no end card showing", () => {
    expect(pillTop(null)).toBe(PILL_TOP);
    expect(PILL_TOP).toBe("8%");
  });

  it("is 8 px under the card's box, or 8% when that is lower", () => {
    expect(pillTop(76.375)).toBe("max(8%, 85px)");
    expect(pillTop(0)).toBe("max(8%, 8px)");
  });
});

describe("pillClearOf (the pill never covers the game's text)", () => {
  const pill: Box = { left: 300, right: 660, top: 40, bottom: 74 };
  const text = (top: number, bottom: number, left = 100, right = 860): Box => ({
    left,
    right,
    top,
    bottom,
  });

  it("leaves the pill where it is when it covers no line", () => {
    expect(pillClearOf(pill, [], 540)).toBeNull();
    expect(pillClearOf(pill, [text(400, 500)], 540)).toBeNull();
    // Beside it, or a box with nothing in it.
    expect(pillClearOf(pill, [text(20, 200, 700, 900)], 540)).toBeNull();
    expect(pillClearOf(pill, [text(50, 50)], 540)).toBeNull();
  });

  it("puts it under the lines it would cover, or over them when that is nearer", () => {
    expect(pillClearOf(pill, [text(30, 120)], 540)).toBe(128);
    expect(pillClearOf(pill, [text(30, 120), text(130, 200)], 540)).toBe(208);
    expect(pillClearOf(pill, [text(60, 500)], 540)).toBe(18);
  });

  it("stays put when no place is clear", () => {
    expect(pillClearOf(pill, [text(10, 530)], 540)).toBeNull();
  });
});

describe("mountShell: a pill that waits to be read", () => {
  const pillsOf = (root: FakeElement) =>
    root.children.filter((child) => child.id === "flash" && !child.removed);
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });
  async function mountWith(options: PillOptions) {
    const mounted = mountOver(ITEMS, BRANCHES);
    mounted.shell.flashSequence(["Next part of “The red door”"], options);
    await vi.advanceTimersByTimeAsync(0);
    return { ...mounted, doc: mounted.root.ownerDocument };
  }

  it("holds as long as it is told", async () => {
    const { root, shell } = await mountWith({ holdMs: 3000 });
    await vi.advanceTimersByTimeAsync(2900);
    expect(pillsOf(root).map((pill) => pill.style.opacity)).toEqual(["1"]);
    await vi.advanceTimersByTimeAsync(700);
    expect(pillsOf(root)).toEqual([]);
    shell.unmount();
  });

  it("goes on the next key, press or notch when told to, and a held key's repeats leave it", async () => {
    for (const type of ["keydown", "pointerdown", "wheel"]) {
      const { root, shell, doc } = await mountWith({
        holdMs: 3000,
        untilInput: true,
      });
      doc.fire("keydown", { repeat: true });
      expect(pillsOf(root)).toHaveLength(1);
      doc.fire(type);
      expect(pillsOf(root)).toEqual([]);
      shell.unmount();
    }
    const { root, shell, doc } = await mountWith({ holdMs: 3000 });
    doc.fire("keydown");
    expect(pillsOf(root)).toHaveLength(1);
    shell.unmount();
  });

  it("takes the route pill still queued behind it with it", async () => {
    const { root, shell, doc } = await mountWith({
      holdMs: 3000,
      untilInput: true,
    });
    shell.flashSequence(["Next part"], { holdMs: 3000, untilInput: true });
    shell.flashSequence(["Route: Yard"]);
    await vi.advanceTimersByTimeAsync(10);
    doc.fire("keydown");
    await vi.advanceTimersByTimeAsync(4000);
    expect(pillsOf(root)).toEqual([]);
    expect(
      root.children.some((child) => child.textContent === "Route: Yard"),
    ).toBe(false);
    shell.unmount();
  });

  it("stands clear of the line on screen", async () => {
    const { root, shell } = mountOver(ITEMS, BRANCHES);
    const line = byId(root, "overlay-text") as FakeElement;
    line.box = { left: 0, right: 960, top: 20, bottom: 200 };
    const real = FakeElement.prototype.getBoundingClientRect;
    FakeElement.prototype.getBoundingClientRect = function (this: FakeElement) {
      return this.id === "flash"
        ? { left: 300, right: 600, top: 40, bottom: 74 }
        : real.call(this);
    };
    try {
      shell.flash("Bookmarked");
      expect(pillsOf(root)[0].style.top).toBe("208px");
      shell.setTextVisible(false); // `h`: nothing to stand clear of
      expect(pillsOf(root)[0].style.top).toBe("8%");
    } finally {
      FakeElement.prototype.getBoundingClientRect = real;
      shell.unmount();
    }
  });
});

describe("mountShell: the pill and the end card", () => {
  /** The ITEMS walk to `after`, the story's end, where the card shows. */
  function atTheEnd() {
    const mounted = mountOver(ITEMS, BRANCHES);
    const { machine } = mounted;
    machine.advance();
    machine.advance();
    machine.advance();
    machine.choose(0);
    machine.advance();
    machine.choose(1);
    machine.advance();
    return mounted;
  }
  const lastPill = (root: FakeElement) => {
    const pills = root.children.filter((child) => child.id === "flash");
    return pills[pills.length - 1];
  };

  it("stands at 8% away from an ending", () => {
    const { root, shell } = mountOver(ITEMS, BRANCHES);
    shell.flash("Bookmarked");
    expect(lastPill(root)?.style.top).toBe("8%");
    shell.unmount();
  });

  it("stands under the end card while it shows, and back at 8% when it hides", () => {
    const { root, shell, machine } = atTheEnd();
    expect(machine.getState().endCard).toBeDefined();
    const card = byId(root, "end-card") as FakeElement;
    expect(card.hidden).toBe(false);
    card.bottom = 90;
    shell.flash("Bookmarked");
    const pill = lastPill(root);
    expect(pill?.style.top).toBe("max(8%, 98px)");
    shell.setTextVisible(false); // `h` hides the card
    expect(pill?.style.top).toBe("8%");
    shell.setTextVisible(true);
    expect(pill?.style.top).toBe("max(8%, 98px)");
    // The Esc screen's opaque ground covers the card: nothing there moves.
    shell.setStageVisible(false);
    expect(pill?.style.top).toBe("8%");
    shell.unmount();
  });
});

// --------------------------------------------------------------------------
// Text boxes (docs/plan.md Phase 64 item 10): a line in a box is drawn
// there with its run and the band draws nothing; `h`, a choice and a skip
// hide the box as they hide the band.
// --------------------------------------------------------------------------

describe("mountShell: a line in a text box", () => {
  const BOXED: readonly Item[] = [
    picture("room", "The room."),
    { id: "m1", type: "text", text: "Are you up?", box: "phone" },
    { id: "m2", type: "text", text: "Now I am.", box: "phone", side: "out" },
    picture("r1", "Route one."),
    picture("r2", "Route two."),
  ];
  const BOXED_BRANCHES: readonly Branch[] = [
    {
      id: "d",
      after: "m2",
      prompt: "Reply?",
      routes: [
        { id: "one", label: "One", start: "r1", end: "r1", result: "return" },
        { id: "two", label: "Two", start: "r2", end: "r2", result: "return" },
      ],
    },
  ];
  function mountBoxed() {
    const doc = new FakeDocument();
    const root = doc.createElement();
    const manifest = {
      schemaVersion: 1,
      width: 960,
      height: 540,
      items: BOXED,
      branches: BOXED_BRANCHES,
      boxes: {
        phone: { x: 600, y: 40, width: 300, height: 460, history: true },
      },
    } as Manifest;
    const machine = createMachine({
      items: BOXED,
      branches: BOXED_BRANCHES,
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
      autoAdvance: false,
    });
    const shell = mountShell({
      root: root as unknown as HTMLElement,
      manifest,
      machine,
    });
    const overlay = byId(root, "overlay") as FakeElement;
    const boxes = byId(root, "boxes") as FakeElement;
    const boxLines = (): string[] => {
      const area = byId(boxes, "text-box");
      return (area?.children ?? [])
        .filter((el) => el.className === "box-line")
        .map((el) => el.textContent);
    };
    return { machine, shell, root, overlay, boxes, boxLines };
  }

  it("draws a band line in the band and leaves the box hidden", () => {
    const { overlay, boxes, boxLines, shell } = mountBoxed();
    expect(overlay.hidden).toBe(false);
    expect(byId(overlay, "overlay-text")?.textContent).toBe("The room.");
    expect(boxes.hidden).toBe(true);
    expect(boxLines()).toEqual([]);
    shell.unmount();
  });

  it("draws a boxed line in its box with the run, the band hidden and empty", () => {
    const { machine, overlay, boxes, boxLines, shell } = mountBoxed();
    machine.advance(); // m1
    expect(overlay.hidden).toBe(true);
    expect(byId(overlay, "overlay-text")).toBeNull();
    expect(boxes.hidden).toBe(false);
    expect(boxLines()).toEqual(["Are you up?"]);
    machine.advance(); // m2
    expect(boxLines()).toEqual(["Are you up?", "Now I am."]);
    machine.wheelBack(); // m1 again: the run as it was there
    expect(boxLines()).toEqual(["Are you up?"]);
    machine.wheelBack(); // the room: back in the band
    expect(boxes.hidden).toBe(true);
    expect(byId(overlay, "overlay-text")?.textContent).toBe("The room.");
    shell.unmount();
  });

  it("hides the box with h and under an open choice, as the band hides", () => {
    const { machine, boxes, shell } = mountBoxed();
    machine.advance();
    machine.advance(); // m2
    shell.toggleText();
    expect(boxes.hidden).toBe(true);
    shell.toggleText();
    expect(boxes.hidden).toBe(false);
    machine.advance(); // the choice opens over m2
    expect(machine.getState().choice?.decisionId).toBe("d");
    expect(boxes.hidden).toBe(true);
    shell.unmount();
  });
});

describe("mountShell: an item's shake moves the stage, the text still (docs/content-format.md, Shakes)", () => {
  const SHAKEN: readonly Item[] = [
    picture("open", "The opening line."),
    {
      id: "ouch",
      type: "text",
      text: "Ouch!",
      shake: { axis: "x", amplitude: 15, seconds: 0.275, period: 0.1 },
    },
    picture("last", "The last line."),
  ];

  function mountShaken() {
    const mounted = mountOver(SHAKEN);
    const played: { keyframes: Keyframe[]; cancelled: boolean }[] = [];
    Object.assign(mounted.stage, {
      clientWidth: 2560,
      clientHeight: 1440,
      animate(keyframes: Keyframe[]) {
        const run = { keyframes, cancelled: false };
        played.push(run);
        return {
          cancel() {
            run.cancelled = true;
          },
        };
      },
    });
    return { played, ...mounted };
  }

  it("reading on to a line with a shake moves the stage, its line shown at once; the band and boxes are not in the stage", () => {
    const { machine, played, root, stage, seen, shell } = mountShaken();
    machine.advance();
    expect(seen().text).toBe("Ouch!");
    expect(played).toHaveLength(1);
    // 2560 wide over a 1280-wide stage: 2 screen pixels a stage pixel.
    expect(played[0].keyframes[0]).toMatchObject({ translate: "30px 0px" });
    expect(byId(stage, "overlay")).toBeNull();
    expect(byId(stage, "boxes")).toBeNull();
    expect(byId(root, "overlay")).not.toBeNull();
    machine.advance(); // reached while it runs: it ends
    expect(played[0].cancelled).toBe(true);
    expect(played).toHaveLength(1);
    shell.unmount();
  });

  it("the wheel back onto it plays none; a jump to it plays it again", () => {
    const { machine, played, shell } = mountShaken();
    machine.advance();
    machine.advance();
    machine.wheelBack();
    expect(machine.getState().cursor).toBe(1);
    expect(played).toHaveLength(1);
    machine.goTo(2);
    machine.goTo(1);
    expect(machine.arrival().kind).toBe("jump");
    expect(played).toHaveLength(2);
    shell.unmount();
  });

  it("a shake after the item's transition starts after its delay; the wheel back onto it plays none (Phase 67 item 10)", () => {
    const items: readonly Item[] = [
      picture("open", "The opening line."),
      {
        id: "hit",
        type: "image",
        file: "hit.png",
        text: "Ouch!",
        transition: { kind: "dissolve", seconds: 0.5 },
        shake: {
          axis: "x",
          amplitude: 15,
          seconds: 0.275,
          period: 0.1,
          delay: 0.5,
        },
      },
      picture("last", "The last line."),
    ];
    const mounted = mountOver(items);
    const played: KeyframeAnimationOptions[] = [];
    Object.assign(mounted.stage, {
      clientWidth: 2560,
      clientHeight: 1440,
      animate(_keyframes: Keyframe[], options: KeyframeAnimationOptions) {
        played.push(options);
        return { cancel() {} };
      },
    });
    const { machine, shell } = mounted;
    machine.advance();
    expect(played).toHaveLength(1);
    expect(played[0]).toMatchObject({ delay: 500, duration: 275 });
    machine.advance();
    machine.wheelBack();
    expect(machine.getState().cursor).toBe(1);
    expect(played).toHaveLength(1);
    shell.unmount();
  });

  it("a menu's hold ends it", () => {
    const { machine, played, shell } = mountShaken();
    machine.advance();
    shell.setMediaPaused(true);
    expect(played[0].cancelled).toBe(true);
    shell.setMediaPaused(false);
    shell.unmount();
  });
});

describe("a line shown in parts (docs/plan.md Phase 66 item 6)", () => {
  it("draws the part on screen and names it as data-part, `n/m` from 1, dropping it on leaving", () => {
    const items: readonly Item[] = [
      picture("room", "A room."),
      { id: "three", type: "text", text: "One,{w} two,{w=1} three." },
      { id: "after", type: "text", text: "After." },
    ];
    const doc = new FakeVideoDocument();
    const root = doc.createElement();
    const machine = createMachine({
      items,
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
      autoAdvance: false,
    });
    const shell = mountShell({
      root: root as unknown as HTMLElement,
      manifest: { schemaVersion: 1, width: 1280, height: 720, items },
      machine,
    });
    const stage = byId(root, "stage") as FakeElement;
    const text = byId(root, "overlay-text") as FakeElement;
    const seen = (): string =>
      text.children
        .map((node) =>
          node.getAttribute("data-unshown") === null ? node.textContent : "",
        )
        .join("");
    expect(stage.hasAttribute("data-part")).toBe(false);
    machine.advance();
    expect(stage.getAttribute("data-part")).toBe("1/3");
    expect(seen()).toBe("One,");
    expect(text.textContent).toBe("One, two, three.");
    machine.advance();
    expect(stage.getAttribute("data-part")).toBe("2/3");
    expect(seen()).toBe("One, two,");
    machine.advance();
    expect(stage.getAttribute("data-part")).toBe("3/3");
    expect(seen()).toBe("One, two, three.");
    machine.advance();
    expect(stage.getAttribute("data-item")).toBe("after");
    expect(stage.hasAttribute("data-part")).toBe(false);
    machine.wheelBack(); // a landing: the line whole
    expect(stage.getAttribute("data-item")).toBe("three");
    expect(stage.hasAttribute("data-part")).toBe(false);
    expect(seen()).toBe("One, two, three.");
    shell.unmount();
  });
});
