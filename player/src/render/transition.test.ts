// Transitions (docs/content-format.md, "Transitions"; docs/plan.md Phase 57
// item 3): the pure rules (render/transition.ts) and the shell drawing
// them over the real machine and a small fake document, so each cut case
// is the machine's own arrival. scripts/scenarios/presentation.scenario.mjs
// checks the ramps in Chrome and WebKit.

import { afterEach, describe, expect, it, vi } from "vitest";
import { createMachine } from "../machine/machine";
import type {
  Arrival,
  Branch,
  Item,
  Manifest,
  Transition,
} from "../machine/types";
import { DEFAULT_SETTINGS } from "../machine/types";
import { mountShell } from "./app";
import {
  type TransitionBox,
  type TransitionCue,
  transitionFor,
  transitionMask,
  transitionPlan,
  usableSteps,
} from "./transition";

const DISSOLVE: Transition = { kind: "dissolve", seconds: 1 };
const FADE: Transition = { kind: "fade", out: 0.5, hold: 0.25, in: 0.75 };

const pic = (id: string, extra: Partial<Item> = {}): Item =>
  ({
    id,
    type: "image",
    file: `${id}.jpg`,
    text: `${id} line`,
    ...extra,
  }) as Item;

describe("transitionFor", () => {
  const visual = pic("b", { transition: DISSOLVE });
  const read: Arrival = { kind: "read", number: 5 };
  const cue = (fields: Partial<TransitionCue> = {}): TransitionCue => ({
    visual,
    cursorItem: visual,
    shownId: "a",
    arrival: read,
    lastArrival: 4,
    skipping: false,
    reducedMotion: false,
    held: false,
    ...fields,
  });

  it("runs on a fresh read arrival at the item that carries it", () => {
    expect(transitionFor(cue())).toBe(DISSOLVE);
    expect(
      transitionFor(cue({ visual: pic("b", { transition: FADE }) })),
    ).toEqual(FADE);
  });

  it("cuts on skip, the wheel and every jump", () => {
    for (const kind of ["skip", "walk", "jump"] as const) {
      expect(transitionFor(cue({ arrival: { kind, number: 5 } }))).toBeNull();
    }
  });

  it("cuts under reduced motion, a skip burst and a menu's hold", () => {
    expect(transitionFor(cue({ reducedMotion: true }))).toBeNull();
    expect(transitionFor(cue({ skipping: true }))).toBeNull();
    expect(transitionFor(cue({ held: true }))).toBeNull();
  });

  it("starts nothing on a re-emit of the same arrival, or with no arrival", () => {
    expect(transitionFor(cue({ lastArrival: 5 }))).toBeNull();
    expect(transitionFor(cue({ arrival: undefined }))).toBeNull();
  });

  it("starts nothing when the picture is already on screen or the cursor is on a line over it", () => {
    expect(transitionFor(cue({ shownId: "b" }))).toBeNull();
    expect(
      transitionFor(
        cue({ cursorItem: { id: "c", type: "text", text: "A line." } as Item }),
      ),
    ).toBeNull();
  });

  it("has nothing to run for an item without one", () => {
    expect(transitionFor(cue({ visual: pic("b") }))).toBeNull();
    expect(transitionFor(cue({ visual: undefined }))).toBeNull();
  });
});

// A 1000 x 600 box with a 4:3 stage pillarboxed in it: the stage's edges
// lie 100 px from the box's left and right.
const BOX: TransitionBox = {
  width: 1000,
  height: 600,
  stage: { x: 100, y: 0, width: 800, height: 600 },
};
const FRAME = "inset(0px 100px 0px 100px)";
const linear = (delay: number, duration: number, fill: string) => ({
  delay,
  duration,
  fill,
  easing: "linear",
});

