// Large pictures on choice rows (docs/plan.md Phase 63 item 12d; the
// pictures themselves are Phase 61 item 7, render/choice.ts). A pictured
// choice is laid out by the shape of its pictures, read from their natural
// sizes once they have loaded (the manifest gives no pixel size):
//
// - "rows": landscape pictures. One row per route as on a plain choice,
//   the picture between the number and the label, every frame as tall as
//   the window allows with all the rows still fitting (`rowsFrame`).
// - "columns": portrait and square pictures. The routes stand side by side,
//   each picture over its number and label, every frame as wide as the
//   window allows with all of them fitting (`columnsFrame`); when one line
//   of columns would make them smaller than two or more lines would (many
//   routes, a narrow window), they wrap onto balanced lines. A landscape
//   choice in a window too narrow to keep its labels beside the pictures (a
//   phone held upright) uses this layout too, so the label goes under.
//
// Every frame of a choice is one size, so labels line up; a picture whose
// shape differs from the frame's is drawn whole inside it (letterboxed). A
// picture smaller than its frame is scaled up to it, so a small picture
// (the converter's trimmed screen buttons can be 90 pixels wide) is drawn
// as large as the layout allows.
//
// Pure: the overlay measures the room and the rows' own parts and applies
// the sizes these return.

/** A picture's natural size, in pixels. */
export interface PictureSize {
  readonly width: number;
  readonly height: number;
}

export type PictureShape = "landscape" | "portrait" | "square";

/** Within 10% of square either way, a picture counts as square. */
const SQUARE_SLACK = 1.1;

/** A picture's shape from its natural size. */
export function pictureShape(size: PictureSize): PictureShape {
  const aspect = size.width / size.height;
  if (aspect > SQUARE_SLACK) return "landscape";
  if (aspect < 1 / SQUARE_SLACK) return "portrait";
  return "square";
}

export type ChoiceLayout = "rows" | "columns";

/**
 * Below this many pixels of room across, a landscape choice puts its labels
 * under the pictures ("columns"): beside them, the label and the picture
 * would each get too little.
 */
export const NARROW_ROOM = 480;

/** The frame's widest and narrowest shapes (width over height). */
const MAX_ASPECT = 2.4;
const MIN_ASPECT = 0.4;

/** The frame's shape when no picture of the layout's kind has loaded. */
const ROWS_ASPECT = 16 / 9;
const COLUMNS_ASPECT = 2 / 3;

/** A layout and its frames' shape (width over height). */
export interface LayoutChoice {
  readonly layout: ChoiceLayout;
  readonly aspect: number;
}

function usable(size: PictureSize | null): size is PictureSize {
  return size !== null && size.width > 0 && size.height > 0;
}

/**
 * The layout for a choice whose pictures have these natural sizes (null: no
 * picture, or one that failed to load, which has no say), with `roomWidth`
 * pixels across for the list. The shape most pictures have wins: columns
 * when portrait and square pictures outnumber landscape ones, rows
 * otherwise (a tie too, and a choice with no loaded picture, which draws
 * its frames empty). The frame takes the widest shape among the winners,
 * so the widest of them fills it and the rest are letterboxed. A landscape
 * choice under `NARROW_ROOM` across uses columns, keeping its shape.
 */
export function choiceLayout(
  sizes: readonly (PictureSize | null)[],
  roomWidth: number,
): LayoutChoice {
  const known = sizes.filter(usable);
  const wide = known.filter((size) => pictureShape(size) === "landscape");
  const upright = known.filter((size) => pictureShape(size) !== "landscape");
  const columns = upright.length > wide.length;
  const winners = columns ? upright : wide;
  const widest = Math.max(
    ...winners.map((size) => size.width / size.height),
    -Infinity,
  );
  const aspect =
    winners.length === 0
      ? columns
        ? COLUMNS_ASPECT
        : ROWS_ASPECT
      : Math.min(MAX_ASPECT, Math.max(MIN_ASPECT, widest));
  return {
    layout: columns || roomWidth < NARROW_ROOM ? "columns" : "rows",
    aspect,
  };
}

/** A frame's size in whole pixels. */
export interface FrameSize {
  readonly width: number;
  readonly height: number;
}

/** No frame is drawn shorter than this (rows) or narrower (columns). */
export const MIN_FRAME = 32;

/** What the rows layout has to fit, all in CSS pixels. */
export interface RowsRoom {
  /** The list's room at its largest: across and down, inside its padding. */
  readonly roomWidth: number;
  readonly roomHeight: number;
  /** The space between two rows. */
  readonly gap: number;
  /** Rows with a frame: the pictured routes. */
  readonly pictured: number;
  /** The other rows (plain routes, the return row): how many, how tall. */
  readonly plainCount: number;
  readonly plainHeight: number;
  /** A pictured row's height besides its frame (padding and border). */
  readonly rowChromeHeight: number;
  /** A row's width besides the frame and the label (number, gaps, seen). */
  readonly rowChromeWidth: number;
  /** The width a label keeps beside its picture. */
  readonly labelMin: number;
  /** The frame's shape, width over height. */
  readonly aspect: number;
}

