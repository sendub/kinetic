import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { layersIndexFor } from "../machine/machine";
import type {
  AnimationItem,
  ImageItem,
  Item,
  Manifest,
  TextItem,
  VideoItem,
} from "../machine/types";
import { cardPictures, stackStill } from "./bookmarks";
import { captureVisualThumbnail } from "./capture";
import { DECODED } from "./decoded.testkit";
import { type LayeredPicture, layerBox, stackItem } from "./layers";
import { pictureResolver } from "./pictures";
import {
  createVisualLayer,
  PICTURE_WAIT_MS,
  upcomingVisualFiles,
} from "./visual";

// Layers on video and animation items (docs/plan.md Phase 65 item 2;
// docs/content-format.md, "Layered pictures"): the layers drawn over the
// playing video or animation, its poster, a held last frame and a video
// segment, with every rule of an image item's layers.

const ines = { file: "ines.png", x: 100, y: 60, width: 200, height: 480 };
const mei = { file: "mei.png", x: 620, y: 40, width: 240, height: 500 };

const clip = (fields: Partial<VideoItem> = {}): VideoItem => ({
  id: "clip-1",
  type: "video",
  file: "clip.mp4",
  poster: "clip.poster.jpg",
  durationSeconds: 6,
  layers: [ines, mei],
  ...fields,
});

const spin = (fields: Partial<AnimationItem> = {}): AnimationItem => ({
  id: "spin-1",
  type: "animation",
  frames: ["spin.f000.jpg", "spin.f001.jpg", "spin.f002.jpg"],
  fps: 10,
  loopCount: 1,
  layers: [ines],
  ...fields,
});

const line = (id: string): Item => ({ id, type: "text", text: "A line." });

// --- a small page standing in for the browser's -------------------------

class El {
  readonly tag: string;
  id = "";
  className = "";
  alt = "";
  draggable = true;
  src = "";
  children: El[] = [];
  parent: El | null = null;
  readonly style: Record<string, string> & {
    setProperty(name: string, value: string): void;
  };
  complete = false;
  naturalWidth = 0;
  decode?: () => Promise<void>;
  animations: { keyframes: unknown; options: unknown; cancelled: boolean }[] =
    [];
  private readonly attributes = new Map<string, string>();
  private readonly listeners = new Map<string, (() => void)[]>();

  constructor(tag: string) {
    this.tag = tag;
    const style: Record<string, string> = {};
    this.style = Object.assign(style, {
      setProperty(name: string, value: string) {
        style[name] = value;
      },
    }) as El["style"];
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

  replaceWith(el: El): void {
    const parent = this.parent;
    if (parent === null) return;
    el.remove();
    el.parent = parent;
    parent.children.splice(parent.children.indexOf(this), 1, el);
    this.parent = null;
  }

  get isConnected(): boolean {
    let el: El | null = this;
    while (el.parent !== null) el = el.parent;
    return el.tag === "stage";
  }

  setAttribute(name: string, value: string): void {
    this.attributes.set(name, value);
  }

  getAttribute(name: string): string | null {
    if (name === "src") return this.src;
    return this.attributes.get(name) ?? null;
  }

  removeAttribute(name: string): void {
    if (name === "src") this.src = "";
    this.attributes.delete(name);
  }

  addEventListener(type: string, fn: () => void): void {
    this.listeners.set(type, [...(this.listeners.get(type) ?? []), fn]);
  }

  removeEventListener(type: string, fn: () => void): void {
    this.listeners.set(
      type,
      (this.listeners.get(type) ?? []).filter((f) => f !== fn),
    );
  }

  fire(type: string): void {
    for (const fn of this.listeners.get(type) ?? []) fn();
  }

  listenerCount(): number {
    return [...this.listeners.values()].reduce((n, fns) => n + fns.length, 0);
  }

  animate(keyframes: unknown, options?: unknown): Animation {
    const record = { keyframes, options, cancelled: false };
    this.animations.push(record);
    return {
      cancel() {
        record.cancelled = true;
      },
    } as unknown as Animation;
  }

  /** Every element under this one, depth first. */
  all(): El[] {
    return this.children.flatMap((c) => [c, ...c.all()]);
  }
}

class VideoEl extends El {
  muted = false;
  playsInline = false;
  preload = "";
  poster = "";
  paused = true;
  ended = false;
  seeking = false;
  duration = 6;
  readyState = 0;
  videoWidth = 0;
  videoHeight = 0;
  currentTime = 0;
  plays = 0;
  loads = 0;
  seeks: number[] = [];

  constructor() {
    super("video");
    let time = 0;
    Object.defineProperty(this, "currentTime", {
      get: () => time,
      set: (seconds: number) => {
        time = seconds;
        this.seeks.push(seconds);
      },
    });
  }

  play(): Promise<void> {
    this.plays += 1;
    this.paused = false;
    return Promise.resolve();
  }

  pause(): void {
    this.paused = true;
  }