describe("usableSteps", () => {
  it("reads every kind with its fields", () => {
    expect(usableSteps({ kind: "dissolve", seconds: 0.5 })).toEqual([
      { kind: "dissolve", ms: 500 },
    ]);
    expect(
      usableSteps({
        kind: "fade",
        out: 0.1,
        hold: 0,
        in: 0.5,
        color: "#FFFFFF",
      }),
    ).toEqual([
      { kind: "fade", outMs: 100, holdMs: 0, inMs: 500, color: "#ffffff" },
    ]);
    for (const kind of ["wipe", "slide", "slideaway", "push"] as const) {
      for (const side of ["left", "right", "up", "down"] as const) {
        expect(usableSteps({ kind, direction: side, seconds: 1 })).toEqual([
          { kind, side, ms: 1000 },
        ]);
      }
    }
    expect(usableSteps({ kind: "iris", direction: "in", seconds: 1 })).toEqual([
      { kind: "iris", way: "in", ms: 1000 },
    ]);
    expect(
      usableSteps({ kind: "zoom", direction: "inout", seconds: 0.5 }),
    ).toEqual([{ kind: "zoom", way: "inout", ms: 500, origin: [0.5, 1] }]);
    expect(
      usableSteps({
        kind: "zoom",
        direction: "in",
        seconds: 0.5,
        origin: [0.5, 0.5],
      }),
    ).toEqual([{ kind: "zoom", way: "in", ms: 500, origin: [0.5, 0.5] }]);
  });

  it("reads the mask and tile kinds and a pixellation (since 1.20.0)", () => {
    expect(
      usableSteps({ kind: "imageDissolve", mask: "m/iris.png", seconds: 1 }),
    ).toEqual([
      {
        kind: "mask",
        ms: 1000,
        mask: { file: "m/iris.png" },
        ramp: 8,
        reverse: false,
      },
    ]);
    expect(
      usableSteps({
        kind: "imageDissolve",
        mask: "m/iris.png",
        seconds: 2,
        ramp: 256,
        reverse: true,
      }),
    ).toEqual([
      {
        kind: "mask",
        ms: 2000,
        mask: { file: "m/iris.png" },
        ramp: 256,
        reverse: true,
      },
    ]);
    // Ren'Py's squares and blinds: ImageDissolve of its tiles, ramps 256
    // and 8, the tiles 50 pixels unless given.
    expect(usableSteps({ kind: "squares", seconds: 1 })).toEqual([
      {
        kind: "mask",
        ms: 1000,
        mask: { pattern: "squares", tile: 50 },
        ramp: 256,
        reverse: false,
      },
    ]);
    expect(usableSteps({ kind: "blinds", seconds: 1, tile: 75 })).toEqual([
      {
        kind: "mask",
        ms: 1000,
        mask: { pattern: "blinds", tile: 75 },
        ramp: 8,
        reverse: false,
      },
    ]);
    expect(usableSteps({ kind: "pixellate", seconds: 1, steps: 5 })).toEqual([
      { kind: "pixellate", ms: 1000, steps: 5 },
    ]);
  });

  it("cuts a mask, tile or pixellation it cannot play", () => {
    const cut = [{ kind: "cut" }];
    for (const bad of [
      { kind: "imageDissolve", seconds: 1 },
      { kind: "imageDissolve", mask: "", seconds: 1 },
      { kind: "imageDissolve", mask: "m.png", seconds: 6 },
      { kind: "imageDissolve", mask: "m.png", seconds: 1, ramp: 0 },
      { kind: "imageDissolve", mask: "m.png", seconds: 1, ramp: 257 },
      { kind: "imageDissolve", mask: "m.png", seconds: 1, ramp: 8.5 },
      { kind: "imageDissolve", mask: "m.png", seconds: 1, reverse: "yes" },
      { kind: "squares", seconds: 0 },
      { kind: "blinds", seconds: 1, tile: 1 },
      { kind: "blinds", seconds: 1, tile: 5000 },
      { kind: "pixellate", seconds: 1 },
      { kind: "pixellate", seconds: 1, steps: 0 },
      { kind: "pixellate", seconds: 1, steps: 17 },
      { kind: "pixellate", seconds: 1, steps: 2.5 },
    ]) {
      expect(usableSteps(bad)).toEqual(cut);
    }
  });

  it("names the mask picture of a first imageDissolve, for decoding ahead", () => {
    const mask = { kind: "imageDissolve", mask: "m.png", seconds: 1 };
    expect(transitionMask(mask)).toBe("m.png");
    expect(transitionMask([mask, DISSOLVE])).toBe("m.png");
    // A later step draws nothing of its own; squares has no picture.
    expect(transitionMask([DISSOLVE, mask])).toBeNull();
    expect(transitionMask({ kind: "squares", seconds: 1 })).toBeNull();
    expect(transitionMask({ ...mask, ramp: 0 })).toBeNull();
    expect(transitionMask(undefined)).toBeNull();
  });

  it("a black colour is the plain fade to black", () => {
    expect(
      usableSteps({
        kind: "fade",
        out: 0.5,
        hold: 0,
        in: 0.5,
        color: "#000000",
      }),
    ).toEqual([
      { kind: "fade", outMs: 500, holdMs: 0, inMs: 500, color: null },
    ]);
  });

  it("an array is its steps in turn", () => {
    expect(
      usableSteps([
        { kind: "fade", out: 0.1, hold: 0, in: 0.1, color: "#ffffff" },
        { kind: "dissolve", seconds: 0.2 },
      ]),
    ).toEqual([
      { kind: "fade", outMs: 100, holdMs: 0, inMs: 100, color: "#ffffff" },
      { kind: "dissolve", ms: 200 },
    ]);
  });

  it("reads a kind it does not know, or one it cannot play, as a cut", () => {
    const cut = [{ kind: "cut" }];
    expect(usableSteps({ kind: "ripple", seconds: 1 })).toEqual(cut);
    expect(usableSteps({ kind: "wipe", direction: "in", seconds: 1 })).toEqual(
      cut,
    );
    expect(
      usableSteps({ kind: "iris", direction: "left", seconds: 1 }),
    ).toEqual(cut);
    expect(usableSteps({ kind: "slide", direction: "up", seconds: 0 })).toEqual(
      cut,
    );
    expect(usableSteps({ kind: "push", direction: "up", seconds: 6 })).toEqual(
      cut,
    );
    expect(usableSteps({ kind: "fade", out: 0, hold: 1, in: 0 })).toEqual(cut);
    expect(usableSteps({ kind: "dissolve" })).toEqual(cut);
    expect(usableSteps([])).toEqual(cut);
    expect(usableSteps("dissolve")).toEqual(cut);
    expect(
      usableSteps([{ kind: "ripple" }, { kind: "dissolve", seconds: 1 }]),
    ).toEqual([{ kind: "cut" }, { kind: "dissolve", ms: 1000 }]);
  });
});

