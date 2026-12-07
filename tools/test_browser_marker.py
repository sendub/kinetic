"""Every test module that starts a browser carries the `browser` marker
(docs/plan.md Phase 62 item 2), so tools/run_pytest.py can run the rest
at `-n auto` and the browser set apart at `-n 4`. Run with:

    .venv/bin/pytest tools/test_browser_marker.py -q

A module starts a browser, read from its syntax tree (so a docstring,
comment or string that only names a helper does not count), when it:

- calls a runner (a function whose name holds "run") with the string
  "check" as its first argument (`run_kinetic("check", ...)`, a wheel's
  `installed.run("check", ...)`), unless an argument is `--version`,
  `--help` or `--library`, which start none;
- lists "check" right after the CLI (`[..., "kinetic_extract.kinetic_cli",
  "check", ...]` or `["kinetic", "check", ...]`);
- holds a script that opens the testing library's browser (a string,
  not a docstring, calling openGame, launchBrowser, launchChrome or
  launchWebKit);
- calls a helper that does any of these: a function of its own, or one
  imported from a sibling test module (`check_folder` from
  test_jump_menus, `check_translated` from test_conditions).

It is marked when it sets `pytestmark = pytest.mark.browser` (alone or in
a list).
"""

from __future__ import annotations

import ast
from collections.abc import Iterable
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TEST_DIRS = (REPO_ROOT / "converter" / "tests", REPO_ROOT / "tools")
INFO_FLAGS = frozenset({"--version", "--help", "--library"})
CLI_NAMES = frozenset({"kinetic", "kinetic_extract.kinetic_cli"})
LAUNCHES = tuple(f"{name}(" for name in ("openGame", "launchBrowser",
                                          "launchChrome", "launchWebKit"))


def _strings(nodes: Iterable[ast.AST]) -> list[str]:
    return [n.value for n in nodes
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def _callee(func: ast.expr) -> str:
    """The name a call's function goes by: `f` for f(...) and
    m.f(...)."""
    if isinstance(func, ast.Name):
        return func.id
    return func.attr if isinstance(func, ast.Attribute) else ""


def _docstrings(tree: ast.AST) -> set[int]:
    """The ids of the docstring nodes in `tree`."""
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                             ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(
                    first.value, ast.Constant) and isinstance(
                    first.value.value, str):
                found.add(id(first.value))
    return found


def _direct(node: ast.AST, docstrings: set[int]) -> bool:
    """Whether `node` itself starts a browser (no helper followed)."""
    if isinstance(node, ast.Call) and node.args \
            and "run" in _callee(node.func):
        first = node.args[0]
        if isinstance(first, ast.Constant) and first.value == "check":
            return not INFO_FLAGS & set(_strings(node.args))
    if isinstance(node, (ast.List, ast.Tuple)):
        words = [e.value if isinstance(e, ast.Constant) else None
                 for e in node.elts]
        if any(w == "check" and prev in CLI_NAMES
               for prev, w in zip(words, words[1:])):
            return not INFO_FLAGS & set(_strings(node.elts))
    if isinstance(node, ast.Constant) and isinstance(node.value, str) \
            and id(node) not in docstrings:
        return any(launch in node.value for launch in LAUNCHES)
    return False


def _called_name(call: ast.Call, modules: dict[str, str]
                 ) -> tuple[str | None, str] | None:
    """(module, name) a call names: (None, f) for `f(...)`, (m, f) for
    `m.f(...)` where `m` is an imported sibling module."""
    func = call.func
    if isinstance(func, ast.Name):
        return None, func.id
    if (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name)
            and func.value.id in modules):
        return modules[func.value.id], func.attr
    return None