  load(): void {
    this.loads += 1;
  }
}

interface Decoding {
  img: El;
  resolve(): void;
  reject(): void;
}

/**
 * A visual layer on the fake page. Every picture waits for its decode to
 * be settled by the test (`settleAll`), unless `cached` names its file.
 */
function harness(
  items: Item[],
  cached: readonly string[] = [],
  loaded: readonly string[] = [],
) {
  const decodes: Decoding[] = [];
  const videos: VideoEl[] = [];
  const doc = {
    createElement(tag: string) {
      if (tag === "video") {
        const v = new VideoEl();
        videos.push(v);
        return v;
      }
      const el = new El(tag);
      if (tag === "canvas") {
        // A canvas that draws: a still of a video's frame (`frameStill`).
        Object.assign(el, {
          width: 0,
          height: 0,
          getContext: () => ({ drawImage() {} }),
        });
      }
      if (tag === "img") {
        const whole = () => {
          el.complete = true;
          el.naturalWidth = 10;
        };
        el.decode = () => {
          if (cached.includes(el.src)) return DECODED;
          return new Promise<void>((resolve, reject) => {
            decodes.push({
              img: el,
              resolve: () => {
                whole();
                resolve();
              },
              reject: () => {
                el.complete = true;
                reject(new Error("broken"));
              },
            });
          });
        };
        let src = "";
        Object.defineProperty(el, "src", {
          get: () => src,
          set: (value: string) => {
            src = value;
            if (cached.includes(value) || loaded.includes(value)) whole();
          },
        });
      }
      return el;
    },
    addEventListener() {},
    removeEventListener() {},
  };
  const stage = new El("stage");
  Object.assign(stage, { ownerDocument: doc });
  const manifest = {
    schemaVersion: 1,
    width: 960,
    height: 540,
    items,
  } as unknown as Manifest;
  let told = 0;
  let ended = 0;
  const layer = createVisualLayer(stage as unknown as HTMLElement, manifest, {
    onVideoEnded() {
      ended += 1;
    },
    onStackDrawn() {
      told += 1;
    },
  });
  let arrival = 0;
  let frontier = 0;
  const show = (
    index: number,
    {
      kind = "read",
      transition = "advance",
      skipping = false,
      segment,
    }: {
      kind?: "read" | "nav" | "walk" | "jump" | "skip";
      transition?: "advance" | "nav";
      skipping?: boolean;
      segment?: number;
    } = {},
  ): void => {
    frontier =
      transition === "nav" ? items.length : Math.max(frontier, index + 1);
    let visual = index;
    while (items[visual].type === "text") visual -= 1;
    const shown = items[visual];
    const count = shown.type === "video" ? (shown.segments?.length ?? 0) : 0;
    arrival += 1;
    layer.update(
      // A text item's sprites over the picture (Phase 65 item 4b).
      stackItem(items[visual], items[layersIndexFor(items, index)]),
      {
        cursor: index,
        frontier,
        settled: false,
        skipping,
        transition,
        ...(segment === undefined
          ? {}
          : { segment: { index: segment, count } }),
      } as never,
      { number: arrival, kind } as never,
    );
  };
  const byId = (id: string): El | undefined =>
    stage.all().find((el) => el.id === id);
  /** The pictures drawn on the stage, in order (a video by its poster). */
  const drawn = (): string[] =>
    stage
      .all()
      .filter(
        (el) =>
          (el.tag === "img" || el.tag === "video") &&
          el.style.visibility !== "hidden" &&
          el.style.display !== "none",
      )
      .map((el) =>
        el instanceof VideoEl ? `video:${el.src}|${el.poster}` : el.src,
      );
  const settleAll = async (): Promise<void> => {
    for (const d of decodes.splice(0)) d.resolve();
    await flush();
  };
  return {
    layer,
    stage,
    show,
    byId,
    drawn,
    videos,
    decodes,
    settleAll,
    told: () => told,
    ended: () => ended,
  };
}

const flush = () => new Promise((resolve) => setTimeout(resolve, 0));

// --- a video with layers ------------------------------------------------

describe("a video with layers", () => {
  it("draws the video filling the stage box with its poster beneath, each layer placed over it", async () => {
    const { show, byId, settleAll, stage, videos } = harness([clip()]);
    show(0);
    await settleAll();
    const wrapper = byId("visual-layers");
    expect(stage.children).toEqual([wrapper]);
    const box = wrapper?.children[0];
    expect(box?.className).toBe("visual-layers");
    const [under, first, second] = box?.children ?? [];
    expect(under).toBe(videos[0]);
    expect(under.id).toBe("visual-video");
    expect(under.className).toBe("visual-layer-background");
    const video = under as VideoEl;
    expect(video.src).toBe("clip.mp4");
    expect(video.poster).toBe("clip.poster.jpg");
    expect(video.muted).toBe(true);
    expect(video.style.backgroundImage).toBe('url("clip.poster.jpg")');
    expect(video.style.backgroundSize).toBe("100% 100%");
    expect(video.plays).toBe(1);
    expect([first.src, second.src]).toEqual(["ines.png", "mei.png"]);
    const at = layerBox(ines, 960, 540);
    expect(first.style).toMatchObject({
      left: `${at.left}%`,
      top: `${at.top}%`,
      width: `${at.width}%`,
      height: `${at.height}%`,
    });
  });

  it("goes in only once its poster and every layer have decoded, the picture before on screen meanwhile, and tells the shell", async () => {
    const { layer, show, drawn, decodes, settleAll, told, videos } = harness([
      { id: "before", type: "image", file: "before.jpg" },
      clip(),
    ]);
    show(0);
    await settleAll();
    show(1);
    expect(layer.stackPending()).toBe(true);
    expect(drawn()).toEqual(["before.jpg"]);
    const waiting = decodes
      .filter((d) => d.img.className.startsWith("visual-layer"))
      .map((d) => d.img.src);
    expect(waiting).toEqual(["clip.poster.jpg", "ines.png", "mei.png"]);
    // The video's file is not loaded before the stack goes in.
    expect(videos.every((v) => v.src === "")).toBe(true);
    await settleAll();
    expect(layer.stackPending()).toBe(false);
    expect(told()).toBe(1);
    expect(drawn()).toEqual([
      "video:clip.mp4|clip.poster.jpg",
      "ines.png",
      "mei.png",
    ]);
  });

  it("goes in at once when the cache holds the poster and the layers", () => {
    const { layer, show, drawn, told } = harness(
      [clip()],
      ["clip.poster.jpg", "ines.png", "mei.png"],
    );
    show(0);
    expect(layer.stackPending()).toBe(false);
    expect(told()).toBe(0);
    expect(drawn()).toEqual([
      "video:clip.mp4|clip.poster.jpg",
      "ines.png",
      "mei.png",
    ]);
  });

  it("a text chain over it keeps the same stack and element, never re-seeking", async () => {
    const { show, byId, settleAll, videos } = harness([
      clip(),
      line("line-2"),
      line("line-3"),
    ]);
    show(0);
    await settleAll();
    const wrapper = byId("visual-layers");
    const video = videos[0];
    const seeks = video.seeks.length;
    show(1);
    show(2);
    await settleAll();
    expect(byId("visual-layers")).toBe(wrapper);
    expect(videos).toHaveLength(1);
    expect(video.seeks.length).toBe(seeks);
    expect(video.paused).toBe(false);
  });

  it("a still (skip) is the poster's picture under the layers, no video made", async () => {
    const { show, byId, drawn, settleAll, videos } = harness([
      clip({ startSeconds: 2 }),
    ]);
    show(0, { skipping: true });
    expect(byId("visual-layers")).toBeUndefined();
    await settleAll(); // the pictures held off the page,
    await settleAll(); // then the stack's own, not cached on this page
    expect(byId("visual-layers")).toBeDefined();
    expect(drawn()[0]).toBe("clip.poster.jpg");
    expect(videos).toHaveLength(0);
  });

  it("a video segment stepped to seeks once to the segment, the layers staying", async () => {
    const segmented = clip({
      segments: [
        { startSeconds: 0, endSeconds: 2 },
        { startSeconds: 2, loopStartSeconds: 2.5, endSeconds: 4 },
        { startSeconds: 4, endSeconds: 6 },
      ],
    });
    const { show, byId, drawn, settleAll, videos } = harness([segmented]);
    show(0);
    await settleAll();
    const wrapper = byId("visual-layers");
    const video = videos[0];
    const seeks = video.seeks.length;
    show(0, { segment: 1 });
    expect(video.seeks.slice(seeks)).toEqual([2]);
    show(0, { segment: 2 });
    expect(video.seeks.slice(seeks)).toEqual([2, 4]);
    expect(byId("visual-layers")).toBe(wrapper);
    expect(videos).toHaveLength(1);
    expect(drawn()).toEqual([
      "video:clip.mp4|clip.poster.jpg",
      "ines.png",
      "mei.png",
    ]);
  });

  it("a plain picture after it takes its place: the stack and its video gone, the video released", async () => {
    const { show, byId, drawn, settleAll, videos } = harness(
      [clip(), { id: "plain", type: "image", file: "plain.jpg" }],
      ["plain.jpg"],
    );
    show(0);
    await settleAll();
    const video = videos[0];
    show(1);
    expect(byId("visual-layers")).toBeUndefined();
    expect(drawn()).toEqual(["plain.jpg"]);
    expect(video.src).toBe("");
    expect(video.loads).toBe(1);
    expect(video.listenerCount()).toBe(0);
    expect(video.isConnected).toBe(false);
  });

  it("the same file without layers after it plays on a fresh element in the stage", async () => {
    const { show, byId, settleAll, stage, videos } = harness([
      clip(),
      clip({ id: "clip-2", layers: undefined }),
    ]);
    show(0);
    await settleAll();
    show(1);
    expect(byId("visual-layers")).toBeUndefined();
    expect(videos).toHaveLength(2);
    expect(videos[0].isConnected).toBe(false);
    expect(stage.children).toEqual([videos[1]]);
    expect(videos[1].src).toBe("clip.mp4");
    expect(videos[1].id).toBe("visual-video");
  });

  it("a layered video after a plain one of the same file brings its own element once its stack is in", async () => {
    const { show, byId, settleAll, videos } = harness([
      clip({ id: "clip-0", layers: undefined }),
      clip(),
    ]);
    show(0);
    const plain = videos[0];
    show(1);
    // Decoding: the plain video plays on, still the stage's.
    expect(plain.isConnected).toBe(true);
    await settleAll();
    expect(plain.isConnected).toBe(false);
    expect(byId("visual-video")).toBe(videos[1]);
    expect(videos[1].src).toBe("clip.mp4");
  });

  it("a stack still decoding is forgotten when another picture is drawn first; its video never loads", async () => {
    const { show, drawn, settleAll, videos } = harness([
      clip(),
      { id: "next", type: "image", file: "next.jpg" },
    ]);
    show(0);
    show(1);
    await settleAll();
    expect(drawn()).toEqual(["next.jpg"]);
    expect(videos.every((v) => v.src === "" && v.plays === 0)).toBe(true);
  });

  it("a dissolve into it takes the picture before out once the stack has decoded: old beneath, the whole new stack ramping in", async () => {
    const { show, byId, settleAll, stage } = harness([
      { id: "before", type: "image", file: "before.jpg" },
      clip({ transition: { kind: "dissolve", seconds: 1 } }),
    ]);
    show(0);
    await settleAll();
    show(1);
    expect(byId("visual-outgoing")).toBeUndefined();
    await settleAll();
    const out = byId("visual-outgoing");
    const wrapper = byId("visual-layers");
    expect(out?.src).toBe("before.jpg");
    expect(stage.children).toEqual([out, wrapper]);
    expect(wrapper?.animations).toHaveLength(1);
  });

  it("a dissolve out of it takes the whole stack out, its video paused on its frame and released at the end", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "performance"] });
    try {
      const { show, byId, videos } = harness(
        [
          clip(),
          {
            id: "after",
            type: "image",
            file: "after.jpg",
            transition: { kind: "dissolve", seconds: 1 },
          },
        ],
        ["clip.poster.jpg", "ines.png", "mei.png", "after.jpg"],
      );
      show(0);
      const wrapper = byId("visual-layers");
      show(1);
      expect(byId("visual-outgoing")).toBe(wrapper);
      expect(videos[0].paused).toBe(true);
      expect(videos[0].id).toBe("");
      expect(byId("visual-image")?.src).toBe("after.jpg");
      vi.advanceTimersByTime(1100);
      expect(byId("visual-outgoing")).toBeUndefined();
      expect(videos[0].src).toBe("");
    } finally {
      vi.useRealTimers();
    }
  });

  it("a language switch redraws a layer in place, the video playing on", async () => {
    const { layer, show, drawn, settleAll, videos } = harness([clip()]);
    show(0);
    await settleAll();
    const video = videos[0];
    layer.setPictures(
      pictureResolver({
        language: "de",
        files: { "ines.png": "lang/de/media/ines.png" },
      } as never),
    );
    show(0);
    await settleAll();
    expect(videos).toHaveLength(1);
    expect(video.isConnected).toBe(true);
    expect(drawn()).toEqual([
      "video:clip.mp4|clip.poster.jpg",
      "lang/de/media/ines.png",
      "mei.png",
    ]);
  });
});

