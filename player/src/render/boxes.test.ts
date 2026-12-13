import { describe, expect, it } from "vitest";
import { createMachine } from "../machine/machine";
import type { Branch, Item, MachineSettings, TextBox } from "../machine/types";
import { DEFAULT_SETTINGS } from "../machine/types";
import {
  boxNameOf,
  boxRun,
  createBoxLayer,
  frameStyle,
  lineLook,
  MAX_RUN,
  stageLength,
  textArea,
  usableBox,
  usableBoxes,
} from "./boxes";
import { FakeDocument, type FakeElement, walk } from "./fakedom.testkit";
import { createGameWords } from "./gamewords";

// Text boxes (docs/content-format.md, "Text boxes"; docs/plan.md Phase 64
// item 10): the box table read with its defaults, the run read back along
// the reader's path, how each line is drawn, and the layer's DOM.

const STAGE = { width: 960, height: 540 };

const BUBBLE_IN = {
  file: "media/chat/in.png",
  border: { left: 20, top: 18, right: 16, bottom: 22 },
  padding: { left: 24, top: 10, right: 20, bottom: 12 },
};
const BUBBLE_OUT = {
  file: "media/chat/out.png",
  border: { left: 16, top: 18, right: 20, bottom: 22 },
  color: "#ffffff",
  maxWidth: 240,
};
const PHONE: TextBox = {
  x: 600,
  y: 40,
  width: 300,
  height: 460,
  size: 18,
  color: "#1a1a1a",
  history: true,
  bubbles: { in: BUBBLE_IN, out: BUBBLE_OUT },
};
const BOXES = usableBoxes({
  ...STAGE,
  boxes: {
    phone: PHONE,
    caption: { x: 80, y: 400, width: 800, height: 100, align: "center" },
  },
});

const line = (id: string, text: string, fields: Partial<Item> = {}): Item =>
  ({ id, type: "text", text, ...fields }) as Item;
const picture = (id: string, fields: Partial<Item> = {}): Item =>
  ({ id, type: "image", file: `${id}.jpg`, ...fields }) as Item;

describe("usableBoxes", () => {
  it("fills every default: size the stage height / 30, left, bottom, names on, no history, gap half the size, no shade", () => {
    const box = usableBox("plain", { x: 0, y: 0, width: 10, height: 20 }, 540);
    expect(box).toEqual({
      name: "plain",
      x: 0,
      y: 0,
      width: 10,
      height: 20,
      size: 18,
      align: "left",
      valign: "bottom",
      names: true,
      history: false,
      maxLines: MAX_RUN,
      gap: 9,
      padding: { left: 0, top: 0, right: 0, bottom: 0 },
      shade: 0,
      shadeArea: "box",
      throughBand: false,
      bubbles: {},
    });
  });

  it("keeps a padding that leaves the area room both ways, a whole-stage shade and throughBand", () => {
    const box = usableBox(
      "page",
      {
        x: 0,
        y: 0,
        width: 960,
        height: 540,
        padding: { left: 180, top: 27, right: 180, bottom: 27 },
        shade: 0.6,
        shadeArea: "stage",
        throughBand: true,
      },
      540,
    );
    expect(box?.padding).toEqual({
      left: 180,
      top: 27,
      right: 180,
      bottom: 27,
    });
    expect(box?.shadeArea).toBe("stage");
    expect(box?.throughBand).toBe(true);
    expect(box === null ? null : textArea(box)).toEqual({
      x: 180,
      y: 27,
      width: 600,
      height: 486,
    });
    // A padding with no room left, or malformed, plays as none.
    const none = { left: 0, top: 0, right: 0, bottom: 0 };
    for (const padding of [
      { left: 500, top: 0, right: 460, bottom: 0 },
      { left: 0, top: 300, right: 0, bottom: 240 },
      { left: -1, top: 0, right: 0, bottom: 0 },
      { left: 1 },
    ]) {
      const odd = usableBox(
        "odd",
        { x: 0, y: 0, width: 960, height: 540, padding } as unknown as TextBox,
        540,
      );
      expect(odd?.padding).toEqual(none);
    }
  });

  it("keeps the fields given, a bubble's padding defaulting to its border", () => {
    const phone = BOXES.get("phone");
    expect(phone?.bubbles.in?.padding).toEqual(BUBBLE_IN.padding);
    expect(phone?.bubbles.out?.padding).toEqual(BUBBLE_OUT.border);
    expect(phone?.bubbles.out?.color).toBe("#ffffff");
    expect(phone?.bubbles.out?.maxWidth).toBe(240);
    expect(phone?.history).toBe(true);
    expect(BOXES.get("caption")?.align).toBe("center");
  });

  it("drops a box whose area is unusable, and plays a bad optional field as absent", () => {
    const boxes = usableBoxes({
      height: 540,
      boxes: {
        flat: { x: 0, y: 0, width: 10, height: 0 },
        words: { x: "0", y: 0, width: 10, height: 10 } as unknown as TextBox,
        odd: {
          x: 0,
          y: 0,
          width: 10,
          height: 10,
          size: -1,
          color: "red",
          align: "justify",
          valign: "middle",
          shade: 4,
          shadeArea: "window",
          throughBand: "yes",
          maxLines: 2.5,
          bubbles: {
            in: { file: "../x.png", border: BUBBLE_IN.border },
            out: { file: "a.png", border: { left: 1 } },
          },
        } as unknown as TextBox,
      },
    });
    expect([...boxes.keys()]).toEqual(["odd"]);
    const odd = boxes.get("odd");
    expect(odd?.size).toBe(18);
    expect(odd?.color).toBeUndefined();
    expect(odd?.align).toBe("left");
    expect(odd?.valign).toBe("bottom");
    expect(odd?.shade).toBe(1);
    expect(odd?.shadeArea).toBe("box");
    expect(odd?.throughBand).toBe(false);
    expect(odd?.maxLines).toBe(MAX_RUN);
    expect(odd?.bubbles).toEqual({});
    expect(usableBoxes({ height: 540 }).size).toBe(0);
    expect(
      usableBoxes({ height: 540, boxes: [] as unknown as undefined }).size,
    ).toBe(0);
  });

  it("names a line's box only for a line naming a usable box", () => {
    expect(boxNameOf(line("a", "Hi.", { box: "phone" }), BOXES)).toBe("phone");
    expect(boxNameOf(line("a", "Hi.", { box: "tablet" }), BOXES)).toBeNull();
    expect(boxNameOf(line("a", "  ", { box: "phone" }), BOXES)).toBeNull();
    expect(boxNameOf(picture("p", { box: "phone" }), BOXES)).toBeNull();
    expect(boxNameOf(line("a", "Hi."), BOXES)).toBeNull();
    expect(boxNameOf(undefined, BOXES)).toBeNull();
  });
});

