// The stored form of what Play all routes is following (docs/plan.md Phase
// 69 item 2; machine/types.ts `FollowRecord`): the same record keyed by ids,
// as the rest of `SavedContext` is. `mapFollowing` converts it either way
// (storage/ids.ts gives the lookups) and drops each piece naming something
// the manifest lacks; `sanitizeFollowing` reads a stored one defensively.
// Pure: no DOM, no storage.

interface Frame<D, R> {
  readonly decision: D;
  readonly route: R;
}

interface Choice<D, R> extends Frame<D, R> {
  readonly first: number;
  readonly since: number;
  readonly done?: true;
  readonly again?: true;
}

/** The marks of a choice's record, or of a stored one. */
function marks(at: { readonly done?: unknown; readonly again?: unknown }): {
  done?: true;
  again?: true;
} {
  return {
    ...(at.done === true ? { done: true } : {}),
    ...(at.again === true ? { again: true } : {}),
  };
}

interface Run<I> {
  readonly from: I;
  readonly to: I;
  readonly turn: number;
}

interface Detour<I, D, R> extends Frame<D, R> {
  readonly since: number;
  readonly reading: number;
  readonly entered?: true;
  readonly exit?: I;
  readonly picks: readonly Frame<D, R>[];
  readonly at: I;
  readonly stack: readonly Frame<D, R>[];
}

interface Exit<I, D, R> extends Frame<D, R> {
  readonly index: I;
  readonly offer?: D;
  readonly stack: readonly Frame<D, R>[];
  readonly picks: readonly Frame<D, R>[];
}

interface Jump<I, D, R> {
  readonly from: I;
  readonly to: I;
  readonly reading: number;
  readonly picks: readonly Frame<D, R>[];
  readonly detours: readonly Detour<I, D, R>[];
}

interface Parked<I, D, R> {
  readonly at: I;
  readonly picks?: readonly Frame<D, R>[];
}

/** `FollowRecord` with items `I`, decisions `D` and routes `R`. */
export interface Following<I, D, R> {
  readonly turn: number;
  readonly reading: number;
  readonly choices: readonly Choice<D, R>[];
  readonly reads: readonly Run<I>[];
  readonly detours: readonly Detour<I, D, R>[];
  readonly exits: readonly Exit<I, D, R>[];
  readonly jumps: readonly Jump<I, D, R>[];
  readonly over?: I;
  readonly asked?: Frame<D, R>;
  readonly parked?: Parked<I, D, R>;
}

/** By ids; null where the machine's form has -1, for no item or no pick. */
export type SavedFollowing = Following<string | null, string, string | null>;

/** The lookups a conversion makes; undefined for what is not known. */
export interface FollowingLookup<I, D, R, J, E, S> {
  item(item: I): J | undefined;
  decision(decision: D): E | undefined;
  route(decision: D, route: R): S | undefined;
}

export function mapFollowing<I, D, R, J, E, S>(
  record: Following<I, D, R>,
  to: FollowingLookup<I, D, R, J, E, S>,
): Following<J, E, S> {
  /** `list` by `one`; the entries it does not know are left out. */
  const known = <A, B>(list: readonly A[], one: (a: A) => B | undefined): B[] =>
    list.map(one).filter((b): b is B => b !== undefined);
  /** As `known`, but undefined where one entry is not known. */
  const whole = <A, B>(
    list: readonly A[],
    one: (a: A) => B | undefined,
  ): B[] | undefined => {
    const found = known(list, one);
    return found.length === list.length ? found : undefined;
  };
  const frame = (at: Frame<D, R>): Frame<E, S> | undefined => {
    const decision = to.decision(at.decision);
    const route = to.route(at.decision, at.route);
    return decision === undefined || route === undefined
      ? undefined
      : { decision, route };
  };
  const detour = (at: Detour<I, D, R>): Detour<J, E, S> | undefined => {
    const own = frame(at);
    const from = to.item(at.at);
    const exit = at.exit === undefined ? undefined : to.item(at.exit);
    const picks = whole(at.picks, frame);
    const stack = whole(at.stack, frame);
    if (own === undefined || from === undefined) return undefined;
    if (picks === undefined || stack === undefined) return undefined;
    if (at.exit !== undefined && exit === undefined) return undefined;
    return {
      ...own,
      since: at.since,
      reading: at.reading,
      ...(at.entered === true ? { entered: true } : {}),
      ...(exit === undefined ? {} : { exit }),
      picks,
      at: from,
      stack,
    };
  };
  const mapParked = (
    was: Parked<I, D, R> | undefined,
  ): Parked<J, E, S> | undefined => {
    const at = was === undefined ? undefined : to.item(was.at);
    if (was === undefined || at === undefined) return undefined;
    const picks = was.picks && whole(was.picks, frame);
    return { at, ...(picks === undefined ? {} : { picks }) };
  };
  const over = record.over === undefined ? undefined : to.item(record.over);
  const asked = record.asked === undefined ? undefined : frame(record.asked);
  const parked = mapParked(record.parked);
  return {
    turn: record.turn,
    reading: record.reading,
    choices: known(record.choices, (at) => {
      const own = frame(at);
      if (own === undefined) return undefined;
      const { first, since } = at;
      return { ...own, first, since, ...marks(at) };
    }),
    reads: known(record.reads, (run) => {
      const from = to.item(run.from);
      const last = to.item(run.to);
      return from === undefined || last === undefined
        ? undefined
        : { from, to: last, turn: run.turn };
    }),
    detours: known(record.detours, detour),
    exits: known(record.exits, (at) => {
      const own = frame(at);
      const index = to.item(at.index);
      const offer = at.offer === undefined ? undefined : to.decision(at.offer);
      const picks = whole(at.picks, frame);
      const stack = whole(at.stack, frame);
      if (own === undefined || index === undefined) return undefined;
      if (picks === undefined || stack === undefined) return undefined;
      if (at.offer !== undefined && offer === undefined) return undefined;
      const offered = offer === undefined ? {} : { offer };
      return { ...own, index, ...offered, stack, picks };
    }),
    jumps: known(record.jumps, (at) => {
      const from = to.item(at.from);
      const next = to.item(at.to);
      const picks = whole(at.picks, frame);
      const detours = whole(at.detours, detour);
      if (from === undefined || next === undefined) return undefined;
      if (picks === undefined || detours === undefined) return undefined;
      return { from, to: next, reading: at.reading, picks, detours };
    }),
    ...(over === undefined ? {} : { over }),
    ...(asked === undefined ? {} : { asked }),
    ...(parked === undefined ? {} : { parked }),
  };
}