// --- a video that holds its last frame ----------------------------------

describe("a layered video that holds its last frame", () => {
  const held = clip({
    holdLastFrame: true,
    lastFrame: "clip.last.jpg",
    endSeconds: 4,
  });

  it("its lines over a run under way keep the playing video under the layers", async () => {
    const { show, byId, settleAll, videos } = harness([held, line("l-1")]);
    show(0);
    await settleAll();
    const wrapper = byId("visual-layers");
    show(1);
    await settleAll();
    expect(byId("visual-layers")).toBe(wrapper);
    expect(byId("visual-video")).toBe(videos[0]);
  });

  it("a line reached with no run under way (a reload, the wheel) shows lastFrame under the layers", async () => {
    const { show, byId, drawn, settleAll, videos } = harness([
      held,
      line("l-1"),
    ]);
    show(1, { kind: "nav", transition: "nav" });
    await settleAll();
    expect(videos).toHaveLength(0);
    expect(byId("visual-image")?.src).toBe("clip.last.jpg");
    expect(byId("visual-image")?.className).toBe("visual-layer-background");
    expect(drawn()).toEqual(["clip.last.jpg", "ines.png", "mei.png"]);
  });

  it("is drawn by a bookmark card as lastFrame under the layers", () => {
    const stack = stackStill(
      held,
      { width: 960, height: 540 },
      undefined,
      "clip.last.jpg",
    );
    expect(stack?.parts.map((p) => p.src)).toEqual([
      "clip.last.jpg",
      "ines.png",
      "mei.png",
    ]);
    expect(stackStill(held, { width: 960, height: 540 })?.parts[0].src).toBe(
      "clip.poster.jpg",
    );
  });
});

// --- an animation with layers -------------------------------------------

describe("an animation with layers", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "performance"] });
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  const cache = [
    "spin.f000.jpg",
    "spin.f001.jpg",
    "spin.f002.jpg",
    "ines.png",
    "mei.png",
  ];

  it("cycles its frames on the stack's background, the layers over them", () => {
    const { show, byId, drawn, stage } = harness([spin()], cache);
    show(0);
    const wrapper = byId("visual-layers");
    expect(stage.children).toEqual([wrapper]);
    const frame = byId("visual-image");
    expect(frame?.parent).toBe(wrapper?.children[0]);
    expect(drawn()).toEqual(["spin.f000.jpg", "ines.png"]);
    vi.advanceTimersByTime(100);
    expect(drawn()).toEqual(["spin.f001.jpg", "ines.png"]);
    vi.advanceTimersByTime(100);
    expect(drawn()).toEqual(["spin.f002.jpg", "ines.png"]);
    expect(byId("visual-layers")).toBe(wrapper);
    expect(byId("visual-image")).toBe(frame);
  });

  it("waits for its first frame and layers before it goes in", async () => {
    vi.useRealTimers();
    const { layer, show, drawn, settleAll } = harness([
      { id: "before", type: "image", file: "before.jpg" },
      spin(),
    ]);
    show(0);
    await settleAll();
    show(1);
    expect(layer.stackPending()).toBe(true);
    expect(drawn()).toEqual(["before.jpg"]);
    await settleAll();
    expect(drawn()).toEqual(["spin.f000.jpg", "ines.png"]);
  });

  it("a frame dissolve lays the old frame over the new one inside the stack, under the layers", () => {
    const { show, byId } = harness(
      [spin({ frameDissolveSeconds: [0, 0.05, 0] })],
      cache,
    );
    show(0);
    vi.advanceTimersByTime(100);
    const box = byId("visual-layers")?.children[0];
    expect(box?.children.map((c) => c.id || c.src)).toEqual([
      "visual-image",
      "visual-frame-out",
      "ines.png",
    ]);
    expect(byId("visual-frame-out")?.className).toBe("visual-layer-background");
  });

  it("a held animation's line reached with no run shows its last frame under the layers", () => {
    const { show, drawn } = harness(
      [spin({ holdLastFrame: true }), line("l-1")],
      cache,
    );
    show(1, { kind: "nav", transition: "nav" });
    expect(drawn()).toEqual(["spin.f002.jpg", "ines.png"]);
  });

  it("a plain picture after it stops the run and takes the stack away", () => {
    const { show, byId, drawn } = harness(
      [spin(), { id: "plain", type: "image", file: "plain.jpg" }],
      [...cache, "plain.jpg"],
    );
    show(0);
    show(1);
    vi.advanceTimersByTime(500);
    expect(byId("visual-layers")).toBeUndefined();
    expect(drawn()).toEqual(["plain.jpg"]);
  });
});

// --- playing on (docs/content-format.md, "Playing on") -------------------

