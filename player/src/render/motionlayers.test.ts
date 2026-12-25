import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { layersIndexFor } from "../machine/machine";
import type { ImageItem, Item, Manifest, Motion } from "../machine/types";
import { captureVisualThumbnail } from "./capture";
import { DECODED } from "./decoded.testkit";
import { type LayeredPicture, stackItem } from "./layers";
import { createVisualLayer } from "./visual";

// Motion on the stage (docs/content-format.md, "Motion"; docs/plan.md
// Phase 65 item 6): a moving picture drawn as a stack, its clock going on
// as the reader reads on and starting again on any other arrival, reduced
// motion, a layer's motion under a text item's sprites, and a leave.

const PUSH: Motion = {
  tracks: { zoom: { from: 1, steps: [{ to: 1.2, seconds: 30 }] } },
};
const FADE_OUT: Motion = {
  leave: { tracks: { alpha: { from: 1, steps: [{ to: 0, seconds: 1 }] } } },
};

const room = (fields: Partial<ImageItem> = {}): ImageItem => ({
  id: "room-1",
  type: "image",
  file: "room.jpg",
  motion: PUSH,
  ...fields,
});
const line = (id: string, fields: Partial<Item> = {}): Item =>
  ({ id, type: "text", text: "A line.", ...fields }) as Item;

interface Played {
  keyframes: { transform: string; opacity: number }[];
  options: { duration: number };
  currentTime: number;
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
    const record: Played = {
      keyframes,
      options,
      currentTime: 0,
      cancelled: false,
    };
    this.played.push(record);
    return {
      set currentTime(ms: number) {
        record.currentTime = ms;
      },
      cancel() {
        record.cancelled = true;
      },
      pause() {},
    };
  }

  /** The animations still running on it. */
  running(): Played[] {
    return this.played.filter((p) => !p.cancelled);
  }

  all(): El[] {
    return this.children.flatMap((c) => [c, ...c.all()]);
  }
}

let clock = 1_000_000;

/** The zoom an animation's first keyframe draws: where its window starts. */
const startZoom = (played: Played | undefined): number =>
  Number(/scale\(([-\d.]+),/.exec(played?.keyframes[0].transform ?? "")?.[1]);

beforeEach(() => {
  vi.useFakeTimers();
  clock = 1_000_000;
  vi.spyOn(globalThis.performance, "now").mockImplementation(() => clock);
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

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
  let arrival = 0;
  const show = (
    index: number,
    kind: "read" | "walk" | "jump" | "skip" = "read",
    skipping = false,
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
        skipping,
        transition: kind === "read" ? "advance" : "nav",
      } as never,
      { number: arrival, kind } as never,
    );
  };
  const background = (): El | undefined =>
    stage.all().find((el) => el.id === "visual-image");
  const layerImg = (src: string): El | undefined =>
    stage.all().find((el) => el.className === "visual-layer" && el.src === src);
  return { layer, stage, show, background, layerImg };
}

