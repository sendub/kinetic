// Large pictures on choice rows (docs/plan.md Phase 63 item 12d): the
// layout a choice's picture shapes call for and the frame each layout
// sizes for the room. The overlay (render/choice.ts) measures and applies;
// the screens are walked by the `choicelist` scenario.

import { describe, expect, it } from "vitest";
import {
  type ColumnsRoom,
  choiceLayout,
  columnsFrame,
  MIN_FRAME,
  NARROW_ROOM,
  pictureShape,
  type RowsRoom,
  rowsFrame,
  sidewaysStep,
} from "./choicelayout";

const wide = { width: 960, height: 540 };
const tall = { width: 360, height: 540 };
const square = { width: 500, height: 500 };
const ROOM = 1100; // across, at 1280 wide

describe("pictureShape", () => {
  it("reads landscape, portrait and square, square within 10%", () => {
    expect(pictureShape(wide)).toBe("landscape");
    expect(pictureShape(tall)).toBe("portrait");
    expect(pictureShape(square)).toBe("square");
    expect(pictureShape({ width: 105, height: 100 })).toBe("square");
    expect(pictureShape({ width: 100, height: 108 })).toBe("square");
    expect(pictureShape({ width: 120, height: 100 })).toBe("landscape");
    // The converter's small trimmed screen buttons read by shape alone.
    expect(pictureShape({ width: 91, height: 61 })).toBe("landscape");
  });
});

describe("choiceLayout (which layout a choice's pictures call for)", () => {
  it("landscape pictures make rows, the frame their widest shape", () => {
    expect(
      choiceLayout([wide, wide, { width: 800, height: 600 }], ROOM),
    ).toEqual({
      layout: "rows",
      aspect: 16 / 9,
    });
  });

  it("portrait pictures make columns, the frame their widest shape", () => {
    expect(choiceLayout([tall, { width: 300, height: 600 }], ROOM)).toEqual({
      layout: "columns",
      aspect: 2 / 3,
    });
  });

  it("square pictures make columns too", () => {
    expect(choiceLayout([square, square, square], ROOM)).toEqual({
      layout: "columns",
      aspect: 1,
    });
  });

  it("mixed shapes follow the most pictures; a tie keeps rows", () => {
    expect(choiceLayout([tall, tall, wide], ROOM).layout).toBe("columns");
    expect(choiceLayout([wide, wide, tall], ROOM).layout).toBe("rows");
    expect(choiceLayout([wide, tall], ROOM)).toEqual({
      layout: "rows",
      aspect: 16 / 9,
    });
    // Square sides with portrait.
    expect(choiceLayout([square, tall, wide], ROOM).layout).toBe("columns");
  });

  it("a failed picture and a plain route have no say; none loaded draws empty 16:9 rows", () => {
    expect(choiceLayout([null, tall, null], ROOM)).toEqual({
      layout: "columns",
      aspect: 2 / 3,
    });
    expect(choiceLayout([null, null], ROOM)).toEqual({
      layout: "rows",
      aspect: 16 / 9,
    });
    expect(choiceLayout([{ width: 0, height: 0 }, wide], ROOM).layout).toBe(
      "rows",
    );
  });

  it("clamps an extreme shape so the frame stays drawable", () => {
    expect(choiceLayout([{ width: 4000, height: 100 }], ROOM).aspect).toBe(2.4);
    expect(choiceLayout([{ width: 100, height: 4000 }], ROOM).aspect).toBe(0.4);
  });

  it("a landscape choice in a narrow window puts its labels under the pictures, keeping its shape", () => {
    expect(choiceLayout([wide, wide], NARROW_ROOM - 1)).toEqual({
      layout: "columns",
      aspect: 16 / 9,
    });
    expect(choiceLayout([wide, wide], NARROW_ROOM).layout).toBe("rows");
  });
});

/** Three landscape rows at 1280x720, roughly as measured. */
const rows: RowsRoom = {
  roomWidth: 1100,
  roomHeight: 560,
  gap: 7,
  pictured: 3,
  plainCount: 0,
  plainHeight: 0,
  rowChromeHeight: 16,
  rowChromeWidth: 90,
  labelMin: 160,
  aspect: 16 / 9,
};

describe("rowsFrame (landscape pictures as tall as every row allows)", () => {
  it("shares the room's height among the pictured rows, gaps and padding counted", () => {
    const frame = rowsFrame(rows);
    // (560 - 2 * 7 - 3 * 16) / 3 = 166
    expect(frame).toEqual({ height: 166, width: 295 });
    const used = 3 * (frame.height + 16) + 2 * 7;
    expect(used).toBeLessThanOrEqual(rows.roomHeight);
  });

  it("plain rows and the return row take their own height first", () => {
    const frame = rowsFrame({ ...rows, plainCount: 1, plainHeight: 46 });
    // (560 - 46 - 3 * 7 - 3 * 16) / 3 = 148.3
    expect(frame.height).toBe(148);
  });

  it("one or two rows grow until the label's room across stops them", () => {
    const frame = rowsFrame({ ...rows, pictured: 1 });
    // (1100 - 90 - 160) / (16 / 9) = 478.1, under the 544 the height allows
    expect(frame.height).toBe(478);
    expect(
      frame.width + rows.rowChromeWidth + rows.labelMin,
    ).toBeLessThanOrEqual(rows.roomWidth);
  });

  it("many rows in a short window stop at the floor and scroll", () => {
    const frame = rowsFrame({ ...rows, pictured: 9, roomHeight: 400 });
    expect(frame.height).toBe(MIN_FRAME);
  });
});

