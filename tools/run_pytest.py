#!/usr/bin/env python3
"""Run the Python tests in two halves (docs/plan.md Phase 62 item 2).

Usage (from anywhere in the checkout):

    .venv/bin/python tools/run_pytest.py [--half rest|browser] [PYTEST ARGS...]

It waits until more than 20% of memory is free (macOS: what
`memory_pressure` reports; elsewhere MemAvailable in /proc/meminfo, or no
wait with a note when neither can be read), saying so every 10 s. Then it
runs pytest twice with TMPDIR and MAC_CHROMIUM_TMPDIR set to
.tmp/chrome-tmp (pytest's own tmp_path folders stay in the caller's
temporary folder, PYTEST_DEBUG_TEMPROOT): the tests without the `browser` marker at `-n auto`,
then the modules that start a browser (`-m browser`, which
tools/test_browser_marker.py keeps true) at `-n 4`. Other arguments go to
both halves, after the script's own, so a `-n` given there wins; a `-m`
given there narrows both halves' filters. With no test paths among them
it runs converter/ and tools/. It prints each half's time and exit
status. `--half rest` or `--half browser` runs that half alone (Phase 62
item 9c: `npm run verify:full` runs the rest at `-n 2` beside the
scenarios, then the browser half).

Both halves run even when the first fails. A half that selects no test
(pytest's 5) counts as passed unless both do (one half alone: 5 when it
selects none). Exit status: 0 both passed, otherwise the higher of the
two halves' statuses; 130 when interrupted; 2 bad arguments.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
from functools import partial
from collections.abc import Callable, Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "converter") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "converter"))
from kinetic_extract.version import add_version_option  # noqa: E402

PROG = "run_pytest.py"
CHROME_TMP = REPO_ROOT / ".tmp" / "chrome-tmp"
DEFAULT_PATHS = (REPO_ROOT / "converter", REPO_ROOT / "tools")
FREE_FLOOR = 20.0
WAIT_SECONDS = 10
NO_TESTS = 5
# pytest's root for tmp_path (its reference, "Environment variables").
TEMPROOT_ENV = "PYTEST_DEBUG_TEMPROOT"
# Each half: its --half name, its marker filter and its worker count.
HALVES = (("rest", "not browser", "auto"), ("browser", "browser", "4"))
# pytest options whose value is the next argument (so it is no test path).
VALUE_OPTIONS = frozenset({
    "-k", "-m", "-n", "-p", "-o", "-c", "-W", "-r", "--maxfail",
    "--deselect", "--ignore", "--ignore-glob", "--rootdir", "--basetemp",
    "--confcutdir", "--junitxml", "--junit-xml", "--durations",
    "--dist", "--maxprocesses", "--tb", "--capture", "--import-mode",
    "--log-level", "--override-ini", "--config-file"})
MEMORY_LINE = re.compile(r"System-wide memory free percentage:\s*(\d+)%")

Runner = Callable[[list[str], dict[str, str]], int]


def macos_free_percent() -> float | None:
    """Free memory as `memory_pressure` reports it, else None."""
    try:
        proc = subprocess.run(["memory_pressure"], capture_output=True,
                              text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    found = MEMORY_LINE.findall(proc.stdout)
    return float(found[-1]) if found else None


def meminfo_free_percent(path: Path = Path("/proc/meminfo")) -> float | None:
    """MemAvailable over MemTotal from /proc/meminfo, else None."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    fields = dict(re.findall(r"^(\w+):\s+(\d+)", text, re.MULTILINE))
    total, available = fields.get("MemTotal"), fields.get("MemAvailable")
    if not total or available is None or int(total) == 0:
        return None
    return 100.0 * int(available) / int(total)


def free_percent() -> float | None:
    """This machine's free memory in percent, else None."""
    if sys.platform == "darwin":
        found = macos_free_percent()
        if found is not None:
            return found
    return meminfo_free_percent()


def wait_for_memory(read: Callable[[], float | None],
                    sleep: Callable[[float], None],
                    say: Callable[[str], None]) -> None:
    """Return once more than FREE_FLOOR percent is free, saying every
    WAIT_SECONDS what it waits for; at once, with a note, when free
    memory cannot be read."""
    free = read()
    if free is None:
        say(f"{PROG}: free memory unknown; not waiting for it")
        return
    while free is not None and free <= FREE_FLOOR:
        say(f"{PROG}: {free:.0f}% of memory free; waiting for more than "
            f"{FREE_FLOOR:.0f}%")
        sleep(WAIT_SECONDS)
        free = read()