describe("a picture with motion", () => {
  it("is drawn as a stack, its picture animated on the compositor", () => {
    const { show, stage, background } = harness([room()]);
    show(0);
    expect(stage.children[0]?.id).toBe("visual-layers");
    const bg = background();
    expect(bg?.src).toBe("room.jpg");
    const [played] = bg?.running() ?? [];
    // A 30 s push-in plays in windows of 20 s on its clock.
    expect(played.options.duration).toBe(20_000);
    expect(played.keyframes[0].transform).toBe(
      "translate(0%, 0%) rotate(0deg) scale(1, 1)",
    );
    expect(
      startZoom({ ...played, keyframes: played.keyframes.slice(-1) }),
    ).toBeCloseTo(1 + 0.2 * (2 / 3), 5);
    clock += 19_000;
    vi.advanceTimersByTime(19_000);
    const next = bg?.played[1];
    expect(next?.options.duration).toBe(10_000);
    expect(next?.currentTime).toBe(-1000);
    expect(startZoom(next)).toBeCloseTo(1 + 0.2 * (2 / 3), 5);
  });

  it("keeps its clock reading on over its lines: nothing starts again", () => {
    const { show, background } = harness([room(), line("l-2"), line("l-3")]);
    show(0);
    const bg = background();
    clock += 5000;
    show(1);
    clock += 5000;
    show(2);
    expect(background()).toBe(bg);
    expect(bg?.played).toHaveLength(1);
    expect(bg?.running()).toHaveLength(1);
  });

  it("goes on reading on to the next item with the same picture and motion, timed from the first", () => {
    const { show, background } = harness([
      room(),
      room({
        id: "room-2",
        motion: structuredClone(PUSH),
        transition: { kind: "dissolve", seconds: 0.5 },
      }),
    ]);
    show(0);
    const first = background();
    clock += 10_000;
    show(1);
    const next = background();
    expect(next).not.toBe(first);
    // Its first window starts where the clock stands, 10 s in.
    expect(startZoom(next?.running()[0])).toBeCloseTo(1 + 0.2 / 3, 5);
  });

  it("starts again on a wheel step back onto its line", () => {
    const { show, background } = harness([room(), line("l-2"), line("l-3")]);
    show(0);
    show(1);
    clock += 8000;
    show(2);
    clock += 1000;
    show(1, "walk");
    const bg = background();
    expect(bg?.played).toHaveLength(2);
    expect(bg?.played[0].cancelled).toBe(true);
    expect(startZoom(bg?.running()[0])).toBe(1);
  });

  it("starts again on a jump to an item with the same picture and motion", () => {
    const { show, background } = harness([
      room(),
      room({ id: "room-2", transition: { kind: "dissolve", seconds: 0.5 } }),
    ]);
    show(0);
    clock += 10_000;
    show(1, "jump");
    expect(startZoom(background()?.running()[0])).toBe(1);
  });

  it("starts again reading on to a different motion", () => {
    const { show, background } = harness([
      room(),
      room({
        id: "room-2",
        motion: {
          tracks: { zoom: { from: 1.2, steps: [{ to: 1, seconds: 30 }] } },
        },
      }),
    ]);
    show(0);
    clock += 10_000;
    show(1);
    expect(startZoom(background()?.running()[0])).toBe(1.2);
  });

  it("goes on reading on to another picture with motionContinues (an attribute change)", () => {
    const night = room({
      id: "night-2",
      file: "night.jpg",
      motionContinues: true,
      transition: { kind: "dissolve", seconds: 0.5 },
    });
    const { show, background } = harness([room(), night]);
    show(0);
    clock += 15_000;
    show(1);
    expect(background()?.src).toBe("night.jpg");
    // 15 s into the 30 s push-in: the zoom goes on from 1.1.
    expect(startZoom(background()?.running()[0])).toBeCloseTo(1.1, 5);
  });

  it("starts another picture again without motionContinues, or arrived at otherwise", () => {
    const night = room({ id: "night-2", file: "night.jpg" });
    const plain = harness([room(), night]);
    plain.show(0);
    clock += 15_000;
    plain.show(1);
    expect(startZoom(plain.background()?.running()[0])).toBe(1);
    const jumped = harness([room(), { ...night, motionContinues: true }]);
    jumped.show(0);
    clock += 15_000;
    jumped.show(1, "jump");
    expect(startZoom(jumped.background()?.running()[0])).toBe(1);
  });

  it("is still under reduced motion: a motion that ends at its end", () => {
    const { show, background } = harness([room()], { reduced: true });
    show(0);
    const bg = background();
    expect(bg?.played).toHaveLength(0);
    expect(bg?.style.transform).toBe(
      "translate(0%, 0%) rotate(0deg) scale(1.2, 1.2)",
    );
  });

  it("drawn under a menu's hold (the first load's help), waits for the hold's end to start", () => {
    const { layer, show, background } = harness([room()]);
    layer.setPaused(true);
    show(0);
    clock += 10_000;
    const bg = background();
    // Nothing plays behind the menu: the pose at its start, still.
    expect(bg?.running()).toHaveLength(0);
    expect(bg?.style.transform).toBe(
      "translate(0%, 0%) rotate(0deg) scale(1, 1)",
    );
    layer.setPaused(false);
    expect(bg?.running()).toHaveLength(1);
    expect(startZoom(bg?.running()[0])).toBe(1);
  });

  it("paints the moment in the b capture", async () => {
    const { layer, show } = harness([room()]);
    show(0);
    clock += 15_000;
    const stack = layer.currentVisual() as LayeredPicture;
    expect(stack.kind).toBe("layers");
    expect(stack.parts[0].pose?.().zoom).toBeCloseTo(1.1, 6);
    const calls: string[] = [];
    const ctx = {
      drawImage: (_el: unknown, x: number, y: number, w: number) =>
        calls.push(`draw ${x},${y},${w}`),
      save: () => calls.push("save"),
      restore: () => calls.push("restore"),
      translate: (x: number, y: number) => calls.push(`translate ${x},${y}`),
      rotate: () => undefined,
      scale: (x: number) => calls.push(`scale ${Math.round(x * 100) / 100}`),
      globalAlpha: 1,
    };
    const canvas = {
      width: 0,
      height: 0,
      getContext: () => ctx,
      addEventListener() {},
      toBlob: (cb: (b: Blob | null) => void) => cb(new Blob(["x"])),
    };
    const blob = await captureVisualThumbnail(stack, {
      createCanvas: () => canvas as unknown as HTMLCanvasElement,
      createImage: () => ({}) as HTMLImageElement,
    });
    expect(blob).not.toBeNull();
    expect(calls).toContain("scale 1.1");
  });
});