describe("transitionPlan", () => {
  it("dissolves the incoming in over the outgoing, which stays", () => {
    expect(transitionPlan({ kind: "dissolve", seconds: 2.5 }, BOX)).toEqual({
      incoming: [
        {
          keyframes: [{ opacity: 0 }, { opacity: 1 }],
          options: linear(0, 2500, "both"),
        },
      ],
      outgoing: [],
      veils: [],
      outgoingOnTop: false,
      canvas: null,
      totalMs: 2500,
    });
  });

  it("fades the outgoing out, holds black, then brings the incoming in", () => {
    const plan = transitionPlan(FADE, BOX);
    expect(plan.outgoing).toEqual([
      {
        keyframes: [{ opacity: 1 }, { opacity: 0 }],
        options: linear(0, 500, "forwards"),
      },
    ]);
    expect(plan.incoming).toEqual([
      {
        keyframes: [{ opacity: 0 }, { opacity: 1 }],
        options: linear(750, 750, "both"),
      },
    ]);
    expect(plan.veils).toEqual([]);
    expect(plan.totalMs).toBe(1500);
    const quick = transitionPlan({ kind: "fade", out: 0, hold: 0, in: 1 }, BOX);
    expect(quick.incoming[0].options).toEqual(linear(0, 1000, "both"));
    expect(quick.outgoing[0].options).toEqual(linear(0, 0, "forwards"));
  });

  it("fades through a colour under a veil over the stage: up over out, held, lifted off the new picture over in", () => {
    const plan = transitionPlan(
      { kind: "fade", out: 0.5, hold: 0.25, in: 0.25, color: "#ffffff" },
      BOX,
    );
    expect(plan.veils).toEqual([
      {
        color: "#ffffff",
        animation: {
          keyframes: [
            { opacity: 0, offset: 0 },
            { opacity: 1, offset: 0.5 },
            { opacity: 1, offset: 0.75 },
            { opacity: 0, offset: 1 },
          ],
          options: linear(0, 1000, "none"),
        },
      },
    ]);
    // The old picture stays whole under the veil; the new one is hidden
    // until the veil holds, then shows whole under it.
    expect(plan.outgoing).toEqual([]);
    expect(plan.incoming).toEqual([
      {
        keyframes: [{ opacity: 0 }, { opacity: 0 }],
        options: linear(0, 750, "none"),
      },
    ]);
    expect(plan.totalMs).toBe(1000);
  });

  it("wipes the new picture in from the edge opposite its direction, inside the stage", () => {
    const start = (direction: "left" | "right" | "up" | "down") =>
      transitionPlan({ kind: "wipe", direction, seconds: 1 }, BOX).incoming[0];
    expect(start("right")).toEqual({
      keyframes: [
        { clipPath: "inset(0px 900px 0px 100px)" },
        { clipPath: FRAME },
      ],
      options: linear(0, 1000, "both"),
    });
    expect(start("left").keyframes[0]).toEqual({
      clipPath: "inset(0px 100px 0px 900px)",
    });
    expect(start("down").keyframes[0]).toEqual({
      clipPath: "inset(0px 100px 600px 100px)",
    });
    expect(start("up").keyframes[0]).toEqual({
      clipPath: "inset(600px 100px 0px 100px)",
    });
    const plan = transitionPlan(
      { kind: "wipe", direction: "up", seconds: 1 },
      BOX,
    );
    expect(plan.outgoing).toEqual([]);
    expect(plan.outgoingOnTop).toBe(false);
  });

  it("slides the new picture in over the old, one stage width or height, clipped to the stage as it moves", () => {
    const right = transitionPlan(
      { kind: "slide", direction: "right", seconds: 1 },
      BOX,
    );
    // From the left: its right edge at the stage's left edge.
    expect(right.incoming).toEqual([
      {
        keyframes: [
          {
            transform: "translate(-800px, 0px)",
            clipPath: "inset(0px 100px 0px 900px)",
          },
          { transform: "translate(0px, 0px)", clipPath: FRAME },
        ],
        options: linear(0, 1000, "both"),
      },
    ]);
    expect(right.outgoing).toEqual([]);
    const up = transitionPlan(
      { kind: "slide", direction: "up", seconds: 1 },
      BOX,
    );
    expect(up.incoming[0].keyframes[0]).toEqual({
      transform: "translate(0px, 600px)",
      clipPath: "inset(0px 100px 600px 100px)",
    });
    const left = transitionPlan(
      { kind: "slide", direction: "left", seconds: 1 },
      BOX,
    );
    expect(left.incoming[0].keyframes[0]).toEqual({
      transform: "translate(800px, 0px)",
      clipPath: "inset(0px 900px 0px 100px)",
    });
    const down = transitionPlan(
      { kind: "slide", direction: "down", seconds: 1 },
      BOX,
    );
    expect(down.incoming[0].keyframes[0]).toEqual({
      transform: "translate(0px, -600px)",
      clipPath: "inset(600px 100px 0px 100px)",
    });
  });

  it("slides the old picture away off the new, over it", () => {
    const plan = transitionPlan(
      { kind: "slideaway", direction: "left", seconds: 1 },
      BOX,
    );
    expect(plan.incoming).toEqual([]);
    expect(plan.outgoingOnTop).toBe(true);
    expect(plan.outgoing).toEqual([
      {
        keyframes: [
          { transform: "translate(0px, 0px)", clipPath: FRAME },
          {
            transform: "translate(-800px, 0px)",
            clipPath: "inset(0px 100px 0px 900px)",
          },
        ],
        options: linear(0, 1000, "forwards"),
      },
    ]);
  });

  it("pushes the old picture off with the new one, both the same way", () => {
    const plan = transitionPlan(
      { kind: "push", direction: "down", seconds: 1 },
      BOX,
    );
    expect(plan.incoming[0].keyframes).toEqual([
      {
        transform: "translate(0px, -600px)",
        clipPath: "inset(600px 100px 0px 100px)",
      },
      { transform: "translate(0px, 0px)", clipPath: FRAME },
    ]);
    expect(plan.outgoing[0].keyframes).toEqual([
      { transform: "translate(0px, 0px)", clipPath: FRAME },
      {
        transform: "translate(0px, 600px)",
        clipPath: "inset(0px 100px 600px 100px)",
      },
    ]);
    expect(plan.outgoingOnTop).toBe(false);
  });

  it("opens the new picture from the stage's centre, or closes the old one to it", () => {
    const point = "inset(300px 500px 300px 500px)";
    const out = transitionPlan(
      { kind: "iris", direction: "out", seconds: 1 },
      BOX,
    );
    expect(out.incoming[0].keyframes).toEqual([
      { clipPath: point },
      { clipPath: FRAME },
    ]);
    expect(out.outgoing).toEqual([]);
    const into = transitionPlan(
      { kind: "iris", direction: "in", seconds: 1 },
      BOX,
    );
    expect(into.incoming).toEqual([]);
    expect(into.outgoingOnTop).toBe(true);
    expect(into.outgoing[0].keyframes).toEqual([
      { clipPath: FRAME },
      { clipPath: point },
    ]);
  });

  it("zooms about the origin, Ren'Py's bottom centre by default", () => {
    const transformOrigin = "500px 600px";
    const grow = [
      { transform: "scale(0.01)", transformOrigin },
      { transform: "scale(1)", transformOrigin },
    ];
    const zin = transitionPlan(
      { kind: "zoom", direction: "in", seconds: 0.5 },
      BOX,
    );
    expect(zin.incoming).toEqual([
      { keyframes: grow, options: linear(0, 500, "both") },
    ]);
    // The old picture is gone at once, as Ren'Py drops a picture that
    // leaves with no leave motion.
    expect(zin.outgoing).toEqual([
      {
        keyframes: [{ opacity: 0 }, { opacity: 0 }],
        options: linear(0, 500, "forwards"),
      },
    ]);
    const zout = transitionPlan(
      { kind: "zoom", direction: "out", seconds: 0.5 },
      BOX,
    );
    expect(zout.incoming).toEqual([]);
    expect(zout.outgoingOnTop).toBe(true);
    expect(zout.outgoing[0].keyframes).toEqual([grow[1], grow[0]]);
    const both = transitionPlan(
      { kind: "zoom", direction: "inout", seconds: 0.5, origin: [0, 0.5] },
      BOX,
    );
    expect(both.outgoingOnTop).toBe(false);
    expect(both.incoming[0].keyframes[0]).toEqual({
      transform: "scale(0.01)",
      transformOrigin: "100px 300px",
    });
    expect(both.outgoing[0].keyframes[0]).toEqual({
      transform: "scale(1)",
      transformOrigin: "100px 300px",
    });
  });

  it("plays an array's steps in turn: later fades under veils, the old picture hidden after the first", () => {
    const flash = {
      kind: "fade",
      out: 0.1,
      hold: 0,
      in: 0.1,
      color: "#ffffff",
    } as const;
    const plan = transitionPlan(
      [
        flash,
        { kind: "fade", out: 0.1, hold: 0.1, in: 0.2 },
        { kind: "wipe", direction: "left", seconds: 1 },
      ],
      BOX,
    );
    expect(plan.totalMs).toBe(1600);
    expect(plan.veils.map((v) => [v.color, v.animation.options])).toEqual([
      ["#ffffff", linear(0, 200, "none")],
      ["#000000", linear(200, 400, "none")],
    ]);
    // The wipe from the picture to itself draws nothing.
    expect(plan.incoming).toEqual([
      {
        keyframes: [{ opacity: 0 }, { opacity: 0 }],
        options: linear(0, 100, "none"),
      },
    ]);
    expect(plan.outgoing).toEqual([
      {
        keyframes: [{ opacity: 0 }, { opacity: 0 }],
        options: linear(200, 1400, "forwards"),
      },
    ]);
  });

  it("hands a mask, tile or pixellation to the canvases, the old picture hidden under them", () => {
    const plan = transitionPlan(
      { kind: "imageDissolve", mask: "m.png", seconds: 1.5 },
      BOX,
    );
    expect(plan.canvas).toEqual({
      kind: "mask",
      ms: 1500,
      mask: { file: "m.png" },
      ramp: 8,
      reverse: false,
    });
    expect(plan.incoming).toEqual([]);
    expect(plan.outgoing).toEqual([
      {
        keyframes: [{ opacity: 0 }, { opacity: 0 }],
        options: linear(0, 1500, "forwards"),
      },
    ]);
    expect(plan.totalMs).toBe(1500);
    const pixels = transitionPlan(
      { kind: "pixellate", seconds: 1, steps: 5 },
      BOX,
    );
    expect(pixels.canvas).toEqual({ kind: "pixellate", ms: 1000, steps: 5 });
    expect(pixels.totalMs).toBe(1000);
    // As a later step of an array it draws nothing for its time.
    const later = transitionPlan(
      [DISSOLVE, { kind: "squares", seconds: 1 }],
      BOX,
    );
    expect(later.canvas).toBeNull();
    expect(later.totalMs).toBe(2000);
  });

  it("a step this player does not know takes no time and draws nothing: alone, a cut", () => {
    expect(
      transitionPlan({ kind: "ripple", seconds: 1 } as never, BOX),
    ).toEqual({
      incoming: [],
      outgoing: [],
      veils: [],
      outgoingOnTop: false,
      canvas: null,
      totalMs: 0,
    });
    const after = transitionPlan(
      [
        { kind: "ripple" } as never,
        { kind: "fade", out: 0.2, hold: 0, in: 0.2 },
      ],
      BOX,
    );
    expect(after.totalMs).toBe(400);
    expect(after.outgoing).toEqual([
      {
        keyframes: [{ opacity: 0 }, { opacity: 0 }],
        options: linear(0, 400, "forwards"),
      },
    ]);
  });
});

