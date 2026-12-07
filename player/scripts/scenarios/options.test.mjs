// options.mjs: the scenario runner's arguments, and the usage and refusals
// of run.mjs and verify-full.mjs as commands (both exit before any build,
// lock or browser).
import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  parseRunArgs,
  RUN_OPTIONS,
  RUN_USAGE,
  runOption,
  UsageError,
} from "./options.mjs";

const here = dirname(fileURLToPath(import.meta.url));

describe("parseRunArgs", () => {
  it("asks for the usage on --help or -h, whatever else is given", () => {
    for (const args of [["--help"], ["-h"], ["smoke", "--bogus", "-h"]]) {
      expect(parseRunArgs(args)).toEqual({ help: true });
    }
  });

  it("takes every option the runner gives or is given", () => {
    expect(
      parseRunArgs([
        "--engine",
        "all",
        "--smoke",
        "--jobs=2",
        "--webkit-jobs=5",
        "--child=a.scenario.mjs",
        "--part=1",
        '--folders={"demo":"/x=y"}',
        '--shapes=["a.scenario.mjs"]',
      ]),
    ).toEqual({
      help: false,
      engines: ["chrome", "webkit"],
      values: {
        jobs: "2",
        "webkit-jobs": "5",
        child: "a.scenario.mjs",
        part: "1",
        folders: '{"demo":"/x=y"}',
        shapes: '["a.scenario.mjs"]',
      },
      smoke: true,
      filters: [],
    });
    expect(parseRunArgs(["--webkit"]).engines).toEqual(["webkit"]);
    expect(parseRunArgs(["--engine=all"]).engines).toHaveLength(2);
    expect(parseRunArgs([], "webkit").engines).toEqual(["webkit"]);
  });

  it("takes the other arguments as filters", () => {
    expect(parseRunArgs(["branches", "--jobs=1", "map"])).toMatchObject({
      engines: ["chrome"],
      values: { jobs: "1" },
      smoke: false,
      filters: ["branches", "map"],
    });
  });

  it("refuses an option it does not know, naming it", () => {
    for (const arg of ["--bogus", "--bogus=1", "-x", "--skip-pytest"]) {
      expect(() => parseRunArgs(["smoke", arg])).toThrow(UsageError);
      expect(() => parseRunArgs(["smoke", arg])).toThrow(
        `run.mjs: unknown option ${arg}`,
      );
    }
  });

  it("refuses a flag with a value and a valued option without one", () => {
    expect(() => parseRunArgs(["--smoke=1"])).toThrow(/--smoke takes no value/);
    expect(() => parseRunArgs(["--jobs"])).toThrow(
      /--jobs needs a value, as --jobs=N/,
    );
    expect(() => parseRunArgs(["--engine=firefox"])).toThrow(UsageError);
  });
});

describe("runOption", () => {
  it("gives each option's spec, and the command's name in a refusal", () => {
    expect(runOption("--jobs=3")).toEqual({
      name: "--jobs",
      value: "3",
      spec: RUN_OPTIONS["--jobs"],
    });
    expect(() => runOption("--nope", "verify:full")).toThrow(
      "verify:full: unknown option --nope",
    );
  });
});

describe("RUN_USAGE", () => {
  it("lists every option but the runner's own", () => {
    for (const [name, spec] of Object.entries(RUN_OPTIONS)) {
      expect(RUN_USAGE.includes(`  ${name}`)).toBe(!spec.internal);
    }
  });
});

describe("the commands", () => {
  const node = (script, args) =>
    spawnSync(process.execPath, [join(here, script), ...args], {
      encoding: "utf8",
      timeout: 30000,
    });

  for (const script of ["run.mjs", "../verify-full.mjs"]) {
    it(`${script} prints its usage for --help and -h, running nothing`, () => {
      for (const flag of ["--help", "-h"]) {
        const done = node(script, ["smoke", flag]);
        expect(done.status).toBe(0);
        expect(done.stdout).toMatch(/^Usage: /);
        expect(done.stdout).toContain("--jobs=N");
        expect(done.stderr).toBe("");
      }
    });

    it(`${script} refuses a made-up option with exit 2`, () => {
      const done = node(script, ["smoke", "--made-up"]);
      expect(done.status).toBe(2);
      expect(done.stdout).toBe("");
      expect(done.stderr).toMatch(/unknown option --made-up/);
    });
  }
});