describe("a layer's motion", () => {
  const eve = {
    file: "eve.png",
    x: 100,
    y: 40,
    width: 200,
    height: 480,
    motion: {
      tracks: {
        alpha: {
          from: 1,
          steps: [
            { to: 0.2, seconds: 0.5 },
            { to: 1, seconds: 0.5 },
          ],
          repeat: true as const,
        },
      },
    },
  };

  it("goes on under a text item's sprites that keep it, reading on", () => {
    const ben = { file: "ben.png", x: 600, y: 40, width: 200, height: 480 };
    const { show, layerImg } = harness([
      { id: "room-1", type: "image", file: "room.jpg", layers: [eve] },
      line("l-2", { layers: [eve, ben] } as Partial<Item>),
    ]);
    show(0);
    clock += 3250;
    show(1);
    const img = layerImg("eve.png");
    // 3.25 s in: a quarter into its fourth pass, halfway down to 0.2.
    expect(img?.running()[0].keyframes[0].opacity).toBeCloseTo(0.6, 5);
  });

  it("plays its leave over the next picture, the rest hidden, gone after", () => {
    const ines = { ...eve, file: "ines.png", motion: FADE_OUT };
    const { show, stage } = harness([
      {
        id: "room-1",
        type: "image",
        file: "room.jpg",
        layers: [{ ...ines }],
      },
      { id: "hall-2", type: "image", file: "hall.jpg" },
    ]);
    show(0);
    show(1);
    const leaving = stage.children.find((el) =>
      el.className.includes("visual-leaving"),
    );
    expect(leaving).toBeDefined();
    expect(stage.children[stage.children.length - 1]).toBe(leaving);
    const [bg, sprite] = leaving?.children[0]?.children ?? [];
    expect(bg.style.visibility).toBe("hidden");
    expect(sprite.style.visibility).toBeUndefined();
    expect(sprite.running()[0].keyframes.slice(-1)[0]?.opacity).toBe(0);
    vi.advanceTimersByTime(1100);
    expect(stage.children).not.toContain(leaving);
  });

  it("goes on in a new picture with motionContinues (an expression change), playing no leave", () => {
    const eveLeaving = {
      ...eve,
      motion: { ...eve.motion, ...FADE_OUT },
    };
    const sad = {
      ...eveLeaving,
      file: "eve-sad.png",
      x: 104,
      width: 190,
      motionContinues: true,
    };
    const { show, stage, layerImg } = harness([
      { id: "room-1", type: "image", file: "room.jpg", layers: [eveLeaving] },
      { id: "room-2", type: "image", file: "room.jpg", layers: [sad] },
    ]);
    show(0);
    clock += 3250;
    show(1);
    const img = layerImg("eve-sad.png");
    // Eve's clock goes on: 3.25 s in, halfway down to 0.2.
    expect(img?.running()[0].keyframes[0].opacity).toBeCloseTo(0.6, 5);
    expect(
      stage.children.some((el) => el.className.includes("visual-leaving")),
    ).toBe(false);
  });

  it("plays no leave under a wheel step", () => {
    const ines = { ...eve, file: "ines.png", motion: FADE_OUT };
    const { show, stage } = harness([
      { id: "room-1", type: "image", file: "room.jpg", layers: [ines] },
      { id: "hall-2", type: "image", file: "hall.jpg" },
    ]);
    show(0);
    show(1, "walk");
    expect(
      stage.children.some((el) => el.className.includes("visual-leaving")),
    ).toBe(false);
  });
});