describe("a video that plays on (continues)", () => {
  const plain = (id: string, fields: Partial<VideoItem> = {}) =>
    clip({ id, layers: undefined, ...fields });

  /**
   * The video has run on to 2.5 s, playing; playing on, it is sought only
   * to where it stands (WebKit's time stops after a move otherwise).
   */
  const runOn = (video: VideoEl): void => {
    video.currentTime = 2.5;
    video.seeks.length = 0;
  };

  it("read on to from a plain video of the same file, plays on in the same element, never sought away", () => {
    const { show, stage, videos } = harness([
      plain("clip-1"),
      line("l-1"),
      plain("clip-2", { continues: true }),
    ]);
    show(0);
    show(1);
    const video = videos[0];
    runOn(video);
    show(2);
    expect(videos).toHaveLength(1);
    expect(stage.children).toEqual([video]);
    expect(video.id).toBe("visual-video");
    expect(new Set(video.seeks)).toEqual(new Set([2.5]));
    expect(video.currentTime).toBe(2.5);
    expect(video.paused).toBe(false);
    expect(video.loads).toBe(0);
  });

  it("without continues the same file starts again from its start", async () => {
    const { show, videos, settleAll } = harness([
      plain("clip-1"),
      line("l-1"),
      plain("clip-2", { startSeconds: 0 }),
    ]);
    show(0);
    await settleAll();
    show(1);
    runOn(videos[0]);
    show(2);
    expect(videos[0].seeks).toEqual([0]);
  });

  it("a sprite's change over it: the new stack takes in the playing video, its own element never loading", async () => {
    const { show, byId, settleAll, videos } = harness([
      clip({ layers: [ines] }),
      line("l-1"),
      clip({ id: "clip-2", layers: [mei], continues: true }),
    ]);
    show(0);
    await settleAll();
    show(1);
    const video = videos[0];
    runOn(video);
    show(2);
    // Decoding: the stack before plays on with the video.
    expect(video.parent?.parent).toBe(byId("visual-layers"));
    await settleAll();
    const wrapper = byId("visual-layers");
    const [under, sprite] = wrapper?.children[0]?.children ?? [];
    expect(under).toBe(video);
    expect(sprite.src).toBe("mei.png");
    expect(video.id).toBe("visual-video");
    expect(video.className).toBe("visual-layer-background");
    expect(new Set(video.seeks)).toEqual(new Set([2.5]));
    expect(video.paused).toBe(false);
    expect(video.loads).toBe(0);
    expect(video.listenerCount()).toBeGreaterThan(0);
    // The new stack's own element was never given the file.
    expect(videos.slice(1).every((v) => v.src === "" && v.plays === 0)).toBe(
      true,
    );
  });

  it("a plain video plays on into a layered one, and a layered one into a plain one", async () => {
    const { show, byId, settleAll, stage, videos } = harness([
      plain("clip-0"),
      line("l-1"),
      clip({ id: "clip-1", continues: true }),
      line("l-2"),
      plain("clip-2", { continues: true }),
    ]);
    show(0);
    show(1);
    const video = videos[0];
    runOn(video);
    show(2);
    await settleAll();
    expect(byId("visual-video")).toBe(video);
    expect(video.parent?.parent).toBe(byId("visual-layers"));
    expect(video.style.backgroundSize).toBe("100% 100%");
    show(3);
    show(4);
    expect(byId("visual-layers")).toBeUndefined();
    expect(stage.children).toEqual([video]);
    expect(video.className).toBe("visual");
    expect(video.style.backgroundSize).toBe("contain");
    expect(new Set(video.seeks)).toEqual(new Set([2.5]));
    expect(video.paused).toBe(false);
  });

  it.each([
    ["walk", "a wheel step"],
    ["jump", "a jump"],
  ] as const)(
    "reached by %s (%s) it starts again on its own element",
    async (kind, _what) => {
      const { show, byId, settleAll, videos } = harness([
        clip({ layers: [ines] }),
        line("l-1"),
        clip({ id: "clip-2", layers: [mei], continues: true, startSeconds: 1 }),
      ]);
      show(0);
      await settleAll();
      show(1);
      const before = videos[0];
      runOn(before);
      show(2, { kind });
      await settleAll();
      const now = byId("visual-video") as VideoEl;
      expect(now).not.toBe(before);
      expect(now.src).toBe("clip.mp4");
      expect(now.seeks).toEqual([1]);
      expect(before.src).toBe("");
      expect(before.isConnected).toBe(false);
    },
  );

  it("other media starts as before: another file, or another range", async () => {
    const { show, byId, settleAll, videos } = harness([
      clip({ layers: [ines] }),
      line("l-1"),
      clip({ id: "clip-2", file: "other.mp4", continues: true }),
      line("l-2"),
      clip({ id: "clip-3", file: "other.mp4", continues: true, endSeconds: 4 }),
    ]);
    show(0);
    await settleAll();
    show(1);
    runOn(videos[0]);
    show(2);
    await settleAll();
    const other = byId("visual-video") as VideoEl;
    expect(other).not.toBe(videos[0]);
    expect(other.src).toBe("other.mp4");
    expect(videos[0].src).toBe("");
    show(3);
    runOn(other);
    show(4);
    await settleAll();
    expect(byId("visual-video")).not.toBe(other);
  });

  it("a video a skip showed the still of starts from its start", async () => {
    const { show, byId, settleAll, videos } = harness([
      clip({ layers: [ines] }),
      line("l-1"),
      clip({ id: "clip-2", layers: [mei], continues: true }),
    ]);
    show(0, { skipping: true });
    show(1, { skipping: true });
    await settleAll();
    expect(videos).toHaveLength(0);
    show(2);
    await settleAll();
    expect(videos).toHaveLength(1);
    expect(byId("visual-video")).toBe(videos[0]);
    expect(videos[0].currentTime).toBe(0);
  });

  it("a dissolve takes out a still of the frame in the stack going out, the video playing on in the new one", async () => {
    const dissolve = { kind: "dissolve" as const, seconds: 1 };
    const { show, byId, settleAll, stage, videos } = harness([
      clip({ layers: [ines] }),
      line("l-1"),
      clip({
        id: "clip-2",
        layers: [mei],
        continues: true,
        transition: dissolve,
      }),
    ]);
    show(0);
    await settleAll();
    show(1);
    const video = videos[0];
    Object.assign(video, { videoWidth: 960, videoHeight: 540, readyState: 4 });
    runOn(video);
    show(2);
    await settleAll();
    const out = byId("visual-outgoing");
    const wrapper = byId("visual-layers");
    expect(stage.children).toEqual([out, wrapper]);
    const [still, oldSprite] = out?.children[0]?.children ?? [];
    expect(still.tag).toBe("canvas");
    expect(oldSprite.src).toBe("ines.png");
    expect(wrapper?.children[0]?.children[0]).toBe(video);
    expect(wrapper?.animations).toHaveLength(1);
    expect(new Set(video.seeks)).toEqual(new Set([2.5]));
    expect(video.paused).toBe(false);
  });

  it("a dissolve from a plain video takes out a still of its frame; with no frame to copy it cuts", () => {
    const dissolve = { kind: "dissolve" as const, seconds: 1 };
    const { show, byId, stage, videos } = harness([
      plain("clip-1"),
      line("l-1"),
      plain("clip-2", { continues: true, transition: dissolve }),
      line("l-2"),
      plain("clip-3", { continues: true, transition: dissolve }),
    ]);
    show(0);
    show(1);
    const video = videos[0];
    Object.assign(video, { videoWidth: 960, videoHeight: 540, readyState: 4 });
    runOn(video);
    show(2);
    const out = byId("visual-outgoing");
    expect(out?.tag).toBe("canvas");
    expect(stage.children).toEqual([out, video]);
    expect(video.animations).toHaveLength(1);
    expect(new Set(video.seeks)).toEqual(new Set([2.5]));
    show(3);
    Object.assign(video, { readyState: 1 });
    show(4);
    expect(stage.children.filter((c) => c.tag === "canvas")).toHaveLength(0);
    expect(byId("visual-video")).toBe(video);
    expect(new Set(video.seeks)).toEqual(new Set([2.5]));
  });
});