def has_paths(args: Sequence[str]) -> bool:
    """Whether the pytest arguments name a test path (an existing file or
    folder, a node id's file)."""
    previous = ""
    for arg in args:
        if not arg.startswith("-") and previous not in VALUE_OPTIONS \
                and Path(arg.split("::")[0]).exists():
            return True
        previous = arg
    return False


def split_marker(args: Sequence[str]) -> tuple[str | None, list[str]]:
    """The caller's `-m` expression (the last one, as pytest takes it)
    and the arguments without it."""
    expression, rest = None, []
    items = iter(args)
    for arg in items:
        if arg == "-m":
            expression = next(items, "")
        elif arg.startswith("-m") and not arg.startswith("--"):
            expression = arg[2:]
        else:
            rest.append(arg)
    return expression, rest


def chosen_halves(half: str | None) -> tuple[tuple[str, str, str], ...]:
    """The halves `--half` names (both when None), in their order."""
    return tuple(h for h in HALVES if half in (None, h[0]))


def half_commands(args: Sequence[str], half: str | None = None
                  ) -> list[list[str]]:
    """The pytest command lines for `args`, one per half run."""
    expression, rest = split_marker(args)
    if not has_paths(rest):
        rest = [*rest, *(str(p) for p in DEFAULT_PATHS)]
    commands = []
    for _name, marker, workers in chosen_halves(half):
        if expression:
            marker = f"({marker}) and ({expression})"
        commands.append([sys.executable, "-m", "pytest", "-m", marker,
                         "-n", workers, *rest])
    return commands


def child_env(base: dict[str, str]) -> dict[str, str]:
    """`base` with TMPDIR and MAC_CHROMIUM_TMPDIR at .tmp/chrome-tmp,
    which is made, and pytest's own temporary folders (tmp_path) kept
    where they were, outside the checkout: tools/test_build_wheel.py runs
    the installed wheel where no node_modules above can serve it."""
    CHROME_TMP.mkdir(parents=True, exist_ok=True)
    return {**base, "TMPDIR": str(CHROME_TMP),
            "MAC_CHROMIUM_TMPDIR": str(CHROME_TMP),
            TEMPROOT_ENV: base.get(TEMPROOT_ENV) or tempfile.gettempdir()}


def overall_status(statuses: Sequence[int]) -> int:
    """0 when each half passed or selected nothing (but not both
    nothing), else the highest status."""
    if all(s == NO_TESTS for s in statuses):
        return NO_TESTS
    counted = [0 if s == NO_TESTS else s for s in statuses]
    return max(counted)


def subprocess_runner(command: list[str], env: dict[str, str]) -> int:
    return subprocess.run(command, env=env).returncode


def run(args: Sequence[str], half: str | None = None,
        runner: Runner = subprocess_runner,
        read_free: Callable[[], float | None] = free_percent,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        say: Callable[[str], None] = partial(print, flush=True)) -> int:
    """Wait for memory, run both halves (or the one `half` names), report
    them; the exit status."""
    wait_for_memory(read_free, sleep, say)
    env = child_env(dict(os.environ))
    statuses, lines = [], []
    for (_name, marker, workers), command in zip(
            chosen_halves(half), half_commands(args, half)):
        say(f"{PROG}: -m \"{marker}\" -n {workers}")
        start = clock()
        status = runner(command, env)
        minutes, seconds = divmod(round(clock() - start), 60)
        statuses.append(status)
        lines.append(f"{PROG}: -m \"{marker}\": exit {status} in "
                     f"{minutes} min {seconds} s")
    for line in lines:
        say(line)
    return overall_status(statuses)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog=PROG, allow_abbrev=False,
        description="Run pytest's tests without browsers at -n auto, then "
                    "the browser set at -n 4, once more than 20% of memory "
                    "is free. Other arguments go to pytest.")
    add_version_option(parser)
    parser.add_argument("--half", choices=[h[0] for h in HALVES],
                        help="run only this half: the tests without "
                             "browsers or the browser set")
    known, rest = parser.parse_known_args(argv)
    try:
        return run(rest, half=known.half)
    except KeyboardInterrupt:
        print(f"{PROG}: interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
