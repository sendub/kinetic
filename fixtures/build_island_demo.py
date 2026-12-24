#!/usr/bin/env python3
"""Convert fixtures/island_demo, a small free-roam Ren'Py game, and
assemble fixtures/island-demo, the folder to play.

Usage (from the repo root, once `npm run build` in player/ has made the
player and `kinetic setup` has installed the media tools):

    .venv/bin/python fixtures/build_island_demo.py [--out DIR]

`--out` (default fixtures/island-demo, gitignored) is replaced; a folder
that holds anything but a build of a game (no index.html and
manifest.json) is refused. Open its index.html to play. The build runs
the commands an author would, stopping at the first that fails: `kinetic
extract` with the hints file beside the game
(fixtures/island_demo/hints.json), `kinetic validate --strict`, then
`kinetic assemble`. It ends with where the script's lines went.

fixtures/island_demo/EXPECTED.md says how the game unfolds;
converter/tests/test_island_demo.py holds the conversion to
converter/tests/data/island_demo.manifest.json.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent
REPO_ROOT = FIXTURES.parent
GAME = FIXTURES / "island_demo"
OUT_DIR = FIXTURES / "island-demo"

# The summary's lines on the free-roam part.
SHOWN = ("walk: ", "coverage: ", "screen hubs: ", "story days: ")


def kinetic(*args: str) -> str:
    """Run one `kinetic` command; its output, or exit with it."""
    proc = subprocess.run(
        [sys.executable, "-m", "kinetic_extract.kinetic_cli", *args],
        cwd=REPO_ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.exit(f"kinetic {args[0]} failed (exit {proc.returncode}):\n"
                 f"{proc.stdout}{proc.stderr}")
    return proc.stdout + proc.stderr


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Convert the free-roam demo and assemble it to play.")
    parser.add_argument("--out", type=Path, default=OUT_DIR,
                        help=f"folder to replace (default: {OUT_DIR})")
    out = parser.parse_args().out.resolve()
    if out.exists() and not out.is_dir():
        sys.exit(f"{out}: not a folder")
    if out.is_dir() and any(out.iterdir()) and not all(
            (out / name).is_file() for name in ("index.html",
                                                "manifest.json")):
        sys.exit(f"{out}: holds something other than a built game; "
                 "not replacing it")
    with tempfile.TemporaryDirectory() as scratch:
        content = Path(scratch) / "content"
        summary = kinetic("extract", str(GAME), str(content),
                          "--hints", str(GAME / "hints.json"))
        kinetic("validate", str(content), "--strict")
        kinetic("assemble", str(content), str(out), "--force")
    for text in summary.splitlines():
        if text.startswith(SHOWN):
            print(text)
    print(f"built {out / 'index.html'}")


if __name__ == "__main__":
    main()