describe("boxRun on a story without decisions (the path is the array)", () => {
  // idx id      box
  //  0  room    (band)
  //  1  m1      phone
  //  2  m2      phone, out
  //  3  bare    (a picture with no line)
  //  4  m3      phone
  //  5  cap     caption
  //  6  m4      phone
  //  7  m5      phone, boxClear
  //  8  m6      phone, out
  //  9  band    (band)
  // 10  m7      phone
  const ITEMS: Item[] = [
    picture("room", { text: "The room." }),
    line("m1", "Are you up?", { box: "phone", speaker: "Ana" }),
    line("m2", "Now I am.", { box: "phone", side: "out" }),
    picture("bare"),
    line("m3", "Good.", { box: "phone", speaker: "Ana" }),
    line("cap", "Later.", { box: "caption" }),
    line("m4", "Still there?", { box: "phone" }),
    line("m5", "New day.", { box: "phone", boxClear: true }),
    line("m6", "Yes.", { box: "phone", side: "out" }),
    line("band", "Back to the room."),
    line("m7", "Hello again.", { box: "phone" }),
  ];
  const back = (i: number) => i - 1;
  const ids = (run: number[]) => run.map((i) => ITEMS[i].id);

  it("holds the box's lines back to the band, passing over a bare picture, newest last", () => {
    expect(ids(boxRun(4, ITEMS, BOXES, back))).toEqual(["m1", "m2", "m3"]);
    expect(ids(boxRun(1, ITEMS, BOXES, back))).toEqual(["m1"]);
  });

  it("ends at a line in another box or in the band", () => {
    expect(ids(boxRun(6, ITEMS, BOXES, back))).toEqual(["m4"]);
    expect(ids(boxRun(10, ITEMS, BOXES, back))).toEqual(["m7"]);
  });

  it("starts a new run at a line with boxClear, which is kept", () => {
    expect(ids(boxRun(7, ITEMS, BOXES, back))).toEqual(["m5"]);
    expect(ids(boxRun(8, ITEMS, BOXES, back))).toEqual(["m5", "m6"]);
  });

  it("is empty for a line in the band or an item with no line", () => {
    expect(boxRun(0, ITEMS, BOXES, back)).toEqual([]);
    expect(boxRun(3, ITEMS, BOXES, back)).toEqual([]);
    expect(boxRun(9, ITEMS, BOXES, back)).toEqual([]);
  });

  it("is the newest line alone in a box without history", () => {
    const flat = usableBoxes({
      ...STAGE,
      boxes: { phone: { ...PHONE, history: false } },
    });
    expect(ids(boxRun(4, ITEMS, flat, back))).toEqual(["m3"]);
    expect(ids(boxRun(5, ITEMS, BOXES, back))).toEqual(["cap"]);
  });

  it("holds at most MAX_RUN lines (any limit given), the newest kept", () => {
    const long = Array.from({ length: MAX_RUN + 20 }, (_, i) =>
      line(`l${i}`, `Line ${i}.`, { box: "phone" }),
    );
    const run = boxRun(long.length - 1, long, BOXES, back);
    expect(run.length).toBe(MAX_RUN);
    expect(run[run.length - 1]).toBe(long.length - 1);
    expect(run[0]).toBe(long.length - MAX_RUN);
    expect(boxRun(5, long, BOXES, back, 3)).toEqual([3, 4, 5]);
  });

  it("holds at most the box's maxLines, the newest kept, as Ren'Py's nvl_list_length", () => {
    const page = usableBoxes({
      ...STAGE,
      boxes: { phone: { ...PHONE, maxLines: 3 } },
    });
    const long = Array.from({ length: 6 }, (_, i) =>
      line(`l${i}`, `Line ${i}.`, { box: "phone" }),
    );
    expect(boxRun(5, long, page, back)).toEqual([3, 4, 5]);
    expect(boxRun(5, long, page, back, 2)).toEqual([4, 5]);
    expect(boxRun(1, long, page, back)).toEqual([0, 1]);
    const many = usableBoxes({
      ...STAGE,
      boxes: { phone: { ...PHONE, maxLines: MAX_RUN + 10 } },
    });
    expect(many.get("phone")?.maxLines).toBe(MAX_RUN);
  });

  it("with throughBand passes over band lines to the box's earlier lines, still ending at boxClear, another box and the start", () => {
    const paged = usableBoxes({
      ...STAGE,
      boxes: {
        phone: { ...PHONE, throughBand: true },
        caption: { x: 80, y: 400, width: 800, height: 100 },
      },
    });
    // m7 after the band line: back over it to m6 and m5, which starts the run.
    expect(ids(boxRun(10, ITEMS, paged, back))).toEqual(["m5", "m6", "m7"]);
    // The band line itself is in no box: the box is hidden there.
    expect(boxRun(9, ITEMS, paged, back)).toEqual([]);
    // A line in another box still ends the run.
    expect(ids(boxRun(6, ITEMS, paged, back))).toEqual(["m4"]);
    // Back over the opening band line to the start.
    expect(ids(boxRun(4, ITEMS, paged, back))).toEqual(["m1", "m2", "m3"]);
    // A line naming no usable box shows in the band, so is passed over too.
    const odd = [
      line("p1", "One.", { box: "phone" }),
      line("x", "Elsewhere.", { box: "tablet" }),
      picture("still", { text: "A caption." }),
      line("p2", "Two.", { box: "phone" }),
    ];
    expect(boxRun(3, odd, paged, back)).toEqual([0, 3]);
    // Without the flag the same band line ends the run, as before.
    expect(ids(boxRun(10, ITEMS, BOXES, back))).toEqual(["m7"]);
    expect(boxRun(3, odd, BOXES, back)).toEqual([3]);
  });

  it("with throughBand still holds at most maxLines, the band lines not counted", () => {
    const paged = usableBoxes({
      ...STAGE,
      boxes: { phone: { ...PHONE, throughBand: true, maxLines: 2 } },
    });
    const items = [
      line("p1", "One.", { box: "phone" }),
      line("p2", "Two.", { box: "phone" }),
      line("adv", "Aside."),
      line("p3", "Three.", { box: "phone" }),
    ];
    expect(boxRun(3, items, paged, back)).toEqual([1, 3]);
  });

  it("stops at a step that comes back to an item already passed", () => {
    expect(ids(boxRun(2, ITEMS, BOXES, (i) => (i === 1 ? 2 : i - 1)))).toEqual([
      "m1",
      "m2",
    ]);
  });
});