// --------------------------------------------------------------------------
// The shell over the real machine.
// --------------------------------------------------------------------------

interface FakeAnimation {
  keyframes: Record<string, unknown>[];
  options: KeyframeAnimationOptions;
  cancelled: boolean;
  cancel(): void;
}

class FakeElement {
  [field: string]: unknown;
  id = "";
  className = "";
  hidden = false;
  src = "";
  style: Record<string, string> = {};
  children: FakeElement[] = [];
  parent: FakeElement | null = null;
  animations: FakeAnimation[] = [];
  private attributes = new Map<string, string>();
  private ownText = "";
  constructor(
    readonly ownerDocument: FakeDocument,
    readonly tag = "div",
  ) {}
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
    if (name === "src") this.src = "";
  }
  private nodes(nodes: (FakeElement | string)[]): FakeElement[] {
    return nodes.map((node) => {
      if (typeof node !== "string") return node;
      const text = new FakeElement(this.ownerDocument);
      text.textContent = node;
      return text;
    });
  }
  append(...nodes: (FakeElement | string)[]): void {
    for (const node of this.nodes(nodes)) {
      node.remove();
      node.parent = this;
      this.children.push(node);
    }
  }
  appendChild(node: FakeElement): FakeElement {
    this.append(node);
    return node;
  }
  replaceChildren(...nodes: (FakeElement | string)[]): void {
    for (const child of this.children) child.parent = null;
    this.children = [];
    this.append(...nodes);
  }
  remove(): void {
    if (this.parent === null) return;
    this.parent.children = this.parent.children.filter((c) => c !== this);
    this.parent = null;
  }
  get isConnected(): boolean {
    return this.parent !== null;
  }
  getBoundingClientRect(): { bottom: number } {
    return { bottom: 0 };
  }
  animate(
    keyframes: Record<string, unknown>[],
    options: KeyframeAnimationOptions,
  ): FakeAnimation {
    const animation: FakeAnimation = {
      keyframes,
      options,
      cancelled: false,
      cancel() {
        animation.cancelled = true;
      },
    };
    this.animations.push(animation);
    this.ownerDocument.ramps += 1;
    return animation;
  }
}