/** Portrait columns at 1280x720, roughly as measured. */
const columns: ColumnsRoom = {
  roomWidth: 1100,
  roomHeight: 560,
  columnGap: 16,
  rowGap: 7,
  cells: 3,
  extraHeight: 0,
  cellChromeWidth: 22,
  cellMinWidth: 100,
  cellComfortWidth: 200,
  cellChromeHeight: 70,
  aspect: 2 / 3,
};

describe("columnsFrame (portrait pictures as wide as all of them allow)", () => {
  it("a few columns stand on one line, as wide as the room's height allows", () => {
    const frame = columnsFrame(columns);
    // Down: (560 - 70) * 2/3 = 326.7; across: (1100 - 32) / 3 - 22 = 334
    expect(frame).toEqual({
      width: 326,
      height: 489,
      perLine: 3,
      lines: 1,
      cellWidth: 326,
    });
  });

  it("the return row under them takes its height first", () => {
    const frame = columnsFrame({ ...columns, extraHeight: 53 });
    expect(frame.width).toBe(291); // (560 - 53 - 70) * 2/3
  });

  it("many columns wrap onto balanced lines when that makes them larger", () => {
    const frame = columnsFrame({ ...columns, cells: 9 });
    // One line of 9 would leave no label its 100 px; two lines of 5:
    // (1100 - 64) / 5 - 22 = 185 across, (276.5 - 70) * 2/3 = 137.7 down.
    expect(frame.lines).toBe(2);
    expect(frame.perLine).toBe(5);
    expect(frame.width).toBe(137);
  });

  it("a portrait phone wraps the columns onto balanced lines", () => {
    const frame = columnsFrame({
      ...columns,
      roomWidth: 300,
      roomHeight: 640,
      cells: 3,
      columnGap: 10,
    });
    // One line: (300 - 20) / 3 - 22 = 71.3; two lines of two: (300 - 10) /
    // 2 - 22 = 123, down (316.5 - 70) * 2/3 = 164.3: 123 wins over three
    // lines' (300 - 22) = 278 across and (208.7 - 70) * 2/3 = 92.4 down.
    expect(frame).toEqual({
      width: 123,
      height: 184,
      perLine: 2,
      lines: 2,
      cellWidth: 123,
    });
  });

  it("keeps each label its room: a narrow frame sits in a column as wide as the line allows, up to the comfort width", () => {
    // Eight portrait routes at 960x540 with a long label: one line of eight
    // columns at 100 px would not fit across; two lines of four leave
    // ((370 - 7) / 2 - 105) * 2/3 = 51 down, while each column may be
    // (860 - 39) / 4 - 20 = 185 across: the label takes that, under 200.
    const frame = columnsFrame({
      ...columns,
      roomWidth: 860,
      roomHeight: 370,
      columnGap: 13,
      cells: 8,
      cellChromeWidth: 20,
      cellMinWidth: 120,
      cellChromeHeight: 105,
    });
    expect(frame).toEqual({
      width: 51,
      height: 76,
      perLine: 4,
      lines: 2,
      cellWidth: 185,
    });
  });

  it("a landscape choice stacked in a narrow window takes one picture a line", () => {
    const frame = columnsFrame({
      ...columns,
      roomWidth: 300,
      roomHeight: 640,
      cells: 2,
      aspect: 16 / 9,
    });
    expect(frame.perLine).toBe(1);
    expect(frame.width).toBe(278);
  });

  it("never draws a frame under the floor", () => {
    const frame = columnsFrame({ ...columns, roomHeight: 60 });
    expect(frame.width).toBe(MIN_FRAME);
  });
});

describe("sidewaysStep (Left and Right across columns)", () => {
  it("moves to the column on that side, mirrored right to left", () => {
    expect(sidewaysStep("columns", "right", false)).toBe("next");
    expect(sidewaysStep("columns", "left", false)).toBe("prev");
    expect(sidewaysStep("columns", "right", true)).toBe("prev");
    expect(sidewaysStep("columns", "left", true)).toBe("next");
  });

  it("does nothing on rows or before a layout is drawn", () => {
    expect(sidewaysStep("rows", "right", false)).toBeNull();
    expect(sidewaysStep(null, "left", false)).toBeNull();
  });
});