describe("boxRun on the reader's path (Machine.pathBack)", () => {
  // idx id     box
  //  0  room   (band)
  //  1  m1     phone          Ana: Are you up?
  //  2  m2     phone, out     decision D's `after`
  //  3  a1     phone, out     route A
  //  4  b1     phone, out     route B, D's continuing route
  //  5  b2     phone          route B's end
  //  6  join   phone          D's continueAt
  //  7  last   (band)
  const ITEMS: Item[] = [
    picture("room", { text: "The room." }),
    line("m1", "Are you up?", { box: "phone", speaker: "Ana" }),
    line("m2", "Which way?", { box: "phone", side: "out" }),
    line("a1", "The first way.", { box: "phone", side: "out" }),
    line("b1", "The second way.", { box: "phone", side: "out" }),
    line("b2", "Good choice.", { box: "phone" }),
    line("join", "See you there.", { box: "phone" }),
    line("last", "The phone goes dark."),
  ];
  const BRANCHES: Branch[] = [
    {
      id: "D",
      after: "m2",
      prompt: "Reply how?",
      routes: [
        { id: "a", label: "A", start: "a1", end: "a1", result: "continue" },
        { id: "b", label: "B", start: "b1", end: "b2" },
      ],
      continuingRoute: "b",
      continueAt: "join",
    },
  ];
  const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };
  const at = (id: string) => ITEMS.findIndex((it) => it.id === id);
  const machine = () =>
    createMachine({
      items: ITEMS,
      branches: BRANCHES,
      settings: OFF,
      autoAdvance: false,
    });
  type M = ReturnType<typeof machine>;
  const runAt = (m: M, index = m.getState().cursor) =>
    boxRun(index, ITEMS, BOXES, (i) => m.pathBack(i)).map((i) => ITEMS[i].id);
  /** Reads from the opening to the decision and picks `route`. */
  const pick = (m: M, route: number) => {
    m.advance(); // m1
    m.advance(); // m2
    m.advance(); // the choice opens over m2
    expect(m.getState().choice?.decisionId).toBe("D");
    m.choose(route);
  };

  it("crosses the decision to the lines read before it, through the route taken", () => {
    const m = machine();
    pick(m, 0);
    expect(ITEMS[m.getState().cursor].id).toBe("a1");
    expect(runAt(m)).toEqual(["m1", "m2", "a1"]);
    m.advance(); // A ends: the join
    expect(ITEMS[m.getState().cursor].id).toBe("join");
    expect(runAt(m)).toEqual(["m1", "m2", "a1", "join"]);
  });

  it("at the join holds the other route's lines when that route was read, never both", () => {
    const m = machine();
    pick(m, 1);
    m.advance(); // b2
    expect(runAt(m)).toEqual(["m1", "m2", "b1", "b2"]);
    m.advance(); // the join
    expect(runAt(m)).toEqual(["m1", "m2", "b1", "b2", "join"]);
  });

  it("going back with the wheel shows the run as it was at that line", () => {
    const m = machine();
    pick(m, 1);
    m.advance(); // b2
    m.advance(); // join
    m.wheelBack();
    expect(ITEMS[m.getState().cursor].id).toBe("b2");
    expect(runAt(m)).toEqual(["m1", "m2", "b1", "b2"]);
    m.wheelBack();
    expect(ITEMS[m.getState().cursor].id).toBe("b1");
    expect(runAt(m)).toEqual(["m1", "m2", "b1"]);
  });

  it("after a jump (a bookmark, the map) to the join follows the route last picked", () => {
    const m = machine();
    pick(m, 0);
    m.advance(); // join, through A
    m.enterAt(at("room"));
    expect(runAt(m)).toEqual([]);
    m.enterAt(at("join"));
    expect(ITEMS[m.getState().cursor].id).toBe("join");
    expect(runAt(m)).toEqual(["m1", "m2", "a1", "join"]);
  });

  it("after a reload holds the run as reading left it", () => {
    const m = machine();
    pick(m, 1);
    m.advance(); // b2
    const reloaded = createMachine({
      items: ITEMS,
      branches: BRANCHES,
      settings: OFF,
      autoAdvance: false,
      resumeContext: m.exportContext(),
    });
    expect(ITEMS[reloaded.getState().cursor].id).toBe("b2");
    expect(runAt(reloaded)).toEqual(["m1", "m2", "b1", "b2"]);
  });

  it("entering the join on a fresh reading, no pick known, takes one route's lines, never both", () => {
    const m = machine();
    m.enterAt(at("join"));
    expect(ITEMS[m.getState().cursor].id).toBe("join");
    const run = runAt(m);
    expect(run.slice(0, 2)).toEqual(["m1", "m2"]);
    expect(run[run.length - 1]).toBe("join");
    expect(run.includes("a1") && run.includes("b1")).toBe(false);
  });

  it("pathBack is -1 at the start and outside the manifest", () => {
    const m = machine();
    expect(m.pathBack(0)).toBe(-1);
    expect(m.pathBack(-1)).toBe(-1);
    expect(m.pathBack(ITEMS.length)).toBe(-1);
    expect(m.pathBack(at("m1"))).toBe(at("room"));
  });
});