type Raw = Record<string, unknown>;

/**
 * A stored record read back, a fresh copy; undefined where it is none. A
 * malformed piece is dropped, as in `sanitizeContext`.
 */
export function sanitizeFollowing(raw: unknown): SavedFollowing | undefined {
  const object = (value: unknown): Raw | undefined =>
    typeof value === "object" && value !== null ? (value as Raw) : undefined;
  const isText = (value: unknown): value is string => typeof value === "string";
  const isTurn = (value: unknown): value is number =>
    typeof value === "number" && Number.isInteger(value) && value >= 0;
  const list = <T>(value: unknown, one: (at: Raw) => T | undefined): T[] =>
    (Array.isArray(value) ? value : []).flatMap((entry) => {
      const at = object(entry);
      const found = at === undefined ? undefined : one(at);
      return found === undefined ? [] : [found];
    });
  const every = <T>(
    value: unknown,
    one: (at: Raw) => T | undefined,
  ): T[] | undefined => {
    if (!Array.isArray(value)) return undefined;
    const found = list(value, one);
    return found.length === value.length ? found : undefined;
  };
  const frame = ({ decision, route }: Raw) =>
    isText(decision) && (isText(route) || route === null)
      ? { decision, route }
      : undefined;
  const detour = (at: Raw) => {
    const own = frame(at);
    const picks = every(at.picks, frame);
    const stack = every(at.stack, frame);
    if (own === undefined || picks === undefined || stack === undefined)
      return undefined;
    const { since, reading, exit } = at;
    if (!isTurn(since) || !isTurn(reading) || !isText(at.at)) return undefined;
    return {
      ...own,
      since,
      reading,
      ...(at.entered === true ? { entered: true as const } : {}),
      ...(isText(exit) || exit === null ? { exit } : {}),
      picks,
      at: at.at,
      stack,
    };
  };
  const source = object(raw);
  if (source === undefined) return undefined;
  const { turn, reading, over } = source;
  if (!isTurn(turn) || !isTurn(reading)) return undefined;
  const last = object(source.asked);
  const asked = last === undefined ? undefined : frame(last);
  const parked = object(source.parked);
  const inForce = every(parked?.picks, frame);
  return {
    turn,
    reading,
    choices: list(source.choices, (at) => {
      const own = frame(at);
      const { first, since } = at;
      if (own === undefined || !isTurn(first) || !isTurn(since))
        return undefined;
      return { ...own, first, since, ...marks(at) };
    }),
    reads: list(source.reads, ({ from, to, turn: at }) =>
      isText(from) && isText(to) && isTurn(at)
        ? { from, to, turn: at }
        : undefined,
    ),
    detours: list(source.detours, detour),
    exits: list(source.exits, (at) => {
      const own = frame(at);
      const picks = every(at.picks, frame);
      const stack = every(at.stack, frame);
      const { index, offer } = at;
      if (own === undefined || picks === undefined || stack === undefined)
        return undefined;
      if (!isText(index)) return undefined;
      return {
        ...own,
        index,
        ...(isText(offer) ? { offer } : {}),
        stack,
        picks,
      };
    }),
    jumps: list(source.jumps, (at) => {
      const picks = every(at.picks, frame);
      const detours = every(at.detours, detour);
      const { from, to, reading: other } = at;
      if (picks === undefined || detours === undefined) return undefined;
      if (!isText(from) || !isText(to) || !isTurn(other)) return undefined;
      return { from, to, reading: other, picks, detours };
    }),
    ...(isText(over) ? { over } : {}),
    ...(asked === undefined ? {} : { asked }),
    ...(isText(parked?.at)
      ? {
          parked: {
            at: parked.at,
            ...(inForce === undefined ? {} : { picks: inForce }),
          },
        }
      : {}),
  };
}
