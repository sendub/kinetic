"""Tests for tools/run_pytest.py (docs/plan.md Phase 62 item 2), with a
fake pytest and a fake memory reading. Run with:

    .venv/bin/pytest tools/test_run_pytest.py -q
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import run_pytest  # noqa: E402

DEFAULTS = [str(REPO_ROOT / "converter"), str(REPO_ROOT / "tools")]


class Fake:
    """A pytest that records its command lines and environments and
    answers with the given statuses; a clock each run moves on."""

    def __init__(self, *statuses: int, seconds: float = 75.0) -> None:
        self.statuses = list(statuses)
        self.seconds = seconds
        self.now = 0.0
        self.commands: list[list[str]] = []
        self.envs: list[dict[str, str]] = []
        self.said: list[str] = []
        self.slept: list[float] = []

    def runner(self, command: list[str], env: dict[str, str]) -> int:
        self.commands.append(command)
        self.envs.append(env)
        self.now += self.seconds
        return self.statuses.pop(0)

    def run(self, args: list[str], free: list[float | None] | None = None,
            half: str | None = None) -> int:
        readings = iter(free or [80.0])
        return run_pytest.run(
            args, half=half, runner=self.runner, read_free=lambda: next(readings),
            sleep=self.slept.append, clock=lambda: self.now,
            say=self.said.append)

    def pytest_args(self) -> list[list[str]]:
        return [c[3:] for c in self.commands]


def test_the_rest_runs_first_at_auto_then_the_browser_set_at_four() -> None:
    fake = Fake(0, 0)
    assert fake.run([]) == 0
    assert [c[:3] for c in fake.commands] == [
        [sys.executable, "-m", "pytest"]] * 2
    assert fake.pytest_args() == [
        ["-m", "not browser", "-n", "auto", *DEFAULTS],
        ["-m", "browser", "-n", "4", *DEFAULTS]]


def test_both_halves_get_the_chrome_tmp_folder(monkeypatch,
                                                tmp_path) -> None:
    folder = tmp_path / ".tmp" / "chrome-tmp"
    monkeypatch.setattr(run_pytest, "CHROME_TMP", folder)
    monkeypatch.setenv("KEPT", "yes")
    (tmp_path / "callers").mkdir()
    monkeypatch.setenv("TMPDIR", str(tmp_path / "callers"))
    monkeypatch.delenv("PYTEST_DEBUG_TEMPROOT", raising=False)
    monkeypatch.setattr(run_pytest.tempfile, "tempdir", None)
    fake = Fake(0, 0)
    fake.run([])
    assert folder.is_dir()
    for env in fake.envs:
        assert env["TMPDIR"] == env["MAC_CHROMIUM_TMPDIR"] == str(folder)
        assert env["KEPT"] == "yes"
        # pytest's tmp_path stays in the caller's temporary folder.
        assert env["PYTEST_DEBUG_TEMPROOT"] == str(tmp_path / "callers")


def test_a_callers_pytest_temproot_is_kept(monkeypatch) -> None:
    monkeypatch.setenv("PYTEST_DEBUG_TEMPROOT", "/somewhere")
    fake = Fake(0, 0)
    fake.run([])
    assert [e["PYTEST_DEBUG_TEMPROOT"] for e in fake.envs] == \
        ["/somewhere"] * 2


def test_each_halfs_time_and_status_is_printed() -> None:
    fake = Fake(0, 1, seconds=75.4)
    fake.run([])
    assert fake.said[-2:] == [
        'run_pytest.py: -m "not browser": exit 0 in 1 min 15 s',
        'run_pytest.py: -m "browser": exit 1 in 1 min 15 s']


@pytest.mark.parametrize(("statuses", "expected"), [
    ((0, 0), 0), ((1, 0), 1), ((0, 1), 1), ((1, 2), 2), ((4, 1), 4),
    ((5, 0), 0), ((0, 5), 0), ((5, 1), 1), ((5, 5), 5)])
def test_the_exit_status_is_the_worse_half(statuses, expected) -> None:
    fake = Fake(*statuses)
    assert fake.run([]) == expected
    # The second half runs even when the first failed.
    assert len(fake.commands) == 2


def test_other_arguments_go_to_both_halves_after_the_scripts() -> None:
    fake = Fake(0, 0)
    fake.run(["-k", "tools", "-x", "-n", "2", "tools/test_run_pytest.py"])
    assert fake.pytest_args() == [
        ["-m", "not browser", "-n", "auto", "-k", "tools", "-x", "-n", "2",
         "tools/test_run_pytest.py"],
        ["-m", "browser", "-n", "4", "-k", "tools", "-x", "-n", "2",
         "tools/test_run_pytest.py"]]


def test_a_node_id_is_a_path_too(monkeypatch) -> None:
    monkeypatch.chdir(REPO_ROOT)
    fake = Fake(0, 0)
    fake.run(["tools/test_run_pytest.py::test_a_node_id_is_a_path_too"])
    assert fake.pytest_args()[0][-1].startswith("tools/")
    assert not set(DEFAULTS) & set(fake.pytest_args()[0])


def test_an_options_value_is_no_path(monkeypatch) -> None:
    monkeypatch.chdir(REPO_ROOT)
    fake = Fake(0, 0)
    fake.run(["--ignore", "tools", "-q"])
    assert fake.pytest_args()[0] == [
        "-m", "not browser", "-n", "auto", "--ignore", "tools", "-q",
        *DEFAULTS]


@pytest.mark.parametrize("given", [["-m", "slow"], ["-mslow"]])
def test_a_marker_filter_narrows_both_halves(given) -> None:
    fake = Fake(0, 5)
    assert fake.run([*given, "-q"]) == 0
    assert fake.pytest_args() == [
        ["-m", "(not browser) and (slow)", "-n", "auto", "-q", *DEFAULTS],
        ["-m", "(browser) and (slow)", "-n", "4", "-q", *DEFAULTS]]


@pytest.mark.parametrize(("half", "marker", "workers"), [
    ("rest", "not browser", "auto"), ("browser", "browser", "4")])
def test_one_half_runs_alone(half, marker, workers) -> None:
    fake = Fake(1)
    assert fake.run([], half=half) == 1
    assert fake.pytest_args() == [["-m", marker, "-n", workers, *DEFAULTS]]
    assert fake.said[-1] == \
        f'run_pytest.py: -m "{marker}": exit 1 in 1 min 15 s'


def test_a_given_worker_count_wins_for_one_half() -> None:
    fake = Fake(0)
    fake.run(["-n", "2", "-m", "slow"], half="rest")
    assert fake.pytest_args() == [
        ["-m", "(not browser) and (slow)", "-n", "auto", "-n", "2",
         *DEFAULTS]]


@pytest.mark.parametrize(("status", "expected"), [(0, 0), (5, 5), (2, 2)])
def test_one_halfs_status_is_its_own(status, expected) -> None:
    assert Fake(status).run([], half="browser") == expected


def test_it_waits_for_more_than_a_fifth_of_memory_free() -> None:
    fake = Fake(0, 0)
    assert fake.run([], free=[12.0, 20.0, 21.0]) == 0
    assert fake.slept == [10, 10]
    assert fake.said[:2] == [
        "run_pytest.py: 12% of memory free; waiting for more than 20%",
        "run_pytest.py: 20% of memory free; waiting for more than 20%"]
    # Nothing ran before memory was free.
    assert len(fake.commands) == 2


def test_unknown_free_memory_is_said_and_not_waited_for() -> None:
    fake = Fake(0, 0)
    assert fake.run([], free=[None]) == 0
    assert fake.slept == []
    assert fake.said[0] == \
        "run_pytest.py: free memory unknown; not waiting for it"


def test_macos_memory_pressure_is_read(monkeypatch) -> None:
    out = ("The system has 17179869184 (4194304 pages with a page size of "
           "4096).\n...\nSystem-wide memory free percentage: 37%\n")

    class Done:
        stdout = out

    monkeypatch.setattr(run_pytest.subprocess, "run",
                        lambda *a, **k: Done())
    assert run_pytest.macos_free_percent() == 37.0
    Done.stdout = "no such line\n"
    assert run_pytest.macos_free_percent() is None


def test_meminfo_is_read(tmp_path) -> None:
    meminfo = tmp_path / "meminfo"
    meminfo.write_text("MemTotal:       16000000 kB\n"
                       "MemFree:         1000000 kB\n"
                       "MemAvailable:    4000000 kB\n")
    assert run_pytest.meminfo_free_percent(meminfo) == 25.0
    assert run_pytest.meminfo_free_percent(tmp_path / "none") is None
    meminfo.write_text("MemTotal: 16000000 kB\n")
    assert run_pytest.meminfo_free_percent(meminfo) is None


def test_main_passes_arguments_on(monkeypatch) -> None:
    seen = []
    monkeypatch.setattr(run_pytest, "run", lambda args, half: seen.append(
        (args, half)) or 3)
    assert run_pytest.main(["-x", "-k", "walk"]) == 3
    assert run_pytest.main(["--half", "rest", "-n", "2", "-x"]) == 3
    assert seen == [(["-x", "-k", "walk"], None), (["-n", "2", "-x"], "rest")]


def test_main_refuses_an_unknown_half(capsys) -> None:
    with pytest.raises(SystemExit) as exited:
        run_pytest.main(["--half", "other"])
    assert exited.value.code == 2
    assert "--half" in capsys.readouterr().err


def test_an_interrupt_exits_130(monkeypatch, capsys) -> None:
    def interrupted(args, half):
        raise KeyboardInterrupt

    monkeypatch.setattr(run_pytest, "run", interrupted)
    assert run_pytest.main([]) == 130
    assert capsys.readouterr().err == "run_pytest.py: interrupted\n"