describe("boxRun with throughBand on the reader's path (an NVL page an ADV line interrupts)", () => {
  // idx id      box
  //  0  room    (band)
  //  1  n1      page, boxClear
  //  2  n2      page
  //  3  adv     (band)   the page hidden, the band shows it
  //  4  n3      page     the page back with n1, n2
  //  5  n4      page, boxClear
  //  6  end     (band)
  const PAGE = usableBoxes({
    ...STAGE,
    boxes: {
      page: {
        x: 0,
        y: 0,
        width: 960,
        height: 540,
        history: true,
        throughBand: true,
        valign: "top",
      },
    },
  });
  const ITEMS: Item[] = [
    picture("room", { text: "The room." }),
    line("n1", "It began at dusk.", { box: "page", boxClear: true }),
    line("n2", "Nobody spoke.", { box: "page", speaker: "Ana" }),
    line("adv", "Did you hear that?", { speaker: "Ben" }),
    line("n3", "We listened.", { box: "page" }),
    line("n4", "Morning came.", { box: "page", boxClear: true }),
    line("end", "The end."),
  ];
  const machine = (resumeContext?: ReturnType<M["exportContext"]>) =>
    createMachine({
      items: ITEMS,
      branches: [],
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
      autoAdvance: false,
      ...(resumeContext === undefined ? {} : { resumeContext }),
    });
  type M = ReturnType<typeof createMachine>;
  const runAt = (m: M) =>
    boxRun(m.getState().cursor, ITEMS, PAGE, (i) => m.pathBack(i)).map(
      (i) => ITEMS[i].id,
    );
  const cursorId = (m: M) => ITEMS[m.getState().cursor].id;

  it("reading on: the page, hidden for the ADV line, back with its earlier lines, a new page at boxClear", () => {
    const m = machine();
    const seen: [string, string[]][] = [];
    for (let k = 0; k < ITEMS.length; k += 1) {
      seen.push([cursorId(m), runAt(m)]);
      m.advance();
    }
    expect(seen).toEqual([
      ["room", []],
      ["n1", ["n1"]],
      ["n2", ["n1", "n2"]],
      ["adv", []],
      ["n3", ["n1", "n2", "n3"]],
      ["n4", ["n4"]],
      ["end", []],
    ]);
  });

  it("the wheel back across the ADV line hides the page there and shows it whole before it", () => {
    const m = machine();
    for (let k = 0; k < 4; k += 1) m.advance(); // n3
    expect(cursorId(m)).toBe("n3");
    m.wheelBack();
    expect(cursorId(m)).toBe("adv");
    expect(runAt(m)).toEqual([]);
    m.wheelBack();
    expect(cursorId(m)).toBe("n2");
    expect(runAt(m)).toEqual(["n1", "n2"]);
    m.advance();
    m.advance();
    expect(cursorId(m)).toBe("n3");
    expect(runAt(m)).toEqual(["n1", "n2", "n3"]);
  });

  it("a jump to the line after the ADV line, and a reload there, show the page with its earlier lines", () => {
    const m = machine();
    m.enterAt(ITEMS.findIndex((it) => it.id === "n3"));
    expect(cursorId(m)).toBe("n3");
    expect(runAt(m)).toEqual(["n1", "n2", "n3"]);
    const reloaded = machine(m.exportContext());
    expect(cursorId(reloaded)).toBe("n3");
    expect(runAt(reloaded)).toEqual(["n1", "n2", "n3"]);
  });
});