class FakeVideo extends FakeElement {
  currentTime = 0;
  paused = true;
  ended = false;
  seeking = false;
  plays = 0;
  loads = 0;
  muted = false;
  playsInline = false;
  preload = "";
  poster = "";
  addEventListener(): void {}
  removeEventListener(): void {}
  load(): void {
    this.loads += 1;
  }
  pause(): void {
    this.paused = true;
  }
  play(): Promise<void> {
    this.plays += 1;
    this.paused = false;
    return Promise.resolve();
  }
}

type Listener = (event: { timeStamp: number }) => void;

class FakeDocument {
  /** Every ramp started on any element. */
  ramps = 0;
  reduced = false;
  listeners = new Map<string, Listener[]>();
  defaultView = {
    addEventListener() {},
    removeEventListener() {},
    matchMedia: (query: string) => ({
      matches: query === "(prefers-reduced-motion: reduce)" && this.reduced,
    }),
  };
  createElement(tag?: string): FakeElement {
    return tag === "video"
      ? new FakeVideo(this, tag)
      : new FakeElement(this, tag);
  }
  addEventListener(type: string, fn: Listener): void {
    this.listeners.set(type, [...(this.listeners.get(type) ?? []), fn]);
  }
  removeEventListener(type: string, fn: Listener): void {
    this.listeners.set(
      type,
      (this.listeners.get(type) ?? []).filter((other) => other !== fn),
    );
  }
  /** A reader's input now, as the browser stamps it. */
  input(type: string, timeStamp = performance.now()): void {
    for (const fn of this.listeners.get(type) ?? []) fn({ timeStamp });
  }
}

function byId(root: FakeElement, id: string): FakeElement | null {
  for (const child of root.children) {
    if (child.id === id) return child;
    const found = byId(child, id);
    if (found !== null) return found;
  }
  return null;
}

/**
 * The shell over `items`: `pictures()` lists the stage's `<img>` and
 * `<video>` elements in paint order (later on top).
 */
function mount(
  items: readonly Item[],
  options: {
    branches?: readonly Branch[];
    autoAdvance?: boolean;
    startAt?: number;
    reduced?: boolean;
  } = {},
) {
  const doc = new FakeDocument();
  doc.reduced = options.reduced === true;
  const root = doc.createElement();
  const manifest = {
    schemaVersion: 1,
    width: 1280,
    height: 720,
    items,
    ...(options.branches === undefined ? {} : { branches: options.branches }),
  } as Manifest;
  const machine = createMachine({
    items,
    branches: options.branches,
    settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
    autoAdvance: options.autoAdvance === true,
    ...(options.startAt === undefined ? {} : { startAt: options.startAt }),
  });
  const shell = mountShell({
    root: root as unknown as HTMLElement,
    manifest,
    machine,
  });
  const stage = byId(root, "stage") as FakeElement;
  // A window wider than the 16:9 stage: it lies 160 px from each side.
  stage.clientWidth = 1600;
  stage.clientHeight = 720;
  const pictures = () =>
    stage.children.filter(
      (el) =>
        (el.tag === "img" || el.tag === "video") && el.style.display !== "none",
    );
  const incoming = () => pictures()[pictures().length - 1] as FakeElement;
  const outgoing = () => byId(stage, "visual-outgoing");
  const line = () => byId(root, "overlay-text")?.textContent ?? "";
  return { doc, machine, shell, stage, pictures, incoming, outgoing, line };
}

/** No transition draws: one picture, no ramp running on it. */
function cut(view: ReturnType<typeof mount>): boolean {
  return (
    view.outgoing() === null &&
    view.pictures().length === 1 &&
    view.incoming().animations.every((animation) => animation.cancelled)
  );
}

afterEach(() => {
  vi.useRealTimers();
});