describe("an animation that plays on (continues)", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "performance"] });
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  const cache = [
    "spin.f000.jpg",
    "spin.f001.jpg",
    "spin.f002.jpg",
    "ines.png",
    "mei.png",
  ];
  const items = (fields: Partial<AnimationItem> = {}): Item[] => [
    spin({ loopCount: 100 }),
    line("l-1"),
    spin({
      id: "spin-2",
      loopCount: 100,
      layers: [mei],
      continues: true,
      ...fields,
    }),
  ];

  it("read on to, keeps its frame and clock under the new layers, the frame on screen sounding no frame sound again", () => {
    const { layer, show, drawn } = harness(items(), cache);
    const heard: string[] = [];
    layer.watchFrames((item, frame) =>
      heard.push(`${(item as AnimationItem).id}:${frame}`),
    );
    show(0);
    show(1);
    vi.advanceTimersByTime(150);
    expect(drawn()).toEqual(["spin.f001.jpg", "ines.png"]);
    show(2);
    expect(drawn()).toEqual(["spin.f001.jpg", "mei.png"]);
    vi.advanceTimersByTime(50);
    expect(drawn()).toEqual(["spin.f002.jpg", "mei.png"]);
    expect(heard).toEqual(["spin-1:0", "spin-1:1", "spin-2:2"]);
  });

  it("from a plain animation into a plain one it plays on too", () => {
    const { show, drawn } = harness(
      [
        spin({ loopCount: 100, layers: undefined }),
        line("l-1"),
        spin({
          id: "spin-2",
          loopCount: 100,
          layers: undefined,
          continues: true,
        }),
      ],
      cache,
    );
    show(0);
    show(1);
    vi.advanceTimersByTime(250);
    show(2);
    expect(drawn()).toEqual(["spin.f002.jpg"]);
    vi.advanceTimersByTime(50);
    expect(drawn()).toEqual(["spin.f000.jpg"]);
  });

  it.each([["walk"], ["jump"]] as const)(
    "reached by %s it starts again from its first frame",
    (kind) => {
      const { show, drawn } = harness(items(), cache);
      show(0);
      show(1);
      vi.advanceTimersByTime(150);
      show(2, { kind });
      expect(drawn()).toEqual(["spin.f000.jpg", "mei.png"]);
    },
  );

  it("other frames, or another pace, start again from the first frame", () => {
    for (const fields of [
      { frames: ["spin.f000.jpg", "spin.f002.jpg", "spin.f001.jpg"] },
      { fps: 5 },
    ]) {
      const { show, drawn } = harness(items(fields), cache);
      show(0);
      show(1);
      vi.advanceTimersByTime(150);
      show(2);
      expect(drawn()).toEqual(["spin.f000.jpg", "mei.png"]);
    }
  });
});

// --- preloading, the b capture, bookmark stills --------------------------

describe("preloading, capturing and stills of layered media", () => {
  it("warms a video's poster and an animation's frames, then their layers", () => {
    const items: Item[] = [
      { id: "a", type: "image", file: "a.jpg" },
      clip({ holdLastFrame: true, lastFrame: "clip.last.jpg" }),
      spin(),
    ];
    expect(upcomingVisualFiles(items, 0, 2)).toEqual([
      "clip.poster.jpg",
      "clip.last.jpg",
      "ines.png",
      "mei.png",
      "spin.f000.jpg",
      "spin.f001.jpg",
      "spin.f002.jpg",
      "ines.png",
    ]);
  });

  it("the visual layer hands capture the stack with the playing video under its layers", async () => {
    const { layer, show, settleAll, videos } = harness([clip()]);
    show(0);
    await settleAll();
    const visual = layer.currentVisual() as LayeredPicture;
    expect(visual.kind).toBe("layers");
    expect(visual.parts.map((p) => p.element)[0]).toBe(videos[0]);
    expect(visual.parts).toHaveLength(3);
  });

  const fakeImage = (w: number) =>
    ({ naturalWidth: w, naturalHeight: w }) as unknown as HTMLImageElement;

  /**
   * A capture of `stack` on a recording canvas: what it drew, and the
   * pictures it loaded (a poster loads when `posterLoads`).
   */
  async function capture(stack: LayeredPicture, posterLoads = true) {
    const calls: unknown[][] = [];
    const loaded: unknown[] = [];
    const ctx = { drawImage: (...args: unknown[]) => calls.push(args) };
    const canvas = {
      width: 0,
      height: 0,
      getContext: () => ctx,
      addEventListener() {},
      toBlob: (cb: (b: Blob) => void) => cb(new Blob(["x"])),
    } as unknown as HTMLCanvasElement;
    const createImage = (): HTMLImageElement => {
      const img = { naturalWidth: 960, naturalHeight: 540 } as {
        naturalWidth: number;
        naturalHeight: number;
        onload?: () => void;
        onerror?: () => void;
      };
      Object.defineProperty(img, "src", {
        set() {
          queueMicrotask(() =>
            posterLoads ? img.onload?.() : img.onerror?.(),
          );
        },
      });
      loaded.push(img);
      return img as unknown as HTMLImageElement;
    };
    const blob = await captureVisualThumbnail(stack, {
      createCanvas: () => canvas,
      createImage,
    });
    return { blob, calls, loaded };
  }

  it("paints a decoded video frame under the layers, and the poster in its place before the video has a frame", async () => {
    const layerImg = fakeImage(10);
    const decoded = {
      readyState: 4,
      videoWidth: 960,
      videoHeight: 540,
      getAttribute: () => "clip.poster.jpg",
    } as unknown as HTMLVideoElement;
    const stack = (element: HTMLVideoElement): LayeredPicture => ({
      kind: "layers",
      width: 960,
      height: 540,
      parts: [
        { element, x: 0, y: 0, width: 960, height: 540 },
        { element: layerImg, x: 100, y: 60, width: 200, height: 480 },
      ],
    });
    const live = await capture(stack(decoded));
    expect(live.blob).not.toBeNull();
    expect(live.calls.map((c) => c[0])).toEqual([decoded, layerImg]);
    expect(live.calls[0].slice(1)).toEqual([0, 0, 480, 270]);
    expect(live.calls[1].slice(1)).toEqual([50, 30, 100, 240]);

    expect(live.loaded).toEqual([]);
    const undecoded = {
      ...decoded,
      readyState: 0,
      videoWidth: 0,
    } as unknown as HTMLVideoElement;
    const early = await capture(stack(undecoded));
    expect(early.loaded).toHaveLength(1);
    expect(early.calls.map((c) => c[0])).toEqual([early.loaded[0], layerImg]);
    // A poster that does not load: the layers alone.
    const bare = await capture(stack(undecoded), false);
    expect(bare.calls.map((c) => c[0])).toEqual([layerImg]);
  });

  it("a bookmark card shows a layered video's poster under its layers, shrunk once per stack", async () => {
    const items: Item[] = [clip(), line("l-1")];
    const shrink = vi.fn(
      async () => () => ({ setAttribute() {} }) as unknown as HTMLElement,
    );
    const picturesOf = cardPictures({
      doc: {} as Document,
      items,
      itemIndex: (row) => items.findIndex((it) => it.id === row.itemId),
      visualIndex: () => 0,
      readCapture: async () => null,
      stage: { width: 960, height: 540 },
      shrink,
    });
    await picturesOf({ itemId: "clip-1", hasThumb: false } as never);
    await picturesOf({ itemId: "l-1", hasThumb: false } as never);
    expect(shrink).toHaveBeenCalledTimes(1);
    const [src, stack] = shrink.mock.calls[0] as unknown as [
      string,
      { parts: { src: string }[] },
    ];
    expect(src).toBe("clip.poster.jpg");
    expect(stack.parts.map((p) => p.src)).toEqual([
      "clip.poster.jpg",
      "ines.png",
      "mei.png",
    ]);
  });
});

// --- a text item's sprites over the reader's picture (Phase 65 item 4b) --