class _Module:
    """One test module's tree, what it imports from its siblings, and
    the names it defines that start a browser (filled by `scan`)."""

    def __init__(self, source: str) -> None:
        self.tree = ast.parse(source)
        self.docstrings = _docstrings(self.tree)
        # local name -> (sibling module, name there)
        self.imported: dict[str, tuple[str, str]] = {}
        # local name -> sibling module
        self.modules: dict[str, str] = {}
        for node in self.tree.body:
            if isinstance(node, ast.ImportFrom) and node.module \
                    and node.level == 0:
                for alias in node.names:
                    self.imported[alias.asname or alias.name] = (
                        node.module, alias.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    self.modules[alias.asname or alias.name] = alias.name
        self.functions = {n.name: n for n in self.tree.body
                          if isinstance(n, (ast.FunctionDef,
                                            ast.AsyncFunctionDef))}
        self.helpers: set[str] = set()

    def starts(self, root: ast.AST, scanned: dict[str, _Module]) -> bool:
        """Whether anything under `root` starts a browser, directly or
        through a known helper."""
        for node in ast.walk(root):
            if _direct(node, self.docstrings):
                return True
            if not isinstance(node, ast.Call):
                continue
            called = _called_name(node, self.modules)
            if called is None:
                continue
            module, name = called
            if module is None:
                if name in self.helpers:
                    return True
                module, name = self.imported.get(name, (None, name))
            other = scanned.get(module) if module else None
            if other is not None and name in other.helpers:
                return True
        return False

    def marked(self) -> bool:
        """Whether a module-level `pytestmark` holds pytest.mark.browser."""
        for node in self.tree.body:
            if not (isinstance(node, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == "pytestmark"
                    for t in node.targets)):
                continue
            value = node.value
            marks = value.elts if isinstance(value, (ast.List, ast.Tuple)) \
                else [value]
            if any(ast.unparse(m) == "pytest.mark.browser" for m in marks):
                return True
        return False


def scan(sources: dict[str, str]) -> dict[str, tuple[bool, bool]]:
    """Module name -> (starts a browser, carries the marker), for test
    modules given as name -> source text; helpers imported from one
    another are followed."""
    scanned = {name: _Module(text) for name, text in sources.items()}
    changed = True
    while changed:
        changed = False
        for module in scanned.values():
            for fname, fdef in module.functions.items():
                if fname not in module.helpers and module.starts(fdef,
                                                                 scanned):
                    module.helpers.add(fname)
                    changed = True
    return {name: (m.starts(m.tree, scanned), m.marked())
            for name, m in scanned.items()}


def unmarked(sources: dict[str, str]) -> list[str]:
    """The modules that start a browser without the `browser` marker."""
    return sorted(name for name, (starts, marked) in scan(sources).items()
                  if starts and not marked)


def repo_sources() -> dict[str, str]:
    """The repo's test modules (converter/tests/, tools/), by name."""
    return {path.stem: path.read_text(encoding="utf-8")
            for folder in TEST_DIRS for path in sorted(folder.glob("test_*.py"))}


def test_every_browser_module_is_marked() -> None:
    missing = unmarked(repo_sources())
    assert missing == [], (
        "these test modules start a browser without "
        "`pytestmark = pytest.mark.browser`: " + ", ".join(missing))


def test_the_known_browser_modules_are_found() -> None:
    """The scan sees the shapes the repo uses, so the guard above is not
    passing for want of looking."""
    found = {name for name, (starts, _m) in scan(repo_sources()).items()
             if starts}
    assert {"test_jump_menus", "test_call_joins", "test_menu_shapes",
            "test_atl_animation", "test_build_wheel"} <= found
    assert not {"test_check", "test_kinetic_cli", "test_publish_demo",
                "test_build_apps", "test_browser_marker"} & found


HELPER = '''
import subprocess

def run_kinetic(*args):
    return subprocess.run(["python", "-m", "kinetic_extract.kinetic_cli",
                           *args])

def check_folder(out):
    assert run_kinetic("check", str(out), "--steps", "all").returncode == 0
'''
MARKED_HELPER = HELPER + "pytestmark = pytest.mark.browser\n"


@pytest.mark.parametrize("body", [
    "from helper import check_folder\n\n"
    "def test_walk(tmp_path):\n    check_folder(tmp_path)\n",
    "import helper\n\n"
    "def test_walk(tmp_path):\n    helper.check_folder(tmp_path)\n",
    "from helper import check_folder as walk\n\n"
    "def test_walk(tmp_path):\n    walk(tmp_path)\n",
    "from helper import check_folder\n\n"
    "def again(p):\n    check_folder(p)\n\n"
    "def test_walk(tmp_path):\n    again(tmp_path)\n",
    "from helper import run_kinetic\n\n"
    "def test_walk(tmp_path):\n    run_kinetic('check', str(tmp_path))\n",
    "import subprocess, sys\n\n"
    "def test_walk(tmp_path):\n"
    "    subprocess.run([sys.executable, '-m', 'kinetic_extract.kinetic_cli',"
    " 'check', str(tmp_path)])\n",
    # Split so this file's own strings hold no launch call.
    "SCRIPT = 'const game = await open" + "Game(folder);'\n",
], ids=["imported", "module-attribute", "renamed", "own-helper",
        "run-check", "command-list", "library-script"])
def test_an_unmarked_browser_module_is_named(body: str) -> None:
    assert unmarked({"helper": MARKED_HELPER, "test_walks": body}) == [
        "test_walks"]


@pytest.mark.parametrize("mark", [
    "pytestmark = pytest.mark.browser\n",
    "pytestmark = [pytest.mark.browser, pytest.mark.usefixtures('x')]\n",
])
def test_a_marked_browser_module_passes(mark: str) -> None:
    body = ("import pytest\nfrom helper import check_folder\n" + mark +
            "\ndef test_walk(tmp_path):\n    check_folder(tmp_path)\n")
    assert unmarked({"helper": MARKED_HELPER, "test_walks": body}) == []


def test_an_unmarked_helper_module_is_named_too() -> None:
    assert unmarked({"helper": HELPER}) == ["helper"]


@pytest.mark.parametrize("body", [
    '"""Walks nothing; check_folder and run_kinetic("check") are only'
    ' named."""\n# check_folder(tmp_path) would start a browser\n'
    "NOTE = 'check_folder(out) walks the folder'\n",
    "from helper import run_kinetic\n\n"
    "def test_version():\n    run_kinetic('check', '--version')\n",
    "from helper import run_kinetic\n\n"
    "def test_help():\n    help_of(['check', '--help'])\n"
    "NAMES = ['setup', 'check']\n",
    "def test_cache(tmp_path):\n    assert cache_dir('check') == tmp_path\n",
    "pytestmark = pytest.mark.skip\n",
], ids=["mentions", "version", "help-and-names", "not-a-runner",
        "other-mark"])
def test_a_module_that_starts_no_browser_is_not_named(body: str) -> None:
    assert unmarked({"helper": MARKED_HELPER, "test_quiet": body}) == []


def test_a_wrong_mark_does_not_count() -> None:
    body = ("import pytest\nfrom helper import check_folder\n"
            "pytestmark = pytest.mark.browsers\n\n"
            "def test_walk(tmp_path):\n    check_folder(tmp_path)\n")
    assert unmarked({"helper": MARKED_HELPER, "test_walks": body}) == [
        "test_walks"]
