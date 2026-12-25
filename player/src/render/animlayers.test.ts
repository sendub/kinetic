import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { layersIndexFor } from "../machine/machine";
import type { ImageItem, Item, Layer, Manifest } from "../machine/types";
import { stackStill } from "./bookmarks";
import { DECODED } from "./decoded.testkit";
import {
  childLayers,
  drawStack,
  type LayeredPicture,
  layerFiles,
  layerFrames,
  layerParts,
  layerPlays,
  layerStill,
  MAX_LAYER_DEPTH,
  type StackContext,
  sameLayer,
  stackItem,
  usableLayers,
} from "./layers";
import { STILL_POSE } from "./motion";
import { createVisualLayer, type FrameSounds } from "./visual";

// Animated and nested layers (docs/content-format.md, "Layered pictures";
// docs/plan.md Phase 65 item 8): a layer that is an animation, its frames
// timed as an animation item's, playing on when read on to the same layer
// and starting again on any other arrival; a layer holding layers, each
// placed in its box and moving with it; and the stills and captures that
// draw them.

const BLINK: Layer = {
  frames: ["eye-open.png", "eye-shut.png"],
  fps: 4,
  frameSounds: [["tick"], null],
  x: 700,
  y: 20,
  width: 200,
  height: 120,
};

const SCROLL: Layer = {
  x: 0,
  y: 0,
  width: 960,
  height: 540,
  layers: [
    {
      file: "sky.png",
      x: 0,
      y: 0,
      width: 960,
      height: 540,
      motion: {
        tracks: {
          xoffset: {
            from: 0,
            steps: [{ to: -960, seconds: 10 }],
            repeat: true,
          },
        },
      },
    },
    {
      file: "sky.png",
      x: 960,
      y: 0,
      width: 960,
      height: 540,
      motion: {
        tracks: {
          xoffset: {
            from: 0,
            steps: [{ to: -960, seconds: 10 }],
            repeat: true,
          },
        },
      },
    },
  ],
};

const room = (fields: Partial<ImageItem> = {}): ImageItem => ({
  id: "room-1",
  type: "image",
  file: "room.jpg",
  layers: [BLINK],
  ...fields,
});
const line = (id: string, fields: Partial<Item> = {}): Item =>
  ({ id, type: "text", text: "A line.", ...fields }) as Item;

interface Played {
  keyframes: { transform?: string; opacity: number }[];
  options: { duration: number; delay?: number };
  cancelled: boolean;
}

class El {
  readonly tag: string;
  id = "";
  className = "";
  alt = "";
  draggable = true;
  src = "";
  complete = true;
  naturalWidth = 10;
  offsetWidth = 960;
  children: El[] = [];
  parent: El | null = null;
  ownerDocument: unknown = null;
  readonly classList = {
    add: (name: string) => {
      this.className = `${this.className} ${name}`.trim();
    },
  };
  readonly style: Record<string, string> & {
    setProperty(name: string, value: string): void;
  };
  played: Played[] = [];

  constructor(tag: string) {
    this.tag = tag;
    const style: Record<string, string> = {};
    this.style = Object.assign(style, {
      setProperty(name: string, value: string) {
        style[name] = value;
      },
    }) as El["style"];
  }

  decode(): Promise<void> {
    return DECODED;
  }

  append(...els: El[]): void {
    for (const el of els) {
      el.remove();
      el.parent = this;
      this.children.push(el);
    }
  }

  after(el: El): void {
    const parent = this.parent;
    if (parent === null) return;
    el.remove();
    el.parent = parent;
    parent.children.splice(parent.children.indexOf(this) + 1, 0, el);
  }

  remove(): void {
    if (this.parent === null) return;
    this.parent.children = this.parent.children.filter((c) => c !== this);
    this.parent = null;
  }

  get lastElementChild(): El | null {
    return this.children[this.children.length - 1] ?? null;
  }

  setAttribute(): void {}
  getAttribute(name: string): string | null {
    return name === "src" ? this.src : null;
  }
  addEventListener(): void {}
  removeEventListener(): void {}

  animate(keyframes: Played["keyframes"], options: Played["options"]) {
    const record: Played = { keyframes, options, cancelled: false };
    this.played.push(record);
    return {
      set currentTime(_ms: number) {},
      cancel() {
        record.cancelled = true;
      },
      pause() {},
    };
  }

  running(): Played[] {
    return this.played.filter((p) => !p.cancelled);
  }