describe("lineLook", () => {
  const phone = BOXES.get("phone");
  const caption = BOXES.get("caption");
  if (phone === undefined || caption === undefined) throw new Error("boxes");

  it("puts an in bubble at the left and an out bubble at the right, the text aligned by the box", () => {
    const left = lineLook(line("a", "Hi.", { box: "phone" }), phone);
    expect(left).toMatchObject({
      side: "in",
      place: "flex-start",
      textAlign: "left",
    });
    expect(left.bubble?.file).toBe("media/chat/in.png");
    const right = lineLook(
      line("a", "Hi.", { box: "phone", side: "out" }),
      phone,
    );
    expect(right).toMatchObject({
      side: "out",
      place: "flex-end",
      textAlign: "left",
    });
    expect(right.bubble?.file).toBe("media/chat/out.png");
  });

  it("aligns a bare line by the box, mirrored on the out side", () => {
    const bare = usableBox(
      "bare",
      { x: 0, y: 0, width: 10, height: 10, align: "left" },
      540,
    );
    if (bare === null) throw new Error("box");
    expect(lineLook(line("a", "x"), bare)).toMatchObject({
      bubble: null,
      place: "flex-start",
      textAlign: "left",
    });
    expect(lineLook(line("a", "x", { side: "out" }), bare)).toMatchObject({
      place: "flex-end",
      textAlign: "right",
    });
    expect(lineLook(line("a", "x", { side: "out" }), caption)).toMatchObject({
      place: "center",
      textAlign: "center",
    });
  });

  it("colours the text by the bubble, else the box, else the speaker; the name by the speaker, else the box", () => {
    const characters = {
      Ana: { nameColor: "#e6b566", textColor: "#f6dca8" },
      Ben: { textColor: "#7fd6c2" },
    };
    const inLine = line("a", "x", { box: "phone", speaker: "Ana" });
    expect(lineLook(inLine, phone, characters)).toMatchObject({
      textColor: "#1a1a1a",
      nameColor: "#e6b566",
    });
    const outLine = line("a", "x", {
      box: "phone",
      side: "out",
      speaker: "Ben",
    });
    expect(lineLook(outLine, phone, characters)).toMatchObject({
      textColor: "#ffffff",
      nameColor: "#1a1a1a",
    });
    const plain = lineLook(
      line("a", "x", { speaker: "Ben" }),
      caption,
      characters,
    );
    expect(plain.textColor).toBe("#7fd6c2");
    expect(plain.nameColor).toBe("#7fd6c2");
    const none = lineLook(line("a", "x"), caption);
    expect(none.textColor).toBeUndefined();
    expect(none.nameColor).toBeUndefined();
  });
});