// Phase 66 item 5: `show x at shake`, `pause 0.2`, `show x`, a line. The
// timed item and the line show the same picture (or sprite) with the same
// motion, so the line plays the rest of the shake on the timed item's
// clock rather than all of it again.
describe("a shake over a timed item", () => {
  const SHAKE: Motion = {
    tracks: {
      xoffset: {
        from: 0,
        steps: [
          { to: 10, seconds: 0.05 },
          { to: -10, seconds: 0.05 },
          { to: 0, seconds: 0.05 },
        ],
        repeat: 2,
      },
    },
  };
  const eve = {
    file: "eve.png",
    x: 100,
    y: 40,
    width: 200,
    height: 480,
    motion: SHAKE,
  };
  const ben = { file: "ben.png", x: 600, y: 40, width: 200, height: 480 };
  const timedRoom = {
    id: "room-1",
    type: "image",
    file: "room.jpg",
    layers: [eve],
    moveOn: 0.2,
  } as ImageItem;

  it("plays on into the line's item with the same picture and motion", () => {
    const { show, background } = harness([
      room({ motion: SHAKE, moveOn: 0.2 } as Partial<ImageItem>),
      room({ id: "room-2", motion: structuredClone(SHAKE), text: "Ouch." }),
    ]);
    show(0);
    const shaking = background()?.running();
    clock += 200;
    show(1);
    // The animation under way goes on; none starts again.
    expect(background()?.running()).toEqual(shaking);
    expect(background()?.played).toHaveLength(1);
  });

  it("plays on in a sprite another sprite joins on the line", () => {
    const { show, layerImg } = harness([
      timedRoom,
      { id: "room-2", type: "image", file: "room.jpg", layers: [eve, ben] },
    ]);
    show(0);
    clock += 200;
    show(1);
    // A new stack: Eve's one window runs from 0.2 s to the shake's end at
    // 0.3 s, where one starting again would run all 0.3 s.
    const running = layerImg("eve.png")?.running() ?? [];
    expect(running.map((p) => Math.round(p.options.duration))).toEqual([100]);
    expect(running[0]?.currentTime).toBe(0);
  });

  it("starts again on a wheel step onto the line", () => {
    const { show, layerImg } = harness([
      timedRoom,
      { id: "room-2", type: "image", file: "room.jpg", layers: [eve, ben] },
    ]);
    show(0);
    clock += 200;
    show(1, "walk");
    const running = layerImg("eve.png")?.running() ?? [];
    expect(running.map((p) => Math.round(p.options.duration))).toEqual([300]);
  });
});

describe("a skip's picture stands whole (docs/plan.md Phase 69 item 4)", () => {
  const flushed = async () => {
    for (let i = 0; i < 5; i += 1) await Promise.resolve();
  };
  /** Its opacity as plain style, none set being all of it. */
  const opacity = (el: El | undefined) => Number(el?.style.opacity || 1);
  const FADE_IN: Motion = {
    tracks: { alpha: { from: 0, steps: [{ to: 1, seconds: 2 }] } },
  };
  const YARD: ImageItem = { id: "yard", type: "image", file: "yard.jpg" };

  it("a fade-in is at its end, still, and stays there where the burst stops", async () => {
    const { show, background } = harness([
      YARD,
      room({ motion: FADE_IN }),
      line("l-3"),
    ]);
    show(0);
    show(1, "skip", true);
    await flushed();
    expect(background()?.src).toBe("room.jpg");
    expect(opacity(background())).toBe(1);
    expect(background()?.running()).toHaveLength(0);
    show(2, "skip", false); // the burst's last step
    expect(opacity(background())).toBe(1);
    expect(background()?.running()).toHaveLength(0);
  });

  it("a pulse from nothing stands where it is all in view, and goes on from there", async () => {
    const pulse: Motion = {
      tracks: {
        alpha: {
          from: 0,
          steps: [
            { to: 1, seconds: 1 },
            { to: 0, seconds: 1 },
          ],
          repeat: true,
        },
      },
    };
    const { show, background } = harness([YARD, room({ motion: pulse })]);
    show(0);
    show(1, "skip", true);
    await flushed();
    expect(opacity(background())).toBe(1);
    expect(background()?.running()).toHaveLength(0);
    clock += 60_000;
    show(1, "skip", true);
    show(1, "skip", false);
    expect(background()?.running()).toHaveLength(1);
    expect(background()?.running()[0].keyframes[0].opacity).toBeCloseTo(1, 5);
  });

  it("the wheel back to it starts its motion again as before", async () => {
    const { show, background } = harness([YARD, room({ motion: FADE_IN })]);
    show(0);
    show(1, "skip", true);
    await flushed();
    show(1, "skip", false);
    show(1, "walk");
    expect(background()?.running()[0].keyframes[0].opacity).toBe(0);
  });
});