/**
 * The rows layout's frame: as tall as the room's height shared among the
 * pictured rows allows, once the plain rows, the gaps and each row's own
 * padding are counted, and no wider than leaves `labelMin` for the label;
 * at least `MIN_FRAME` tall, where a list that still does not fit scrolls
 * as any long list does.
 */
export function rowsFrame(room: RowsRoom): FrameSize {
  const rows = room.pictured + room.plainCount;
  const forPictures =
    room.roomHeight -
    room.plainHeight -
    room.gap * Math.max(0, rows - 1) -
    room.pictured * room.rowChromeHeight;
  const byHeight = forPictures / Math.max(1, room.pictured);
  const byWidth =
    (room.roomWidth - room.rowChromeWidth - room.labelMin) / room.aspect;
  const height = Math.max(MIN_FRAME, Math.floor(Math.min(byHeight, byWidth)));
  return { width: Math.round(height * room.aspect), height };
}

/** What the columns layout has to fit, all in CSS pixels. */
export interface ColumnsRoom {
  /** The list's room at its largest: across and down, inside its padding. */
  readonly roomWidth: number;
  readonly roomHeight: number;
  /** The space between two columns, and between two lines of them. */
  readonly columnGap: number;
  readonly rowGap: number;
  /** The columns: one per route. */
  readonly cells: number;
  /** The height under the columns: the return row and its gap, if any. */
  readonly extraHeight: number;
  /** A column's width besides its frame (padding and border). */
  readonly cellChromeWidth: number;
  /**
   * The least width inside a column, for its number and label: a frame
   * narrower than this sits centred in a column this wide.
   */
  readonly cellMinWidth: number;
  /**
   * The width inside a column a label may take to wrap less, when the line
   * has room for it: a narrow frame then sits centred in a wider column, so
   * a long label does not grow down and shrink every picture.
   */
  readonly cellComfortWidth: number;
  /**
   * A column's height besides its frame: padding, border and the label
   * line under the picture, the tallest column's.
   */
  readonly cellChromeHeight: number;
  /** The frame's shape, width over height. */
  readonly aspect: number;
}

/** The columns layout's frame, and how its columns fall into lines. */
export interface ColumnsFrame extends FrameSize {
  /** Columns on a full line, and how many lines. */
  readonly perLine: number;
  readonly lines: number;
  /**
   * The width inside each column: the frame's, or more, up to
   * `cellComfortWidth` where the line has room, never under `cellMinWidth`.
   */
  readonly cellWidth: number;
}

/**
 * The columns layout's frame: for each number of lines, the columns split
 * as evenly as they go (`ceil(cells / lines)` on a full line), the frame is
 * as wide as both the room across and the room down allow; the most lines
 * that give the widest frame win, fewer lines on a tie. A split whose
 * columns at `cellMinWidth` would not fit across is never taken, so a label
 * always keeps its room. At least `MIN_FRAME` wide, where a list that still
 * does not fit scrolls.
 */
export function columnsFrame(room: ColumnsRoom): ColumnsFrame {
  const cells = Math.max(1, room.cells);
  let best: {
    width: number;
    byWidth: number;
    perLine: number;
    lines: number;
  } | null = null;
  for (let lines = 1; lines <= cells; lines += 1) {
    const perLine = Math.ceil(cells / lines);
    const used = Math.ceil(cells / perLine);
    if (used !== lines) continue; // the same split as fewer lines
    const narrowest =
      perLine * (room.cellMinWidth + room.cellChromeWidth) +
      room.columnGap * (perLine - 1);
    if (perLine > 1 && narrowest > room.roomWidth) continue;
    const byWidth =
      (room.roomWidth - room.columnGap * (perLine - 1)) / perLine -
      room.cellChromeWidth;
    const byHeight =
      ((room.roomHeight - room.extraHeight - room.rowGap * (lines - 1)) /
        lines -
        room.cellChromeHeight) *
      room.aspect;
    const width = Math.min(byWidth, byHeight);
    if (best === null || width > best.width + 0.5) {
      best = { width, byWidth, perLine, lines };
    }
  }
  const chosen = best ?? {
    width: MIN_FRAME,
    byWidth: MIN_FRAME,
    perLine: cells,
    lines: 1,
  };
  const width = Math.max(MIN_FRAME, Math.floor(chosen.width));
  const roomy = Math.min(Math.floor(chosen.byWidth), room.cellComfortWidth);
  return {
    width,
    height: Math.floor(width / room.aspect),
    perLine: chosen.perLine,
    lines: chosen.lines,
    cellWidth: Math.ceil(Math.max(width, roomy, room.cellMinWidth)),
  };
}

/**
 * Where Left or Right moves the row cursor in the columns layout: the
 * column before or after in reading order (`prev` / `next`), mirrored right
 * to left, where the first column is on the right. Null in the rows layout,
 * whose rows Up and Down walk.
 */
export function sidewaysStep(
  layout: ChoiceLayout | null,
  key: "left" | "right",
  rtl: boolean,
): "prev" | "next" | null {
  if (layout !== "columns") return null;
  return (key === "right") !== rtl ? "next" : "prev";
}