  all(): El[] {
    return this.children.flatMap((c) => [c, ...c.all()]);
  }
}

let clock = 1_000_000;

beforeEach(() => {
  vi.useFakeTimers();
  clock = 1_000_000;
  vi.spyOn(globalThis.performance, "now").mockImplementation(() => clock);
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

/** Moves the page's clock and its timers on together. */
function pass(ms: number): void {
  clock += ms;
  vi.advanceTimersByTime(ms);
}

function harness(items: Item[], { reduced = false } = {}) {
  const doc = {
    createElement: (tag: string) => {
      const el = new El(tag);
      el.ownerDocument = doc;
      return el;
    },
    addEventListener() {},
    removeEventListener() {},
    defaultView: {
      matchMedia: () => ({ matches: reduced }),
    },
  };
  const stage = new El("stage");
  stage.ownerDocument = doc;
  const manifest = {
    schemaVersion: 1,
    width: 960,
    height: 540,
    items,
  } as unknown as Manifest;
  const layer = createVisualLayer(stage as unknown as HTMLElement, manifest, {
    onVideoEnded() {},
  });
  const heard: string[] = [];
  layer.watchFrames((source: FrameSounds, frame: number) => {
    heard.push(
      ...(source.frameSounds?.[frame] ?? []).map((t) => `${t}@${frame}`),
    );
  });
  let arrival = 0;
  const show = (
    index: number,
    kind: "read" | "walk" | "jump" = "read",
  ): void => {
    let visual = index;
    while (items[visual].type === "text") visual -= 1;
    arrival += 1;
    layer.update(
      stackItem(items[visual], items[layersIndexFor(items, index)]),
      {
        cursor: index,
        frontier: items.length,
        settled: false,
        skipping: false,
        transition: kind === "read" ? "advance" : "nav",
      } as never,
      { number: arrival, kind } as never,
    );
  };
  const boxes = (): El[] =>
    stage.all().filter((el) => el.className === "visual-layer-box");
  const pictures = (): El[] =>
    stage.all().filter((el) => el.className === "visual-layer-picture");
  const plain = (src: string): El | undefined =>
    stage.all().find((el) => el.className === "visual-layer" && el.src === src);
  return { layer, stage, show, boxes, pictures, plain, heard };
}

describe("an animated layer", () => {
  it("is a box placed as a layer, its frames drawn on a picture filling it", () => {
    const { show, boxes, pictures } = harness([room()]);
    show(0);
    const [box] = boxes();
    expect(box.style.left).toBe(`${(700 / 960) * 100}%`);
    expect(box.style.width).toBe(`${(200 / 960) * 100}%`);
    expect(pictures().map((p) => p.src)).toEqual(["eye-open.png"]);
    expect(pictures()[0].parent).toBe(box);
  });

  it("plays its frames at its pace, looping for as long as it shows, each frame's sounds with it", () => {
    const { show, pictures, heard } = harness([room()]);
    show(0);
    const drawn = () => pictures()[0].src;
    expect(drawn()).toBe("eye-open.png");
    pass(250);
    expect(drawn()).toBe("eye-shut.png");
    pass(250);
    expect(drawn()).toBe("eye-open.png");
    for (let k = 0; k < 40; k += 1) pass(250);
    expect(drawn()).toBe("eye-open.png");
    pass(250);
    expect(drawn()).toBe("eye-shut.png");
    // Frame 0 sounds each time it shows: at the start and every loop.
    expect(heard.length).toBe(1 + 1 + 20);
    expect(new Set(heard)).toEqual(new Set(["tick@0"]));
  });

  it("sounds a frame a late timer passed over, when the frame shown has none (Phase 65 item 9)", () => {
    const { show, pictures, heard } = harness([room()]);
    show(0);
    pass(250); // frame 1, on time
    // The tick due at 500 ms (frame 0 again, a tick) runs 250 ms late, on
    // frame 1: the tick still sounds.
    clock += 250;
    pass(250);
    expect(pictures()[0].src).toBe("eye-shut.png");
    expect(heard).toEqual(["tick@0", "tick@0"]);
  });

  it("with a loopCount plays that many loops and holds its last frame", () => {
    const counted = { ...BLINK, loopCount: 2, frameSounds: undefined };
    const { show, pictures } = harness([room({ layers: [counted] })]);
    show(0);
    pass(750);
    expect(pictures()[0].src).toBe("eye-shut.png");
    pass(10_000);
    expect(pictures()[0].src).toBe("eye-shut.png");
  });

  it("times its frames by frameSeconds when it has them", () => {
    const timed: Layer = { ...BLINK, frameSeconds: [1, 0.1], fps: undefined };
    const { show, pictures } = harness([room({ layers: [timed] })]);
    show(0);
    pass(900);
    expect(pictures()[0].src).toBe("eye-open.png");
    pass(150);
    expect(pictures()[0].src).toBe("eye-shut.png");
    pass(100);
    expect(pictures()[0].src).toBe("eye-open.png");
  });

  it("plays on, read on to an item showing the same layer: its frame and clock kept, the frame on screen sounding no sound again", () => {
    const items = [
      room(),
      line("l-2"),
      room({ id: "room-3", file: "hall.jpg" }),
    ];
    const { show, pictures, heard } = harness(items);
    show(0);
    pass(125);
    show(1);
    pass(500);
    // 625 ms in: frame 0 of its third loop.
    expect(pictures()[0].src).toBe("eye-open.png");
    expect(heard).toHaveLength(2);
    show(2);
    expect(pictures()).toHaveLength(1);
    expect(pictures()[0].src).toBe("eye-open.png");
    expect(heard).toHaveLength(2);
    pass(125);
    expect(pictures()[0].src).toBe("eye-shut.png");
    pass(250);
    expect(heard).toHaveLength(3);
  });

  it("starts again from its first frame on a jump, and on a wheel step back onto its line", () => {
    const items = [room(), line("l-2"), room({ id: "room-3" })];
    const { show, pictures, heard } = harness(items);
    show(0);
    pass(300);
    expect(pictures()[0].src).toBe("eye-shut.png");
    show(2, "jump");
    expect(pictures()[0].src).toBe("eye-open.png");
    expect(heard).toHaveLength(2);
    pass(300);
    show(1, "walk");
    show(0, "walk");
    expect(pictures()[0].src).toBe("eye-open.png");
    pass(250);
    expect(pictures()[0].src).toBe("eye-shut.png");
  });

  it("starts again read on to a layer with other frames or another pace", () => {
    const items = [
      room(),
      room({ id: "room-2", layers: [{ ...BLINK, fps: 2 }] }),
    ];
    const { show, pictures } = harness(items);
    show(0);
    pass(300);
    show(1);
    expect(pictures()[0].src).toBe("eye-open.png");
    pass(300);
    expect(pictures()[0].src).toBe("eye-open.png");
    pass(250);
    expect(pictures()[0].src).toBe("eye-shut.png");
  });

  it("plays its frames under reduced motion, as an animation item does, its dissolves cut", () => {
    const dissolving = { ...BLINK, frameDissolveSeconds: [0.1, 0.1] };
    const reduced = harness([room({ layers: [dissolving] })], {
      reduced: true,
    });
    reduced.show(0);
    pass(250);
    expect(reduced.pictures().map((p) => p.src)).toEqual(["eye-shut.png"]);
    const full = harness([room({ layers: [dissolving] })]);
    full.show(0);
    pass(250);
    // The frame going out lies over the new one, fading out.
    const [picture, copy] = full.pictures();
    expect([picture.src, copy?.src]).toEqual(["eye-shut.png", "eye-open.png"]);
    expect(copy.played[0].keyframes.map((k) => k.opacity)).toEqual([1, 0]);
    pass(200);
    expect(full.pictures()).toHaveLength(1);
  });

  it("stops when its stack goes", () => {
    const { show, pictures, heard } = harness([
      room(),
      { id: "hall", type: "image", file: "hall.jpg" },
    ]);
    show(0);
    show(1);
    expect(pictures()).toHaveLength(0);
    const before = heard.length;
    pass(2000);
    expect(heard).toHaveLength(before);
  });
});

describe("a layer holding layers", () => {
  it("is a box holding its layers, each placed by percentages of it, each moving in its own box", () => {
    const { show, boxes, plain } = harness([room({ layers: [SCROLL] })]);
    show(0);
    const [box] = boxes();
    const right = stage_child(box, 1);
    expect(right.style.left).toBe("100%");
    expect(right.style.width).toBe("100%");
    expect(plain("sky.png")?.parent).toBe(box);
    // Each child's motion runs on the child, against its own box.
    expect(right.running()).toHaveLength(1);
    const keyframes = right.running()[0].keyframes;
    expect(keyframes[keyframes.length - 1]?.transform).toBe(
      "translate(-100%, 0%) rotate(0deg) scale(1, 1)",
    );
    expect(box.running()).toHaveLength(0);
  });

  it("moves its layers with its own motion: the motion runs on its box", () => {
    const moving: Layer = {
      ...SCROLL,
      motion: {
        tracks: { alpha: { from: 0, steps: [{ to: 1, seconds: 1 }] } },
      },
    };
    const { show, boxes } = harness([room({ layers: [moving] })]);
    show(0);
    expect(boxes()[0].running()).toHaveLength(1);
    expect(boxes()[0].running()[0].keyframes[0].opacity).toBe(0);
  });

  it("goes on, read on to an item with the same layer: its layers' motion keeps its clock", () => {
    const items = [
      room({ layers: [SCROLL] }),
      room({ id: "r-2", file: "hall.jpg", layers: [SCROLL] }),
    ];
    const { show, boxes } = harness(items);
    show(0);
    pass(5000);
    show(1);
    const right = stage_child(boxes()[0], 1);
    // Its window starts 5 s into the 10 s scroll: half way.
    expect(right.running()[0].keyframes[0].transform).toBe(
      "translate(-50%, 0%) rotate(0deg) scale(1, 1)",
    );
    show(0, "jump");
    expect(stage_child(boxes()[0], 1).running()[0].keyframes[0].transform).toBe(
      "translate(0%, 0%) rotate(0deg) scale(1, 1)",
    );
  });

  it("hands capture its layers inside its part, relative to its box, posed by their motion", () => {
    const { layer, show } = harness([room({ layers: [SCROLL, BLINK] })]);
    show(0);
    pass(5000);
    const visual = layer.currentVisual() as LayeredPicture;
    expect(visual.parts).toHaveLength(3);
    const group = visual.parts[1];
    expect(group.element).toBeNull();
    expect(group.children?.map((c) => [c.element?.src, c.x])).toEqual([
      ["sky.png", 0],
      ["sky.png", 960],
    ]);
    expect(group.children?.[1].pose?.().xoffset).toBeCloseTo(-480, 5);
    expect(visual.parts[2].element?.src).toBe("eye-open.png");
  });
});

/** The `k`th child of `box` that is a layer (its picture aside). */
function stage_child(box: El, k: number): El {
  return box.children.filter((c) => c.className !== "visual-layer-picture")[k];
}

describe("drawing a stack with layers inside layers", () => {
  const img = (src: string) =>
    ({ src, naturalWidth: 10 }) as unknown as HTMLImageElement;

  function recorder() {
    const calls: string[] = [];
    let tx = 0;
    let ty = 0;
    const stack: [number, number][] = [];
    const ctx: StackContext = {
      drawImage(image, x, y, w, h) {
        calls.push(
          `${(image as HTMLImageElement).src} ${x + tx},${y + ty} ${w}x${h}`,
        );
      },
      save() {
        stack.push([tx, ty]);
      },
      restore() {
        [tx, ty] = stack.pop() ?? [0, 0];
      },
      translate(x, y) {
        tx += x;
        ty += y;
      },
      rotate() {},
      scale() {},
      globalAlpha: 1,
    };
    return { ctx, calls };
  }

  it("paints a layer's layers over it, from its box's corner, scaled with the stage", () => {
    const { ctx, calls } = recorder();
    const stack: LayeredPicture = {
      kind: "layers",
      width: 960,
      height: 540,
      parts: [
        { element: img("room.jpg"), x: 0, y: 0, width: 960, height: 540 },
        {
          element: null,
          x: 100,
          y: 50,
          width: 400,
          height: 200,
          children: [
            { element: img("a.png"), x: 10, y: 20, width: 40, height: 40 },
          ],
        },
      ],
    };
    expect(drawStack(ctx, stack, 480, 270)).toBe(true);
    expect(calls).toEqual(["room.jpg 0,0 480x270", "a.png 55,35 20x20"]);
  });

  it("moves a layer's layers with its pose", () => {
    const { ctx, calls } = recorder();
    const stack: LayeredPicture = {
      kind: "layers",
      width: 960,
      height: 540,
      parts: [
        {
          element: img("frame.png"),
          x: 0,
          y: 0,
          width: 960,
          height: 540,
          pose: () => ({ ...STILL_POSE, xoffset: 96 }),
          children: [
            {
              element: img("a.png"),
              x: 0,
              y: 0,
              width: 96,
              height: 54,
              pose: () => STILL_POSE,
            },
          ],
        },
      ],
    };
    drawStack(ctx, stack, 960, 540);
    expect(calls).toEqual(["frame.png 96,0 960x540", "a.png 96,0 96x54"]);
  });
});

describe("the layer helpers", () => {
  it("reads an animated layer's frames only with a pace and two good paths", () => {
    expect(layerFrames(BLINK)).toEqual(BLINK.frames);
    expect(layerFrames({ ...BLINK, fps: 0 })).toBeNull();
    expect(
      layerFrames({ ...BLINK, fps: undefined, frameSeconds: [1, 2] }),
    ).toEqual(BLINK.frames);
    expect(
      layerFrames({ ...BLINK, fps: undefined, frameSeconds: [1] }),
    ).toBeNull();
    expect(layerFrames({ ...BLINK, frames: ["a.png"] })).toBeNull();
    expect(layerFrames({ ...BLINK, frames: ["a.png", "../b.png"] })).toBeNull();
  });

  it("keeps the usable layers: a picture, an animation, or layers of its own", () => {
    const item = room({
      layers: [
        BLINK,
        SCROLL,
        { x: 0, y: 0, width: 9, height: 9 },
        { ...BLINK, fps: 0 },
        { x: 0, y: 0, width: 9, height: 9, layers: [] },
      ],
    });
    expect(usableLayers(item)).toEqual([BLINK, SCROLL]);
  });

  it("draws layers no deeper than MAX_LAYER_DEPTH", () => {
    expect(MAX_LAYER_DEPTH).toBe(4);
    expect(childLayers(SCROLL, 1)).toHaveLength(2);
    expect(childLayers(SCROLL, MAX_LAYER_DEPTH)).toEqual([]);
  });

  it("lists every frame and every layer inside a layer among the files to load", () => {
    expect(layerFiles(room({ layers: [BLINK, SCROLL] }))).toEqual([
      "eye-open.png",
      "eye-shut.png",
      "sky.png",
      "sky.png",
    ]);
  });

  it("rests an animated layer on its last frame when counted, else its first", () => {
    expect(layerStill(BLINK)).toBe("eye-open.png");
    expect(layerStill({ ...BLINK, loopCount: 1 })).toBe("eye-shut.png");
    expect(layerStill(SCROLL)).toBeNull();
  });

  it("knows what plays, and the same layer wherever its box lies", () => {
    expect(layerPlays(BLINK)).toBe(true);
    expect(layerPlays(SCROLL)).toBe(true);
    expect(layerPlays({ file: "a.png", x: 0, y: 0, width: 1, height: 1 })).toBe(
      false,
    );
    expect(sameLayer(BLINK, { ...BLINK, x: 5 })).toBe(true);
    expect(sameLayer(BLINK, { ...BLINK, fps: 5 })).toBe(false);
    expect(sameLayer(SCROLL, structuredClone(SCROLL))).toBe(true);
    expect(
      sameLayer(SCROLL, { ...SCROLL, layers: SCROLL.layers?.slice(1) }),
    ).toBe(false);
  });

  it("keys a plain layer as before, and an animated or nested one by everything it draws", () => {
    const plainLayer = { file: "a.png", x: 1, y: 2, width: 3, height: 4 };
    expect(layerParts([plainLayer])).toEqual([["a.png", 1, 2, 3, 4, null]]);
    expect(layerParts([BLINK])[0]).toContainEqual(BLINK.frames);
    const scroll = layerParts([SCROLL])[0];
    expect(scroll[scroll.length - 1]).toHaveLength(2);
  });

  it("draws a card's still with an animated layer's resting frame and the layers inside a layer", () => {
    const still = stackStill(
      room({ layers: [{ ...BLINK, loopCount: 1 }, SCROLL] }),
      { width: 960, height: 540 },
    );
    expect(still?.parts.map((p) => p.src)).toEqual([
      "room.jpg",
      "eye-shut.png",
      null,
    ]);
    expect(still?.parts[2].children?.map((c) => [c.src, c.x])).toEqual([
      ["sky.png", 0],
      ["sky.png", 960],
    ]);
    // Each moving one in its reduced-motion pose: a loop at its start.
    expect(still?.parts[2].children?.[1].pose?.xoffset).toBe(0);
  });
});