describe("the nine-slice frame and stage lengths", () => {
  it("slices the picture by its border and draws the corners at that many stage pixels, stretched between", () => {
    const style = frameStyle(
      { ...BUBBLE_IN, padding: BUBBLE_IN.padding },
      960,
      (path) => `lang/de/${path}`,
    );
    expect(style).toEqual({
      borderStyle: "solid",
      borderColor: "transparent",
      borderWidth: [18, 16, 22, 20]
        .map((n) => `calc(${n} * 100cqw / 960)`)
        .join(" "),
      borderImageSource: 'url("lang/de/media/chat/in.png")',
      borderImageSlice: "18 16 22 20 fill",
      borderImageWidth: "1",
      borderImageRepeat: "stretch",
    });
  });

  it("scales a stage pixel by the fitted stage's width", () => {
    expect(stageLength(18, 960)).toBe("calc(18 * 100cqw / 960)");
  });
});

describe("createBoxLayer", () => {
  const ITEMS: Item[] = [
    picture("room"),
    line("m1", "Are {i}you{/i} up?", { box: "phone", speaker: "Ana" }),
    line("m2", "Now I am.", { box: "phone", side: "out", speaker: "Ben" }),
    line("m3", "Thinking.", { box: "phone", thought: true }),
    line("cap", "Later.", { box: "caption" }),
  ];
  const mount = () => {
    const doc = new FakeDocument();
    const root = doc.createElement("div");
    const layer = createBoxLayer(
      root as unknown as HTMLElement,
      { ...STAGE, items: ITEMS },
      BOXES,
    );
    const area = () =>
      walk(root).find((el) => el.id === "text-box") as FakeElement | undefined;
    const lines = () => walk(root).filter((el) => el.className === "box-line");
    return { root, layer, area, lines };
  };

  it("draws the part on screen of the newest line only, the older lines whole (Phase 66 item 6)", () => {
    const doc = new FakeDocument();
    const root = doc.createElement("div");
    const items: Item[] = [
      picture("room"),
      line("m1", "First{w} line.", { box: "phone" }),
      line("m2", "Second{w} line.", { box: "phone" }),
    ];
    const layer = createBoxLayer(
      root as unknown as HTMLElement,
      { ...STAGE, items },
      BOXES,
    );
    layer.update([1, 2], undefined, 0);
    const texts = walk(root).filter((el) => el.className === "box-text");
    const hidden = texts.map(
      (el) =>
        el.children.find((c) => c.getAttribute("data-unshown") !== null)
          ?.textContent ?? null,
    );
    expect(texts.map((el) => el.textContent)).toEqual([
      "First line.",
      "Second line.",
    ]);
    expect(hidden).toEqual([null, " line."]);
  });

  it("draws nothing, hidden, for an empty run", () => {
    const { root, layer, area } = mount();
    expect(root.hidden).toBe(true);
    layer.update([]);
    expect(root.hidden).toBe(true);
    expect(area()).toBeUndefined();
  });

  it("draws the run's lines in order in the box's area, the newest marked, each in its side's bubble", () => {
    const { root, layer, area, lines } = mount();
    layer.update([1, 2, 3]);
    expect(root.hidden).toBe(false);
    const box = area();
    expect(box?.getAttribute("data-box")).toBe("phone");
    expect(box?.style.left).toBe(`${(600 / 960) * 100}%`);
    expect(box?.style.top).toBe(`${(40 / 540) * 100}%`);
    expect(box?.style.width).toBe(`${(300 / 960) * 100}%`);
    expect(box?.style.height).toBe(`${(460 / 540) * 100}%`);
    expect(box?.style.fontSize).toBe("calc(18 * 100cqw / 960)");
    const drawn = lines();
    expect(drawn.map((el) => el.getAttribute("data-side"))).toEqual([
      "in",
      "out",
      "in",
    ]);
    expect(drawn.map((el) => el.getAttribute("data-newest"))).toEqual([
      null,
      null,
      "",
    ]);
    expect(drawn.map((el) => el.getAttribute("data-mode"))).toEqual([
      "speech",
      "speech",
      "thought",
    ]);
    // The first: Ana's name over her bubble, the tags drawn as elements.
    const [first, second] = drawn;
    const name = walk(first).find((el) => el.className === "box-speaker");
    expect(name?.textContent).toBe("Ana");
    const text = walk(first).find((el) => el.className === "box-text");
    expect(text?.textContent).toBe("Are you up?");
    expect(text?.querySelectorAll("i").map((el) => el.textContent)).toEqual([
      "you",
    ]);
    const frame = walk(first).find((el) => el.className === "box-bubble-frame");
    expect(frame?.style.borderImageSource).toBe('url("media/chat/in.png")');
    expect(frame?.getAttribute("aria-hidden")).toBe("true");
    expect(first.style.alignItems).toBe("flex-start");
    expect(second.style.alignItems).toBe("flex-end");
    const outText = walk(second).find((el) => el.className === "box-text");
    expect(outText?.style.color).toBe("#ffffff");
    const outBubble = walk(second).find((el) => el.className === "box-bubble");
    expect(outBubble?.style.maxWidth).toBe(
      "min(100%, calc(240 * 100cqw / 960))",
    );
  });

  it("draws a bare line in a box with no bubbles, and holds a run that fits to the box's valign", () => {
    const { layer, area, lines } = mount();
    layer.update([4]);
    expect(area()?.getAttribute("data-box")).toBe("caption");
    expect(walk(lines()[0]).some((el) => el.className === "box-bubble")).toBe(
      false,
    );
    // bottom: no spacer; a run that fits sits at the bottom.
    expect(
      area()?.children.filter((el) => el.className === "box-spacer").length,
    ).toBe(0);
  });

  it("draws no shade for a box without one", () => {
    const { root, layer } = mount();
    layer.update([1]);
    expect(walk(root).some((el) => el.className === "box-shade")).toBe(false);
  });

  it("insets the lines' area by the box's padding, the shade over the whole box area", () => {
    const padded = usableBoxes({
      ...STAGE,
      boxes: {
        page: {
          x: 48,
          y: 27,
          width: 864,
          height: 486,
          padding: { left: 132, top: 13, right: 132, bottom: 27 },
          shade: 0.6,
        },
      },
    });
    const doc = new FakeDocument();
    const root = doc.createElement("div");
    createBoxLayer(
      root as unknown as HTMLElement,
      { ...STAGE, items: [line("n", "Dusk.", { box: "page" })] },
      padded,
    ).update([0]);
    const area = walk(root).find((el) => el.id === "text-box");
    expect(area?.style.left).toBe(`${(180 / 960) * 100}%`);
    expect(area?.style.top).toBe(`${(40 / 540) * 100}%`);
    expect(area?.style.width).toBe(`${(600 / 960) * 100}%`);
    expect(area?.style.height).toBe(`${(446 / 540) * 100}%`);
    const shade = walk(root).find((el) => el.className === "box-shade");
    expect(shade?.getAttribute("data-area")).toBe("box");
    expect(shade?.style.left).toBe(`${(48 / 960) * 100}%`);
    expect(shade?.style.top).toBe(`${(27 / 540) * 100}%`);
    expect(shade?.style.width).toBe(`${(864 / 960) * 100}%`);
    expect(shade?.style.height).toBe(`${(486 / 540) * 100}%`);
    expect(shade?.style.background).toBe("rgba(0, 0, 0, 0.6)");
    // The shade is under the lines: drawn first in the stage.
    const stage = walk(root).find((el) => el.className === "box-stage");
    expect(stage?.children.map((el) => el.className)).toEqual([
      "box-shade",
      "text-box",
    ]);
  });

  it("with shadeArea stage shades the whole stage, the lines still in the box's area", () => {
    const paged = usableBoxes({
      ...STAGE,
      boxes: {
        page: {
          x: 96,
          y: 54,
          width: 480,
          height: 270,
          shade: 0.5,
          shadeArea: "stage",
        },
      },
    });
    const doc = new FakeDocument();
    const root = doc.createElement("div");
    createBoxLayer(
      root as unknown as HTMLElement,
      { ...STAGE, items: [line("n", "Dusk.", { box: "page" })] },
      paged,
    ).update([0]);
    const shade = walk(root).find((el) => el.className === "box-shade");
    expect(shade?.getAttribute("data-area")).toBe("stage");
    expect([
      shade?.style.left,
      shade?.style.top,
      shade?.style.width,
      shade?.style.height,
    ]).toEqual(["0%", "0%", "100%", "100%"]);
    expect(shade?.style.background).toBe("rgba(0, 0, 0, 0.5)");
    const area = walk(root).find((el) => el.id === "text-box");
    expect(area?.style.left).toBe("10%");
    expect(area?.style.width).toBe("50%");
  });

  it("the h toggle hides the box and shows it again with its run", () => {
    const { root, layer } = mount();
    layer.update([1, 2]);
    layer.setHidden(true);
    expect(root.hidden).toBe(true);
    layer.setHidden(false);
    expect(root.hidden).toBe(false);
    layer.update([]);
    layer.setHidden(false);
    expect(root.hidden).toBe(true);
  });

  it("draws the lines and names in the shown language, each marked with its language", () => {
    const { layer, lines } = mount();
    const words = createGameWords(
      { language: "en" },
      {
        language: "de",
        items: { m1: { text: "Bist du wach?" } },
        speakers: { Ana: "Anna" },
      },
    );
    layer.update([1, 2], words);
    const [first, second] = lines();
    const text = walk(first).find((el) => el.className === "box-text");
    expect(text?.textContent).toBe("Bist du wach?");
    expect((text as unknown as { lang: string }).lang).toBe("de");
    const name = walk(first).find((el) => el.className === "box-speaker");
    expect(name?.textContent).toBe("Anna");
    // An untranslated line falls back to the base, marked so.
    const base = walk(second).find((el) => el.className === "box-text");
    expect(base?.textContent).toBe("Now I am.");
    expect((base as unknown as { lang: string }).lang).toBe("en");
  });

  it("a new language's pictures draw the bubbles from its files", () => {
    const { layer, lines } = mount();
    layer.update([1]);
    layer.setPictures((path) => `lang/de/${path}`);
    const frame = walk(lines()[0]).find(
      (el) => el.className === "box-bubble-frame",
    );
    expect(frame?.style.borderImageSource).toBe(
      'url("lang/de/media/chat/in.png")',
    );
  });

  it("names no speaker in a box with names off", () => {
    const quiet = usableBoxes({
      ...STAGE,
      boxes: { phone: { ...PHONE, names: false } },
    });
    const doc = new FakeDocument();
    const root = doc.createElement("div");
    createBoxLayer(
      root as unknown as HTMLElement,
      { ...STAGE, items: ITEMS },
      quiet,
    ).update([1]);
    expect(walk(root).some((el) => el.className === "box-speaker")).toBe(false);
  });
});