describe("a text item's sprites over the picture on screen", () => {
  const eve = { file: "eve.png", x: 360, y: 40, width: 240, height: 500 };
  const over = (id: string, fields: Partial<TextItem> = {}): TextItem => ({
    id,
    type: "text",
    text: "Eve arrives.",
    layers: [eve],
    ...fields,
  });
  const runOn = (video: VideoEl): void => {
    video.currentTime = 2.5;
    video.seeks.length = 0;
  };

  it("over a playing video: read on to, the video plays on under the sprites in the same element; the lines after keep the stack", async () => {
    const { show, byId, settleAll, videos } = harness([
      clip({ layers: undefined }),
      line("l-1"),
      over("j-1"),
      line("j-2"),
    ]);
    show(0);
    show(1);
    const video = videos[0];
    runOn(video);
    show(2);
    await settleAll();
    const wrapper = byId("visual-layers");
    const [under, sprite] = wrapper?.children[0]?.children ?? [];
    expect(under).toBe(video);
    expect(sprite.src).toBe("eve.png");
    expect(new Set(video.seeks)).toEqual(new Set([2.5]));
    expect(video.paused).toBe(false);
    expect(video.loads).toBe(0);
    show(3);
    await settleAll();
    expect(byId("visual-layers")).toBe(wrapper);
    expect(byId("visual-video")).toBe(video);
    expect(new Set(video.seeks)).toEqual(new Set([2.5]));
  });

  it("the visual layer hands `b`'s capture the stack: the video under the line's sprites", async () => {
    const { layer, show, settleAll, videos } = harness([
      clip({ layers: undefined }),
      line("l-1"),
      over("j-1"),
    ]);
    show(0);
    show(2);
    await settleAll();
    const visual = layer.currentVisual() as LayeredPicture;
    expect(visual.kind).toBe("layers");
    expect(visual.parts).toHaveLength(2);
    expect(visual.parts[0].element).toBe(videos[0]);
  });

  it("over a playing animation: its frame and clock go on under the sprites", () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "performance"] });
    try {
      const { show, drawn } = harness(
        [spin({ loopCount: 100 }), line("l-1"), over("j-1"), line("j-2")],
        ["spin.f000.jpg", "spin.f001.jpg", "spin.f002.jpg", "ines.png"].concat([
          "eve.png",
        ]),
      );
      show(0);
      show(1);
      vi.advanceTimersByTime(150);
      expect(drawn()).toEqual(["spin.f001.jpg", "ines.png"]);
      show(2);
      expect(drawn()).toEqual(["spin.f001.jpg", "eve.png"]);
      vi.advanceTimersByTime(100);
      show(3);
      expect(drawn()).toEqual(["spin.f002.jpg", "eve.png"]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("in place of the picture's own layers, over them with keepLayers, and an empty list shows the picture bare", async () => {
    const { show, drawn, settleAll } = harness([
      { id: "room", type: "image", file: "room.jpg", layers: [ines] },
      over("j-1", { layers: [mei] }),
      over("j-2", { layers: [mei], keepLayers: true }),
      over("j-3", { layers: [] }),
      line("j-4"),
    ]);
    show(0);
    await settleAll();
    expect(drawn()).toEqual(["room.jpg", "ines.png"]);
    show(1);
    await settleAll();
    expect(drawn()).toEqual(["room.jpg", "mei.png"]);
    show(2);
    await settleAll();
    expect(drawn()).toEqual(["room.jpg", "ines.png", "mei.png"]);
    show(3);
    await settleAll();
    expect(drawn()).toEqual(["room.jpg"]);
    show(4);
    await settleAll();
    expect(drawn()).toEqual(["room.jpg"]);
  });

  it("a dissolve on the text item brings the new stack in when read on to; a line after it, or a wheel step onto it, runs none", async () => {
    const dissolve = { kind: "dissolve", seconds: 1 } as const;
    const { show, byId, settleAll, stage } = harness([
      { id: "room", type: "image", file: "room.jpg" },
      over("j-1", { transition: dissolve }),
      line("j-2"),
    ]);
    show(0);
    await settleAll();
    show(1);
    await settleAll();
    const out = byId("visual-outgoing");
    const wrapper = byId("visual-layers");
    expect(out?.src).toBe("room.jpg");
    expect(stage.children).toEqual([out, wrapper]);
    expect(wrapper?.animations).toHaveLength(1);
    show(2);
    await settleAll();
    expect(byId("visual-layers")).toBe(wrapper);
    expect(wrapper?.animations).toHaveLength(1);
    show(0, { kind: "walk", transition: "nav" });
    await settleAll();
    show(1, { kind: "walk", transition: "nav" });
    await settleAll();
    expect(byId("visual-outgoing")).toBeUndefined();
    expect(byId("visual-layers")?.animations ?? []).toHaveLength(0);
  });

  it("reached by a wheel step, a video under them shows as a still under the sprites", async () => {
    const { show, byId, settleAll, videos } = harness([
      clip({ layers: undefined }),
      line("l-1"),
      over("j-1"),
      line("j-2"),
    ]);
    show(2, { kind: "walk", transition: "nav" });
    await settleAll();
    const video = byId("visual-video") as VideoEl;
    expect(video.parent?.parent).toBe(byId("visual-layers"));
    expect(video.paused).toBe(true);
    expect(videos.every((v) => v.plays === 0)).toBe(true);
  });

  it("a picture item after them shows its own layers again", async () => {
    const { show, drawn, settleAll } = harness([
      { id: "room", type: "image", file: "room.jpg", layers: [ines] },
      over("j-1"),
      { id: "hall", type: "image", file: "hall.jpg", layers: [mei] },
      line("h-1"),
    ]);
    show(0);
    await settleAll();
    show(1);
    await settleAll();
    expect(drawn()).toEqual(["room.jpg", "eve.png"]);
    show(2);
    await settleAll();
    show(3);
    await settleAll();
    expect(drawn()).toEqual(["hall.jpg", "mei.png"]);
  });
});

// --- a skip (docs/plan.md Phase 69 item 4) --------------------------------

describe("a skip draws a picture whole or not yet", () => {
  const picture = (id: string, fields: Partial<Item> = {}): Item =>
    ({ id, type: "image", file: `${id}.jpg`, ...fields }) as Item;
  const skip = { kind: "skip", transition: "nav", skipping: true } as const;

  it("keeps the picture before until the next has decoded, then says so", async () => {
    const { layer, show, drawn, settleAll, told } = harness([
      picture("yard"),
      picture("pier"),
    ]);
    show(0);
    await settleAll();
    show(1, skip);
    expect(drawn()).toEqual(["yard.jpg"]);
    expect(layer.stackPending()).toBe(true);
    expect(layer.skipStage.coming()).toBe(true);
    await settleAll();
    expect(drawn()).toEqual(["pier.jpg"]);
    expect(layer.stackPending()).toBe(false);
    expect(layer.skipStage.coming()).toBe(false);
    expect(told()).toBe(1);
  });

  it("draws at once what was decoded ahead, and decodes ahead only what it shows", async () => {
    const { layer, show, drawn, decodes, settleAll } = harness([
      picture("yard"),
      picture("flash", { moveOn: 0 }),
      line("l-1"),
      picture("flip-1", { moveOn: 0.1 }),
      picture("flip-2", { moveOn: 0.1 }),
      picture("pier"),
    ]);
    show(0);
    await settleAll();
    layer.preloadSkip(0);
    expect(decodes.map((d) => d.img.src)).toEqual(["flip-1.jpg", "pier.jpg"]);
    await settleAll();
    show(5, skip);
    expect(drawn()).toEqual(["pier.jpg"]);
  });

  it("gives way to a picture that cannot be decoded, and to a later one", async () => {
    const { show, drawn, decodes, settleAll } = harness([
      picture("yard"),
      picture("torn"),
      picture("pier"),
      picture("quay"),
    ]);
    show(0);
    await settleAll();
    show(1, skip);
    for (const d of decodes.splice(0)) d.reject();
    await flush();
    expect(drawn()).toEqual(["torn.jpg"]);
    show(2, skip);
    show(3, skip);
    await settleAll();
    expect(drawn()).toEqual(["quay.jpg"]);
  });

  it("any other arrival draws at once, the wait given up", async () => {
    const { layer, show, drawn, settleAll } = harness([
      picture("yard"),
      picture("pier"),
    ]);
    show(0);
    await settleAll();
    show(1, skip);
    show(0, { kind: "walk", transition: "nav" });
    expect(layer.stackPending()).toBe(false);
    await settleAll();
    expect(drawn()).toEqual(["yard.jpg"]);
  });

  it("an item passed in no time leaves the stage alone", async () => {
    const { layer, drawn, show, settleAll } = harness([
      picture("yard"),
      picture("flash", { moveOn: 0 }),
    ]);
    show(0);
    await settleAll();
    layer.update(
      picture("flash", { moveOn: 0 }),
      { cursor: 1, frontier: 2, skipping: true, passed: true } as never,
      { number: 9, kind: "skip" } as never,
    );
    expect(drawn()).toEqual(["yard.jpg"]);
    expect(layer.stackPending()).toBe(false);
  });

  it("shows an animated layer's still, then leaves a counted one there where it stops", async () => {
    const wave = {
      frames: ["wave.0.png", "wave.1.png"],
      fps: 10,
      loopCount: 1,
      x: 0,
      y: 0,
      width: 100,
      height: 100,
    };
    const { show, drawn, settleAll } = harness([
      picture("yard"),
      picture("pier", { layers: [wave] } as Partial<Item>),
    ]);
    show(0);
    await settleAll();
    show(1, skip);
    await settleAll(); // the pictures held off the page,
    await settleAll(); // then the stack's own, not cached on this page
    expect(drawn()).toEqual(["pier.jpg", "wave.1.png"]);
    show(1, { ...skip, skipping: false });
    await new Promise((resolve) => setTimeout(resolve, 150));
    expect(drawn()).toEqual(["pier.jpg", "wave.1.png"]);
  });
});