describe("the shell draws a transition when reading on", () => {
  it("a dissolve: the new picture ramps in over the old, its line shows at once", () => {
    vi.useFakeTimers();
    const view = mount([pic("a"), pic("b", { transition: DISSOLVE })]);
    const old = view.incoming();
    view.machine.advance();
    const [under, over] = view.pictures();
    expect(under).toBe(old);
    expect(under.id).toBe("visual-outgoing");
    expect(under.style.position).toBe("absolute");
    expect(under.animations).toEqual([]); // stays at 1 under the dissolve
    expect(over.id).toBe("visual-image");
    expect(over.src).toBe("b.jpg");
    expect(over.style.position).toBe("relative");
    expect(over.animations).toHaveLength(1);
    expect(over.animations[0].keyframes).toEqual([
      { opacity: 0 },
      { opacity: 1 },
    ]);
    expect(over.animations[0].options).toMatchObject({
      delay: 0,
      duration: 1000,
      fill: "both",
    });
    expect(view.line()).toBe("b line");
    expect(view.stage.getAttribute("data-item")).toBe("b");
    vi.advanceTimersByTime(1000 + 50);
    expect(over.animations[0].cancelled).toBe(true);
    expect(over.style.position).toBe("");
    expect(old.isConnected).toBe(false);
    expect(view.pictures()).toEqual([over]);
    view.shell.unmount();
  });

  it("a fade: the old ramps to black over `out`, the new comes in after `out` + `hold`", () => {
    vi.useFakeTimers();
    const view = mount([pic("a"), pic("b", { transition: FADE })]);
    view.machine.advance();
    const [under, over] = view.pictures();
    expect(under.animations).toHaveLength(1);
    expect(under.animations[0].keyframes).toEqual([
      { opacity: 1 },
      { opacity: 0 },
    ]);
    expect(under.animations[0].options).toMatchObject({
      delay: 0,
      duration: 500,
      fill: "forwards",
    });
    expect(over.animations[0].options).toMatchObject({
      delay: 750,
      duration: 750,
      fill: "both",
    });
    vi.advanceTimersByTime(1499);
    expect(under.isConnected).toBe(true);
    vi.advanceTimersByTime(51);
    expect(under.isConnected).toBe(false);
    view.shell.unmount();
  });

  it("a picture of the same file as the one before still runs it", () => {
    const view = mount([
      pic("a"),
      pic("b", { file: "a.jpg", transition: DISSOLVE } as Partial<Item>),
    ]);
    view.machine.advance();
    expect(view.pictures().map((el) => el.src)).toEqual(["a.jpg", "a.jpg"]);
    expect(view.incoming().animations).toHaveLength(1);
    view.shell.unmount();
  });

  it("a pick on the choice screen reads on into its route, through the route's transition", () => {
    const items = [
      pic("ask"),
      pic("r1", { transition: DISSOLVE }),
      pic("r2"),
      pic("end"),
    ];
    const branches: Branch[] = [
      {
        id: "d",
        after: "ask",
        prompt: "Where?",
        routes: [
          { id: "one", label: "One", start: "r1", end: "r1" },
          { id: "two", label: "Two", start: "r2", end: "r2" },
        ],
      },
    ];
    const view = mount(items, { branches });
    view.machine.advance(); // the choice opens over `ask`
    expect(view.machine.getState().choice).toBeDefined();
    view.machine.choose(0);
    expect(view.line()).toBe("r1 line");
    expect(view.outgoing()).not.toBeNull();
    view.shell.unmount();

    // The same route entered from the branch map is a jump: a cut.
    const mapped = mount(items, { branches });
    mapped.machine.advance();
    mapped.machine.choose(0, "map");
    expect(mapped.line()).toBe("r1 line");
    expect(cut(mapped)).toBe(true);
    mapped.shell.unmount();
  });

  it("a video comes in playing at once; the old video pauses under it and is released after", () => {
    vi.useFakeTimers();
    const view = mount([
      {
        id: "v1",
        type: "video",
        file: "v1.mp4",
        poster: "v1.jpg",
        durationSeconds: 2,
      },
      {
        id: "v2",
        type: "video",
        file: "v2.mp4",
        poster: "v2.jpg",
        durationSeconds: 2,
        transition: DISSOLVE,
      },
    ] as Item[]);
    const first = view.incoming() as FakeVideo;
    view.machine.advance();
    const [under, over] = view.pictures() as FakeVideo[];
    expect(under).toBe(first);
    expect(first.paused).toBe(true);
    expect(over.id).toBe("visual-video");
    expect(over.plays).toBe(1);
    expect(over.paused).toBe(false);
    expect(over.style.backgroundImage).toBe('url("v2.jpg")');
    vi.advanceTimersByTime(1050);
    expect(first.isConnected).toBe(false);
    expect(first.src).toBe("");
    expect(first.loads).toBe(1);
    view.shell.unmount();
  });
});

