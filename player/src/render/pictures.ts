// A game's pictures in the shown language (docs/plan.md Phase 61 item 6;
// docs/content-format.md, "Per-language pictures"). A language file's
// optional `files` maps a picture path the manifest uses (an image item's
// file, an animation frame, a video's poster or `lastFrame`) to the
// picture drawn in its place in that language, a file under
// `lang/<tag>/`. Every place that turns a manifest picture path into a
// `src` asks the shown language's resolver: the stage, the preloader and
// the branch map's bookmark stills. Pure.

import type { LanguageFile } from "../machine/types";
import { ownEntry } from "./gamewords";
import { mediaPathError } from "./manifest";

/** A manifest picture path to the path drawn in the shown language. */
export type PictureResolver = (path: string) => string;

/** The base language's resolver: every picture as the manifest names it. */
export const BASE_PICTURES: PictureResolver = (path) => path;

/**
 * The resolver of language file `file` (null: the base). A replacement is
 * used only when it is a usable media path under `lang/<tag>/`, the file's
 * own folder, as the validator requires; any other entry, and a path the
 * table lacks, draws the manifest's picture, so an entry of the wrong
 * shape falls back on its own as a string does.
 */
export function pictureResolver(file: LanguageFile | null): PictureResolver {
  const table = file?.files;
  if (file === null || typeof table !== "object" || table === null) {
    return BASE_PICTURES;
  }
  const folder = `lang/${file.language}/`;
  return (path) => {
    const replacement = ownEntry(table, path);
    return typeof replacement === "string" &&
      replacement.startsWith(folder) &&
      mediaPathError(replacement) === null
      ? replacement
      : path;
  };
}
