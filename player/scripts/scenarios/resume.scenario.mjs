// The resume matrix (docs/plan.md Phase 61, item 1; the table and its
// runner are scripts/testing/resume.mjs, whose header says how to add a
// row). One part per row, each on a matrix folder of its own built from
// the demo's files: for Play all routes off and then on, the row reads to
// its state, records the screen and the state record saved there,
// reloads and compares, then closes the game and opens it again with that
// record (openGame's `savedState`, the same profile) and compares again.
// A state that is not kept (an open Esc screen or branch map, auto-forward,
// a video's place in its clip) says so in its check, with what comes back
// instead.

import { join } from "node:path";
import {
  buildResumeFolder,
  RESUME_ROWS,
  runResumeRow,
} from "../testing/resume.mjs";
import { demoDir, engine, scenarioRoot } from "./harness.mjs";

export const title =
  "resume matrix: each kind of screen after a reload and after a reopen with its saved state, Play all routes off and on";

export const parts = RESUME_ROWS.map((row) => {
  const part = async ({ check }) => {
    const folder = buildResumeFolder(
      demoDir,
      join(scenarioRoot, `resume-${row.name}`),
    );
    // A column that throws is one FAIL; the other column still runs.
    for (const on of [false, true]) {
      const column = on ? "on" : "off";
      try {
        await runResumeRow(row, {
          folder,
          on,
          engine,
          profile: join(
            scenarioRoot,
            "profiles",
            `resume-${row.name}-${column}`,
          ),
          check,
        });
      } catch (error) {
        check(
          `${row.name}, Play all routes ${column}: completed`,
          false,
          String(error?.stack ?? error),
        );
      }
    }
  };
  Object.defineProperty(part, "name", { value: row.name });
  return part;
});