// --- reading on (docs/plan.md Phase 69 item 4c) ---------------------------

describe("a picture not decoded yet never goes in over the one before", () => {
  const picture = (id: string, fields: Partial<Item> = {}): Item =>
    ({ id, type: "image", file: `${id}.jpg`, ...fields }) as Item;
  const dissolve = { transition: { kind: "dissolve", seconds: 1 } } as const;

  it.each([
    ["Space", {}],
    ["the wheel", { kind: "walk", transition: "nav" }],
    ["a jump", { kind: "jump", transition: "nav" }],
  ] as const)(
    "%s: the picture before stays, with its line, until the next has decoded",
    async (_by, how) => {
      const { layer, show, drawn, settleAll, told } = harness([
        picture("yard"),
        picture("pier"),
      ]);
      show(0);
      await settleAll();
      show(1, how);
      expect(drawn()).toEqual(["yard.jpg"]);
      expect(layer.stackPending()).toBe(true);
      expect(layer.currentVisual()).toBeNull(); // no thumbnail of the yard
      await settleAll();
      expect(drawn()).toEqual(["pier.jpg"]);
      expect(layer.stackPending()).toBe(false);
      expect(told()).toBe(1);
    },
  );

  it("one decoded ahead, and the first of all, go in at once", async () => {
    const { layer, show, drawn, settleAll, told } = harness([
      picture("yard"),
      picture("pier"),
    ]);
    show(0);
    expect(drawn()).toEqual(["yard.jpg"]);
    layer.preloadUpcoming(0);
    await settleAll();
    show(1);
    expect(drawn()).toEqual(["pier.jpg"]);
    expect(told()).toBe(0);
  });

  it("its dissolve starts as it goes in, whole", async () => {
    const { show, byId, settleAll, stage } = harness([
      picture("yard"),
      picture("pier", dissolve),
    ]);
    show(0);
    await settleAll();
    const yard = byId("visual-image");
    show(1);
    expect(stage.children).toEqual([yard]);
    expect(yard?.animations).toEqual([]);
    await settleAll();
    expect(byId("visual-outgoing")).toBe(yard);
    expect(byId("visual-image")?.src).toBe("pier.jpg");
    expect(byId("visual-image")?.animations).toHaveLength(1);
  });

  it("Space meanwhile goes on to the next item at once: the one awaited never shows", async () => {
    const { layer, show, drawn, decodes, settleAll, told } = harness([
      picture("yard"),
      picture("pier"),
      picture("quay"),
    ]);
    show(0);
    await settleAll();
    show(1);
    show(2);
    for (const d of decodes) if (d.img.src === "pier.jpg") d.resolve();
    await flush();
    expect(drawn()).toEqual(["yard.jpg"]);
    expect(layer.stackPending()).toBe(true);
    await settleAll();
    expect(drawn()).toEqual(["quay.jpg"]);
    expect(told()).toBe(1);
  });

  it("a line read on to meanwhile comes in with the picture under it", async () => {
    const { layer, show, drawn, settleAll, told } = harness([
      picture("yard"),
      picture("pier", dissolve),
      line("l-1"),
    ]);
    show(0);
    await settleAll();
    show(1);
    show(2);
    expect(drawn()).toEqual(["yard.jpg"]);
    expect(layer.stackPending()).toBe(true);
    await settleAll();
    expect(drawn()).toEqual(["pier.jpg"]);
    expect(told()).toBe(1);
  });

  it("a stack given up for it never goes in under its line", async () => {
    const { show, drawn, decodes, settleAll, told } = harness([
      picture("yard"),
      picture("pier", { layers: [ines] } as Partial<Item>),
      picture("quay"),
    ]);
    show(0);
    await settleAll();
    show(1);
    show(2);
    for (const d of decodes) if (d.img.src !== "quay.jpg") d.resolve();
    await flush();
    expect(drawn()).toEqual(["yard.jpg"]);
    expect(told()).toBe(0);
    await settleAll();
    expect(drawn()).toEqual(["quay.jpg"]);
  });

  it("goes in as it stands after PICTURE_WAIT_MS", async () => {
    vi.useFakeTimers();
    try {
      const { layer, show, drawn, told } = harness([
        picture("yard"),
        picture("pier"),
      ]);
      show(0);
      show(1);
      await vi.advanceTimersByTimeAsync(PICTURE_WAIT_MS - 1);
      expect(drawn()).toEqual(["yard.jpg"]);
      await vi.advanceTimersByTimeAsync(1);
      expect(drawn()).toEqual(["pier.jpg"]);
      expect(layer.stackPending()).toBe(false);
      expect(told()).toBe(1);
    } finally {
      vi.useRealTimers();
    }
  });

  it("steps made meanwhile do not start the wait again: the screen is never further behind than that", async () => {
    vi.useFakeTimers();
    try {
      const { show, drawn } = harness([
        picture("yard"),
        picture("pier"),
        picture("quay"),
      ]);
      show(0);
      show(1);
      await vi.advanceTimersByTimeAsync(PICTURE_WAIT_MS - 100);
      show(2);
      await vi.advanceTimersByTimeAsync(99);
      expect(drawn()).toEqual(["yard.jpg"]);
      await vi.advanceTimersByTimeAsync(1);
      expect(drawn()).toEqual(["quay.jpg"]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("a video waits for its poster; the end of the one before it meanwhile is not told as its own", async () => {
    const plain = (id: string): Item =>
      clip({
        id,
        file: `${id}.mp4`,
        poster: `${id}.jpg`,
        layers: undefined,
      });
    const { show, videos, settleAll, ended, stage } = harness([
      plain("rain"),
      plain("snow"),
    ]);
    show(0);
    await settleAll();
    show(1);
    expect(stage.children).toEqual([videos[0]]);
    videos[0].ended = true;
    videos[0].fire("ended");
    expect(ended()).toBe(0);
    await settleAll();
    expect(videos[1].poster).toBe("snow.jpg");
    expect(videos[1].plays).toBe(1);
    expect(videos[0].isConnected).toBe(false);
  });

  it("a stack whose pictures are only loaded waits for them to decode", async () => {
    const { show, drawn, settleAll } = harness(
      [picture("yard"), picture("pier", { layers: [ines] } as Partial<Item>)],
      [],
      ["pier.jpg", "ines.png"],
    );
    show(0);
    await settleAll();
    show(1);
    expect(drawn()).toEqual(["yard.jpg"]);
    await settleAll();
    expect(drawn()).toEqual(["pier.jpg", "ines.png"]);
  });
});

// --- the picture before's own (docs/plan.md Phase 69 item 4d) -------------

describe("while a layered picture decodes, the one before is still its own item's", () => {
  const plain = (id: string): Item =>
    clip({ id, file: `${id}.mp4`, poster: `${id}.jpg`, layers: undefined });
  const pier = {
    id: "pier",
    type: "image",
    file: "pier.jpg",
    layers: [ines],
  } as Item;

  it.each([
    ["a layered picture", pier],
    ["a layered video", clip()],
  ])(
    "%s: the end of the video before is not told as its own",
    async (_kind, next) => {
      const { layer, show, videos, settleAll, ended } = harness([
        plain("rain"),
        next,
      ]);
      show(0);
      await settleAll();
      show(1);
      expect(layer.stackPending()).toBe(true);
      expect(videos[0].isConnected).toBe(true);
      videos[0].ended = true;
      videos[0].fire("ended");
      expect(ended()).toBe(0);
      await settleAll();
      if (next.type !== "video") return;
      videos[1].ended = true;
      videos[1].fire("ended");
      expect(ended()).toBe(1); // its own is
    },
  );

  it("a bookmark made meanwhile has no thumbnail", async () => {
    const { layer, show, settleAll } = harness([
      { id: "yard", type: "image", file: "yard.jpg" },
      pier,
    ]);
    show(0);
    await settleAll();
    expect(layer.currentVisual()).not.toBeNull();
    show(1);
    expect(layer.currentVisual()).toBeNull();
    await settleAll();
    expect(layer.currentVisual()).toMatchObject({ kind: "layers" });
  });
});

describe("a flip-book's frame not decoded yet is not drawn: the one before stays", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "performance"] });
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  const FRAMES = ["f0.jpg", "f1.jpg", "f2.jpg", "f3.jpg"];
  const flips = (fields: Partial<AnimationItem> = {}): Item =>
    spin({
      id: "flips",
      frames: FRAMES,
      frameSounds: [["a"], ["b"], ["c"], ["d"]],
      layers: undefined,
      ...fields,
    } as Partial<AnimationItem>);
  /** The same frames as a layer over a picture. */
  const layered = (fields: object = {}): Item =>
    ({
      id: "flips",
      type: "image",
      file: "room.jpg",
      layers: [
        {
          frames: FRAMES,
          fps: 10,
          loopCount: 1,
          frameSounds: [["a"], ["b"], ["c"], ["d"]],
          x: 0,
          y: 0,
          width: 960,
          height: 540,
          ...fields,
        },
      ],
    }) as Item;

  /** On `flip`, its first frame alone decoded. */
  async function started(
    flip: Item,
    more: Item[] = [],
    cached: readonly string[] = [],
  ) {
    const whole = ["f0.jpg", "room.jpg", "ines.png", "mei.png", ...cached];
    const made = harness([flip, ...more], whole);
    const heard: number[] = [];
    made.layer.watchFrames((_item, frame) => heard.push(frame));
    const decoded = async (...files: string[]): Promise<void> => {
      whole.push(...files); // for any other element too
      for (const d of made.decodes) if (files.includes(d.img.src)) d.resolve();
      await vi.advanceTimersByTimeAsync(0);
    };
    /** The frames on the stage, the one going out last. */
    const frames = (): string[] =>
      made.drawn().filter((file) => /f\d\.jpg$/.test(file));
    made.show(0);
    await vi.advanceTimersByTimeAsync(0);
    return { ...made, heard, decoded, frames };
  }

  const kinds = [
    ["an animation", flips],
    ["an animation under layers", (f = {}) => flips({ layers: [ines], ...f })],
    ["an animated layer", layered],
  ] as const;

  describe.each(kinds)("%s", (_kind, flip) => {
    it("shows a late frame for what is left of its time, the clock and the sounds not moved", async () => {
      const { decoded, frames, heard } = await started(flip());
      await decoded("f2.jpg");
      await vi.advanceTimersByTimeAsync(140);
      expect(frames()).toEqual(["f0.jpg"]);
      expect(heard).toEqual([0, 1]);
      await decoded("f1.jpg");
      expect(frames()).toEqual(["f1.jpg"]);
      await vi.advanceTimersByTimeAsync(59);
      expect(frames()).toEqual(["f1.jpg"]);
      await vi.advanceTimersByTimeAsync(1);
      expect(frames()).toEqual(["f2.jpg"]);
      expect(heard).toEqual([0, 1, 2]);
    });

    it("passes one whose time is over when it has decoded, and holds the last whenever it comes", async () => {
      const { decoded, frames, heard } = await started(flip());
      await decoded("f2.jpg");
      await vi.advanceTimersByTimeAsync(200);
      expect(frames()).toEqual(["f2.jpg"]);
      await decoded("f1.jpg");
      expect(frames()).toEqual(["f2.jpg"]);
      await vi.advanceTimersByTimeAsync(900);
      expect(frames()).toEqual(["f2.jpg"]);
      expect(heard).toEqual([0, 1, 2, 3]);
      await decoded("f3.jpg");
      expect(frames()).toEqual(["f3.jpg"]);
      expect(heard).toEqual([0, 1, 2, 3]);
    });

    it("a late frame's dissolve is as far on as its time", async () => {
      const { decoded, frames, stage } = await started(
        flip({ frameDissolveSeconds: [0, 0.08, 0.02, 0] }),
      );
      await vi.advanceTimersByTimeAsync(130);
      expect(frames()).toEqual(["f0.jpg"]);
      await decoded("f1.jpg");
      expect(frames()).toEqual(["f1.jpg", "f0.jpg"]);
      const copy = stage.all().find((el) => el.src === "f0.jpg");
      expect(copy?.animations).toHaveLength(1);
      expect(copy?.animations[0]).toMatchObject({ options: { delay: -30 } });
      await vi.advanceTimersByTimeAsync(150); // into f2's time, 80 ms late
      await decoded("f2.jpg");
      expect(frames()).toEqual(["f2.jpg"]); // its dissolve is over: a cut
    });

    it("a frame still late when the item is left is never drawn", async () => {
      const { show, decoded, drawn } = await started(
        flip(),
        [{ id: "quay", type: "image", file: "quay.jpg" }],
        ["quay.jpg"],
      );
      await vi.advanceTimersByTimeAsync(120);
      show(1);
      await decoded("f1.jpg");
      expect(drawn()).toEqual(["quay.jpg"]);
    });
  });

  it.each([
    ["an animation", flips({ loopCount: 9 })],
    ["an animation under layers", flips({ loopCount: 9, layers: [ines] })],
    [
      "an animated layer over an animation",
      spin({ layers: (layered({ loopCount: 9 }) as ImageItem).layers }),
    ],
  ])(
    "%s in another language: the frame on screen stays until its own has decoded",
    async (_kind, flip) => {
      const { layer, decoded, frames } = await started(flip, [], spin().frames);
      await decoded(...FRAMES);
      await vi.advanceTimersByTimeAsync(110);
      layer.setPictures((path) => `de/${path}`);
      expect(frames()).toEqual(["f1.jpg"]);
      await decoded("de/f1.jpg", "de/f2.jpg");
      expect(frames()).toEqual(["de/f1.jpg"]);
      await vi.advanceTimersByTimeAsync(90);
      expect(frames()).toEqual(["de/f2.jpg"]);
    },
  );

  it.each([
    [
      "an animation",
      (id: string, over: object[] | undefined) =>
        flips({ id, loopCount: 9, layers: over, continues: true } as never),
    ],
    [
      "an animated layer",
      (id: string) => ({ ...layered({ loopCount: 9 }), id }),
    ],
  ] as const)(
    "%s played on from another item: the frame on screen stays until the one due has decoded",
    async (_kind, make) => {
      const { show, decoded, frames } = await started(
        make("a", undefined) as Item,
        [make("b", [mei]) as Item, make("c", undefined) as Item],
      );
      await decoded("f1.jpg");
      await vi.advanceTimersByTimeAsync(210); // f2 is due and late
      expect(frames()).toEqual(["f1.jpg"]);
      show(1);
      expect(frames()).toEqual(["f1.jpg"]);
      show(2);
      expect(frames()).toEqual(["f1.jpg"]);
      await decoded("f2.jpg");
      expect(frames()).toEqual(["f2.jpg"]);
    },
  );

  it.each([
    ["an animation", flips],
    ["an animated layer", layered],
  ] as const)(
    "%s of many frames keeps them all decoded while it plays",
    async (_kind, flip) => {
      const many = Array.from({ length: 12 }, (_, i) => `f${i}.jpg`);
      const quiet = { frames: many, frameSounds: undefined, loopCount: 9 };
      const { layer, decodes } = await started(flip(quiet), [
        { id: "quay", type: "image", file: "quay.jpg" },
      ]);
      layer.preloadUpcoming(0);
      for (const d of decodes) d.resolve();
      await vi.advanceTimersByTimeAsync(0);
      const asked = decodes.length;
      await vi.advanceTimersByTimeAsync(3000);
      expect(decodes).toHaveLength(asked);
    },
  );
});