describe("the kinds since 1.20.0, drawn by the shell", () => {
  const FRAME_1600 = "inset(0px 160px 0px 160px)";
  const veils = (view: ReturnType<typeof mount>) =>
    view.stage.children.filter((el) => el.className === "visual-veil");

  it("a wipe: the new picture's clip opens from the stage's left edge, the old stays beneath", () => {
    vi.useFakeTimers();
    const view = mount([
      pic("a"),
      pic("b", {
        transition: { kind: "wipe", direction: "right", seconds: 1 },
      }),
    ]);
    view.machine.advance();
    const [under, over] = view.pictures();
    expect(under.id).toBe("visual-outgoing");
    expect(under.animations).toEqual([]);
    expect(under.style.zIndex).toBeUndefined();
    expect(over.animations[0].keyframes).toEqual([
      { clipPath: "inset(0px 1440px 0px 160px)" },
      { clipPath: FRAME_1600 },
    ]);
    expect(over.animations[0].options).toMatchObject({
      duration: 1000,
      fill: "both",
    });
    expect(view.line()).toBe("b line");
    vi.advanceTimersByTime(1050);
    expect(under.isConnected).toBe(false);
    expect(over.animations[0].cancelled).toBe(true);
    view.shell.unmount();
  });

  it("a slideaway: the old picture lies over the new one and moves off it", () => {
    vi.useFakeTimers();
    const view = mount([
      pic("a"),
      pic("b", {
        transition: { kind: "slideaway", direction: "up", seconds: 1 },
      }),
    ]);
    view.machine.advance();
    const [under, over] = view.pictures();
    expect(under.style.zIndex).toBe("1");
    expect(over.animations).toEqual([]);
    expect(under.animations[0].keyframes[1]).toEqual({
      transform: "translate(0px, -720px)",
      // Moved up a stage height, only its bottom edge is left in the stage.
      clipPath: "inset(720px 160px 0px 160px)",
    });
    vi.advanceTimersByTime(1050);
    expect(under.isConnected).toBe(false);
    view.shell.unmount();
  });

  it("a fade through white: a veil over the stage comes and goes, and goes when a key ends it", () => {
    vi.useFakeTimers();
    const white: Transition = {
      kind: "fade",
      out: 0.25,
      hold: 0,
      in: 0.5,
      color: "#ffffff",
    };
    const view = mount([
      pic("a"),
      pic("b", { transition: white }),
      pic("c", { transition: white }),
    ]);
    view.machine.advance();
    const [veil] = veils(view);
    expect(veils(view)).toHaveLength(1);
    expect(veil.style).toMatchObject({
      position: "absolute",
      left: "160px",
      top: "0px",
      width: "1280px",
      height: "720px",
      background: "#ffffff",
      opacity: "0",
      zIndex: "2",
    });
    expect(veil.animations[0].keyframes).toEqual([
      { opacity: 0, offset: 0 },
      { opacity: 1, offset: 1 / 3 },
      { opacity: 1, offset: 1 / 3 },
      { opacity: 0, offset: 1 },
    ]);
    // The old picture stays whole beneath until the veil holds.
    expect(view.outgoing()?.animations).toEqual([]);
    vi.advanceTimersByTime(800);
    expect(veils(view)).toEqual([]);
    expect(view.outgoing()).toBeNull();
    view.machine.advance(); // b -> c, through white again
    expect(veils(view)).toHaveLength(1);
    view.doc.input("keydown");
    expect(veils(view)).toEqual([]);
    expect(view.outgoing()).toBeNull();
    view.shell.unmount();
  });

  it("an array plays its steps in turn: the transition lasts their sum", () => {
    vi.useFakeTimers();
    const flash: Transition = {
      kind: "fade",
      out: 0.1,
      hold: 0,
      in: 0.1,
      color: "#ffffff",
    };
    const strobe = [flash, flash, flash] as Transition;
    const view = mount([pic("a"), pic("b", { transition: strobe })]);
    view.machine.advance();
    expect(veils(view)).toHaveLength(3);
    expect(veils(view).map((v) => v.animations[0].options.delay)).toEqual([
      0, 200, 400,
    ]);
    vi.advanceTimersByTime(600 + 49);
    expect(view.outgoing()).not.toBeNull();
    vi.advanceTimersByTime(2);
    expect(view.outgoing()).toBeNull();
    expect(veils(view)).toEqual([]);
    view.shell.unmount();
  });

  it("a kind this player does not know is a cut, alone or in an array", () => {
    for (const transition of [
      { kind: "ripple", seconds: 1 },
      [{ kind: "ripple", seconds: 1 }],
    ]) {
      const view = mount([
        pic("a"),
        pic("b", { transition: transition as unknown as Transition }),
      ]);
      view.machine.advance();
      expect(view.line()).toBe("b line");
      expect(cut(view)).toBe(true);
      expect(view.incoming().src).toBe("b.jpg");
      view.shell.unmount();
    }
  });
});

describe("the mask and tile kinds, drawn by the shell (since 1.20.0)", () => {
  it("where this browser cannot draw them on a canvas they cut, the line shown at once", () => {
    for (const transition of [
      { kind: "imageDissolve", mask: "m.png", seconds: 1 },
      { kind: "squares", seconds: 1 },
      { kind: "pixellate", seconds: 1, steps: 4 },
      [{ kind: "blinds", seconds: 1 }, DISSOLVE],
    ]) {
      const view = mount([
        pic("a"),
        pic("b", { transition: transition as unknown as Transition }),
      ]);
      view.machine.advance();
      expect(view.line()).toBe("b line");
      expect(cut(view)).toBe(true);
      expect(view.incoming().src).toBe("b.jpg");
      view.shell.unmount();
    }
  });
});

describe("what cuts", () => {
  const ITEMS = [pic("a"), pic("b", { transition: DISSOLVE }), pic("c")];

  it("the wheel, both ways", () => {
    const back = mount(ITEMS);
    back.machine.advance();
    back.machine.advance(); // a -> b -> c read once
    const ramps = back.doc.ramps;
    back.machine.wheelBack(); // c -> b
    expect(back.line()).toBe("b line");
    expect(cut(back)).toBe(true);
    expect(back.doc.ramps).toBe(ramps);
    back.shell.unmount();

    const fwd = mount(ITEMS);
    fwd.machine.advance();
    fwd.machine.advance(); // a -> b -> c read once
    fwd.machine.wheelBack();
    fwd.machine.wheelBack(); // back on a
    const fwdRamps = fwd.doc.ramps;
    fwd.machine.wheelForward(); // a -> b by the wheel
    expect(fwd.line()).toBe("b line");
    expect(cut(fwd)).toBe(true);
    expect(fwd.doc.ramps).toBe(fwdRamps);
    fwd.shell.unmount();
  });

  it("skip, in every skip mode", async () => {
    vi.useFakeTimers();
    for (const skipAll of [false, true]) {
      const view = mount(ITEMS);
      view.machine.setSettings({
        ...DEFAULT_SETTINGS,
        skipAll,
        playAllRoutes: false,
      });
      if (!skipAll) {
        // Skip steps over seen items only: read them, then go back.
        view.machine.advance();
        view.machine.advance();
        view.machine.goTo(0);
      }
      const ramps = view.doc.ramps;
      const seen: string[] = [];
      view.machine.subscribe(() => seen.push(view.line()));
      view.machine.toggleSkip();
      for (let i = 0; i < 10; i += 1) {
        // Its pictures decode, and tell the burst they are drawn, meanwhile.
        await vi.advanceTimersByTimeAsync(DEFAULT_SETTINGS.skipDwellMs + 1);
      }
      expect(seen).toContain("b line");
      expect(view.machine.getState().cursor).toBe(2);
      expect(view.doc.ramps).toBe(ramps);
      expect(cut(view)).toBe(true);
      view.shell.unmount();
    }
  });

  it("jumps: a bookmark's goTo, the load at the item (a resume or #start)", () => {
    const jump = mount(ITEMS);
    jump.machine.advance();
    jump.machine.advance();
    jump.machine.goTo(0);
    jump.machine.goTo(1);
    expect(jump.line()).toBe("b line");
    expect(cut(jump)).toBe(true);
    jump.shell.unmount();

    const load = mount(ITEMS, { startAt: 1 });
    expect(load.line()).toBe("b line");
    expect(cut(load)).toBe(true);
    load.shell.unmount();
  });

  it("the reader's reduced-motion setting", () => {
    const view = mount(ITEMS, { reduced: true });
    view.machine.advance();
    expect(view.line()).toBe("b line");
    expect(cut(view)).toBe(true);
    view.shell.unmount();
  });

  it("reading onto a line over the picture on show starts nothing and leaves a ramp running", () => {
    const view = mount([
      pic("a"),
      pic("b", { transition: DISSOLVE }),
      { id: "b2", type: "text", text: "Another line." } as Item,
    ]);
    view.machine.advance();
    const over = view.incoming();
    view.machine.advance(); // auto-forward or Space onto the chain's line
    expect(view.line()).toBe("Another line.");
    expect(view.outgoing()).not.toBeNull();
    expect(over.animations).toHaveLength(1);
    expect(over.animations[0].cancelled).toBe(false);
    view.shell.unmount();
  });
});

describe("input during a transition", () => {
  const ITEMS = [
    pic("a"),
    pic("b", { transition: DISSOLVE }),
    pic("c", { transition: FADE }),
  ];

  it("any key, press or wheel ends it at once; the key that started it does not", () => {
    for (const type of ["keydown", "pointerdown", "wheel"]) {
      const view = mount(ITEMS);
      const before = performance.now() - 1;
      view.machine.advance();
      const over = view.incoming();
      view.doc.input(type, before); // the press that read on
      expect(view.outgoing()).not.toBeNull();
      view.doc.input(type); // a later one, `h` say
      expect(view.outgoing()).toBeNull();
      expect(over.animations[0].cancelled).toBe(true);
      expect(over.style.position).toBe("");
      expect(view.doc.listeners.get(type)).toEqual([]);
      view.shell.unmount();
    }
  });

  it("Space mid-transition lands on the next item at once, whose own transition runs", () => {
    const view = mount(ITEMS);
    view.machine.advance(); // a -> b, dissolving
    const bPicture = view.incoming();
    view.doc.input("keydown"); // Space: the dissolve ends ...
    view.machine.advance(); // ... and the press moves on
    expect(view.line()).toBe("c line");
    expect(view.stage.getAttribute("data-item")).toBe("c");
    expect(bPicture.animations[0].cancelled).toBe(true);
    // b's picture, whole, is c's fade's outgoing; a's is gone.
    expect(view.pictures().map((el) => el.src)).toEqual(["b.jpg", "c.jpg"]);
    expect(view.outgoing()).toBe(bPicture);
    view.shell.unmount();
  });

  it("a wheel step back or a menu's hold ends it", () => {
    const view = mount(ITEMS);
    view.machine.advance();
    view.machine.wheelBack(); // no wheel event reached the document
    expect(view.line()).toBe("a line");
    expect(cut(view)).toBe(true);
    view.machine.advance();
    expect(view.outgoing()).not.toBeNull();
    view.shell.setMediaPaused(true);
    expect(view.outgoing()).toBeNull();
    view.shell.unmount();
  });
});

describe("auto-forward's hold starts when the item shows", () => {
  it("moves on at the same moment with or without a transition", () => {
    vi.useFakeTimers();
    const when = (transition?: Transition): number => {
      const view = mount(
        [
          pic("a"),
          pic("b", transition === undefined ? {} : { transition }),
          pic("c"),
        ],
        { autoAdvance: true },
      );
      let guard = 0;
      while (view.machine.getState().cursor === 0 && guard < 2000) {
        vi.advanceTimersByTime(10);
        guard += 1;
      }
      // Auto-forward read on to b: its transition, if any, runs.
      expect(view.outgoing() !== null).toBe(transition !== undefined);
      let ms = 0;
      while (view.machine.getState().cursor === 1 && ms < 20000) {
        vi.advanceTimersByTime(10);
        ms += 10;
      }
      view.shell.unmount();
      return ms;
    };
    const plain = when();
    expect(plain).toBeGreaterThan(0);
    expect(when(DISSOLVE)).toBe(plain);
    expect(when({ kind: "fade", out: 5, hold: 5, in: 5 })).toBe(plain);
  });
});
