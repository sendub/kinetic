"""Tests for tools/validate_content.py.

The passing case runs against the real fixtures/demo; each fault test copies
that folder to a temporary directory, breaks one thing, and requires the
validator to report exactly that problem. Run with:

    .venv/bin/python -m pytest tools/ -q
"""

from __future__ import annotations

import fcntl
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
DEMO_DIR = REPO_ROOT / "fixtures" / "demo"
BUILD_DEMO = REPO_ROOT / "fixtures" / "build_demo.py"
BRANCH_EXAMPLE = TOOLS_DIR / "data" / "branches-example"
CREATE_MD = REPO_ROOT / "CREATE.md"
VALIDATOR = TOOLS_DIR / "validate_content.py"
SCHEMA = REPO_ROOT / "docs" / "content-schema.json"
LANG_SCHEMA = REPO_ROOT / "docs" / "lang.schema.json"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
if str(REPO_ROOT / "converter") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "converter"))

import validate_content  # noqa: E402
from kinetic_extract import audio_format, folder_model  # noqa: E402
from kinetic_extract import language_file  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def demo() -> Path:
    """fixtures/demo, built by fixtures/build_demo.py if it is absent.

    Under a lock: pytest-xdist workers (``-n``) each run this fixture, and
    two building the folder at once would delete each other's files."""
    lock = REPO_ROOT / ".tmp" / "build-demo.lock"
    lock.parent.mkdir(exist_ok=True)
    with lock.open("w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        if not (DEMO_DIR / "manifest.json").is_file():
            proc = subprocess.run([sys.executable, str(BUILD_DEMO)],
                                  capture_output=True, text=True)
            if proc.returncode != 0:
                pytest.fail(f"build_demo.py failed (exit {proc.returncode}):"
                            f"\n{proc.stdout}{proc.stderr}")
    return DEMO_DIR


@pytest.fixture
def folder(demo: Path, tmp_path: Path) -> Path:
    """A throwaway copy of the demo folder."""
    copy = tmp_path / "novel"
    shutil.copytree(demo, copy)
    return copy


# Demo items the tests edit, by role; `test_demo_roles_match_ids` keeps these
# indices honest against fixtures/build_demo.py.
IMAGE = 4  # text-bare: a plain image item with a file
ANIM = 5   # anim-orbit
VIDEO = 6  # video-chain: an MP4 with no range, loop or floor fields
TEXT = 7   # video-chain-2: a text item over video-chain


def test_demo_roles_match_ids(demo: Path) -> None:
    ids = [item["id"] for item in read_manifest(demo)["items"]]
    assert (ids[IMAGE], ids[ANIM], ids[VIDEO], ids[TEXT]) == (
        "text-bare", "anim-orbit", "video-chain", "video-chain-2")


def read_manifest(folder: Path) -> dict[str, Any]:
    return json.loads((folder / "manifest.json").read_text(encoding="utf-8"))


def write_manifest(folder: Path, manifest: dict[str, Any]) -> None:
    """Write manifest.json and its shim the way the fixture builder does."""
    text = json.dumps(manifest, indent=2, ensure_ascii=True)
    (folder / "manifest.json").write_text(text + "\n", encoding="utf-8")
    (folder / "manifest.js").write_text(
        validate_content.SHIM_PREFIX + text + ";\n", encoding="utf-8")


def problems_of(folder: Path) -> list[str]:
    return validate_content.validate_folder(folder, SCHEMA)


def move_to_subpath(folder: Path, rel: str, subpath: str) -> None:
    """Move a media file to `subpath` under the folder root, making dirs."""
    target = folder / subpath
    target.parent.mkdir(parents=True, exist_ok=True)
    (folder / rel).rename(target)


def test_empty_items_list_is_valid(folder: Path) -> None:
    """An empty `items` array is a valid, honestly-empty folder (docs/
    extracting.md BUG 1): a slice in which no visual resolved to a file
    ships zero items — no missing-file placeholders — and the player
    shows its no-content state for it."""
    manifest = read_manifest(folder)
    manifest["items"] = []
    manifest["branches"] = []  # the demo's branches would dangle refs
    manifest.pop("chapters")  # and so would its chapters
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def run_cli(folder: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(VALIDATOR), str(folder), *args],
                          capture_output=True, text=True)


# ---------------------------------------------------------------------------
# Passing case
# ---------------------------------------------------------------------------

def test_demo_folder_passes(demo: Path) -> None:
    assert problems_of(demo) == []


def test_cli_exits_zero_and_prints_nothing_on_demo(demo: Path) -> None:
    proc = run_cli(demo)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == ""


def test_player_bundle_is_optional(folder: Path) -> None:
    """A folder without index.html/app.js is still valid input for tools."""
    assert not (folder / "index.html").exists()
    assert problems_of(folder) == []


def test_video_webm_with_loop_count_passes(folder: Path) -> None:
    """A `.webm` video file and `loopCount` are valid (plan Phase 9b)."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    assert video["type"] == "video"
    new = video["file"].rsplit(".", 1)[0] + ".webm"
    (folder / video["file"]).rename(folder / new)
    video["file"] = new
    video["loopCount"] = 2
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_video_playback_range_passes(folder: Path) -> None:
    """startSeconds/endSeconds within durationSeconds are valid (Phase 9c)."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    assert video["type"] == "video"
    video["durationSeconds"] = 4.0  # the validator trusts this, never probes
    video["startSeconds"] = 1.5
    video["endSeconds"] = 2.5
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_same_video_file_at_two_ranges_passes(folder: Path) -> None:
    """Several items may share one file at different ranges; no dedup,
    no sharing ban."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    duration = video["durationSeconds"]
    video["startSeconds"] = 0.0
    video["endSeconds"] = duration / 2
    second = dict(video, id="intro-006b",
                  startSeconds=duration / 2, endSeconds=duration)
    manifest["items"].insert(6, second)
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_fractional_seconds_are_not_rounded(folder: Path) -> None:
    """Exact fractional seconds validate, and validation leaves the
    stored values verbatim."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    video["durationSeconds"] = 12.345
    video["startSeconds"] = 4.567
    video["endSeconds"] = 12.345
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    stored = read_manifest(folder)["items"][VIDEO]
    assert stored["durationSeconds"] == 12.345
    assert stored["startSeconds"] == 4.567
    assert stored["endSeconds"] == 12.345


def test_video_mkv_with_hold_seconds_passes(folder: Path) -> None:
    """A `.mkv` video file and `holdSeconds` are valid; any playable
    container the browser accepts is allowed."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    new = video["file"].rsplit(".", 1)[0] + ".mkv"
    (folder / video["file"]).rename(folder / new)
    video["file"] = new
    video["holdSeconds"] = 4.5
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


@pytest.mark.parametrize("ext", ["3gp", "mkv", "mov", "m4v", "ogv", "avi"])
def test_any_video_extension_passes(folder: Path, ext: str) -> None:
    """The schema keeps no video extension list of its own: whatever the
    converter's measured rule ships (docs/plan.md Phase 26, `.3gp`
    included) is a valid video file."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    new = video["file"].rsplit(".", 1)[0] + "." + ext
    (folder / video["file"]).rename(folder / new)
    video["file"] = new
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


def test_image_jxl_passes(folder: Path) -> None:
    """A `.jxl` image file is valid; browsers decode JXL since Chrome/Edge
    117, Safari 17, and Firefox 133."""
    manifest = read_manifest(folder)
    old = manifest["items"][0]["file"]
    new = old.rsplit(".", 1)[0] + ".jxl"
    (folder / old).rename(folder / new)
    manifest["items"][0]["file"] = new
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_video_min_play_seconds_with_text_passes(folder: Path) -> None:
    """An exact fractional `minPlaySeconds` on a video carrying dialogue
    is valid (plan Phase 15) and stored verbatim."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    assert video["type"] == "video" and "text" in video
    video["minPlaySeconds"] = 4.5
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert read_manifest(folder)["items"][VIDEO]["minPlaySeconds"] == 4.5


def test_video_zero_min_play_seconds_is_rejected(folder: Path) -> None:
    """The schema `exclusiveMinimum` rejects a zero floor; the validator
    adds no rule of its own, since the field stands alone."""
    manifest = read_manifest(folder)
    manifest["items"][VIDEO]["minPlaySeconds"] = 0
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{VIDEO}].minPlaySeconds:")
    assert "must be greater than 0" in problems[0]


def test_video_negative_min_play_seconds_is_rejected(folder: Path) -> None:
    """A negative floor describes no wait; the schema rejects it."""
    manifest = read_manifest(folder)
    manifest["items"][VIDEO]["minPlaySeconds"] = -1.5
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{VIDEO}].minPlaySeconds:")
    assert "must be greater than 0" in problems[0]


def test_video_absent_min_play_seconds_stays_valid(folder: Path) -> None:
    """`minPlaySeconds` is optional; an item without it is unchanged."""
    manifest = read_manifest(folder)
    assert "minPlaySeconds" not in manifest["items"][VIDEO]
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


# ---------------------------------------------------------------------------
# Fault tests: one deliberate defect each, exactly one problem reported
# ---------------------------------------------------------------------------

def test_corrupted_schema_version(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["schemaVersion"] = 2
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: schemaVersion:")
    assert "schemaVersion" in problems[0]


def test_missing_media_file(folder: Path) -> None:
    name = read_manifest(folder)["items"][0]["file"]
    (folder / name).unlink()
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: items[0].file:")
    assert name in problems[0] and "does not exist" in problems[0]


def test_missing_animation_frame(folder: Path) -> None:
    frames = read_manifest(folder)["items"][ANIM]["frames"]
    (folder / frames[2]).unlink()
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{ANIM}].frames[2]:")


def test_duplicate_item_id(folder: Path) -> None:
    manifest = read_manifest(folder)
    first_id = manifest["items"][0]["id"]
    manifest["items"][1]["id"] = first_id
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: items[1].id:")
    assert "duplicate id" in problems[0] and first_id in problems[0]


def test_manifest_js_differs_from_manifest_json(folder: Path) -> None:
    """Only the shim changes: same shape, different content."""
    manifest = read_manifest(folder)
    manifest["width"] = 640
    (folder / "manifest.js").write_text(
        validate_content.SHIM_PREFIX
        + json.dumps(manifest, indent=2, ensure_ascii=True) + ";\n",
        encoding="utf-8")
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.js:")
    assert "does not equal manifest.json" in problems[0]
    assert "width" in problems[0]


def test_manifest_js_must_be_equal_json_not_bytes(folder: Path) -> None:
    """Invariant 5 compares parsed JSON, so formatting may differ."""
    manifest = read_manifest(folder)
    (folder / "manifest.js").write_text(
        validate_content.SHIM_PREFIX
        + json.dumps(manifest, sort_keys=True, separators=(",", ":")) + ";\n",
        encoding="utf-8")
    assert problems_of(folder) == []


def test_manifest_js_needs_the_shim_assignment(folder: Path) -> None:
    text = (folder / "manifest.js").read_text(encoding="utf-8")
    (folder / "manifest.js").write_text("KINETIC_MANIFEST = "
                                        + text[len(validate_content.SHIM_PREFIX):],
                                        encoding="utf-8")
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.js:")
    assert validate_content.SHIM_PREFIX in problems[0]


def test_manifest_js_must_be_valid_json(folder: Path) -> None:
    (folder / "manifest.js").write_text(
        validate_content.SHIM_PREFIX + "{oops};\n", encoding="utf-8")
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.js:")
    assert "invalid" in problems[0]


def test_absolute_path_in_media_field(folder: Path) -> None:
    manifest = read_manifest(folder)
    name = manifest["items"][0]["file"]
    manifest["items"][0]["file"] = f"/{name}"
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: items[0].file:")
    assert "relative to the content folder" in problems[0]


def test_parent_segment_in_media_path_is_rejected(folder: Path) -> None:
    manifest = read_manifest(folder)
    name = manifest["items"][IMAGE]["file"]
    (folder / name).rename(folder / f"sub-{name}")
    manifest["items"][IMAGE]["file"] = f"sub/../sub-{name}"
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{IMAGE}].file:")
    assert '".." segments' in problems[0]


# ---------------------------------------------------------------------------
# Media paths below the folder root (docs/plan.md Phase 17)
#
# The converter spreads media over bucket subfolders so no single directory
# holds thousands of files, so a manifest path may be a SUBPATH — while its
# last segment keeps the flat file-name rule and the path still resolves
# against the content folder root. Each test moves one demo image into a
# bucket in a throwaway copy; `fixtures/demo` itself stays flat.
# ---------------------------------------------------------------------------

def test_media_file_in_a_subfolder_passes(folder: Path) -> None:
    """`media/ab/<id>.jpg` is a valid `file`; the folder root is the base."""
    manifest = read_manifest(folder)
    name = manifest["items"][IMAGE]["file"]            # text-bare.jpg
    move_to_subpath(folder, name, f"media/ab/{name}")
    manifest["items"][IMAGE]["file"] = f"media/ab/{name}"
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_content_addressed_path_passes(folder: Path) -> None:
    """The converter's layout (docs/plan.md Phase 25): a 64-hex sha256 stem
    under `media/<h[:2]>/` fits the file-name rule."""
    import hashlib

    manifest = read_manifest(folder)
    name = manifest["items"][IMAGE]["file"]            # text-bare.jpg
    digest = hashlib.sha256((folder / name).read_bytes()).hexdigest()
    ref = f"media/{digest[:2]}/{digest}.jpg"
    move_to_subpath(folder, name, ref)
    manifest["items"][IMAGE]["file"] = ref
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


def test_subpath_basename_need_not_equal_the_item_id(folder: Path) -> None:
    """The last segment keeps the flat file-name SHAPE, not the item id.

    Several items may share one derivative file — the demo's `part-012` and
    `part-013` both play `clip-012.mp4` — so an id mismatch is not a defect
    (docs/content-format.md, "Naming conventions").
    """
    manifest = read_manifest(folder)
    ids = [item["id"] for item in manifest["items"]]
    parts = (ids.index("range-a"), ids.index("range-b"))
    shared = manifest["items"][parts[0]]["file"]    # range-clip.mp4
    assert manifest["items"][parts[1]]["file"] == shared
    move_to_subpath(folder, shared, f"media/cd/{shared}")
    for index in parts:
        manifest["items"][index]["file"] = f"media/cd/{shared}"
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


def test_parent_segment_below_the_root_is_rejected(folder: Path) -> None:
    """A subpath may not climb back out: `..` stays forbidden in every segment."""
    manifest = read_manifest(folder)
    name = manifest["items"][IMAGE]["file"]
    manifest["items"][IMAGE]["file"] = f"media/../{name}"
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{IMAGE}].file:")
    assert '".." segments' in problems[0]


def test_absolute_subpath_is_rejected(folder: Path) -> None:
    """A leading "/" names the filesystem, not the content folder."""
    manifest = read_manifest(folder)
    name = manifest["items"][IMAGE]["file"]
    manifest["items"][IMAGE]["file"] = f"/media/ab/{name}"
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{IMAGE}].file:")
    assert "relative to the content folder" in problems[0]


def test_missing_file_in_a_subfolder_is_reported(folder: Path) -> None:
    """Existence is checked against the folder root, subpath included."""
    manifest = read_manifest(folder)
    name = manifest["items"][IMAGE]["file"]
    manifest["items"][IMAGE]["file"] = f"media/ab/{name}"   # never moved
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{IMAGE}].file:")
    assert f"'media/ab/{name}'" in problems[0]
    assert "does not exist" in problems[0]


def test_subpath_basename_must_be_a_flat_file_name(folder: Path) -> None:
    """Only the DIRECTORIES may be new: the last segment stays a flat name, so
    the `.poster` and `.fNNN` suffixes keep parsing unambiguously."""
    manifest = read_manifest(folder)
    name = manifest["items"][IMAGE]["file"]                  # text-bare.jpg
    manifest["items"][IMAGE]["file"] = f"media/ab/{name}.jpg"
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{IMAGE}].file:")
    assert "id-shaped name" in problems[0]


def test_subpath_segment_must_start_with_a_letter(folder: Path) -> None:
    """No empty segment and no dot-leading or underscore segment, root or bucket."""
    manifest = read_manifest(folder)
    name = manifest["items"][IMAGE]["file"]
    manifest["items"][IMAGE]["file"] = f"media/.ab/{name}"
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{IMAGE}].file:")
    assert "non-empty" in problems[0]


def test_animation_frames_in_a_subfolder_pass(folder: Path) -> None:
    """`frames` entries take the same rule as `file` and `poster`."""
    manifest = read_manifest(folder)
    frames = manifest["items"][ANIM]["frames"]
    for frame in frames:
        move_to_subpath(folder, frame, f"media/ef/{frame}")
    manifest["items"][ANIM]["frames"] = [f"media/ef/{frame}" for frame in frames]
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


def test_frames_below_minimum(folder: Path) -> None:
    manifest = read_manifest(folder)
    frames = manifest["items"][ANIM]["frames"]
    manifest["items"][ANIM]["frames"] = frames[:1]
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{ANIM}].frames:")
    assert "at least 2 entries" in problems[0]


# Phase 60 item 7: an animation's per-frame durations and held last frame.

def animation_problems(folder: Path, **fields: Any) -> list[str]:
    manifest = read_manifest(folder)
    manifest["items"][ANIM].update(fields)
    write_manifest(folder, manifest)
    return problems_of(folder)


def test_animation_frame_seconds_one_per_frame_pass(folder: Path) -> None:
    count = len(read_manifest(folder)["items"][ANIM]["frames"])
    seconds = [0.25 + 0.125 * i for i in range(count)]
    assert animation_problems(folder, frameSeconds=seconds,
                              holdLastFrame=True) == []


def test_animation_hold_last_frame_false_passes(folder: Path) -> None:
    assert animation_problems(folder, holdLastFrame=False) == []


def test_animation_frame_seconds_too_few_is_rejected(folder: Path) -> None:
    count = len(read_manifest(folder)["items"][ANIM]["frames"])
    problems = animation_problems(folder, frameSeconds=[0.5] * (count - 1))
    assert problems == [
        f"manifest.json: items[{ANIM}].frameSeconds: must have one entry "
        f"per frame, {count} (found {count - 1})"]


def test_animation_frame_seconds_too_many_is_rejected(folder: Path) -> None:
    count = len(read_manifest(folder)["items"][ANIM]["frames"])
    problems = animation_problems(folder, frameSeconds=[0.5] * (count + 1))
    assert problems == [
        f"manifest.json: items[{ANIM}].frameSeconds: must have one entry "
        f"per frame, {count} (found {count + 1})"]


@pytest.mark.parametrize("bad", [0, -0.25])
def test_animation_frame_seconds_not_above_zero_is_rejected(
        folder: Path, bad: float) -> None:
    count = len(read_manifest(folder)["items"][ANIM]["frames"])
    seconds = [0.5] * count
    seconds[1] = bad
    problems = animation_problems(folder, frameSeconds=seconds)
    assert len(problems) == 1
    assert problems[0].startswith(
        f"manifest.json: items[{ANIM}].frameSeconds[1]:")


def test_animation_frame_seconds_not_a_list_is_rejected(folder: Path) -> None:
    problems = animation_problems(folder, frameSeconds=0.5)
    assert len(problems) == 1
    assert problems[0].startswith(
        f"manifest.json: items[{ANIM}].frameSeconds:")


def test_animation_frame_seconds_non_number_is_rejected(folder: Path) -> None:
    count = len(read_manifest(folder)["items"][ANIM]["frames"])
    problems = animation_problems(folder, frameSeconds=["0.5"] * count)
    assert problems and all(
        p.startswith(f"manifest.json: items[{ANIM}].frameSeconds[")
        for p in problems)


def test_animation_hold_last_frame_must_be_boolean(folder: Path) -> None:
    problems = animation_problems(folder, holdLastFrame="yes")
    assert len(problems) == 1
    assert problems[0].startswith(
        f"manifest.json: items[{ANIM}].holdLastFrame:")


# Phase 61 item 5: an animation's frame dissolves and frame sounds.

def test_animation_frame_dissolves_within_their_frames_pass(
        folder: Path) -> None:
    item = read_manifest(folder)["items"][ANIM]
    count, fps = len(item["frames"]), item["fps"]
    # At most each frame's time: 1 / fps evenly, then each frameSeconds.
    assert animation_problems(
        folder, frameDissolveSeconds=[1 / fps] + [0] * (count - 1)) == []
    seconds = [0.25 + 0.125 * i for i in range(count)]
    assert animation_problems(folder, frameSeconds=seconds,
                              frameDissolveSeconds=seconds) == []


def test_animation_frame_dissolve_longer_than_its_frame_is_rejected(
        folder: Path) -> None:
    count = len(read_manifest(folder)["items"][ANIM]["frames"])
    dissolves = [0.0] * count
    dissolves[1] = 0.6
    problems = animation_problems(folder, frameSeconds=[0.5] * count,
                                  frameDissolveSeconds=dissolves)
    assert problems == [
        f"manifest.json: items[{ANIM}].frameDissolveSeconds[1]: must be at "
        "most the frame's time 0.5 s (found 0.6)"]


def test_animation_frame_dissolve_is_measured_against_fps(
        folder: Path) -> None:
    item = read_manifest(folder)["items"][ANIM]
    count, fps = len(item["frames"]), item["fps"]
    problems = animation_problems(
        folder, frameDissolveSeconds=[1 / fps + 0.01] + [0] * (count - 1))
    assert len(problems) == 1
    assert problems[0].startswith(
        f"manifest.json: items[{ANIM}].frameDissolveSeconds[0]: must be at "
        "most the frame's time")


@pytest.mark.parametrize("field", ["frameDissolveSeconds", "frameSounds"])
def test_animation_frame_fields_one_per_frame(folder: Path,
                                              field: str) -> None:
    count = len(read_manifest(folder)["items"][ANIM]["frames"])
    value = [0.0] * (count + 1) if field == "frameDissolveSeconds" \
        else [None] * (count + 1)
    problems = animation_problems(folder, **{field: value})
    assert problems == [
        f"manifest.json: items[{ANIM}].{field}: must have one entry per "
        f"frame, {count} (found {count + 1})"]


def test_animation_frame_dissolve_below_zero_is_rejected(
        folder: Path) -> None:
    count = len(read_manifest(folder)["items"][ANIM]["frames"])
    problems = animation_problems(
        folder, frameDissolveSeconds=[-0.1] + [0.0] * (count - 1))
    assert len(problems) == 1
    assert problems[0].startswith(
        f"manifest.json: items[{ANIM}].frameDissolveSeconds[0]:")


@pytest.mark.parametrize("entry", [[], "door", [3]])
def test_animation_frame_sound_entry_shape_is_the_schema_s(
        folder: Path, entry: Any) -> None:
    manifest = with_audio(folder)
    count = len(manifest["items"][ANIM]["frames"])
    manifest["items"][ANIM]["frameSounds"] = [entry] + [None] * (count - 1)
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert problems and all(
        p.startswith(f"manifest.json: items[{ANIM}].frameSounds[0]")
        for p in problems), problems


def test_animation_frame_sounds_are_not_on_other_items(folder: Path) -> None:
    manifest = with_audio(folder)
    manifest["items"][IMAGE]["frameSounds"] = [["door"]]
    problem = only_problem(folder, manifest)
    assert problem.startswith(f"manifest.json: items[{IMAGE}]")
    assert "frameSounds" in problem


# Phase 60 item 9n4: a video that plays once and holds its last frame.

VID = f"manifest.json: items[{VIDEO}]"


def held_video_problems(folder: Path, **fields: Any) -> list[str]:
    """Problems of the demo with the video item's fields set; a
    `lastFrame` of "LAST" names a still that is in the folder."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    if fields.get("lastFrame") == "LAST":
        shutil.copyfile(folder / video["poster"],
                        folder / "video-chain.last.jpg")
        fields["lastFrame"] = "video-chain.last.jpg"
    video.update(fields)
    write_manifest(folder, manifest)
    return problems_of(folder)


def test_video_hold_last_frame_with_its_still_passes(folder: Path) -> None:
    assert held_video_problems(folder, holdLastFrame=True,
                               lastFrame="LAST") == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_video_hold_last_frame_with_a_range_passes(folder: Path) -> None:
    """The last frame is the range's end: a range and a loop start are
    allowed with it."""
    assert held_video_problems(folder, holdLastFrame=True, lastFrame="LAST",
                               startSeconds=0.5, endSeconds=1.5,
                               loopStartSeconds=1.0, loopCount=2) == []


def test_video_hold_last_frame_false_passes(folder: Path) -> None:
    assert held_video_problems(folder, holdLastFrame=False) == []


def test_video_hold_last_frame_must_be_boolean(folder: Path) -> None:
    problems = held_video_problems(folder, holdLastFrame="yes",
                                   lastFrame="LAST")
    assert len(problems) == 1
    assert problems[0].startswith(f"{VID}.holdLastFrame:")


def test_video_hold_last_frame_needs_its_still(folder: Path) -> None:
    assert held_video_problems(folder, holdLastFrame=True) == [
        f"{VID}.lastFrame: required when holdLastFrame is true"]


def test_video_last_frame_only_with_hold_last_frame(folder: Path) -> None:
    assert held_video_problems(folder, lastFrame="LAST") == [
        f"{VID}.lastFrame: only with holdLastFrame true"]
    assert held_video_problems(folder, lastFrame="LAST",
                               holdLastFrame=False) == [
        f"{VID}.lastFrame: only with holdLastFrame true"]


def test_video_last_frame_must_be_in_the_folder(folder: Path) -> None:
    problems = held_video_problems(folder, holdLastFrame=True,
                                   lastFrame="missing.last.jpg")
    assert len(problems) == 1
    assert problems[0].startswith(f"{VID}.lastFrame:")
    assert "missing.last.jpg" in problems[0]


def test_video_last_frame_must_be_an_image(folder: Path) -> None:
    problems = held_video_problems(folder, holdLastFrame=True,
                                   lastFrame="video-chain.mp4")
    assert len(problems) == 1
    assert problems[0].startswith(f"{VID}.lastFrame:")


def test_video_hold_last_frame_is_refused_with_segments(folder: Path
                                                        ) -> None:
    problems = segment_problems(folder, [segment(0, 5), segment(6, 10)],
                                holdLastFrame=True)
    assert problems == [
        f"{VID}.holdLastFrame: not allowed with segments",
        f"{VID}.lastFrame: required when holdLastFrame is true"]


@pytest.mark.parametrize("field,value", [("frameSeconds", [1.0]),
                                         ("holdLastFrame", True)])
def test_animation_timing_fields_only_on_animations(
        folder: Path, field: str, value: Any) -> None:
    manifest = read_manifest(folder)
    manifest["items"][IMAGE][field] = value
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{IMAGE}]")
    assert field in problems[0]


def test_animation_frame_seconds_length_reported_without_schema() -> None:
    """The validator's own rule: the schema cannot count frames."""
    manifest = {"items": [{"id": "a", "type": "animation", "fps": 4,
                           "loopCount": 1, "frames": ["a.jpg", "b.jpg"],
                           "frameSeconds": [1.0]}]}
    assert validate_content.animation_timing_problems(manifest) == [
        "manifest.json: items[0].frameSeconds: must have one entry per "
        "frame, 2 (found 1)"]


def test_unknown_item_type(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["items"][2]["type"] = "banana"
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: items[2].type:")
    assert "image, animation, video" in problems[0]


def test_wrong_media_extension(folder: Path) -> None:
    """`.gif` images are allowed now; `.bmp` still breaks the pattern."""
    manifest = read_manifest(folder)
    name = read_manifest(folder)["items"][0]["file"]
    (folder / name).rename(folder / "meadow-001.bmp")
    manifest["items"][0]["file"] = "meadow-001.bmp"
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: items[0].file:")
    assert "does not match pattern" in problems[0]


def test_video_missing_duration_seconds_is_rejected(folder: Path) -> None:
    """`durationSeconds` stays required even when `holdSeconds` is set."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    assert video["type"] == "video"
    del video["durationSeconds"]
    video["holdSeconds"] = 3.0
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{VIDEO}]:")
    assert "durationSeconds" in problems[0]


def test_video_range_end_not_after_start_is_rejected(folder: Path) -> None:
    """`endSeconds` must exceed `startSeconds`; equal is too (Phase 9c)."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    video["startSeconds"] = 1.5
    video["endSeconds"] = 1.5
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{VIDEO}].endSeconds:")
    assert "startSeconds" in problems[0]


def test_video_negative_start_seconds_is_rejected(folder: Path) -> None:
    """`startSeconds` may not be negative, even fractionally."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    video["startSeconds"] = -0.5
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{VIDEO}].startSeconds:")


def test_video_negative_start_seconds_reported_without_schema() -> None:
    """The validator's own rule, not just the schema `minimum`."""
    manifest = {"items": [{"id": "v", "type": "video",
                           "durationSeconds": 2.0, "startSeconds": -0.5}]}
    problems = validate_content.video_range_problems(manifest)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: items[0].startSeconds:")
    assert "negative" in problems[0]


def test_video_range_beyond_duration_is_rejected(folder: Path) -> None:
    """`endSeconds` may not exceed the file's `durationSeconds`."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    video["endSeconds"] = video["durationSeconds"] + 10.0
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{VIDEO}].endSeconds:")
    assert "durationSeconds" in problems[0]


def test_video_loop_start_within_range_passes(folder: Path) -> None:
    """`loopStartSeconds` below the range end is valid (Phase 9d), the
    common case of skipping an intro on the loop-back."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    video["durationSeconds"] = 4.0
    video["startSeconds"] = 1.0
    video["endSeconds"] = 2.0
    video["loopStartSeconds"] = 1.5
    video["loopCount"] = 2
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_video_loop_start_before_start_seconds_passes(folder: Path) -> None:
    """`loopStartSeconds` may sit before `startSeconds`: a loop may
    include pre-roll the first pass skipped."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    video["durationSeconds"] = 4.0
    video["startSeconds"] = 1.0
    video["endSeconds"] = 2.0
    video["loopStartSeconds"] = 0.5
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


def test_video_loop_start_at_effective_end_is_rejected(folder: Path) -> None:
    """A loop pass must have length, so a `loopStartSeconds` equal to
    `endSeconds` leaves it none."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    video["durationSeconds"] = 4.0
    video["startSeconds"] = 1.0
    video["endSeconds"] = 2.0
    video["loopStartSeconds"] = 2.0
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{VIDEO}].loopStartSeconds:")
    assert "must be less than the effective end 2.0 (found 2.0)" in problems[0]


def test_video_loop_start_past_end_is_rejected(folder: Path) -> None:
    """A `loopStartSeconds` past `endSeconds` describes a pass of
    negative length."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    video["durationSeconds"] = 4.0
    video["startSeconds"] = 1.0
    video["endSeconds"] = 2.0
    video["loopStartSeconds"] = 2.5
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{VIDEO}].loopStartSeconds:")
    assert "must be less than the effective end 2.0 (found 2.5)" in problems[0]


def test_video_loop_start_uses_duration_when_end_absent(folder: Path) -> None:
    """With no `endSeconds` the effective end is `durationSeconds`, so
    that is the bound that rejects."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    video["durationSeconds"] = 2.0
    video["startSeconds"] = 0.5
    video.pop("endSeconds", None)
    video["loopStartSeconds"] = 1.9
    write_manifest(folder, manifest)
    assert problems_of(folder) == []

    manifest = read_manifest(folder)
    manifest["items"][VIDEO]["loopStartSeconds"] = 2.0
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{VIDEO}].loopStartSeconds:")
    assert "must be less than the effective end 2.0 (found 2.0)" in problems[0]


def test_video_loop_start_seconds_are_not_rounded(folder: Path) -> None:
    """Exact fractional `loopStartSeconds` validate and are stored
    verbatim."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    video["durationSeconds"] = 12.345
    video["startSeconds"] = 4.567
    video["endSeconds"] = 12.345
    video["loopStartSeconds"] = 8.901
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    stored = read_manifest(folder)["items"][VIDEO]
    assert stored["loopStartSeconds"] == 8.901
    assert stored["startSeconds"] == 4.567


def test_video_loop_start_reported_without_schema() -> None:
    """The validator's own rule, not just the schema `minimum`."""
    manifest = {"items": [{"id": "v", "type": "video",
                           "durationSeconds": 2.0, "endSeconds": 2.0,
                           "loopStartSeconds": 2.0}]}
    problems = validate_content.video_range_problems(manifest)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: items[0].loopStartSeconds:")
    assert "effective end" in problems[0]


# ---------------------------------------------------------------------------
# Video segments (docs/content-format.md § Video segments)
# ---------------------------------------------------------------------------

def segment(start: float, end: float,
            loop_start: float | None = None) -> dict[str, float]:
    out = {"startSeconds": start, "endSeconds": end}
    if loop_start is not None:
        out["loopStartSeconds"] = loop_start
    return out


def segment_problems(folder: Path, segments: Any, duration: float = 30.0,
                     **fields: Any) -> list[str]:
    """Problems of the demo with the video item's `segments` (and any other
    video fields) set; the validator trusts `durationSeconds`."""
    manifest = read_manifest(folder)
    video = manifest["items"][VIDEO]
    video["durationSeconds"] = duration
    video["segments"] = segments
    video.update(fields)
    write_manifest(folder, manifest)
    return problems_of(folder)


SEG = f"manifest.json: items[{VIDEO}].segments"


def test_video_segments_in_order_pass(folder: Path) -> None:
    """Segments in order with gaps between them, the last ending at
    `durationSeconds`, are valid; the CLI agrees."""
    assert segment_problems(folder, [segment(0, 5), segment(6, 10, 7),
                                     segment(12, 30)]) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_video_segments_touching_pass(folder: Path) -> None:
    """A segment may start exactly where the one before ends."""
    assert segment_problems(folder, [segment(0, 5), segment(5, 10)]) == []


def test_video_segments_overlap_is_rejected(folder: Path) -> None:
    problems = segment_problems(folder, [segment(0, 5), segment(4.5, 10)])
    assert problems == [
        f"{SEG}[1].startSeconds: must not be before segments[0].endSeconds "
        f"5 (found 4.5)"]


def test_video_segments_out_of_order_are_rejected(folder: Path) -> None:
    problems = segment_problems(folder, [segment(10, 20), segment(0, 5)])
    assert problems == [
        f"{SEG}[1].startSeconds: must not be before segments[0].endSeconds "
        f"20 (found 0)"]


def test_video_segment_negative_start_is_rejected(folder: Path) -> None:
    """Said once: the schema's `minimum` and the validator's own rule
    name the same location."""
    problems = segment_problems(folder, [segment(-0.5, 5)])
    assert len(problems) == 1
    assert problems[0].startswith(f"{SEG}[0].startSeconds:")
    assert "-0.5" in problems[0]


def test_video_segment_end_not_after_start_is_rejected(folder: Path) -> None:
    problems = segment_problems(folder, [segment(5, 5)])
    assert problems == [
        f"{SEG}[0].endSeconds: must be greater than startSeconds 5 "
        f"(found 5)"]


def test_video_segment_end_beyond_duration_is_rejected(folder: Path) -> None:
    problems = segment_problems(folder, [segment(0, 5), segment(5, 30.5)])
    assert problems == [
        f"{SEG}[1].endSeconds: must not exceed durationSeconds 30.0 "
        f"(found 30.5)"]


def test_video_segment_loop_start_at_end_is_rejected(folder: Path) -> None:
    problems = segment_problems(folder, [segment(0, 5, 5)])
    assert problems == [
        f"{SEG}[0].loopStartSeconds: must be less than endSeconds 5 "
        f"(found 5)"]


def test_video_segment_loop_start_past_end_is_rejected(folder: Path) -> None:
    problems = segment_problems(folder, [segment(0, 5, 6)])
    assert problems == [
        f"{SEG}[0].loopStartSeconds: must be less than endSeconds 5 "
        f"(found 6)"]


def test_video_segment_loop_start_below_start_passes(folder: Path) -> None:
    """As for an item's own `loopStartSeconds`, a loop may restart before
    the segment's start, even inside the segment before."""
    assert segment_problems(folder, [segment(0, 5), segment(6, 10, 1)]) == []


def test_video_segment_negative_loop_start_is_rejected(folder: Path) -> None:
    problems = segment_problems(folder, [segment(2, 5, -1)])
    assert len(problems) == 1
    assert problems[0].startswith(f"{SEG}[0].loopStartSeconds:")
    assert "-1" in problems[0]


def test_video_segment_unknown_key_is_rejected(folder: Path) -> None:
    problems = segment_problems(folder, [dict(segment(0, 5), label="near")])
    assert len(problems) == 1
    assert problems[0].startswith(f"{SEG}[0]:")
    assert "label" in problems[0]


def test_video_segment_missing_end_is_rejected(folder: Path) -> None:
    problems = segment_problems(folder, [{"startSeconds": 0}])
    assert len(problems) == 1
    assert problems[0].startswith(f"{SEG}[0]:")
    assert "endSeconds" in problems[0]


@pytest.mark.parametrize("index", [IMAGE, ANIM, TEXT])
def test_segments_on_a_non_video_item_are_rejected(folder: Path,
                                                   index: int) -> None:
    manifest = read_manifest(folder)
    manifest["items"][index]["segments"] = [segment(0, 1)]
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{index}]:")
    assert "segments" in problems[0]


def test_video_segments_empty_list_is_rejected(folder: Path) -> None:
    problems = segment_problems(folder, [])
    assert len(problems) == 1
    assert problems[0].startswith(f"{SEG}:")
    assert "at least 1 entries" in problems[0]


@pytest.mark.parametrize("value", ["0-5", 3, None, segment(0, 5)])
def test_video_segments_not_a_list_is_rejected(folder: Path,
                                               value: Any) -> None:
    problems = segment_problems(folder, value)
    assert len(problems) == 1
    assert problems[0].startswith(f"{SEG}:")
    assert "type array" in problems[0]


@pytest.mark.parametrize("value", [5, "0-5", [0, 5], None])
def test_video_segment_not_an_object_is_rejected(folder: Path,
                                                 value: Any) -> None:
    """A malformed entry is one schema problem; the validator's own
    rules pass over it, and over its neighbours' order against it."""
    problems = segment_problems(folder, [value, segment(0, 5)])
    assert len(problems) == 1
    assert problems[0].startswith(f"{SEG}[0]:")
    assert "type object" in problems[0]


@pytest.mark.parametrize("field", ["startSeconds", "endSeconds",
                                   "loopStartSeconds"])
@pytest.mark.parametrize("value", ["1", True, None, [1]])
def test_video_segment_non_number_is_rejected(folder: Path, field: str,
                                              value: Any) -> None:
    entry: dict[str, Any] = segment(1, 5)
    entry[field] = value
    problems = segment_problems(folder, [segment(0, 1), entry,
                                         segment(5, 6)])
    assert len(problems) == 1
    assert problems[0].startswith(f"{SEG}[1].{field}:")
    assert "type number" in problems[0]


def test_video_segments_compare_floats_exactly(folder: Path) -> None:
    """No rounding: times copied from timing files, float noise and all,
    touch exactly; values are stored verbatim."""
    segments = [segment(0, 17.04), segment(17.04, 81.03999999999999),
                segment(81.03999999999999, 120.0, 81.03999999999999)]
    assert segment_problems(folder, segments, duration=120.0) == []
    stored = read_manifest(folder)["items"][VIDEO]["segments"]
    assert stored[1]["endSeconds"] == 81.03999999999999
    assert stored[2]["startSeconds"] == 81.03999999999999


def test_video_segments_hair_overlap_is_rejected(folder: Path) -> None:
    """Exact comparison cuts both ways: no tolerance hides an overlap
    of one float step."""
    problems = segment_problems(
        folder, [segment(0, 81.04), segment(81.03999999999999, 120.0)],
        duration=120.0)
    assert problems == [
        f"{SEG}[1].startSeconds: must not be before segments[0].endSeconds "
        f"81.04 (found 81.03999999999999)"]


def test_video_segments_end_at_duration_with_float_noise_pass(
        folder: Path) -> None:
    problems = segment_problems(folder, [segment(10, 81.03999999999999)],
                                duration=81.03999999999999)
    assert problems == []


def test_video_segments_outside_the_item_range_pass(folder: Path) -> None:
    """Segments are file times, free of the item's own range."""
    assert segment_problems(folder, [segment(0, 5), segment(20, 30, 0)],
                            startSeconds=10.0, endSeconds=15.0,
                            loopStartSeconds=12.0) == []


def test_video_segment_rules_reported_without_schema() -> None:
    """The validator's own rules, for the cross-field ones the schema
    cannot express and the negatives it can."""
    manifest = {"items": [{"id": "v", "type": "video", "durationSeconds": 10,
                           "segments": [segment(-1, 4, -2), segment(3, 3),
                                        segment(5, 11, 11)]}]}
    assert validate_content.video_segment_problems(manifest) == [
        "manifest.json: items[0].segments[0].startSeconds: must not be "
        "negative (found -1)",
        "manifest.json: items[0].segments[0].loopStartSeconds: must not be "
        "negative (found -2)",
        "manifest.json: items[0].segments[1].startSeconds: must not be "
        "before segments[0].endSeconds 4 (found 3)",
        "manifest.json: items[0].segments[1].endSeconds: must be greater "
        "than startSeconds 3 (found 3)",
        "manifest.json: items[0].segments[2].endSeconds: must not exceed "
        "durationSeconds 10 (found 11)",
        "manifest.json: items[0].segments[2].loopStartSeconds: must be "
        "less than endSeconds 11 (found 11)",
    ]


@pytest.mark.parametrize("manifest", [
    None, [], {"items": "x"}, {"items": [None, 3, "v"]},
    {"items": [{"type": "video", "segments": "x"}]},
    {"items": [{"type": "video", "segments": [None, 1, "s", [], {}]}]},
    {"items": [{"type": "video", "durationSeconds": "10",
                "segments": [{"startSeconds": "0", "endSeconds": None,
                              "loopStartSeconds": True}]}]},
    {"items": [{"type": "image", "segments": [segment(-1, -2)]}]},
])
def test_video_segment_rules_skip_malformed_input(manifest: Any) -> None:
    """Shapes the schema reports leave the validator's own rules silent,
    never raising."""
    assert validate_content.video_segment_problems(manifest) == []


def test_missing_manifest_json(folder: Path) -> None:
    (folder / "manifest.json").unlink()
    problems = problems_of(folder)
    assert problems
    assert any(p.startswith("manifest.json:") and "cannot read" in p
               for p in problems)


def test_unreadable_manifest_json_reports_json_error(folder: Path) -> None:
    (folder / "manifest.json").write_text("{not json", encoding="utf-8")
    problems = problems_of(folder)
    assert any(p.startswith("manifest.json:") and "invalid JSON" in p
               for p in problems)


def test_leading_text_item_is_rejected(folder: Path) -> None:
    """The first item may not be `text`: it would have no visual to show."""
    manifest = read_manifest(folder)
    manifest["items"].insert(0, {
        "id": "cold-open-000", "type": "text",
        "text": "It began before the lights came up.",
    })
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: items[0]:")
    assert "first item" in problems[0] and '"text"' in problems[0]


def test_text_only_manifest_is_rejected(folder: Path) -> None:
    """A manifest of only `text` items has no media-bearing item anywhere."""
    manifest = read_manifest(folder)
    manifest["items"] = [
        {"id": "line-a", "type": "text", "speaker": "Mei",
         "text": "One line over nothing."},
        {"id": "line-b", "type": "text", "text": "Another, still no visual."},
    ]
    manifest["branches"] = []  # the demo's branches would dangle refs
    manifest.pop("chapters")  # and so would its chapters
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 2
    assert problems[0].startswith("manifest.json: items[0]:")
    assert "first item" in problems[0]
    assert problems[1].startswith("manifest.json: items[1]:")
    assert "no media-bearing item" in problems[1]


def test_text_item_after_media_passes(folder: Path) -> None:
    """A `text` item following media items is valid; the video loops under it."""
    manifest = read_manifest(folder)
    manifest["items"].append({
        "id": "line-after-video", "type": "text", "speaker": "Mei",
        "text": "The street glowed under the awning.",
    })
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_thought_without_text_is_rejected(folder: Path) -> None:
    """`thought: true` with no `text` marks nothing; the validator rejects it."""
    manifest = read_manifest(folder)
    assert "text" not in manifest["items"][IMAGE]
    manifest["items"][IMAGE]["thought"] = True
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{IMAGE}].thought:")
    assert "non-empty" in problems[0] and '"text"' in problems[0]


def test_thought_with_empty_text_is_rejected(folder: Path) -> None:
    """An empty `text` is a bare visual, so a `thought` on it is meaningless."""
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["text"] = ""
    manifest["items"][IMAGE]["thought"] = True
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{IMAGE}].thought:")


def test_move_on_forms_pass(folder: Path) -> None:
    """`moveOn` (docs/content-format.md § Timing): seconds at least 0 on
    any item with no non-empty text, a bare line's and a blank line's
    included, and `"media"` on an animation or a video."""
    manifest = read_manifest(folder)
    items = manifest["items"]
    items[IMAGE]["moveOn"] = 0.04
    items[ANIM].pop("text", None)
    items[ANIM]["moveOn"] = "media"
    items[VIDEO].pop("text", None)
    items[VIDEO]["moveOn"] = "media"
    items.append({"id": "timed-pause", "type": "text", "moveOn": 0})
    items.append({"id": "timed-blank", "type": "text", "text": " ",
                  "moveOn": 1.5})
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_move_on_with_text_is_rejected(folder: Path) -> None:
    """A timed item moves on by itself: it cannot carry a line."""
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["text"] = "Wait for me."
    manifest["items"][IMAGE]["moveOn"] = 2
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1
    assert problems[0].startswith(f"manifest.json: items[{IMAGE}].moveOn:")
    assert "non-empty" in problems[0] and '"text"' in problems[0]


@pytest.mark.parametrize("role, value", [
    ("image", "media"),     # media only on an animation or a video
    ("text", "media"),
    ("image", -0.5),        # seconds at least 0
    ("anim", -1),
    ("anim", "frames"),     # no other word
    ("video", True),
])
def test_move_on_bad_forms_are_rejected(folder: Path, role: str,
                                        value: Any) -> None:
    manifest = read_manifest(folder)
    items = manifest["items"]
    if role == "text":
        items.append({"id": "timed-line", "type": "text", "moveOn": value})
        index = len(items) - 1
    else:
        index = {"image": IMAGE, "anim": ANIM, "video": VIDEO}[role]
        items[index].pop("text", None)
        items[index]["moveOn"] = value
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert problems, f"moveOn {value!r} on {role} passed"
    assert all(p.startswith(f"manifest.json: items[{index}]")
               for p in problems), problems


def test_text_item_thought_with_text_passes(folder: Path) -> None:
    """A `text` item with `thought: true` and text is a valid thought line."""
    manifest = read_manifest(folder)
    manifest["items"].append({
        "id": "thought-after-video", "type": "text", "speaker": "Mei",
        "thought": True,
        "text": "I should have said something then.",
    })
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_thought_false_is_accepted(folder: Path) -> None:
    """`thought: false` is the default and never a problem."""
    manifest = read_manifest(folder)
    manifest["items"][2]["thought"] = False
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


def test_extra_unreferenced_file_is_tolerated(folder: Path) -> None:
    """A folder may carry extra files (e.g. the converter build ledger)."""
    (folder / "build-ledger.json").write_text('{"sources": []}\n',
                                              encoding="utf-8")
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


# ---------------------------------------------------------------------------
# Output contract
# ---------------------------------------------------------------------------

def test_cli_prints_one_line_per_problem(folder: Path) -> None:
    name = read_manifest(folder)["items"][0]["file"]
    (folder / name).unlink()
    manifest = read_manifest(folder)
    manifest["items"][1]["id"] = manifest["items"][0]["id"]
    write_manifest(folder, manifest)

    proc = run_cli(folder)
    assert proc.returncode != 0
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    assert len(lines) == 2
    assert any("does not exist" in line for line in lines)
    assert any("duplicate id" in line for line in lines)


def test_cli_exits_nonzero_on_missing_folder(tmp_path: Path) -> None:
    proc = run_cli(tmp_path / "absent")
    assert proc.returncode != 0
    assert "not a directory" in proc.stderr


# ---------------------------------------------------------------------------
# Branches (docs/content-format.md § Branches)
# ---------------------------------------------------------------------------

@pytest.fixture
def branch_folder(tmp_path: Path) -> Path:
    """A throwaway copy of the tools/data/branches-example folder."""
    copy = tmp_path / "branch-novel"
    shutil.copytree(BRANCH_EXAMPLE, copy)
    return copy


def test_branch_example_folder_passes() -> None:
    """The branch fixture validates cleanly, schema and cross-field rules."""
    assert problems_of(BRANCH_EXAMPLE) == []
    proc = run_cli(BRANCH_EXAMPLE)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_create_md_branch_example_matches_fixture() -> None:
    """The CREATE.md worked example IS the branch fixture: extracting the
    manifest with `branches` from the guide and comparing it to
    tools/data/branches-example keeps prose, example, and validation in
    lockstep (the pattern of the Phase 2 acceptance criterion)."""
    text = CREATE_MD.read_text(encoding="utf-8")
    blocks = re.findall(r"^```json\n(.*?)^```", text, re.DOTALL | re.MULTILINE)
    branch_blocks = [b for b in blocks if '"branches"' in b]
    assert len(branch_blocks) == 1
    assert json.loads(branch_blocks[0]) == read_manifest(BRANCH_EXAMPLE)


def test_empty_branches_array_is_valid(folder: Path) -> None:
    """`branches` is optional and may be empty."""
    manifest = read_manifest(folder)
    manifest["branches"] = []
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_route_result_defaults_to_ending(branch_folder: Path) -> None:
    """Omitting `result` is valid and means "ending": the schema declares
    the default, so no validator rule is needed."""
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert schema["$defs"]["route"]["properties"]["result"]["default"] == \
        "ending"
    manifest = read_manifest(branch_folder)
    del manifest["branches"][1]["routes"][0]["result"]
    write_manifest(branch_folder, manifest)
    assert problems_of(branch_folder) == []
    proc = run_cli(branch_folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_decision_without_continuing_route_passes(branch_folder: Path) -> None:
    """A pure-choice decision — no continuingRoute, no continueAt, routes
    that return to the decision — is valid."""
    manifest = read_manifest(branch_folder)
    decision = manifest["branches"][0]
    del decision["continuingRoute"]
    del decision["continueAt"]
    write_manifest(branch_folder, manifest)
    assert problems_of(branch_folder) == []
    proc = run_cli(branch_folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_nested_continuing_routes_sharing_an_ending_pass(
        branch_folder: Path) -> None:
    """Nested decisions whose continuing routes end on the same item and
    join at the same `continueAt` (docs/plan.md Phase 13, shared endings)
    are valid: the inner `continueAt` lies past the enclosing route."""
    manifest = read_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"][:6]]
    manifest["branches"] = [
        {
            "id": "outer", "after": ids[0], "prompt": "Outer?",
            "routes": [
                {"id": "o-alt", "label": "Outer alt", "start": ids[1],
                 "end": ids[1], "result": "return"},
                {"id": "o-cont", "label": "Outer cont", "start": ids[2],
                 "end": ids[4]},
            ],
            "continuingRoute": "o-cont", "continueAt": ids[5],
        },
        {
            "id": "inner", "after": ids[2], "prompt": "Inner?",
            "routes": [
                {"id": "n-alt", "label": "Inner alt", "start": ids[3],
                 "end": ids[3], "result": "return"},
                {"id": "n-cont", "label": "Inner cont", "start": ids[4],
                 "end": ids[4]},
            ],
            "continuingRoute": "n-cont", "continueAt": ids[5],
        },
    ]
    write_manifest(branch_folder, manifest)
    assert problems_of(branch_folder) == []


def test_continue_routes_into_the_join_pass(branch_folder: Path) -> None:
    """`result: "continue"` on a decision with continuingRoute/continueAt is
    valid (docs/plan.md Phase 38), on the continuing route itself too,
    where it is moot like the other results."""
    manifest = read_manifest(branch_folder)
    decision = manifest["branches"][0]
    decision["routes"][1]["result"] = "continue"  # leave, on cafe-choice
    decision["routes"][0]["result"] = "continue"  # stay, its continuingRoute
    write_manifest(branch_folder, manifest)
    assert problems_of(branch_folder) == []
    proc = run_cli(branch_folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_continue_route_without_a_join_rejected(branch_folder: Path) -> None:
    """A pure choice has no join: a "continue" route there is a problem,
    one line per such route, at its `result`."""
    manifest = read_manifest(branch_folder)
    decision = manifest["branches"][0]
    del decision["continuingRoute"]
    del decision["continueAt"]
    decision["routes"][1]["result"] = "continue"
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith(
        "manifest.json: branches[0].routes[1].result:")
    assert '"continue" needs the decision\'s continuingRoute and continueAt' \
        in problems[0]


def test_continue_route_with_half_a_join_rejected(branch_folder: Path) -> None:
    """With continueAt but no continuingRoute there is still no join: the
    pairing problem and the "continue" route are both reported."""
    manifest = read_manifest(branch_folder)
    decision = manifest["branches"][0]
    del decision["continuingRoute"]
    decision["routes"][1]["result"] = "continue"
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 2
    assert any(p.startswith("manifest.json: branches[0].continueAt:")
               and "allowed only with continuingRoute" in p
               for p in problems)
    assert any(p.startswith("manifest.json: branches[0].routes[1].result:")
               and "no join to continue to" in p
               for p in problems)


def test_unknown_route_result_rejected(branch_folder: Path) -> None:
    """The schema's enum is "return", "ending" and "continue" only."""
    manifest = read_manifest(branch_folder)
    manifest["branches"][0]["routes"][1]["result"] = "join"
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith(
        "manifest.json: branches[0].routes[1].result:")


def test_duplicate_branch_id_rejected(branch_folder: Path) -> None:
    manifest = read_manifest(branch_folder)
    manifest["branches"].append(manifest["branches"][0])
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: branches[2].id:")
    assert "duplicate id" in problems[0] and "cafe-choice" in problems[0]


def test_branch_id_collides_with_item_id(branch_folder: Path) -> None:
    manifest = read_manifest(branch_folder)
    manifest["branches"][0]["id"] = "intro-001"
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: branches[0].id:")
    assert "duplicate id" in problems[0]


def test_duplicate_route_id_rejected(branch_folder: Path) -> None:
    manifest = read_manifest(branch_folder)
    manifest["branches"][0]["routes"][1]["id"] = "stay"
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: branches[0].routes[1].id:")
    assert "duplicate route id" in problems[0]


def test_unresolved_after_ref_rejected(branch_folder: Path) -> None:
    manifest = read_manifest(branch_folder)
    manifest["branches"][0]["after"] = "ghost-099"
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: branches[0].after:")
    assert "no item has id 'ghost-099'" in problems[0]


def test_unresolved_route_start_ref_rejected(branch_folder: Path) -> None:
    manifest = read_manifest(branch_folder)
    manifest["branches"][0]["routes"][0]["start"] = "ghost-099"
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: branches[0].routes[0].start:")
    assert "no item has id 'ghost-099'" in problems[0]


def test_unresolved_continue_at_ref_rejected(branch_folder: Path) -> None:
    manifest = read_manifest(branch_folder)
    manifest["branches"][1]["continueAt"] = "ghost-099"
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: branches[1].continueAt:")
    assert "no item has id 'ghost-099'" in problems[0]


def test_route_start_after_end_rejected(branch_folder: Path) -> None:
    """A route's `start` must not come after its `end` in array order."""
    manifest = read_manifest(branch_folder)
    route = manifest["branches"][0]["routes"][0]
    route["start"], route["end"] = "tea-007", "tea-006"
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: branches[0].routes[0].start:")
    assert "must not come after its end" in problems[0]


def test_overlapping_route_spans_rejected(branch_folder: Path) -> None:
    """Spans of one decision must be pairwise disjoint."""
    manifest = read_manifest(branch_folder)
    manifest["branches"][1]["routes"][1]["start"] = "tea-006"
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: branches[1].routes[1]:")
    assert "overlaps the span" in problems[0]


def test_route_span_contains_after_rejected(branch_folder: Path) -> None:
    """No route span may contain its own decision's `after` item."""
    manifest = read_manifest(branch_folder)
    manifest["branches"][0]["after"] = "tea-006"  # inside the stay span
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: branches[0].routes[0].start:")
    assert "contains the decision's after item" in problems[0]


def test_route_starts_before_after_rejected(branch_folder: Path) -> None:
    """Every route of a decision starts after its `after` item."""
    manifest = read_manifest(branch_folder)
    manifest["branches"][0]["after"] = "cafe-008"
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 2  # one per offending route
    assert all(p.startswith("manifest.json: branches[0].routes[")
               and "must start after the decision's after item" in p
               for p in problems)


def test_continuing_route_without_continue_at_rejected(branch_folder: Path) -> None:
    manifest = read_manifest(branch_folder)
    del manifest["branches"][1]["continueAt"]
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: branches[1].continueAt:")
    assert "required when continuingRoute is present" in problems[0]


def test_continue_at_without_continuing_route_rejected(branch_folder: Path) -> None:
    """`continueAt` is allowed only with `continuingRoute`."""
    manifest = read_manifest(branch_folder)
    del manifest["branches"][1]["continuingRoute"]
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: branches[1].continueAt:")
    assert "allowed only with continuingRoute" in problems[0]


def test_continuing_route_must_name_a_route(branch_folder: Path) -> None:
    manifest = read_manifest(branch_folder)
    manifest["branches"][1]["continuingRoute"] = "nope"
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith(
        "manifest.json: branches[1].continuingRoute:")
    assert "names no route of this decision" in problems[0]


def test_continue_at_before_route_end_rejected(branch_folder: Path) -> None:
    """`continueAt` must resolve to an item after every route end."""
    manifest = read_manifest(branch_folder)
    manifest["branches"][1]["continueAt"] = "home-010"
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: branches[1].continueAt:")
    assert "after every route end" in problems[0]


def test_branch_prompt_too_long_rejected(branch_folder: Path) -> None:
    manifest = read_manifest(branch_folder)
    manifest["branches"][0]["prompt"] = "y" * 200
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: branches[0].prompt:")
    assert "shorter than 200 characters" in problems[0]


def test_route_label_too_long_rejected(branch_folder: Path) -> None:
    manifest = read_manifest(branch_folder)
    manifest["branches"][0]["routes"][0]["label"] = "x" * 120
    write_manifest(branch_folder, manifest)
    problems = problems_of(branch_folder)
    assert len(problems) == 1
    assert problems[0].startswith(
        "manifest.json: branches[0].routes[0].label:")
    assert "shorter than 120 characters" in problems[0]


def test_branch_rules_reported_without_schema() -> None:
    """branches_problems is the validator's own rule set, not just schema
    fallthrough: it reports on a bare manifest dict."""
    manifest = {
        "items": [{"id": "a"}, {"id": "b"}, {"id": "c"}],
        "branches": [{
            "id": "d1", "after": "ghost", "prompt": "P?",
            "routes": [{"id": "r", "label": "R", "start": "b", "end": "a"}],
            "continueAt": "c",
        }],
    }
    problems = validate_content.branches_problems(manifest)
    assert any(p.startswith("manifest.json: branches[0].after:") for p in problems)
    assert any("must not come after its end" in p for p in problems)
    assert any("allowed only with continuingRoute" in p for p in problems)
    assert len(problems) == 3


# A decision that follows an earlier one (docs/content-format.md
# § Branches, rules 26 and 27; docs/plan.md Phase 60 item 5).

def follows_manifest(folder: Path) -> dict[str, Any]:
    """The branch fixture's 11 items with two decisions: `first` off item
    0 (routes p at 1, q at 2, r at 3, the continuing route, joining at 4),
    and `second` off item 4 following it (x at 5 when p, y at 6..7 when
    q, z at 8 without `when`, so on r, the continuing route, joining at
    9)."""
    manifest = read_manifest(folder)
    ids = [item["id"] for item in manifest["items"]]
    manifest["branches"] = [
        {
            "id": "first", "after": ids[0], "prompt": "Which?",
            "routes": [
                {"id": "p", "label": "P", "start": ids[1], "end": ids[1],
                 "result": "continue"},
                {"id": "q", "label": "Q", "start": ids[2], "end": ids[2],
                 "result": "continue"},
                {"id": "r", "label": "R", "start": ids[3], "end": ids[3]},
            ],
            "continuingRoute": "r", "continueAt": ids[4],
        },
        {
            "id": "second", "after": ids[4], "prompt": "So far?",
            "follows": "first",
            "routes": [
                {"id": "x", "label": "After P", "start": ids[5],
                 "end": ids[5], "result": "continue", "when": ["p"]},
                {"id": "y", "label": "After Q", "start": ids[6],
                 "end": ids[7], "result": "continue", "when": ["q"]},
                {"id": "z", "label": "After R", "start": ids[8],
                 "end": ids[8]},
            ],
            "continuingRoute": "z", "continueAt": ids[9],
        },
    ]
    return manifest


def follows_problems(folder: Path, manifest: dict[str, Any]) -> list[str]:
    write_manifest(folder, manifest)
    return problems_of(folder)


def test_a_following_decision_passes(branch_folder: Path) -> None:
    manifest = follows_manifest(branch_folder)
    assert follows_problems(branch_folder, manifest) == []
    proc = run_cli(branch_folder, "--strict")
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_every_route_may_give_when(branch_folder: Path) -> None:
    manifest = follows_manifest(branch_folder)
    manifest["branches"][1]["routes"][2]["when"] = ["r"]
    manifest["branches"][1]["routes"][0]["when"] = ["p"]
    assert follows_problems(branch_folder, manifest) == []


def test_a_pick_no_route_takes_passes_on_at_continue_at(
        branch_folder: Path) -> None:
    """No route takes r: a reader who picked it passes on to
    continueAt, which the decision has."""
    manifest = follows_manifest(branch_folder)
    second = manifest["branches"][1]
    second["routes"] = second["routes"][:2]
    second["routes"][1]["end"] = manifest["items"][8]["id"]
    second["continuingRoute"] = "y"
    assert follows_problems(branch_folder, manifest) == []


def test_follows_naming_no_decision_rejected(branch_folder: Path) -> None:
    manifest = follows_manifest(branch_folder)
    manifest["branches"][1]["follows"] = "ghost"
    problems = follows_problems(branch_folder, manifest)
    assert problems == [
        "manifest.json: branches[1].follows: names no decision ('ghost')"]


def test_follows_naming_itself_rejected(branch_folder: Path) -> None:
    manifest = follows_manifest(branch_folder)
    manifest["branches"][1]["follows"] = "second"
    problems = follows_problems(branch_folder, manifest)
    assert problems == [
        "manifest.json: branches[1].follows: names its own decision; it "
        "must name another"]


def test_follows_a_later_decision_rejected(branch_folder: Path) -> None:
    manifest = follows_manifest(branch_folder)
    manifest["branches"][0]["follows"] = "second"
    for route in manifest["branches"][0]["routes"]:
        route["when"] = [{"p": "x", "q": "y", "r": "z"}[route["id"]]]
    problems = follows_problems(branch_folder, manifest)
    assert problems == [
        "manifest.json: branches[0].follows: must name a decision whose "
        "after item comes before this decision's after item items[0] "
        "(found 'second', after items[4])"]


def test_follows_an_enclosing_decision_rejected(branch_folder: Path) -> None:
    """A decision inside a route of the one it names: its routes would be
    the reader's pick, not something to follow."""
    manifest = read_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    manifest["branches"] = [
        {
            "id": "outer", "after": ids[0], "prompt": "Outer?",
            "routes": [
                {"id": "o-a", "label": "A", "start": ids[1], "end": ids[4]},
                {"id": "o-b", "label": "B", "start": ids[5], "end": ids[5]},
            ],
        },
        {
            "id": "inner", "after": ids[1], "prompt": "Inner?",
            "follows": "outer",
            "routes": [
                {"id": "i-a", "label": "IA", "start": ids[2], "end": ids[2],
                 "when": ["o-a"]},
                {"id": "i-b", "label": "IB", "start": ids[3], "end": ids[4]},
            ],
        },
    ]
    problems = follows_problems(branch_folder, manifest)
    assert problems == [
        "manifest.json: branches[1].follows: names 'outer', a decision "
        "enclosing this one (its after item items[1] lies in route 'o-a')"]


def test_when_without_follows_rejected(branch_folder: Path) -> None:
    manifest = follows_manifest(branch_folder)
    del manifest["branches"][1]["follows"]
    problems = follows_problems(branch_folder, manifest)
    assert problems == [
        "manifest.json: branches[1].routes[0].when: is allowed only on a "
        "decision with follows",
        "manifest.json: branches[1].routes[1].when: is allowed only on a "
        "decision with follows",
    ]


def test_when_naming_no_route_of_the_followed_decision_rejected(
        branch_folder: Path) -> None:
    manifest = follows_manifest(branch_folder)
    manifest["branches"][1]["routes"][0]["when"] = ["p", "ghost"]
    problems = follows_problems(branch_folder, manifest)
    assert problems == [
        "manifest.json: branches[1].routes[0].when[1]: names no route of "
        "decision 'first' ('ghost')"]


def test_a_route_id_in_two_whens_rejected(branch_folder: Path) -> None:
    manifest = follows_manifest(branch_folder)
    manifest["branches"][1]["routes"][1]["when"] = ["q", "p"]
    problems = follows_problems(branch_folder, manifest)
    assert problems == [
        "manifest.json: branches[1].routes[1].when[1]: route 'p' is "
        "already taken by branches[1].routes[0]"]


def test_two_routes_without_when_rejected(branch_folder: Path) -> None:
    manifest = follows_manifest(branch_folder)
    del manifest["branches"][1]["routes"][1]["when"]
    problems = follows_problems(branch_folder, manifest)
    assert problems == [
        "manifest.json: branches[1].routes[2]: at most one route of a "
        "following decision may have no when (branches[1].routes[1] has "
        "none either)"]


def test_a_pick_no_route_takes_needs_continue_at(branch_folder: Path) -> None:
    """No route takes r and the decision is a pure choice: there is
    nowhere to pass on to."""
    manifest = follows_manifest(branch_folder)
    second = manifest["branches"][1]
    second["routes"] = second["routes"][:2]
    second["routes"][1]["end"] = manifest["items"][8]["id"]
    for route in second["routes"]:
        del route["result"]
    del second["continuingRoute"]
    del second["continueAt"]
    problems = follows_problems(branch_folder, manifest)
    assert problems == [
        "manifest.json: branches[1].follows: no route takes route 'r' of "
        "decision 'first', so a reader who picked it passes this decision "
        "on to its continueAt: it needs continuingRoute and continueAt"]


@pytest.mark.parametrize("routes_when, field", [
    ([], "branches[1].routes[0].when"),
    (["p", "p"], "branches[1].routes[0].when"),
    ("p", "branches[1].routes[0].when"),
    ([["p", "first"]], "branches[1].routes[0].when[0]"),
    ([["p", 3, "x"]], "branches[1].routes[0].when[0]"),
])
def test_when_shape_is_the_schemas(branch_folder: Path, routes_when: Any,
                                   field: str) -> None:
    """A non-empty array of distinct ids: the schema says so."""
    manifest = follows_manifest(branch_folder)
    manifest["branches"][1]["routes"][0]["when"] = routes_when
    problems = follows_problems(branch_folder, manifest)
    assert problems, problems
    assert all(p.startswith(f"manifest.json: {field}") for p in problems), \
        problems


def nested_follows_manifest(folder: Path) -> dict[str, Any]:
    """`when` paths (docs/plan.md Phase 61 item 11): `first` off item 0
    (p at 1, q at 2..5, the continuing route, joining at 6); `inner` off
    item 2 inside q (k at 3, t at 4, the continuing route, joining at 5);
    `second` off item 6 following `first`: x at 7 when p, y at 8 when q
    then k, z at 9 when q then t, the continuing route, joining at 10."""
    manifest = read_manifest(folder)
    ids = [item["id"] for item in manifest["items"]]
    manifest["branches"] = [
        {
            "id": "first", "after": ids[0], "prompt": "Which?",
            "routes": [
                {"id": "p", "label": "P", "start": ids[1], "end": ids[1],
                 "result": "continue"},
                {"id": "q", "label": "Q", "start": ids[2], "end": ids[5]},
            ],
            "continuingRoute": "q", "continueAt": ids[6],
        },
        {
            "id": "inner", "after": ids[2], "prompt": "Inside?",
            "routes": [
                {"id": "k", "label": "K", "start": ids[3], "end": ids[3],
                 "result": "continue"},
                {"id": "t", "label": "T", "start": ids[4], "end": ids[4]},
            ],
            "continuingRoute": "t", "continueAt": ids[5],
        },
        {
            "id": "second", "after": ids[6], "prompt": "So far?",
            "follows": "first",
            "routes": [
                {"id": "x", "label": "After P", "start": ids[7],
                 "end": ids[7], "result": "continue", "when": ["p"]},
                {"id": "y", "label": "After K", "start": ids[8],
                 "end": ids[8], "result": "continue",
                 "when": [["q", "inner", "k"]]},
                {"id": "z", "label": "After T", "start": ids[9],
                 "end": ids[9], "when": [["q", "inner", "t"]]},
            ],
            "continuingRoute": "z", "continueAt": ids[10],
        },
    ]
    return manifest


def test_a_when_path_names_a_nested_decisions_route(
        branch_folder: Path) -> None:
    manifest = nested_follows_manifest(branch_folder)
    assert follows_problems(branch_folder, manifest) == []
    proc = run_cli(branch_folder, "--strict")
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_the_route_without_when_takes_the_paths_none_names(
        branch_folder: Path) -> None:
    manifest = nested_follows_manifest(branch_folder)
    del manifest["branches"][2]["routes"][2]["when"]
    assert follows_problems(branch_folder, manifest) == []


def test_a_nested_outcome_no_route_takes_passes_on(
        branch_folder: Path) -> None:
    manifest = nested_follows_manifest(branch_folder)
    second = manifest["branches"][2]
    second["routes"] = second["routes"][:2]
    second["routes"][1]["end"] = manifest["items"][9]["id"]
    second["continuingRoute"] = "y"
    assert follows_problems(branch_folder, manifest) == []
    for route in second["routes"]:
        del route["result"]
    del second["continuingRoute"]
    del second["continueAt"]
    assert follows_problems(branch_folder, manifest) == [
        "manifest.json: branches[2].follows: no route takes outcome "
        "['q', 'inner', 't'] of decision 'first', so a reader who picked "
        "it passes this decision on to its continueAt: it needs "
        "continuingRoute and continueAt"]


@pytest.mark.parametrize("when, problem", [
    ([["q", "inner", "k", "t"]],
     "branches[2].routes[1].when[0]: a path must end on a route id: a "
     "route, then a decision nested in it and one of its routes, and so on "
     "(found 4 ids)"),
    ([["p", "inner", "k"]],
     "branches[2].routes[1].when[0][1]: decision 'inner' is not nested in "
     "route 'p' of decision 'first' (its after item items[2] lies outside "
     "items[1]..items[1])"),
    ([["q", "ghost", "k"]],
     "branches[2].routes[1].when[0][1]: names no decision ('ghost')"),
    ([["q", "inner", "zz"]],
     "branches[2].routes[1].when[0][2]: names no route of decision "
     "'inner' ('zz')"),
    ([["zz", "inner", "k"]],
     "branches[2].routes[1].when[0][0]: names no route of decision "
     "'first' ('zz')"),
])
def test_a_when_path_that_names_no_outcome_rejected(
        branch_folder: Path, when: list[Any], problem: str) -> None:
    manifest = nested_follows_manifest(branch_folder)
    manifest["branches"][2]["routes"][1]["when"] = when
    problems = follows_problems(branch_folder, manifest)
    assert f"manifest.json: {problem}" in problems, problems


def test_a_route_id_and_a_path_below_it_overlap(branch_folder: Path) -> None:
    manifest = nested_follows_manifest(branch_folder)
    manifest["branches"][2]["routes"][1]["when"] = ["q"]
    assert follows_problems(branch_folder, manifest) == [
        "manifest.json: branches[2].routes[2].when[0]: path ['q', 'inner', "
        "'t'] overlaps route 'q' (a route id covers every outcome under "
        "it), taken by branches[2].routes[1]"]


def test_a_path_in_two_whens_rejected(branch_folder: Path) -> None:
    manifest = nested_follows_manifest(branch_folder)
    manifest["branches"][2]["routes"][1]["when"] = [["q", "inner", "t"]]
    assert follows_problems(branch_folder, manifest) == [
        "manifest.json: branches[2].routes[2].when[0]: path ['q', 'inner', "
        "'t'] is already taken by branches[2].routes[1]"]


def test_one_route_refined_by_two_decisions_rejected() -> None:
    """Paths through one route name one nested decision next."""
    clash = validate_content._outcome_clash(
        ("q", "other", "m"), {("q", "inner", "k"): 1})
    assert clash is not None
    other, why = clash
    assert other == ("q", "inner", "k")
    assert why == (
        "path ['q', 'other', 'm'] refines route 'q' by decision 'other', "
        "but path ['q', 'inner', 'k'] refines it by decision 'inner' (one "
        "nested decision per route), taken by")
    assert validate_content._outcome_clash(
        ("q", "inner", "t"), {("q", "inner", "k"): 1}) is None


def test_follows_must_be_an_id(branch_folder: Path) -> None:
    manifest = follows_manifest(branch_folder)
    manifest["branches"][1]["follows"] = 3
    problems = follows_problems(branch_folder, manifest)
    assert len(problems) == 1
    assert problems[0].startswith("manifest.json: branches[1].follows:")


# Shared spans (docs/content-format.md § Branches, rules 28 to 30;
# docs/plan.md Phase 60 item 9e).

def shared_manifest(folder: Path) -> dict[str, Any]:
    """The branch fixture's 11 items with one decision, `fork`, off item 1:
    routes a at 2 (then the span `fall`), b at 3 (then `rest`) and c at 4,
    the continuing route, joining at 8; shared spans `fall` at 5..6
    ("continue") and `rest` at 7 ("ending")."""
    manifest = read_manifest(folder)
    ids = [item["id"] for item in manifest["items"]]
    manifest["branches"] = [{
        "id": "fork", "after": ids[1], "prompt": "Which way?",
        "routes": [
            {"id": "a", "label": "A", "start": ids[2], "end": ids[2],
             "result": "return", "then": "fall"},
            {"id": "b", "label": "B", "start": ids[3], "end": ids[3],
             "then": "rest"},
            {"id": "c", "label": "C", "start": ids[4], "end": ids[4]},
        ],
        "shared": [
            {"id": "fall", "start": ids[5], "end": ids[6],
             "result": "continue"},
            {"id": "rest", "start": ids[7], "end": ids[7],
             "result": "ending"},
        ],
        "continuingRoute": "c", "continueAt": ids[8],
    }]
    return manifest


def nested_shared_manifest(folder: Path) -> dict[str, Any]:
    """`outer` off item 0 (o1 at 1..5, o2 at 6, the continuing route,
    joining at 9; the span `fall` at 7..8, "continue"), and `inner` off
    item 2 inside o1 (i1 at 3, then `fall`, the outer decision's span; i2
    at 4, the continuing route, joining at 5)."""
    manifest = read_manifest(folder)
    ids = [item["id"] for item in manifest["items"]]
    manifest["branches"] = [
        {
            "id": "outer", "after": ids[0], "prompt": "Outer?",
            "routes": [
                {"id": "o1", "label": "O1", "start": ids[1], "end": ids[5]},
                {"id": "o2", "label": "O2", "start": ids[6], "end": ids[6]},
            ],
            "shared": [{"id": "fall", "start": ids[7], "end": ids[8],
                        "result": "continue"}],
            "continuingRoute": "o2", "continueAt": ids[9],
        },
        {
            "id": "inner", "after": ids[2], "prompt": "Inner?",
            "routes": [
                {"id": "i1", "label": "I1", "start": ids[3], "end": ids[3],
                 "then": "fall"},
                {"id": "i2", "label": "I2", "start": ids[4], "end": ids[4]},
            ],
            "continuingRoute": "i2", "continueAt": ids[5],
        },
    ]
    return manifest


def shared_problems(folder: Path, manifest: dict[str, Any]) -> list[str]:
    write_manifest(folder, manifest)
    return problems_of(folder)


def test_shared_spans_after_the_routes_pass(branch_folder: Path) -> None:
    manifest = shared_manifest(branch_folder)
    assert shared_problems(branch_folder, manifest) == []


@pytest.mark.parametrize("result", ["ending", "return", "continue", None])
def test_each_span_result_passes(branch_folder: Path,
                                 result: str | None) -> None:
    manifest = shared_manifest(branch_folder)
    span = manifest["branches"][0]["shared"][0]
    if result is None:
        del span["result"]  # "ending", the default
    else:
        span["result"] = result
    assert shared_problems(branch_folder, manifest) == []


def test_span_result_defaults_to_ending() -> None:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    result = schema["$defs"]["sharedSpan"]["properties"]["result"]
    assert result["default"] == "ending"
    assert result["enum"] == ["return", "ending", "continue"]


def test_a_nested_route_may_name_an_enclosing_span(
        branch_folder: Path) -> None:
    manifest = nested_shared_manifest(branch_folder)
    assert shared_problems(branch_folder, manifest) == []


def test_the_continuing_route_may_name_its_own_continue_span(
        branch_folder: Path) -> None:
    manifest = shared_manifest(branch_folder)
    manifest["branches"][0]["routes"][2]["then"] = "fall"
    assert shared_problems(branch_folder, manifest) == []


def test_a_pure_choice_may_share_an_ending_span(branch_folder: Path) -> None:
    manifest = shared_manifest(branch_folder)
    decision = manifest["branches"][0]
    del decision["continuingRoute"]
    del decision["continueAt"]
    decision["shared"][0]["result"] = "ending"
    assert shared_problems(branch_folder, manifest) == []


def test_a_span_id_may_not_repeat_a_route_id(branch_folder: Path) -> None:
    manifest = shared_manifest(branch_folder)
    decision = manifest["branches"][0]
    decision["shared"][1]["id"] = "a"
    del decision["routes"][1]["then"]
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[0].shared[1].id: duplicate span id 'a' "
        "(first used by branches[0].routes[0])"]


def test_span_ids_are_unique(branch_folder: Path) -> None:
    manifest = shared_manifest(branch_folder)
    decision = manifest["branches"][0]
    decision["shared"][1]["id"] = "fall"
    del decision["routes"][1]["then"]
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[0].shared[1].id: duplicate span id 'fall' "
        "(first used by branches[0].shared[0])"]


def test_a_span_start_must_resolve(branch_folder: Path) -> None:
    manifest = shared_manifest(branch_folder)
    manifest["branches"][0]["shared"][0]["start"] = "ghost"
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[0].shared[0].start: no item has id "
        "'ghost'"]


def test_a_span_start_may_not_follow_its_end(branch_folder: Path) -> None:
    manifest = shared_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    span = manifest["branches"][0]["shared"][0]
    span["start"], span["end"] = ids[6], ids[5]
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[0].shared[0].start: shared span start "
        "items[6] must not come after its end items[5] in array order"]


@pytest.mark.parametrize("span, why", [
    ((0, 0), "shared span must start after the decision's after item "
             "items[1] (found items[0])"),
    ((0, 1), "shared span items[0]..items[1] contains the decision's after "
             "item items[1]"),
])
def test_a_span_comes_after_the_decisions_after_item(
        branch_folder: Path, span: tuple[int, int], why: str) -> None:
    manifest = shared_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    rest = manifest["branches"][0]["shared"][1]
    rest["start"], rest["end"] = ids[span[0]], ids[span[1]]
    assert shared_problems(branch_folder, manifest) == [
        f"manifest.json: branches[0].shared[1].start: {why}"]


@pytest.mark.parametrize("span, other", [
    ((4, 4), "items[4]..items[4] of branches[0].routes[2]"),
    ((6, 7), "items[5]..items[6] of branches[0].shared[0]"),
])
def test_a_span_overlaps_no_route_or_span(
        branch_folder: Path, span: tuple[int, int], other: str) -> None:
    manifest = shared_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    rest = manifest["branches"][0]["shared"][1]
    rest["start"], rest["end"] = ids[span[0]], ids[span[1]]
    assert shared_problems(branch_folder, manifest) == [
        f"manifest.json: branches[0].shared[1]: shared span "
        f"items[{span[0]}]..items[{span[1]}] overlaps the span {other}"]


@pytest.mark.parametrize("at", [8, 9])
def test_a_span_ends_before_continue_at(branch_folder: Path,
                                        at: int) -> None:
    manifest = shared_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    rest = manifest["branches"][0]["shared"][1]
    rest["start"] = rest["end"] = ids[at]
    assert shared_problems(branch_folder, manifest) == [
        f"manifest.json: branches[0].shared[1].end: shared span must end "
        f"before the decision's continueAt items[8] (found items[{at}])"]


def test_a_continue_span_needs_the_join(branch_folder: Path) -> None:
    manifest = shared_manifest(branch_folder)
    decision = manifest["branches"][0]
    del decision["continuingRoute"]
    del decision["continueAt"]
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[0].shared[0].result: \"continue\" needs "
        "the decision's continuingRoute and continueAt: without them there "
        "is no join to continue to"]


def holding_manifest(folder: Path) -> dict[str, Any]:
    """`fork` off item 0 (a at 1 and b at 2 going on to `scene`, c at 3
    the continuing route, joining at 10; `scene` at 4..8, "continue", and
    `coda` at 9, "ending"), and `inside` off item 5, inside `scene` (x at
    6, y at 7 the continuing route, joining at 8): a shared span holding a
    decision (since 1.16.0), so in `sharedHolding`; `coda` in `shared`."""
    manifest = read_manifest(folder)
    ids = [item["id"] for item in manifest["items"]]
    manifest["branches"] = [
        {
            "id": "fork", "after": ids[0], "prompt": "Fork?",
            "routes": [
                {"id": "a", "label": "A", "start": ids[1], "end": ids[1],
                 "then": "scene"},
                {"id": "b", "label": "B", "start": ids[2], "end": ids[2],
                 "then": "scene"},
                {"id": "c", "label": "C", "start": ids[3], "end": ids[3]},
            ],
            "shared": [{"id": "coda", "start": ids[9], "end": ids[9]}],
            "sharedHolding": [
                {"id": "scene", "start": ids[4], "end": ids[8],
                 "result": "continue"},
            ],
            "continuingRoute": "c", "continueAt": ids[10],
        },
        {
            "id": "inside", "after": ids[5], "prompt": "Inside?",
            "routes": [
                {"id": "x", "label": "X", "start": ids[6], "end": ids[6]},
                {"id": "y", "label": "Y", "start": ids[7], "end": ids[7]},
            ],
            "continuingRoute": "y", "continueAt": ids[8],
        },
    ]
    return manifest


def test_a_span_may_hold_a_decision(branch_folder: Path) -> None:
    manifest = holding_manifest(branch_folder)
    assert shared_problems(branch_folder, manifest) == []


def test_a_span_holding_a_decision_goes_in_shared_holding(
        branch_folder: Path) -> None:
    """A player older than 1.16.0 enters a `shared` span, so one holding a
    decision is refused there."""
    manifest = holding_manifest(branch_folder)
    fork = manifest["branches"][0]
    fork["shared"] = fork.pop("sharedHolding") + fork["shared"]
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[0].shared[0]: shared span 'scene' holds "
        "decision 'inside' (after items[5]): a span holding a decision goes "
        "in sharedHolding, which a player older than 1.16.0 never enters"]


def test_shared_holding_spans_follow_the_span_rules(
        branch_folder: Path) -> None:
    """Rule 28 over both lists: one id space, no overlap between them."""
    manifest = holding_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    fork = manifest["branches"][0]
    fork["sharedHolding"].append(
        {"id": "coda", "start": ids[8], "end": ids[9]})
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[0].sharedHolding[1].id: duplicate span id "
        "'coda' (first used by branches[0].shared[0])",
        "manifest.json: branches[0].sharedHolding[1]: shared span "
        "items[8]..items[9] overlaps the span items[9]..items[9] of "
        "branches[0].shared[0]",
        "manifest.json: branches[0].sharedHolding[1]: shared span "
        "items[8]..items[9] overlaps the span items[4]..items[8] of "
        "branches[0].sharedHolding[0]"]


def test_a_held_decision_may_join_past_its_spans_end(
        branch_folder: Path) -> None:
    """A join past the span's last item ends the span there, as a join
    past the end of the route holding a nested decision ends that
    route."""
    manifest = holding_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    manifest["branches"][0]["sharedHolding"][0]["end"] = ids[7]
    manifest["branches"][1]["continueAt"] = ids[10]
    assert shared_problems(branch_folder, manifest) == []


def test_a_held_decision_lies_inside_its_span(branch_folder: Path) -> None:
    manifest = holding_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    manifest["branches"][0]["sharedHolding"][0]["end"] = ids[6]
    manifest["branches"][0]["shared"][0]["start"] = ids[8]
    manifest["branches"][0]["shared"][0]["end"] = ids[9]
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[1].routes[1]: route span items[7]..items[7] "
        "leaves shared span 'scene' of decision 'fork' (items[4]..items[6]), "
        "which holds this decision: a decision inside a shared span lies "
        "inside it"]


def test_a_held_decisions_span_lies_inside_too(branch_folder: Path) -> None:
    manifest = holding_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    manifest["branches"][0]["sharedHolding"][0]["end"] = ids[7]
    manifest["branches"][1]["shared"] = [
        {"id": "late", "start": ids[8], "end": ids[8]}]
    manifest["branches"][1]["continueAt"] = ids[9]
    manifest["branches"][1]["routes"][0]["then"] = "late"
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[1].shared[0]: shared span items[8]..items[8] "
        "leaves shared span 'scene' of decision 'fork' (items[4]..items[7]), "
        "which holds this decision: a decision inside a shared span lies "
        "inside it"]


def test_then_reaches_an_enclosing_span_through_a_span(
        branch_folder: Path) -> None:
    """A route of a decision inside a span may name a span of the
    decision holding that span."""
    manifest = holding_manifest(branch_folder)
    manifest["branches"][1]["routes"][0]["then"] = "coda"
    assert shared_problems(branch_folder, manifest) == []


def test_then_may_not_name_the_span_holding_it(branch_folder: Path) -> None:
    manifest = holding_manifest(branch_folder)
    manifest["branches"][1]["routes"][0]["then"] = "scene"
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[1].routes[0].then: names 'scene', which "
        "leads back to shared span 'scene' of decision 'fork', which holds "
        "this route: a reading would go round for ever"]


def test_a_span_may_go_on_to_another(branch_folder: Path) -> None:
    manifest = holding_manifest(branch_folder)
    manifest["branches"][0]["shared"][0]["then"] = "scene"
    manifest["branches"][0]["routes"][1]["then"] = "coda"
    assert shared_problems(branch_folder, manifest) == []


@pytest.mark.parametrize("name, why", [
    ("ghost", "names no shared span of this decision or of one enclosing "
              "it ('ghost')"),
    ("coda", "names its own span ('coda'); it must name another"),
])
def test_a_spans_then_names_another_span(branch_folder: Path, name: str,
                                         why: str) -> None:
    manifest = holding_manifest(branch_folder)
    manifest["branches"][0]["shared"][0]["then"] = name
    assert shared_problems(branch_folder, manifest) == [
        f"manifest.json: branches[0].shared[0].then: {why}"]


def test_span_thens_may_not_go_round(branch_folder: Path) -> None:
    manifest = holding_manifest(branch_folder)
    manifest["branches"][0]["sharedHolding"][0]["then"] = "coda"
    manifest["branches"][0]["shared"][0]["then"] = "scene"
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[0].sharedHolding[0].then: names 'coda', "
        "which leads back to this span: a reading would go round for ever"]


def test_a_span_may_not_lead_back_to_a_span_holding_it(
        branch_folder: Path) -> None:
    """`inside`, a pure choice, gets a span of its own whose then names
    `scene`, the span holding it: a loop."""
    manifest = holding_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    inside = manifest["branches"][1]
    del inside["continuingRoute"], inside["continueAt"]
    inside["routes"][0]["then"] = "aside"
    inside["shared"] = [{"id": "aside", "start": ids[8], "end": ids[8],
                         "then": "scene"}]
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[1].shared[0].then: names 'scene', which "
        "leads back to shared span 'scene' of decision 'fork', which holds "
        "this span: a reading would go round for ever"]


def test_the_continuing_routes_span_chain_must_continue(
        branch_folder: Path) -> None:
    manifest = holding_manifest(branch_folder)
    fork = manifest["branches"][0]
    fork["sharedHolding"][0]["then"] = "coda"
    fork["routes"][2]["then"] = "scene"
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[0].routes[2].then: the continuing route's "
        "then must name a shared span of its own decision whose result is "
        "\"continue\" (found 'scene', which goes on to 'coda', whose "
        "result is \"ending\")"]


def test_the_continuing_route_may_reach_a_continue_span_through_another(
        branch_folder: Path) -> None:
    manifest = holding_manifest(branch_folder)
    fork = manifest["branches"][0]
    fork["shared"][0]["then"] = "scene"
    fork["routes"][2]["then"] = "coda"
    assert shared_problems(branch_folder, manifest) == []


@pytest.mark.parametrize("name", ["ghost", "c"])
def test_then_names_a_span(branch_folder: Path, name: str) -> None:
    manifest = shared_manifest(branch_folder)
    manifest["branches"][0]["routes"][0]["then"] = name
    assert shared_problems(branch_folder, manifest) == [
        f"manifest.json: branches[0].routes[0].then: names no shared span "
        f"of this decision or of one enclosing it ({name!r})"]


def test_then_may_not_name_a_span_of_a_decision_not_enclosing_it(
        branch_folder: Path) -> None:
    manifest = shared_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    manifest["branches"].append({
        "id": "later", "after": ids[8], "prompt": "Later?",
        "routes": [
            {"id": "p", "label": "P", "start": ids[9], "end": ids[9],
             "then": "fall"},
            {"id": "q", "label": "Q", "start": ids[10], "end": ids[10]},
        ],
    })
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[1].routes[0].then: names no shared span "
        "of this decision or of one enclosing it ('fall')"]


def test_the_continuing_routes_span_must_continue(
        branch_folder: Path) -> None:
    manifest = shared_manifest(branch_folder)
    manifest["branches"][0]["routes"][2]["then"] = "rest"
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[0].routes[2].then: the continuing route's "
        "then must name a shared span of its own decision whose result is "
        "\"continue\" (found 'rest', whose result is \"ending\")"]


def test_the_continuing_route_may_not_name_an_enclosing_span(
        branch_folder: Path) -> None:
    manifest = nested_shared_manifest(branch_folder)
    manifest["branches"][1]["routes"][1]["then"] = "fall"
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[1].routes[1].then: the continuing route's "
        "then must name a shared span of its own decision whose result is "
        "\"continue\" (found 'fall' of decision 'outer')"]


@pytest.mark.parametrize("change, field", [
    (lambda d: d.__setitem__("shared", []), "branches[0].shared"),
    (lambda d: d["shared"][0].__setitem__("label", "Fall"),
     "branches[0].shared[0]"),
    (lambda d: d["shared"][0].pop("end"), "branches[0].shared[0]"),
    (lambda d: d["shared"][0].__setitem__("result", "loop"),
     "branches[0].shared[0].result"),
    (lambda d: d["routes"][0].__setitem__("then", 3),
     "branches[0].routes[0].then"),
])
def test_shared_and_then_shapes_are_the_schemas(
        branch_folder: Path, change: Any, field: str) -> None:
    manifest = shared_manifest(branch_folder)
    change(manifest["branches"][0])
    problems = shared_problems(branch_folder, manifest)
    assert problems, problems
    assert any(p.startswith(f"manifest.json: {field}") for p in problems), \
        problems


# Between-only spans (docs/content-format.md § Branches, rule 35;
# docs/plan.md Phase 63 item 3).

def between_manifest(folder: Path) -> dict[str, Any]:
    """The branch fixture's 11 items with one pure choice, `pick`, off
    item 1: routes s1 at 2, s2 at 3 and s3 at 4, each going on to the
    between-only span `gap` at 5..6; items 7..10 follow the region."""
    manifest = read_manifest(folder)
    ids = [item["id"] for item in manifest["items"]]
    manifest["branches"] = [{
        "id": "pick", "after": ids[1], "prompt": "Which path first?",
        "routes": [{"id": f"s{n}", "label": f"S{n}", "start": ids[n + 1],
                    "end": ids[n + 1], "then": "gap"} for n in (1, 2, 3)],
        "shared": [{"id": "gap", "start": ids[5], "end": ids[6],
                    "between": True}],
    }]
    return manifest


def test_a_between_span_on_a_pure_choice_passes(branch_folder: Path) -> None:
    manifest = between_manifest(branch_folder)
    assert shared_problems(branch_folder, manifest) == []
    assert validate_content.reach_warnings(manifest) == []


def test_between_false_passes_anywhere(branch_folder: Path) -> None:
    manifest = shared_manifest(branch_folder)
    manifest["branches"][0]["shared"][0]["between"] = False
    assert shared_problems(branch_folder, manifest) == []


def test_between_is_a_boolean(branch_folder: Path) -> None:
    manifest = between_manifest(branch_folder)
    manifest["branches"][0]["shared"][0]["between"] = "yes"
    problems = shared_problems(branch_folder, manifest)
    assert problems and all(
        p.startswith("manifest.json: branches[0].shared[0]")
        for p in problems), problems


def test_a_between_span_is_on_a_pure_choice_only(
        branch_folder: Path) -> None:
    manifest = shared_manifest(branch_folder)
    decision = manifest["branches"][0]
    decision["shared"][1]["between"] = True  # `rest`, b's span
    problems = shared_problems(branch_folder, manifest)
    assert (
        "manifest.json: branches[0].shared[1].between: is allowed only on "
        "a pure choice (no continuingRoute): with a continuing route the "
        "choice is offered again after every other route already"
    ) in problems, problems


def test_a_between_span_goes_in_shared(branch_folder: Path) -> None:
    manifest = between_manifest(branch_folder)
    decision = manifest["branches"][0]
    decision["sharedHolding"] = decision.pop("shared")
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[0].sharedHolding[0].between: a "
        "between-only span goes in shared: it holds no decision"]


def test_a_between_span_has_no_then(branch_folder: Path) -> None:
    manifest = between_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    decision = manifest["branches"][0]
    decision["shared"][0]["then"] = "coda"
    decision["shared"].append({"id": "coda", "start": ids[7],
                               "end": ids[7]})
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[0].shared[0].between: a between-only span "
        "has no then of its own: after it the choice is offered again"]


@pytest.mark.parametrize("then", [None, "coda"])
def test_every_route_names_the_between_span(branch_folder: Path,
                                            then: str | None) -> None:
    manifest = between_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    decision = manifest["branches"][0]
    decision["shared"].append({"id": "coda", "start": ids[7],
                               "end": ids[7]})
    if then is None:
        del decision["routes"][1]["then"]
    else:
        decision["routes"][1]["then"] = then
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[0].routes[1].then: must name the "
        "between-only span 'gap': every route of its decision goes on to "
        "it"]


def test_only_its_own_routes_name_a_between_span(
        branch_folder: Path) -> None:
    """A route of a decision nested in s1 (made longer: 2..4, holding
    `inner` off item 2 with routes at 3 and 4) and another span of the
    decision may not go on to the between-only span."""
    manifest = between_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    decision = manifest["branches"][0]
    decision["routes"] = [
        {"id": "s1", "label": "S1", "start": ids[2], "end": ids[4],
         "then": "gap"},
        {"id": "s2", "label": "S2", "start": ids[5], "end": ids[5],
         "then": "gap"},
    ]
    decision["shared"] = [
        {"id": "gap", "start": ids[6], "end": ids[6], "between": True},
        {"id": "coda", "start": ids[7], "end": ids[7], "then": "gap"},
    ]
    manifest["branches"].append({
        "id": "inner", "after": ids[2], "prompt": "Inner?",
        "routes": [
            {"id": "i1", "label": "I1", "start": ids[3], "end": ids[3],
             "then": "gap"},
            {"id": "i2", "label": "I2", "start": ids[4], "end": ids[4]},
        ],
        "continuingRoute": "i2", "continueAt": ids[8],
    })
    problems = shared_problems(branch_folder, manifest)
    assert (
        "manifest.json: branches[0].shared[1].then: names the between-only "
        "span 'gap' of decision 'pick': only routes of that decision go on "
        "to it, not a span") in problems, problems
    assert (
        "manifest.json: branches[1].routes[0].then: names the between-only "
        "span 'gap' of decision 'pick': only routes of that decision go on "
        "to it, not a route of another decision") in problems, problems


# Routes that go back (docs/content-format.md § Branches, rule 36;
# docs/plan.md Phase 63 item 8).

def return_manifest(folder: Path) -> dict[str, Any]:
    """The branch fixture's 11 items with `doors` off item 1: red at 2..4
    ("continue") and green at 5, the continuing route, joining at 6. Red
    opens with the confirmation `sure` off item 2: go at 3, and back at 4
    going back to the doors."""
    manifest = read_manifest(folder)
    ids = [item["id"] for item in manifest["items"]]
    manifest["branches"] = [
        {"id": "doors", "after": ids[1], "prompt": "Which door?",
         "routes": [
             {"id": "red", "label": "Red", "start": ids[2], "end": ids[4],
              "result": "continue"},
             {"id": "green", "label": "Green", "start": ids[5],
              "end": ids[5]}],
         "continuingRoute": "green", "continueAt": ids[6]},
        {"id": "sure", "after": ids[2], "prompt": "Open it?",
         "routes": [
             {"id": "go", "label": "Go on", "start": ids[3], "end": ids[3]},
             {"id": "back", "label": "Choose again", "start": ids[4],
              "end": ids[4], "result": "return", "returnTo": "doors"}]},
    ]
    return manifest


def test_a_route_going_back_passes(branch_folder: Path) -> None:
    manifest = return_manifest(branch_folder)
    assert shared_problems(branch_folder, manifest) == []
    # Play all routes never picks it, and its line is not warned on.
    assert validate_content.reach_warnings(manifest) == []


def test_a_route_goes_back_two_levels(branch_folder: Path) -> None:
    """Red made 2..6, green at 7 joining at 8: `sure` off item 2, go at
    3..5 and back at 6; go holds `path` off item 3, on at 4 and back at 5,
    both going back to the doors."""
    manifest = return_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    doors = manifest["branches"][0]
    doors["routes"][0]["end"] = ids[6]
    doors["routes"][1].update(start=ids[7], end=ids[7])
    doors["continueAt"] = ids[8]
    manifest["branches"] = [
        doors,
        {"id": "sure", "after": ids[2], "prompt": "Open it?",
         "routes": [
             {"id": "go", "label": "Go on", "start": ids[3], "end": ids[5]},
             {"id": "back", "label": "Choose again", "start": ids[6],
              "end": ids[6], "result": "return", "returnTo": "doors"}]},
        {"id": "path", "after": ids[3], "prompt": "Which path?",
         "routes": [
             {"id": "on", "label": "Walk on", "start": ids[4],
              "end": ids[4]},
             {"id": "back", "label": "Choose again", "start": ids[5],
              "end": ids[5], "result": "return", "returnTo": "doors"}]},
    ]
    assert shared_problems(branch_folder, manifest) == []
    assert validate_content.reach_warnings(manifest) == []


@pytest.mark.parametrize("name", ["sure", "nowhere"])
def test_return_to_names_an_enclosing_decision(branch_folder: Path,
                                               name: str) -> None:
    manifest = return_manifest(branch_folder)
    manifest["branches"][1]["routes"][1]["returnTo"] = name
    assert shared_problems(branch_folder, manifest) == [
        f"manifest.json: branches[1].routes[1].returnTo: names no decision "
        f"enclosing this one ({name!r}): it goes back to a decision whose "
        f"route or shared span holds this decision"]


def test_return_to_on_a_top_level_decision(branch_folder: Path) -> None:
    manifest = return_manifest(branch_folder)
    manifest["branches"][0]["routes"][0]["result"] = "return"
    manifest["branches"][0]["routes"][0]["returnTo"] = "doors"
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[0].routes[0].returnTo: names no decision "
        "enclosing this one ('doors'): it goes back to a decision whose "
        "route or shared span holds this decision"]


@pytest.mark.parametrize("result", ["ending", "continue", None])
def test_a_route_going_back_returns(branch_folder: Path,
                                    result: str | None) -> None:
    manifest = return_manifest(branch_folder)
    route = manifest["branches"][1]["routes"][1]
    if result is None:
        del route["result"]
    else:
        route["result"] = result
    shown = json.dumps(result or "ending")
    problems = shared_problems(branch_folder, manifest)
    assert (
        f"manifest.json: branches[1].routes[1].returnTo: needs result "
        f"\"return\" on its route (found {shown}), which a player older "
        f"than 1.18.0 acts on") in problems, problems


def test_return_to_is_not_on_the_continuing_route(
        branch_folder: Path) -> None:
    manifest = return_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    sure = manifest["branches"][1]
    sure["continuingRoute"] = "back"
    sure["continueAt"] = ids[5]
    problems = shared_problems(branch_folder, manifest)
    assert (
        "manifest.json: branches[1].routes[1].returnTo: is not allowed on "
        "the continuing route: its end joins at continueAt") in problems, \
        problems


def test_return_to_is_not_with_then(branch_folder: Path) -> None:
    manifest = return_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    manifest["branches"][0]["shared"] = [
        {"id": "hall", "start": ids[6], "end": ids[6]}]
    manifest["branches"][0]["continueAt"] = ids[7]
    manifest["branches"][1]["routes"][1]["then"] = "hall"
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[1].routes[1].returnTo: is not allowed "
        "with then: the route either goes on into a shared span or goes "
        "back"]


def test_not_every_route_goes_back(branch_folder: Path) -> None:
    manifest = return_manifest(branch_folder)
    go = manifest["branches"][1]["routes"][0]
    go.update(result="return", returnTo="doors")
    assert shared_problems(branch_folder, manifest) == [
        "manifest.json: branches[1].routes: every route has returnTo: a "
        "decision needs a route that does not go back, which Play all "
        "routes takes"]


def test_return_to_is_an_id(branch_folder: Path) -> None:
    manifest = return_manifest(branch_folder)
    manifest["branches"][1]["routes"][1]["returnTo"] = 3
    problems = shared_problems(branch_folder, manifest)
    assert problems and all(
        p.startswith("manifest.json: branches[1].routes[1]")
        for p in problems), problems


def test_filler_on_a_route_going_back_passes(branch_folder: Path) -> None:
    """Phase 64 item 3: `filler: true` marks a route going back that holds
    only its choice's text."""
    manifest = return_manifest(branch_folder)
    manifest["branches"][1]["routes"][1]["filler"] = True
    assert shared_problems(branch_folder, manifest) == []
    assert validate_content.reach_warnings(manifest) == []
    assert validate_content.filler_warnings(manifest) == []


def test_play_all_shows_a_route_going_back_with_content_only(
        branch_folder: Path) -> None:
    """The validator's walk takes a route going back with content (item 4
    shown) and passes a filler one by, which it does not warn on."""
    from kinetic_extract import folder_model
    manifest = return_manifest(branch_folder)
    items, branches = manifest["items"], manifest["branches"]
    decisions = folder_model.resolve_decisions(items, branches)
    assert 4 in folder_model.shown_by_play_all(items, decisions)
    assert folder_model.filler_items(decisions) == set()
    branches[1]["routes"][1]["filler"] = True
    decisions = folder_model.resolve_decisions(items, branches)
    assert 4 not in folder_model.shown_by_play_all(items, decisions)
    assert folder_model.filler_items(decisions) == {4}
    assert validate_content.reach_warnings(manifest) == []


@pytest.mark.parametrize("route", [0, None])
def test_filler_needs_return_to(branch_folder: Path,
                                route: int | None) -> None:
    manifest = return_manifest(branch_folder)
    routes = manifest["branches"][1]["routes"]
    if route is None:  # on the route going back, its returnTo dropped
        del routes[1]["returnTo"]
        routes[1]["filler"] = True
        route = 1
    else:
        routes[route]["filler"] = True
    assert shared_problems(branch_folder, manifest) == [
        f"manifest.json: branches[1].routes[{route}].filler: is allowed "
        f"only on a route with returnTo: it marks a route going back that "
        f"holds only its choice's text"]


def test_filler_is_a_boolean(branch_folder: Path) -> None:
    manifest = return_manifest(branch_folder)
    manifest["branches"][1]["routes"][1]["filler"] = "yes"
    problems = shared_problems(branch_folder, manifest)
    assert problems and all(
        p.startswith("manifest.json: branches[1].routes[1]")
        for p in problems), problems


def test_a_filler_route_of_two_items_is_warned_on(
        branch_folder: Path) -> None:
    """Red made 2..5, green at 6 joining at 7: back at 4..5, two items,
    marked filler, draws one warning and no problem."""
    manifest = return_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    doors, sure = manifest["branches"]
    doors["routes"][0]["end"] = ids[5]
    doors["routes"][1].update(start=ids[6], end=ids[6])
    doors["continueAt"] = ids[7]
    sure["routes"][1].update(end=ids[5], filler=True)
    assert shared_problems(branch_folder, manifest) == []
    assert validate_content.filler_warnings(manifest) == [
        "warning: manifest.json: branches[1].routes[1].filler: route "
        "'back' holds 2 items: a filler route holds only its choice's "
        "text, and Play all routes, u and the end card leave all of them "
        "out"]
    # Unmarked, the same route is content: no warning.
    del sure["routes"][1]["filler"]
    assert validate_content.filler_warnings(manifest) == []


def test_filler_warnings_reach_the_cli_and_json(branch_folder: Path) -> None:
    manifest = return_manifest(branch_folder)
    ids = [item["id"] for item in manifest["items"]]
    doors, sure = manifest["branches"]
    doors["routes"][0]["end"] = ids[5]
    doors["routes"][1].update(start=ids[6], end=ids[6])
    doors["continueAt"] = ids[7]
    sure["routes"][1].update(end=ids[5], filler=True)
    write_manifest(branch_folder, manifest)
    plain = run_cli(branch_folder)
    assert (plain.returncode, plain.stdout) == (0, ""), plain.stderr
    assert f"{branch_folder}: 1 filler warning\n" in plain.stderr
    _proc, report = run_json(branch_folder)
    assert len(report["warnings"]["filler"]) == 1


# ---------------------------------------------------------------------------
# storyId (docs/plan.md Phase 21): optional, a lowercase slug when present
# ---------------------------------------------------------------------------

def test_demo_carries_a_story_id(demo: Path) -> None:
    assert read_manifest(demo)["storyId"] == "kinetic-demo"


def test_absent_story_id_stays_valid(folder: Path) -> None:
    """Manifests written before Phase 21 have none; the player then keys
    progress by the folder URL."""
    manifest = read_manifest(folder)
    del manifest["storyId"]
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


@pytest.mark.parametrize("story", [
    "gamename-1234567890", "renpy_demo", "a", "0" * 64])
def test_story_id_slugs_pass(folder: Path, story: str) -> None:
    manifest = read_manifest(folder)
    manifest["storyId"] = story
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


@pytest.mark.parametrize("story", [
    "GameName", "two words", "-lead", "_lead", "", "a" * 65, "café", 7])
def test_bad_story_id_is_rejected(folder: Path, story: object) -> None:
    manifest = read_manifest(folder)
    manifest["storyId"] = story
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1, problems
    assert problems[0].startswith("manifest.json: storyId:"), problems


# ---------------------------------------------------------------------------
# title (docs/plan.md Phase 21, Game name on the Esc screen): optional, a
# non-blank string of at most 200 characters when present
# ---------------------------------------------------------------------------

def test_demo_carries_a_title(demo: Path) -> None:
    assert read_manifest(demo)["title"] == "Kinetic demo"


def test_absent_title_stays_valid(folder: Path) -> None:
    """No title, no heading: the player shows the help without one."""
    manifest = read_manifest(folder)
    manifest.pop("title", None)
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


@pytest.mark.parametrize("title", [
    "The Lantern at Low Tide", "PAPER Lanes: Part 'Two'!", "夏の終わり",
    "<b>not html</b>", "x", "x" * 200])
def test_titles_pass(folder: Path, title: str) -> None:
    manifest = read_manifest(folder)
    manifest["title"] = title
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


@pytest.mark.parametrize("title", ["", "   ", "x" * 201, 7, None])
def test_bad_title_is_rejected(folder: Path, title: object) -> None:
    manifest = read_manifest(folder)
    manifest["title"] = title
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1, problems
    assert problems[0].startswith("manifest.json: title:"), problems


# ---------------------------------------------------------------------------
# version (docs/plan.md Phase 51 item 3): the game's own release, optional,
# a non-blank string of at most 40 characters when present. The validator
# checks it through docs/content-schema.json, so these cases are the
# schema's too.
# ---------------------------------------------------------------------------

def test_demo_carries_no_version(demo: Path) -> None:
    assert "version" not in read_manifest(demo)


def test_absent_version_stays_valid(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest.pop("version", None)
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


@pytest.mark.parametrize("version", [
    "1.2", "0.9 beta", "Episode 3", "<b>not html</b>", "第三話", "x",
    " 1.0 ", "x" * 40])
def test_versions_pass(folder: Path, version: str) -> None:
    manifest = read_manifest(folder)
    manifest["version"] = version
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


@pytest.mark.parametrize("version", ["", "   ", "x" * 41, 1.2, 3, None])
def test_bad_version_is_rejected(folder: Path, version: object) -> None:
    manifest = read_manifest(folder)
    manifest["version"] = version
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1, problems
    assert problems[0].startswith("manifest.json: version:"), problems


# ---------------------------------------------------------------------------
# $schema (docs/plan.md Phase 51 item 5): an optional string naming the JSON
# Schema an editor checks manifest.json against; kinetic-extract writes
# "./manifest.schema.json". Its value is never read: any string passes.
# Every other unknown top-level key is still rejected.
# ---------------------------------------------------------------------------

def test_schema_declares_dollar_schema_as_any_string() -> None:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert schema["properties"]["$schema"]["type"] == "string"
    assert set(schema["properties"]["$schema"]) <= {"type", "description"}
    assert "$schema" not in schema["required"]
    assert schema["additionalProperties"] is False


@pytest.mark.parametrize("value", [
    "./manifest.schema.json", "https://example.invalid/schema.json",
    "not a path at all", ""])
def test_dollar_schema_strings_pass(folder: Path, value: str) -> None:
    manifest = {"$schema": value, **read_manifest(folder)}
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr


@pytest.mark.parametrize("value", [1, None, True, {}, ["./x.json"]])
def test_non_string_dollar_schema_is_rejected(folder: Path,
                                              value: object) -> None:
    manifest = read_manifest(folder)
    manifest["$schema"] = value
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1, problems
    assert problems[0].startswith("manifest.json: $schema:"), problems


@pytest.mark.parametrize("key", ["$id", "schema", "manifestSchema"])
def test_other_unknown_top_level_keys_are_still_rejected(
        folder: Path, key: str) -> None:
    manifest = read_manifest(folder)
    manifest["$schema"] = "./manifest.schema.json"
    manifest[key] = "./manifest.schema.json"
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1, problems
    assert problems[0].startswith("manifest.json:"), problems
    assert repr(key) in problems[0], problems


def test_a_schema_copy_in_the_folder_is_not_a_problem(folder: Path) -> None:
    """kinetic-extract's manifest.schema.json beside manifest.json is an
    unreferenced extra like the build ledger."""
    shutil.copyfile(SCHEMA, folder / "manifest.schema.json")
    manifest = {"$schema": "./manifest.schema.json", **read_manifest(folder)}
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout + proc.stderr == ""


# ---------------------------------------------------------------------------
# Poster warnings (--ledger; docs/plan.md Phase 44 item 2): a video item's
# poster whose ledger records do not show it made at the item's start, from
# the item's video source. Warnings go to stderr and never change the exit.
# ---------------------------------------------------------------------------

RANGE_B = 15  # range-b: startSeconds 1.0; VIDEO (video-chain) has none


def test_demo_poster_roles_match_ids(demo: Path) -> None:
    items = read_manifest(demo)["items"]
    assert (items[VIDEO]["id"], items[RANGE_B]["id"]) == (
        "video-chain", "range-b")
    assert "startSeconds" not in items[VIDEO]
    assert items[RANGE_B]["startSeconds"] == 1.0


def matching_ledger(manifest: dict[str, Any]) -> dict[str, Any]:
    """A media ledger in which every video item's poster was made at the
    item's start from the source that made the item's video file."""
    media: dict[str, Any] = {}
    for item in manifest["items"]:
        if item.get("type") != "video":
            continue
        source = {"path": f"game/movies/{item['file']}", "bytes": 1000,
                  "sha256": f"sha-{item['file']}"}
        media[item["file"]] = {
            "kind": "video", "source": source,
            "steps": [{"step": "preserve", "codec": "h264"}]}
        media[item["poster"]] = {
            "kind": "poster", "source": dict(source),
            "steps": [{"step": "poster",
                       "startSeconds": item.get("startSeconds", 0.0),
                       "args": [], "frameFormat": "png", "mode": "RGB",
                       "png": {"optimize": True}},
                      {"step": "preserve"}]}
    return {"mediaTools": {}, "media": media}


def poster_entry(ledger: dict[str, Any], manifest: dict[str, Any],
                 index: int) -> dict[str, Any]:
    return ledger["media"][manifest["items"][index]["poster"]]


def write_ledger(folder: Path, ledger: Any) -> Path:
    path = folder / "media-ledger.json"
    path.write_text(json.dumps(ledger), encoding="utf-8")
    return path


def warning_lines(proc: subprocess.CompletedProcess[str]) -> list[str]:
    return [line for line in proc.stderr.splitlines()
            if line.startswith("warning: ")]


def run_with_ledger(folder: Path, ledger: dict[str, Any]
                    ) -> subprocess.CompletedProcess[str]:
    return run_cli(folder, "--ledger", str(write_ledger(folder, ledger)))


def test_matching_posters_give_no_warning(folder: Path) -> None:
    proc = run_with_ledger(folder, matching_ledger(read_manifest(folder)))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == ""
    assert proc.stderr == ""


def test_later_start_poster_made_at_zero_warns(folder: Path) -> None:
    manifest = read_manifest(folder)
    ledger = matching_ledger(manifest)
    poster_entry(ledger, manifest, RANGE_B)["steps"][0]["startSeconds"] = 0.0
    proc = run_with_ledger(folder, ledger)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == ""
    assert warning_lines(proc) == [
        "warning: manifest.json: items[15].poster: startSeconds 1.0, "
        "poster startSeconds 0.0 (poster made at another start)"]
    assert proc.stderr.endswith(f"{folder}: 1 poster warning\n")


def test_start_zero_poster_made_later_warns(folder: Path) -> None:
    """The converting agent's case: start-0 items whose posters were made
    3 s in."""
    manifest = read_manifest(folder)
    ledger = matching_ledger(manifest)
    poster_entry(ledger, manifest, VIDEO)["steps"][0]["startSeconds"] = 3.0
    proc = run_with_ledger(folder, ledger)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert warning_lines(proc) == [
        "warning: manifest.json: items[6].poster: startSeconds 0, "
        "poster startSeconds 3.0 (poster made at another start)"]


def test_later_start_poster_not_in_ledger_warns(folder: Path) -> None:
    manifest = read_manifest(folder)
    ledger = matching_ledger(manifest)
    del ledger["media"][manifest["items"][RANGE_B]["poster"]]
    proc = run_with_ledger(folder, ledger)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert warning_lines(proc) == [
        "warning: manifest.json: items[15].poster: startSeconds 1.0, "
        "poster startSeconds none (poster not in the ledger)"]


def test_start_zero_poster_not_in_ledger_is_fine(folder: Path) -> None:
    """A hand-made poster on an item that starts at 0 is the first frame."""
    manifest = read_manifest(folder)
    ledger = matching_ledger(manifest)
    del ledger["media"][manifest["items"][VIDEO]["poster"]]
    proc = run_with_ledger(folder, ledger)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert warning_lines(proc) == []


def test_poster_step_without_start_warns_on_a_later_start(
        folder: Path) -> None:
    manifest = read_manifest(folder)
    ledger = matching_ledger(manifest)
    for index in (VIDEO, RANGE_B):
        del poster_entry(ledger, manifest, index)["steps"][0]["startSeconds"]
    proc = run_with_ledger(folder, ledger)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert warning_lines(proc) == [
        "warning: manifest.json: items[15].poster: startSeconds 1.0, "
        "poster startSeconds none (the ledger records no poster "
        "startSeconds)"]


@pytest.mark.parametrize("index, start", [(VIDEO, "0"), (RANGE_B, "1.0")])
def test_matching_start_from_another_source_warns(
        folder: Path, index: int, start: str) -> None:
    manifest = read_manifest(folder)
    ledger = matching_ledger(manifest)
    poster_entry(ledger, manifest, index)["source"]["sha256"] = "sha-other"
    proc = run_with_ledger(folder, ledger)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    recorded = "0.0" if index == VIDEO else "1.0"
    assert warning_lines(proc) == [
        f"warning: manifest.json: items[{index}].poster: startSeconds "
        f"{start}, poster startSeconds {recorded} (poster made from "
        "another source)"]


def test_an_also_from_record_can_pass_the_poster() -> None:
    """The entry and its alsoFrom records all count, for the poster and
    for the video's sources."""
    manifest = {"items": [{"id": "v", "type": "video", "file": "v.mp4",
                           "poster": "v.poster.png", "startSeconds": 2.5}]}
    poster_at = [{"step": "poster", "startSeconds": 0.0}]
    media = {
        "v.mp4": {"source": {"sha256": "a"},
                  "alsoFrom": [{"source": {"sha256": "b"}, "steps": []}]},
        "v.poster.png": {
            "source": {"sha256": "a"}, "steps": poster_at,
            "alsoFrom": [{"source": {"sha256": "b"},
                          "steps": [{"step": "poster",
                                     "startSeconds": 2.5}]}]},
    }
    assert validate_content.poster_warnings(manifest, media) == []
    del media["v.poster.png"]["alsoFrom"]
    assert validate_content.poster_warnings(manifest, media) == [
        "warning: manifest.json: items[0].poster: startSeconds 2.5, "
        "poster startSeconds 0.0 (poster made at another start)"]


@pytest.mark.parametrize("item_start, warns", [
    (2.0000004, False), (2, False), (2.00001, True)])
def test_starts_are_compared_at_six_decimals(item_start: float,
                                             warns: bool) -> None:
    """As kinetic-media posters and the poster recipe use them."""
    manifest = {"items": [{"id": "v", "type": "video", "file": "v.mp4",
                           "poster": "v.poster.png",
                           "startSeconds": item_start}]}
    media = {"v.mp4": {"source": {"sha256": "a"}},
             "v.poster.png": {"source": {"sha256": "a"},
                              "steps": [{"step": "poster",
                                         "startSeconds": 2.0}]}}
    found = validate_content.poster_warnings(manifest, media)
    assert bool(found) is warns, found


def test_video_not_in_ledger_warns_only_on_a_later_start(
        folder: Path) -> None:
    """With no record of the video, the ledger cannot say which source the
    poster should come from: as with a poster not in the ledger, only a
    later start warns."""
    manifest = read_manifest(folder)
    ledger = matching_ledger(manifest)
    for index in (VIDEO, RANGE_B):
        ledger["media"].pop(manifest["items"][index]["file"], None)
    proc = run_with_ledger(folder, ledger)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert warning_lines(proc) == [
        "warning: manifest.json: items[15].poster: startSeconds 1.0, "
        "poster startSeconds 1.0 (video not in the ledger)"]


def test_without_ledger_output_is_unchanged(folder: Path) -> None:
    """No --ledger: no warnings, and ledgers in the folder are not read."""
    manifest = read_manifest(folder)
    ledger = matching_ledger(manifest)
    poster_entry(ledger, manifest, RANGE_B)["steps"][0]["startSeconds"] = 0.0
    write_ledger(folder, ledger)
    (folder / "build-ledger.json").write_text(json.dumps(ledger),
                                              encoding="utf-8")
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")

    (folder / manifest["items"][0]["file"]).unlink()
    problems = problems_of(folder)
    assert len(problems) == 1
    proc = run_cli(folder)
    assert proc.returncode == 1
    assert proc.stdout == problems[0] + "\n"
    assert proc.stderr == f"{folder}: 1 problem\n"


@pytest.mark.parametrize("content", [
    None, "{not json", "[]", '{"sources": []}', '{"media": []}'])
def test_bad_ledger_exits_2(folder: Path, content: str | None) -> None:
    path = folder / "media-ledger.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    proc = run_cli(folder, "--ledger", str(path))
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert proc.stdout == ""
    assert len(proc.stderr.splitlines()) == 1, proc.stderr
    assert proc.stderr.startswith(f"{path}: ")


def test_warnings_leave_problem_lines_and_exit_one_alone(
        folder: Path) -> None:
    manifest = read_manifest(folder)
    ledger = matching_ledger(manifest)
    poster_entry(ledger, manifest, RANGE_B)["steps"][0]["startSeconds"] = 0.0
    (folder / manifest["items"][0]["file"]).unlink()
    without = run_cli(folder)
    proc = run_with_ledger(folder, ledger)
    assert (proc.returncode, without.returncode) == (1, 1)
    assert proc.stdout == without.stdout
    assert "warning" not in proc.stdout
    assert len(warning_lines(proc)) == 1
    assert proc.stderr == (without.stderr + warning_lines(proc)[0] + "\n"
                           + f"{folder}: 1 poster warning\n")


# ---------------------------------------------------------------------------
# Audio (docs/content-format.md § Audio; docs/plan.md Phase 47 item 1): the
# top-level `audio.tracks` and per-item `audio`. The validator checks that
# track files exist and pass the path rule, that each has its script (item
# 17), and decodes nothing, so the test tracks are small dummy files.
# ---------------------------------------------------------------------------

RANGE_A = 14  # range-a: a video item playing seconds 0 to 1 of a 2 s file

AUDIO_FILES = {
    "theme": "media/au/theme.m4a", "rain": "rain.webm", "wind": "wind.flac",
    "sting": "sting.wav", "door": "door.mp3", "line": "line.mp3",
    "clip": "clip.webm",
}


def test_demo_audio_roles_match_ids(demo: Path) -> None:
    items = read_manifest(demo)["items"]
    assert (items[RANGE_A]["id"], items[RANGE_A]["endSeconds"],
            items[RANGE_A]["durationSeconds"]) == ("range-a", 1.0, 2.0)
    assert (items[VIDEO]["durationSeconds"], items[2]["type"],
            items[9]["type"], items[12]["type"]) == (2.0, "text", "image",
                                                     "video")
    assert not any("audio" in item for item in items)


DUMMY = b"not decoded by the validator"


def put_track(folder: Path, path: str, data: bytes = DUMMY) -> None:
    """An audio file and its script (docs/content-format.md § Audio)."""
    (folder / path).parent.mkdir(parents=True, exist_ok=True)
    (folder / path).write_bytes(data)
    audio_format.write_script(folder, path)


def with_audio(folder: Path) -> dict[str, Any]:
    """The demo manifest with every audio field in use, its track files
    written as dummies with their scripts. Every track is used, and no
    looping track is MP3, so nothing warns."""
    for path in AUDIO_FILES.values():
        put_track(folder, path)
    manifest = read_manifest(folder)
    manifest["audio"] = {"tracks": {
        "theme": {"file": AUDIO_FILES["theme"], "durationSeconds": 120.0,
                  "startSeconds": 2.5, "loopStartSeconds": 10.0,
                  "loop": True, "volume": 0.8},
        "rain": {"file": AUDIO_FILES["rain"], "durationSeconds": 30.0},
        "wind": {"file": AUDIO_FILES["wind"], "durationSeconds": 20.0,
                 "volume": 0},
        "sting": {"file": AUDIO_FILES["sting"], "durationSeconds": 3.0,
                  "loop": False},
        "door": {"file": AUDIO_FILES["door"], "durationSeconds": 1.5},
        "door-late": {"file": AUDIO_FILES["door"], "durationSeconds": 1.5,
                      "startSeconds": 0.5},
        "line": {"file": AUDIO_FILES["line"], "durationSeconds": 2.0},
        "clip": {"file": AUDIO_FILES["clip"], "durationSeconds": 2.0},
    }}
    items = manifest["items"]
    items[0]["audio"] = {"music": "theme", "ambience": ["rain", "wind"],
                         "fadeMs": 1500}
    items[1]["audio"] = {"sfx": [
        {"track": "door", "delayMs": 250, "channel": "door"},
        {"track": "door-late"},
        {"track": "door", "after": "door", "delayMs": 100}]}
    items[2]["audio"] = {"voice": "line"}
    items[ANIM]["audio"] = {"ambience": ["wind"], "fadeMs": 0,
                            "ambienceAfter": {"wind": "door"}}
    items[VIDEO]["audio"] = {"videoSound": {"track": "clip", "duck": 0.5}}
    items[9]["audio"] = {"music": None, "ambience": []}
    items[12]["audio"] = {"music": "sting"}
    return manifest


def only_problem(folder: Path, manifest: dict[str, Any]) -> str:
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1, problems
    return problems[0]


def test_manifest_using_every_audio_field_passes(folder: Path) -> None:
    write_manifest(folder, with_audio(folder))
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_missing_track_file_is_reported(folder: Path) -> None:
    # Neither the file nor its script (docs/plan.md Phase 47 item 19).
    manifest = with_audio(folder)
    (folder / AUDIO_FILES["rain"]).unlink()
    (folder / f"{AUDIO_FILES['rain']}.js").unlink()
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: audio.tracks.rain.file:")
    assert "does not exist" in problem
    assert "nor its script 'rain.webm.js'" in problem


def test_track_file_breaking_the_path_rule_is_reported(folder: Path) -> None:
    manifest = with_audio(folder)
    manifest["audio"]["tracks"]["rain"]["file"] = "../rain.webm"
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: audio.tracks.rain.file:")
    assert '".."' in problem


def test_track_file_with_another_extension_is_rejected(folder: Path) -> None:
    manifest = with_audio(folder)
    (folder / "rain.aiff").write_bytes(b"x")
    manifest["audio"]["tracks"]["rain"]["file"] = "rain.aiff"
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: audio.tracks.rain.file:")


def test_track_id_must_be_id_shaped(folder: Path) -> None:
    manifest = with_audio(folder)
    tracks = manifest["audio"]["tracks"]
    tracks["rain.ogg"] = tracks.pop("rain")
    for item in manifest["items"]:
        audio = item.get("audio", {})
        if "ambience" in audio:
            audio["ambience"] = [t for t in audio["ambience"] if t != "rain"]
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: audio.tracks:")
    assert "'rain.ogg'" in problem


@pytest.mark.parametrize("where, value", [
    ("music", "nope"), ("ambience", "nope"), ("sfx", "nope"),
    ("voice", "nope"), ("videoSound", "nope")])
def test_unknown_track_id_is_reported(folder: Path, where: str,
                                      value: str) -> None:
    manifest = with_audio(folder)
    items = manifest["items"]
    index, loc = {
        "music": (0, "music"), "ambience": (0, "ambience[1]"),
        "sfx": (1, "sfx[1].track"), "voice": (2, "voice"),
        "videoSound": (VIDEO, "videoSound.track")}[where]
    audio = items[index]["audio"]
    if where == "ambience":
        audio["ambience"][1] = value
    elif where == "sfx":
        audio["sfx"][1]["track"] = value
    elif where == "videoSound":
        audio["videoSound"]["track"] = value
    else:
        audio[where] = value
    problem = only_problem(folder, manifest)
    assert problem.startswith(f"manifest.json: items[{index}].audio.{loc}:")
    assert "'nope'" in problem


def test_unknown_id_left_unused_track_warns(folder: Path) -> None:
    """The renamed reference fails, and the track it no longer names
    warns as unused."""
    manifest = with_audio(folder)
    manifest["items"][2]["audio"]["voice"] = "nope"
    write_manifest(folder, manifest)
    proc = run_cli(folder)
    assert proc.returncode == 1
    assert warning_lines(proc) == [
        "warning: manifest.json: audio.tracks.line: no item uses this "
        "track"]


def frame_sounds(manifest: dict[str, Any],
                 first: list[str] | None) -> dict[str, Any]:
    """``manifest`` with the animation's first frame playing ``first``
    (None for no sound) and its others none."""
    count = len(manifest["items"][ANIM]["frames"])
    manifest["items"][ANIM]["frameSounds"] = [first] + [None] * (count - 1)
    return manifest


def test_animation_frame_sounds_naming_tracks_pass(folder: Path) -> None:
    manifest = frame_sounds(with_audio(folder), ["door", "door-late"])
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_animation_frame_sound_unknown_track_is_reported(
        folder: Path) -> None:
    manifest = frame_sounds(with_audio(folder), ["door", "nope"])
    problem = only_problem(folder, manifest)
    assert problem == (f"manifest.json: items[{ANIM}].frameSounds[0][1]: "
                       "no track has id 'nope'")


def test_animation_frame_sounds_without_tracks_are_rejected(
        folder: Path) -> None:
    manifest = frame_sounds(read_manifest(folder), ["door"])
    problem = only_problem(folder, manifest)
    assert problem.startswith(f"manifest.json: items[{ANIM}].frameSounds:")
    assert "audio.tracks" in problem


def test_a_track_only_a_frame_plays_is_used(folder: Path) -> None:
    manifest = with_audio(folder)
    manifest["audio"]["tracks"]["spare"] = {"file": AUDIO_FILES["door"],
                                            "durationSeconds": 1.5}
    frame_sounds(manifest, ["spare"])
    write_manifest(folder, manifest)
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_video_sound_on_an_image_item_is_rejected(folder: Path) -> None:
    manifest = with_audio(folder)
    manifest["items"][IMAGE]["audio"] = {"videoSound": {"track": "clip"}}
    problem = only_problem(folder, manifest)
    assert problem.startswith(f"manifest.json: items[{IMAGE}].audio:")
    assert "videoSound" in problem


@pytest.mark.parametrize("index", [ANIM, 2])
def test_video_sound_only_on_video_items(folder: Path, index: int) -> None:
    manifest = with_audio(folder)
    manifest["items"][index]["audio"] = {"videoSound": {"track": "clip"}}
    problem = only_problem(folder, manifest)
    assert problem.startswith(f"manifest.json: items[{index}].audio:")
    assert "videoSound" in problem


def test_video_sound_track_shorter_than_the_video_is_rejected(
        folder: Path) -> None:
    manifest = with_audio(folder)
    manifest["audio"]["tracks"]["clip"]["durationSeconds"] = 1.9
    problem = only_problem(folder, manifest)
    assert problem.startswith(
        f"manifest.json: items[{VIDEO}].audio.videoSound.track:")
    assert "1.9" in problem and "2.0" in problem


def test_video_sound_track_within_the_slack_passes(folder: Path) -> None:
    manifest = with_audio(folder)
    manifest["audio"]["tracks"]["clip"]["durationSeconds"] = 1.96
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


def test_video_sound_track_is_measured_against_the_range_end(
        folder: Path) -> None:
    """range-a ends at 1.0 s of a 2.0 s file: a 1.0 s track is long
    enough, a 0.9 s one is not."""
    manifest = with_audio(folder)
    manifest["items"][RANGE_A]["audio"] = {"videoSound": {"track": "clip"}}
    manifest["audio"]["tracks"]["clip"]["durationSeconds"] = 1.0
    del manifest["items"][VIDEO]["audio"]
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    manifest["audio"]["tracks"]["clip"]["durationSeconds"] = 0.9
    problem = only_problem(folder, manifest)
    assert problem.startswith(
        f"manifest.json: items[{RANGE_A}].audio.videoSound.track:")


def test_one_shot_with_both_channel_and_after_is_rejected(
        folder: Path) -> None:
    """A queued one-shot names its channel in `after` (docs/plan.md
    Phase 61 item 4); `channel` beside it is a problem."""
    manifest = with_audio(folder)
    manifest["items"][1]["audio"]["sfx"][2]["channel"] = "door"
    assert only_problem(folder, manifest) == (
        "manifest.json: items[1].audio.sfx[2]: gives both channel and "
        "after; a queued one-shot names its channel in after alone")


@pytest.mark.parametrize("after, loc", [
    ({"wind": "door", "rain": "door"}, "ambienceAfter.rain"),
    ({"wind": "door", "hum": "door"}, "ambienceAfter.hum"),
])
def test_ambience_after_must_name_a_loop_of_the_item(
        folder: Path, after: dict[str, str], loc: str) -> None:
    manifest = with_audio(folder)
    manifest["items"][ANIM]["audio"]["ambienceAfter"] = after
    problem = only_problem(folder, manifest)
    assert problem.startswith(f"manifest.json: items[{ANIM}].audio.{loc}:")
    assert "is not in this item's ambience" in problem


def test_ambience_after_without_ambience_is_rejected(folder: Path) -> None:
    manifest = with_audio(folder)
    manifest["items"][2]["audio"]["ambienceAfter"] = {"rain": "door"}
    problem = only_problem(folder, manifest)
    assert problem.startswith(
        "manifest.json: items[2].audio.ambienceAfter.rain:")


@pytest.mark.parametrize("path, value, loc", [
    (("items", 1, "audio", "sfx", 2, "after"), "",
     "items[1].audio.sfx[2].after"),
    (("items", ANIM, "audio", "ambienceAfter", "wind"), "",
     f"items[{ANIM}].audio.ambienceAfter.wind"),
    (("items", ANIM, "audio", "ambienceAfter"), ["wind"],
     f"items[{ANIM}].audio.ambienceAfter"),
])
def test_queued_audio_fields_are_shaped_by_the_schema(
        folder: Path, path: tuple[Any, ...], value: object, loc: str) -> None:
    manifest = with_audio(folder)
    target: Any = manifest
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    problem = only_problem(folder, manifest)
    assert problem.startswith(f"manifest.json: {loc}:")


def test_duplicate_ambience_id_is_rejected(folder: Path) -> None:
    manifest = with_audio(folder)
    manifest["items"][0]["audio"]["ambience"] = ["rain", "wind", "rain"]
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: items[0].audio.ambience[2]:")
    assert "duplicate" in problem and "'rain'" in problem


@pytest.mark.parametrize("path, value, loc", [
    (("audio", "tracks", "theme", "volume"), 1.5,
     "audio.tracks.theme.volume"),
    (("audio", "tracks", "theme", "volume"), -0.1,
     "audio.tracks.theme.volume"),
    (("audio", "tracks", "theme", "durationSeconds"), 0,
     "audio.tracks.theme.durationSeconds"),
    (("audio", "tracks", "theme", "startSeconds"), -1,
     "audio.tracks.theme.startSeconds"),
    (("audio", "tracks", "theme", "loop"), "yes",
     "audio.tracks.theme.loop"),
    (("items", VIDEO, "audio", "videoSound", "duck"), 1.5,
     f"items[{VIDEO}].audio.videoSound.duck"),
    (("items", 0, "audio", "fadeMs"), -1, "items[0].audio.fadeMs"),
    (("items", 1, "audio", "sfx", 0, "delayMs"), -1,
     "items[1].audio.sfx[0].delayMs"),
])
def test_audio_numbers_out_of_range_are_rejected(
        folder: Path, path: tuple[Any, ...], value: object, loc: str) -> None:
    manifest = with_audio(folder)
    target: Any = manifest
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    problem = only_problem(folder, manifest)
    assert problem.startswith(f"manifest.json: {loc}:")


def test_volume_above_one_names_the_limit(folder: Path) -> None:
    manifest = with_audio(folder)
    manifest["audio"]["tracks"]["theme"]["volume"] = 1.5
    assert only_problem(folder, manifest) == (
        "manifest.json: audio.tracks.theme.volume: must be at most 1 "
        "(found 1.5)")


@pytest.mark.parametrize("field", ["startSeconds", "loopStartSeconds"])
def test_track_start_must_lie_inside_its_duration(folder: Path,
                                                  field: str) -> None:
    manifest = with_audio(folder)
    manifest["audio"]["tracks"]["theme"][field] = 120.0
    problem = only_problem(folder, manifest)
    assert problem == (
        f"manifest.json: audio.tracks.theme.{field}: must be less than "
        "durationSeconds 120.0 (found 120.0)")


def test_item_audio_without_tracks_is_rejected(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["items"][0]["audio"] = {"fadeMs": 500}
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: items[0].audio:")
    assert "audio.tracks" in problem


def test_item_audio_with_empty_tracks_is_rejected_once(folder: Path) -> None:
    """With no tracks at all the item says so once, not once per id."""
    manifest = read_manifest(folder)
    manifest["audio"] = {"tracks": {}}
    manifest["items"][0]["audio"] = {"music": "theme", "voice": "line"}
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: items[0].audio:")


@pytest.mark.parametrize("ext", [".ogg", ".oga", ".opus"])
def test_ogg_track_warns_and_leaves_the_exit_alone(folder: Path,
                                                   ext: str) -> None:
    manifest = with_audio(folder)
    put_track(folder, f"rain{ext}")
    manifest["audio"]["tracks"]["rain"]["file"] = f"rain{ext}"
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == ""
    [warning] = warning_lines(proc)
    # What is true now that every track decodes with decodeAudioData
    # (docs/content-format.md § Tracks, measured in docs/plan.md Phase 47
    # item 16), and what kinetic-media does with Ogg (assets.py).
    assert warning == (
        f"warning: manifest.json: audio.tracks.rain.file: Ogg audio "
        f"'rain{ext}': Safari plays Ogg only from 18.4 (macOS 15.4) and "
        "WebKit's decode of Vorbis in Ogg loses its first 128 samples; "
        "kinetic-media copies Ogg into WebM, or re-encodes a looping Opus "
        "to AAC")
    assert proc.stderr == f"{warning}\n{folder}: 1 audio warning\n"


def test_ogg_warning_leaves_problem_lines_and_exit_one_alone(
        folder: Path) -> None:
    manifest = with_audio(folder)
    (folder / manifest["items"][0]["file"]).unlink()
    write_manifest(folder, manifest)
    without = run_cli(folder)
    put_track(folder, "rain.ogg")
    manifest["audio"]["tracks"]["rain"]["file"] = "rain.ogg"
    write_manifest(folder, manifest)
    proc = run_cli(folder)
    assert (proc.returncode, without.returncode) == (1, 1)
    assert proc.stdout == without.stdout
    assert len(warning_lines(proc)) == 1
    assert proc.stderr == (without.stderr + warning_lines(proc)[0] + "\n"
                           + f"{folder}: 1 audio warning\n")


def test_unused_track_warns(folder: Path) -> None:
    manifest = with_audio(folder)
    manifest["audio"]["tracks"]["spare"] = {"file": AUDIO_FILES["door"],
                                            "durationSeconds": 1.5}
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == ""
    assert proc.stderr == (
        "warning: manifest.json: audio.tracks.spare: no item uses this "
        f"track\n{folder}: 1 audio warning\n")


def test_audio_warnings_come_before_poster_warnings(folder: Path) -> None:
    manifest = with_audio(folder)
    manifest["audio"]["tracks"]["spare"] = {"file": AUDIO_FILES["door"],
                                            "durationSeconds": 1.5}
    write_manifest(folder, manifest)
    proc = run_with_ledger(folder, matching_ledger(manifest))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stderr.splitlines()[1:] == [f"{folder}: 1 audio warning"]
    ledger = matching_ledger(manifest)
    poster_entry(ledger, manifest, RANGE_B)["steps"][0]["startSeconds"] = 0.0
    lines = run_with_ledger(folder, ledger).stderr.splitlines()
    assert lines[1] == f"{folder}: 1 audio warning"
    assert lines[2].startswith("warning: manifest.json: items[15].poster: ")
    assert lines[3:] == [f"{folder}: 1 poster warning"]


@pytest.mark.parametrize("path", [DEMO_DIR, BRANCH_EXAMPLE])
def test_output_without_audio_is_unchanged(demo: Path, path: Path) -> None:
    """Captured before audio existed: both folders printed nothing and
    exited 0."""
    proc = run_cli(path)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")
    assert validate_content.audio_warnings(read_manifest(path), path) == []


def test_audio_rules_reported_without_schema() -> None:
    """The cross-field audio rules hold without the schema, and malformed
    values the schema reports do not crash them."""
    manifest = {"audio": {"tracks": {
        "a": {"file": "a.mp3", "durationSeconds": 1.0, "startSeconds": 2},
        "b": "not a track"}},
        "items": [
            {"id": "v", "type": "video", "durationSeconds": 3.0,
             "audio": {"videoSound": {"track": "a"},
                       "ambience": ["a", "a", 7], "sfx": [None, {}],
                       "music": 3}},
            {"id": "i", "type": "image", "audio": "not an object"},
            "not an item"]}
    assert validate_content.audio_problems(manifest) == [
        "manifest.json: audio.tracks.a.startSeconds: must be less than "
        "durationSeconds 1.0 (found 2)",
        "manifest.json: items[0].audio.ambience[1]: duplicate ambience id "
        "'a' (first at ambience[0])",
        "manifest.json: items[0].audio.videoSound.track: track 'a' "
        "durationSeconds 1.0 is shorter than the item's range end 3.0 by "
        "more than 0.05 s",
    ]
    assert validate_content.audio_warnings(manifest, Path("absent")) == [
        "warning: manifest.json: audio.tracks.a.file: " + LOOP_MP3_WARNING,
        "warning: manifest.json: audio.tracks.b: no item uses this track"]


# ---------------------------------------------------------------------------
# Audio scripts and loop-safe formats (docs/content-format.md § Audio;
# docs/plan.md Phase 47 item 17)
# ---------------------------------------------------------------------------

LOOP_FIX = ("so it may click at each loop; ship it as AAC (M4A), Vorbis in "
            "WebM, WAV or FLAC (kinetic-media does so for an audio request "
            'with "loops": true)')
LOOP_MP3_WARNING = ("a looping track in MP3: WebKit decodes it 576 samples "
                    "late, " + LOOP_FIX)
# The heads a file's codec is told by: a WebM's CodecID, an Ogg stream's
# first packet.
OPUS_WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 40 + b"\x86\x86A_OPUS" + DUMMY
VORBIS_WEBM = (b"\x1a\x45\xdf\xa3" + b"\x00" * 40 + b"\x86\x88A_VORBIS"
               + DUMMY)
VORBIS_OGG = b"OggS" + b"\x00" * 24 + b"\x01vorbis" + DUMMY
OPUS_OGG = b"OggS" + b"\x00" * 24 + b"OpusHead" + DUMMY


def test_missing_script_is_reported(folder: Path) -> None:
    manifest = with_audio(folder)
    (folder / "rain.webm.js").unlink()
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: audio.tracks.rain.file:")
    assert "'rain.webm.js'" in problem
    assert "tools/assemble_folder.py" in problem


def test_missing_script_of_a_shared_file_is_reported_once(
        folder: Path) -> None:
    manifest = with_audio(folder)
    (folder / "door.mp3.js").unlink()
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: audio.tracks.door.file:")


def test_script_in_a_subfolder_sits_beside_its_file(folder: Path) -> None:
    manifest = with_audio(folder)
    (folder / "media" / "au" / "theme.m4a.js").rename(
        folder / "theme.m4a.js")
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: audio.tracks.theme.file:")
    assert "'media/au/theme.m4a.js'" in problem


@pytest.mark.parametrize(("script", "says"), [
    (audio_format.script_bytes("rain.webm", b"other bytes"),
     "holds 11 bytes that are not the file's 28"),
    (audio_format.script_bytes("wind.flac", DUMMY), "names 'wind.flac'"),
    (b"window.rain = 1;\n", "not one __kineticAudio"),
])
def test_script_that_does_not_match_its_file_is_reported(
        folder: Path, script: bytes, says: str) -> None:
    manifest = with_audio(folder)
    (folder / "rain.webm.js").write_bytes(script)
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: audio.tracks.rain.file:")
    assert "script 'rain.webm.js' does not match it" in problem
    assert says in problem


# An assembled folder ships each track's script alone (docs/plan.md Phase
# 47 item 19): the player reads only the script, so the validator checks
# the script and reads the file's bytes from it.

def test_tracks_shipped_as_their_scripts_alone_pass(folder: Path) -> None:
    manifest = with_audio(folder)
    for path in AUDIO_FILES.values():
        (folder / path).unlink()
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_a_script_alone_in_a_subfolder_passes(folder: Path) -> None:
    manifest = with_audio(folder)
    (folder / AUDIO_FILES["theme"]).unlink()
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


@pytest.mark.parametrize(("script", "says"), [
    (audio_format.script_bytes("wind.flac", DUMMY), "names 'wind.flac'"),
    (b"window.rain = 1;\n", "not one __kineticAudio"),
    (b'__kineticAudio("rain.webm","not base64!");\n',
     "not one __kineticAudio"),
])
def test_a_script_alone_that_is_not_its_files_is_reported(
        folder: Path, script: bytes, says: str) -> None:
    manifest = with_audio(folder)
    (folder / "rain.webm").unlink()
    (folder / "rain.webm.js").write_bytes(script)
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: audio.tracks.rain.file:")
    assert "script 'rain.webm.js'" in problem
    assert says in problem


def test_a_script_alone_that_resolves_outside_the_folder_is_reported(
        folder: Path, tmp_path: Path) -> None:
    manifest = with_audio(folder)
    outside = tmp_path / "outside.js"
    outside.write_bytes(audio_format.script_bytes("rain.webm", DUMMY))
    (folder / "rain.webm").unlink()
    (folder / "rain.webm.js").unlink()
    (folder / "rain.webm.js").symlink_to(outside)
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: audio.tracks.rain.file:")
    assert "outside the content folder" in problem


@pytest.mark.parametrize(("track", "file", "data", "says"), [
    ("theme", "theme.mp3", DUMMY, LOOP_MP3_WARNING),
    ("rain", "rain.webm", OPUS_WEBM,
     "a looping track in Opus in WebM: Chrome's decode loses its first 24 "
     "samples, " + LOOP_FIX),
    ("clip", "clip.mp3", DUMMY, LOOP_MP3_WARNING),
])
def test_looping_track_in_an_unsafe_format_warns(
        folder: Path, track: str, file: str, data: bytes, says: str) -> None:
    manifest = with_audio(folder)
    put_track(folder, file, data)
    manifest["audio"]["tracks"][track]["file"] = file
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout) == (0, ""), proc.stderr
    assert warning_lines(proc) == [
        f"warning: manifest.json: audio.tracks.{track}.file: {says}"]


@pytest.mark.parametrize(("file", "data", "says"), [
    ("rain.webm", OPUS_WEBM,
     "a looping track in Opus in WebM: Chrome's decode loses its first 24 "
     "samples, " + LOOP_FIX),
    ("rain.ogg", VORBIS_OGG,
     "a looping track in Vorbis in Ogg: WebKit's decode loses its first "
     "128 samples, " + LOOP_FIX),
])
def test_a_loops_format_is_read_from_its_script_alone(
        folder: Path, file: str, data: bytes, says: str) -> None:
    manifest = with_audio(folder)
    put_track(folder, file, data)
    (folder / file).unlink()
    manifest["audio"]["tracks"]["rain"]["file"] = file
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    lines = warning_lines(run_cli(folder))
    assert lines[-1] == f"warning: manifest.json: audio.tracks.rain.file: {says}"


def test_looping_ogg_vorbis_warns_twice(folder: Path) -> None:
    manifest = with_audio(folder)
    put_track(folder, "rain.ogg", VORBIS_OGG)
    manifest["audio"]["tracks"]["rain"]["file"] = "rain.ogg"
    write_manifest(folder, manifest)
    lines = warning_lines(run_cli(folder))
    assert len(lines) == 2
    assert "Ogg audio" in lines[0]
    assert lines[1] == (
        "warning: manifest.json: audio.tracks.rain.file: a looping track in "
        "Vorbis in Ogg: WebKit's decode loses its first 128 samples, "
        + LOOP_FIX)


@pytest.mark.parametrize(("track", "file", "data", "fields"), [
    ("theme", "theme.mp3", DUMMY, {"loop": False}),
    ("rain", "rain.webm", VORBIS_WEBM, {}),
    ("door", "door.mp3", DUMMY, {}),
    ("line", "line.webm", OPUS_WEBM, {}),
    ("rain", "rain.flac", DUMMY, {}),
])
def test_one_shots_voice_and_safe_loops_do_not_warn(
        folder: Path, track: str, file: str, data: bytes,
        fields: dict[str, Any]) -> None:
    manifest = with_audio(folder)
    put_track(folder, file, data)
    manifest["audio"]["tracks"][track].update(file=file, **fields)
    write_manifest(folder, manifest)
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_looping_ogg_opus_gets_only_the_ogg_warning(folder: Path) -> None:
    manifest = with_audio(folder)
    put_track(folder, "rain.opus", OPUS_OGG)
    manifest["audio"]["tracks"]["rain"]["file"] = "rain.opus"
    write_manifest(folder, manifest)
    [line] = warning_lines(run_cli(folder))
    assert "Ogg audio" in line


# ---------------------------------------------------------------------------
# Voices (docs/content-format.md § Voices; docs/plan.md Phase 52 item 1):
# the top-level `voices` (speaker name -> reference clip) and `narrator`.
# A voice's `file` follows a track file's rules: an audio extension, a
# media path in the folder, and its script beside it or alone.
# ---------------------------------------------------------------------------

VOICE_FILES = {"Mei": "voices/mei.flac", "Theo": "theo.wav",
               "narrator": "media/vo/narrator.m4a"}


def with_voices(folder: Path) -> dict[str, Any]:
    """The demo manifest with voices for its two speakers (Mei and Theo)
    and a narrator, each clip a dummy with its script. Every voice is
    used, so nothing warns."""
    for path in VOICE_FILES.values():
        put_track(folder, path)
    manifest = read_manifest(folder)
    manifest["voices"] = {
        "Mei": {"file": VOICE_FILES["Mei"],
                "text": "The tide is coming in early tonight.",
                "description": "A bright, quick young woman."},
        "Theo": {"file": VOICE_FILES["Theo"]},
    }
    manifest["narrator"] = {"file": VOICE_FILES["narrator"],
                            "text": "Evening settled over the harbour."}
    return manifest


def test_voices_and_narrator_pass(folder: Path) -> None:
    write_manifest(folder, with_voices(folder))
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_a_speaker_without_a_voice_is_fine(folder: Path) -> None:
    manifest = with_voices(folder)
    del manifest["voices"]["Theo"]
    del manifest["narrator"]
    write_manifest(folder, manifest)
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


@pytest.mark.parametrize(("name", "loc"), [
    ("Mei", "voices.Mei.file"), ("narrator", "narrator.file")])
def test_missing_voice_file_and_script_is_reported(
        folder: Path, name: str, loc: str) -> None:
    manifest = with_voices(folder)
    (folder / VOICE_FILES[name]).unlink()
    (folder / f"{VOICE_FILES[name]}.js").unlink()
    problem = only_problem(folder, manifest)
    assert problem.startswith(f"manifest.json: {loc}:")
    assert "does not exist" in problem
    assert f"nor its script '{VOICE_FILES[name]}.js'" in problem


@pytest.mark.parametrize(("name", "loc"), [
    ("Theo", "voices.Theo.file"), ("narrator", "narrator.file")])
def test_missing_voice_script_is_reported(folder: Path, name: str,
                                          loc: str) -> None:
    manifest = with_voices(folder)
    (folder / f"{VOICE_FILES[name]}.js").unlink()
    problem = only_problem(folder, manifest)
    assert problem.startswith(f"manifest.json: {loc}:")
    assert f"no script '{VOICE_FILES[name]}.js' beside it" in problem


def test_voice_script_that_does_not_match_its_file_is_reported(
        folder: Path) -> None:
    manifest = with_voices(folder)
    (folder / "theo.wav.js").write_bytes(
        audio_format.script_bytes("theo.wav", b"other bytes"))
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: voices.Theo.file:")
    assert "script 'theo.wav.js' does not match it" in problem


def test_voices_shipped_as_their_scripts_alone_pass(folder: Path) -> None:
    manifest = with_voices(folder)
    for path in VOICE_FILES.values():
        (folder / path).unlink()
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_a_voice_script_alone_that_is_not_its_files_is_reported(
        folder: Path) -> None:
    manifest = with_voices(folder)
    (folder / "theo.wav").unlink()
    (folder / "theo.wav.js").write_bytes(
        audio_format.script_bytes("other.wav", DUMMY))
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: voices.Theo.file:")
    assert "shipped without the file" in problem


def test_a_file_both_a_track_and_a_voice_is_checked_once(
        folder: Path) -> None:
    manifest = with_voices(folder)
    manifest["audio"] = {"tracks": {"mei-ref": {
        "file": VOICE_FILES["Mei"], "durationSeconds": 11.0}}}
    manifest["items"][1]["audio"] = {"voice": "mei-ref"}
    (folder / f"{VOICE_FILES['Mei']}.js").unlink()
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: audio.tracks.mei-ref.file:")


@pytest.mark.parametrize("file", ["voices/mei.txt", "voices/mei.mp4",
                                  "../mei.flac", "/voices/mei.flac"])
def test_voice_file_breaking_the_audio_path_rules_is_reported(
        folder: Path, file: str) -> None:
    manifest = with_voices(folder)
    if not file.startswith(("/", "..")):
        put_track(folder, file)  # present, so only the extension is wrong
    manifest["voices"]["Mei"]["file"] = file
    problem = only_problem(folder, manifest)
    assert problem.startswith("manifest.json: voices.Mei.file:")


@pytest.mark.parametrize("ext", ["mp3", "m4a", "wav", "flac", "webm",
                                 "ogg", "oga", "opus"])
def test_every_track_extension_is_a_voice_extension(
        folder: Path, ext: str) -> None:
    manifest = with_voices(folder)
    put_track(folder, f"mei.{ext}")
    manifest["voices"]["Mei"]["file"] = f"mei.{ext}"
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


@pytest.mark.parametrize(("change", "loc"), [
    (lambda m: m["voices"]["Mei"].update(pitch=1.2), "voices.Mei"),
    (lambda m: m["narrator"].update(speaker="Narrator"), "narrator"),
    (lambda m: m["voices"]["Mei"].update(text=""), "voices.Mei.text"),
    (lambda m: m["voices"]["Mei"].update(description=""),
     "voices.Mei.description"),
    (lambda m: m["narrator"].update(text=7), "narrator.text"),
    (lambda m: m["voices"]["Theo"].pop("file"), "voices.Theo"),
    (lambda m: m["voices"].update(Theo="theo.wav"), "voices.Theo"),
    (lambda m: m.update(narrator=[VOICE_FILES["narrator"]]), "narrator"),
    (lambda m: m.update(voices=["Mei"]), "voices"),
    (lambda m: m["voices"].update({"": {"file": "theo.wav"}}), "voices"),
])
def test_a_badly_shaped_voice_is_rejected(folder: Path, change: Any,
                                          loc: str) -> None:
    manifest = with_voices(folder)
    change(manifest)
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert problems, "expected a problem"
    assert all(p.startswith(f"manifest.json: {loc}:") for p in problems), \
        problems


def test_an_unused_voice_warns_only(folder: Path) -> None:
    manifest = with_voices(folder)
    manifest["voices"]["Nadia"] = {"file": VOICE_FILES["Theo"]}
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout) == (0, ""), proc.stderr
    assert warning_lines(proc) == [
        "warning: manifest.json: voices.Nadia: no item's speaker is 'Nadia'"]
    assert proc.stderr.endswith(f"{folder}: 1 voice warning\n")


def test_a_narrator_with_no_line_to_speak_warns_only(folder: Path) -> None:
    manifest = with_voices(folder)
    for item in manifest["items"]:
        if item.get("text") and not item.get("speaker"):
            item["speaker"] = "Theo"
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout) == (0, ""), proc.stderr
    assert warning_lines(proc) == [
        "warning: manifest.json: narrator: no item has text without a "
        "speaker"]


def test_voice_warnings_read_speakers_and_text_as_the_overlay_does() -> None:
    """A voice counts as used by an item that names its speaker; the
    narrator by an item with non-blank text and no speaker (absent or
    empty). Malformed values the schema reports do not crash it."""
    voice = {"file": "a.wav"}
    assert validate_content.voice_warnings({
        "voices": {"A": voice, "B": voice, "C": voice},
        "narrator": voice,
        "items": [{"speaker": "A"}, {"speaker": "B", "text": "Hi."},
                  {"speaker": "", "text": "Rain."}, "not an item"]}) == [
        "warning: manifest.json: voices.C: no item's speaker is 'C'"]
    assert validate_content.voice_warnings({
        "narrator": voice, "items": [{"text": "  "}, {"speaker": "A",
                                                      "text": "Hi."}]}) == [
        "warning: manifest.json: narrator: no item has text without a "
        "speaker"]
    assert validate_content.voice_warnings(None) == []
    assert validate_content.voice_warnings({"voices": "x", "items": "x"}) \
        == []


def test_demo_folders_have_no_voices(demo: Path) -> None:
    manifest = read_manifest(demo)
    assert "voices" not in manifest and "narrator" not in manifest
    assert validate_content.voice_warnings(manifest) == []


# ---------------------------------------------------------------------------
# Unreachable items (docs/plan.md Phase 48 item 6; docs/content-format.md,
# "Rules and validator invariants"): an item no reading from the opening
# shows, Play all routes included, warns on stderr; stdout and the exit
# status stay as they were. player/src/machine/reach.test.ts checks on
# generated manifests that the warned items are exactly the ones the
# machine's play-all walk never shows.
# ---------------------------------------------------------------------------

AUDIO_DEMO_DIR = REPO_ROOT / "fixtures" / "audio-demo"
BUILD_AUDIO_DEMO = REPO_ROOT / "fixtures" / "build_audio_demo.py"


@pytest.fixture(scope="session")
def audio_demo() -> Path:
    """fixtures/audio-demo, built by fixtures/build_audio_demo.py (PATH
    ffmpeg) if it is absent, under a lock as `demo` is."""
    lock = REPO_ROOT / ".tmp" / "build-audio-demo.lock"
    lock.parent.mkdir(exist_ok=True)
    with lock.open("w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        if not (AUDIO_DEMO_DIR / "manifest.json").is_file():
            proc = subprocess.run([sys.executable, str(BUILD_AUDIO_DEMO)],
                                  capture_output=True, text=True)
            if proc.returncode != 0:
                pytest.fail(f"build_audio_demo.py failed (exit "
                            f"{proc.returncode}):\n{proc.stdout}{proc.stderr}")
    return AUDIO_DEMO_DIR


def insert_gap(folder: Path, before: str, file: str = "meet-003.jpg"
               ) -> dict[str, Any]:
    """Insert an image item `gap` before the item `before` of the branch
    example copy, reusing one of its pictures, and write the manifest."""
    manifest = read_manifest(folder)
    ids = [item["id"] for item in manifest["items"]]
    manifest["items"].insert(ids.index(before),
                             {"id": "gap", "type": "image", "file": file})
    write_manifest(folder, manifest)
    return manifest


def reach_lines(proc: subprocess.CompletedProcess[str]) -> list[str]:
    return [line for line in warning_lines(proc) if "never shown" in line]


GAP_CASES = {
    # After the last route end, before continueAt (the converting agent's
    # case): home-010 is afternoon's last route end, epilogue-011 its join.
    "after-last-route": (
        "epilogue-011", 10,
        "inside decision 'afternoon' (after 'meet-003', before "
        "'epilogue-011') in none of its routes"),
    # Between `after` and the first route start.
    "before-first-route": (
        "cafe-004", 3,
        "inside decision 'afternoon' (after 'meet-003', before "
        "'epilogue-011') in none of its routes"),
    # Between two route spans.
    "between-routes": (
        "home-009", 8,
        "inside decision 'afternoon' (after 'meet-003', before "
        "'epilogue-011') in none of its routes"),
    # A nested decision's gap, inside the enclosing route `cafe`.
    "nested": (
        "cafe-008", 7,
        "inside decision 'cafe-choice' (after 'cafe-005', before "
        "'cafe-008') in none of its routes"),
}


@pytest.mark.parametrize("case", list(GAP_CASES))
def test_gap_item_warns_once(branch_folder: Path, case: str) -> None:
    before, index, why = GAP_CASES[case]
    insert_gap(branch_folder, before)
    proc = run_cli(branch_folder)
    assert (proc.returncode, proc.stdout) == (0, ""), proc.stderr
    expected = (f"warning: manifest.json: items[{index}]: item 'gap' is "
                f"never shown: {why}")
    assert reach_lines(proc) == [expected]
    assert proc.stderr == (f"{expected}\n{branch_folder}: 1 unreachable "
                           f"item warning\n")


def test_pure_choice_gap_between_routes_warns(branch_folder: Path) -> None:
    """A pure choice's region runs to its last route end: an item between
    its routes is never shown, while what follows the region is (the
    all-played close falls through to it)."""
    manifest = insert_gap(branch_folder, "home-009")
    decision = manifest["branches"][1]
    del decision["continuingRoute"]
    del decision["continueAt"]
    write_manifest(branch_folder, manifest)
    assert validate_content.reach_warnings(manifest) == [
        "warning: manifest.json: items[8]: item 'gap' is never shown: "
        "inside decision 'afternoon' (after 'meet-003', to its last route "
        "end 'home-010') in none of its routes"]


def test_items_of_a_decision_no_reading_reaches_warn() -> None:
    """Past a route end with no decision open the story ends there
    (machine.ts `nothingFollows`): a join landing inside another
    decision's route stops at that route's end, so what lies after it is
    never shown, and the decision whose `after` is skipped never fires."""
    items = [{"id": f"i{n}", "type": "image", "file": f"i{n}.jpg"}
             for n in range(10)]
    manifest = {"items": items, "branches": [
        {"id": "a", "after": "i0", "prompt": "?", "routes": [
            {"id": "a1", "label": "1", "start": "i1", "end": "i1",
             "result": "return"},
            {"id": "a2", "label": "2", "start": "i2", "end": "i2"}],
         "continuingRoute": "a2", "continueAt": "i5"},
        {"id": "b", "after": "i3", "prompt": "?", "routes": [
            {"id": "b1", "label": "1", "start": "i4", "end": "i5"},
            {"id": "b2", "label": "2", "start": "i6", "end": "i7"}]},
    ]}
    lines = validate_content.reach_warnings(manifest)
    assert [re.match(r"warning: manifest\.json: items\[(\d+)\]", line)[1]
            for line in lines] == ["3", "4", "6", "7", "8", "9"]
    assert lines[-1] == ("warning: manifest.json: items[9]: item 'i9' is "
                         "never shown: no reading from the opening reaches "
                         "it")


def spans_manifest() -> dict[str, Any]:
    """i0 `d` | d1 i1 | d2 i2..i5 holding `n` off i3 (n1 i4, n2 i5, the
    continuing route, joining at i6) and i6 | d3 i7 (continuing) | the
    span `fall` i8..i9 | i10 the join | i11. d1 and n1 read `fall`."""
    items = [{"id": f"i{n}", "type": "image", "file": f"i{n}.jpg"}
             for n in range(12)]
    return {"items": items, "branches": [
        {"id": "d", "after": "i0", "prompt": "?", "routes": [
            {"id": "d1", "label": "1", "start": "i1", "end": "i1",
             "then": "fall"},
            {"id": "d2", "label": "2", "start": "i2", "end": "i6"},
            {"id": "d3", "label": "3", "start": "i7", "end": "i7"}],
         "continuingRoute": "d3", "continueAt": "i10",
         "shared": [{"id": "fall", "start": "i8", "end": "i9",
                     "result": "return"}]},
        {"id": "n", "after": "i3", "prompt": "?", "routes": [
            {"id": "n1", "label": "1", "start": "i4", "end": "i4",
             "then": "fall"},
            {"id": "n2", "label": "2", "start": "i5", "end": "i5"}],
         "continuingRoute": "n2", "continueAt": "i6"},
    ]}


def test_the_walk_follows_then_into_a_span() -> None:
    """The walk follows each route's `then` into its span and the span's
    `result` back to its decision: the span's items show. n1, played
    first at `n`, leaves d2 at the enclosing decision's span, whose end
    offers `n` again for n2 (docs/plan.md Phase 60 item 9i2), d2 open
    again, so n2 joins at i6 and every item shows."""
    manifest = spans_manifest()
    assert validate_content.branches_problems(manifest) == []
    assert validate_content.reach_warnings(manifest) == []


def test_a_span_and_the_routes_around_it_all_show() -> None:
    """With only d1 reading the span (n1 now an ordinary route), every
    item shows: d1, then d2 with both of n's routes, then d3."""
    manifest = spans_manifest()
    manifest["branches"][1]["routes"][0].pop("then")
    assert validate_content.branches_problems(manifest) == []
    assert validate_content.reach_warnings(manifest) == []


def test_a_shared_span_no_route_reads_warns() -> None:
    manifest = spans_manifest()
    manifest["branches"][0]["routes"][0].pop("then")
    manifest["branches"][1]["routes"][0].pop("then")
    lines = validate_content.reach_warnings(manifest)
    assert lines == [
        f"warning: manifest.json: items[{n}]: item 'i{n}' is never shown: "
        f"inside shared span 'fall' of decision 'd' (after 'i0', before "
        f"'i10'), which no reading enters" for n in (8, 9)]


@pytest.mark.parametrize("o1_then", [False, True])
def test_a_span_end_returns_through_the_route_that_led_in(
        o1_then: bool) -> None:
    """`n`'s route n1, inside `o`'s route o1, goes on into `o`'s span
    `scene`, which holds `h`; both of `h`'s routes go on into `o`'s span
    `coda`. At `coda`'s end the walk goes out from `h` through n1, the
    route that led into `scene`, so `n` is offered again for n2, whose
    close reads on to i6 in o1 (docs/plan.md Phase 61 item 13b). With o1
    going on into `scene` too, n1 is still the route that led in."""
    items = [{"id": f"i{n}", "type": "image", "file": f"i{n}.jpg"}
             for n in range(14)]
    manifest = {"items": items, "branches": [
        {"id": "o", "after": "i1", "prompt": "?", "routes": [
            {"id": "o1", "label": "1", "start": "i2", "end": "i6"},
            {"id": "o2", "label": "2", "start": "i7", "end": "i7"}],
         "sharedHolding": [{"id": "scene", "start": "i8", "end": "i11"}],
         "shared": [{"id": "coda", "start": "i12", "end": "i12"}]},
        {"id": "n", "after": "i3", "prompt": "?", "routes": [
            {"id": "n1", "label": "1", "start": "i4", "end": "i4",
             "then": "scene"},
            {"id": "n2", "label": "2", "start": "i5", "end": "i5"}]},
        {"id": "h", "after": "i9", "prompt": "?", "routes": [
            {"id": "h1", "label": "1", "start": "i10", "end": "i10",
             "then": "coda"},
            {"id": "h2", "label": "2", "start": "i11", "end": "i11",
             "then": "coda"}]},
    ]}
    if o1_then:
        manifest["branches"][0]["routes"][0]["then"] = "scene"
    assert validate_content.branches_problems(manifest) == []
    assert validate_content.shared_problems(manifest) == []
    assert validate_content.reach_warnings(manifest) == []


def test_a_pure_choices_region_runs_to_its_last_span_end() -> None:
    """A pure choice's close continues past its shared spans: an item
    between its last route and its span is inside its region, unread,
    and what follows the span shows."""
    items = [{"id": f"i{n}", "type": "image", "file": f"i{n}.jpg"}
             for n in range(7)]
    manifest = {"items": items, "branches": [
        {"id": "p", "after": "i0", "prompt": "?", "routes": [
            {"id": "p1", "label": "1", "start": "i1", "end": "i1",
             "then": "tail"},
            {"id": "p2", "label": "2", "start": "i2", "end": "i2",
             "then": "tail"}],
         "shared": [{"id": "tail", "start": "i4", "end": "i5"}]}]}
    assert validate_content.branches_problems(manifest) == []
    assert validate_content.reach_warnings(manifest) == [
        "warning: manifest.json: items[3]: item 'i3' is never shown: "
        "inside decision 'p' (after 'i0', to its last span end 'i5') in "
        "none of its routes"]


def test_stdout_and_exit_unchanged_by_the_warning(branch_folder: Path
                                                  ) -> None:
    """With a problem present, adding a gap item changes stderr only."""
    manifest = read_manifest(branch_folder)
    manifest["items"][0]["file"] = "missing.jpg"
    write_manifest(branch_folder, manifest)
    without = run_cli(branch_folder)
    insert_gap(branch_folder, "epilogue-011")
    with_gap = run_cli(branch_folder)
    assert without.returncode == with_gap.returncode == 1
    assert with_gap.stdout == without.stdout != ""
    assert reach_lines(without) == []
    assert len(reach_lines(with_gap)) == 1


@pytest.mark.parametrize("which", ["demo", "branches", "audio"])
def test_fixtures_warn_nothing_unreachable(
        demo: Path, audio_demo: Path, which: str) -> None:
    path = {"demo": demo, "branches": BRANCH_EXAMPLE,
            "audio": audio_demo}[which]
    assert validate_content.reach_warnings(read_manifest(path)) == []
    proc = run_cli(path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "never shown" not in proc.stderr
    assert "unreachable" not in proc.stderr


def test_reach_warnings_survive_malformed_manifests() -> None:
    """Values the schema reports do not crash the walk, and a linear
    manifest is all reachable."""
    assert validate_content.reach_warnings(None) == []
    assert validate_content.reach_warnings({"items": "x"}) == []
    assert validate_content.reach_warnings({"items": [
        {"id": "a"}, "not an item", {"id": 3}], "branches": [
        "x", {"id": "d", "after": "a", "routes": "x"},
        {"id": "e", "after": "a", "routes": [None, {"start": 1}]}]}) == []


# ---------------------------------------------------------------------------
# Translations (docs/content-format.md § Translations; docs/plan.md Phase
# 54 item 1): the manifest's `language` and `languages`, and a language
# file lang/<tag>.json with its script lang/<tag>.js per listed tag.
# ---------------------------------------------------------------------------

def full_language(manifest: dict[str, Any], tag: str) -> dict[str, Any]:
    """A language file translating every string of `manifest`, each the
    base reversed (so no length warning) with its base hash."""
    def tr(base: str) -> dict[str, str]:
        # Reversed without braces, so a base's text tags leave none
        # broken behind.
        text = base.replace("{", "").replace("}", "")[::-1]
        return {"text": text, "from": language_file.base_hash(base)}

    items = [item for item in manifest["items"] if item.get("text")]
    data: dict[str, Any] = {
        "language": tag,
        "speakers": {item["speaker"]: item["speaker"].upper()
                     for item in items if item.get("speaker")},
        "items": {item["id"]: tr(item["text"]) for item in items},
        "decisions": {branch["id"]: {
            "prompt": tr(branch["prompt"]),
            "routes": {route["id"]: tr(route["label"])
                       for route in branch["routes"]}}
            for branch in manifest.get("branches", [])},
    }
    if manifest.get("chapters"):
        data["chapters"] = {chapter["id"]: tr(chapter["label"])
                            for chapter in manifest["chapters"]}
    for key in ("title", "version"):
        if key in manifest:
            data[key] = tr(manifest[key])
    return data


def add_languages(folder: Path, *tags: str,
                  **fields: Any) -> tuple[dict[str, Any], dict[str, dict]]:
    """List `tags` in the folder's manifest (plus top-level `fields`) and
    write a full language file for each; (manifest, tag -> file data)."""
    manifest = read_manifest(folder)
    manifest["languages"] = list(tags)
    manifest.update(fields)
    write_manifest(folder, manifest)
    files = {}
    for tag in tags:
        files[tag] = full_language(manifest, tag)
        language_file.write_language_file(folder, files[tag])
    return manifest, files


def write_language(folder: Path, data: dict[str, Any],
                   tag: str | None = None) -> None:
    """Write a language file and its script as lang/<tag>.json."""
    tag = tag or data["language"]
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    (folder / "lang").mkdir(exist_ok=True)
    (folder / "lang" / f"{tag}.json").write_text(text, encoding="utf-8")
    (folder / "lang" / f"{tag}.js").write_text(
        language_file.script_text(tag, text), encoding="utf-8")


def lang_warnings(folder: Path) -> list[str]:
    return validate_content.language_warnings(read_manifest(folder), folder)


def coverage_of(folder: Path) -> list[str]:
    """Each language's coverage as tools/translations.py prints it."""
    _unlisted, reports = validate_content.language_reports(
        read_manifest(folder), folder)
    return [report.coverage() for report in reports]


def test_schema_tag_patterns_match_the_helper() -> None:
    """The manifest schema, the language file schema, the helper and the
    player all spell the canonical tag the same way."""
    content = json.loads(SCHEMA.read_text(encoding="utf-8"))
    lang = json.loads(LANG_SCHEMA.read_text(encoding="utf-8"))
    assert content["$defs"]["languageTag"]["pattern"] == \
        language_file.TAG_PATTERN
    assert lang["$defs"]["languageTag"]["pattern"] == \
        language_file.TAG_PATTERN
    player = (REPO_ROOT / "player" / "src" / "render" / "manifest.ts"
              ).read_text(encoding="utf-8")
    assert f"/{language_file.TAG_PATTERN}/" in player


def test_a_full_translation_passes_with_full_coverage(folder: Path) -> None:
    manifest, _files = add_languages(folder, "de", "ja", version="Episode 1")
    assert problems_of(folder) == []
    assert lang_warnings(folder) == []
    # title, version, 3 speakers, 54 item texts, 4 prompts, 8 labels and
    # 6 chapter labels
    assert coverage_of(folder) == [
        "de: 83 of 83 strings (100%), 0 stale, 0 unchecked",
        "ja: 83 of 83 strings (100%), 0 stale, 0 unchecked"]
    assert validate_content.language_coverage(read_manifest(folder),
                                              folder) == {
        tag: {"strings": 83, "translated": 83, "missing": 0, "stale": 0,
              "unchecked": 0, "long": 0, "percent": 100.0}
        for tag in ("de", "ja")}


def test_language_fields_absent_print_nothing(demo: Path) -> None:
    assert validate_content.language_warnings(read_manifest(demo), demo) \
        == []
    assert validate_content.language_coverage(read_manifest(demo), demo) \
        == {}


def test_an_explicit_base_language_passes(folder: Path) -> None:
    add_languages(folder, "en", "pt-BR", language="ja")
    assert problems_of(folder) == []


def test_empty_languages_passes(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["languages"] = []
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


def test_a_minimal_language_file_passes_with_warnings(folder: Path) -> None:
    """Only `language` is required; every string is then missing."""
    add_languages(folder, "de")
    write_language(folder, {"language": "de"})
    assert problems_of(folder) == []
    assert coverage_of(folder) == [
        "de: 0 of 82 strings (0.0%), 0 stale, 0 unchecked"]


@pytest.mark.parametrize("tag, why", [
    ("DE", "'DE' must be written 'de' (canonical casing)"),
    ("pt-br", "'pt-br' must be written 'pt-BR' (canonical casing)"),
    ("zh-hans", "'zh-hans' must be written 'zh-Hans' (canonical casing)"),
    ("pt_BR", "'pt_BR' is not a BCP 47 tag"),
    ("english", "'english' is not a BCP 47 tag"),
    ("", "'' is not a BCP 47 tag"),
])
def test_a_bad_tag_in_languages_is_reported(folder: Path, tag: str,
                                            why: str) -> None:
    manifest = read_manifest(folder)
    manifest["languages"] = [tag]
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert len(problems) == 1, problems
    assert problems[0].startswith(f"manifest.json: languages[0]: {why}")


def test_a_bad_base_language_is_reported(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["language"] = "EN"
    write_manifest(folder, manifest)
    assert problems_of(folder) == [
        "manifest.json: language: 'EN' must be written 'en' (canonical "
        "casing)"]


@pytest.mark.parametrize("fields, index", [
    ({}, 1),                     # the default base, en
    ({"language": "de"}, 0),
])
def test_the_base_language_in_languages_is_reported(
        folder: Path, fields: dict[str, str], index: int) -> None:
    base = fields.get("language", "en")
    add_languages(folder, "de" if base == "en" else "fr", **fields)
    manifest = read_manifest(folder)
    manifest["languages"].insert(index, base)
    write_manifest(folder, manifest)
    assert problems_of(folder) == [
        f"manifest.json: languages[{index}]: {base!r} is the manifest's own "
        "language, which has no language file"]


def test_a_repeated_tag_is_reported(folder: Path) -> None:
    add_languages(folder, "de")
    manifest = read_manifest(folder)
    manifest["languages"] = ["de", "ja", "de"]
    write_manifest(folder, manifest)
    write_language(folder, full_language(manifest, "ja"))
    assert problems_of(folder) == [
        "manifest.json: languages: must not repeat an entry (found 'de' "
        "twice)"]


def test_a_missing_language_file_is_reported(folder: Path) -> None:
    add_languages(folder, "de")
    (folder / "lang" / "de.json").unlink()
    assert problems_of(folder) == [
        "manifest.json: languages[0]: language file 'lang/de.json' does "
        "not exist in the folder"]


def test_a_missing_language_script_is_reported(folder: Path) -> None:
    add_languages(folder, "de")
    (folder / "lang" / "de.js").unlink()
    assert problems_of(folder) == [
        "manifest.json: languages[0]: language script 'lang/de.js' does "
        "not exist in the folder"]


def test_a_language_file_named_in_other_casing_is_missing(
        folder: Path) -> None:
    """The name must equal the tag exactly, even on a file system that
    ignores case."""
    _manifest, files = add_languages(folder, "de")
    shutil.rmtree(folder / "lang")
    write_language(folder, files["de"], tag="DE")
    problems = problems_of(folder)
    assert "manifest.json: languages[0]: language file 'lang/de.json' does " \
           "not exist in the folder" in problems


def test_a_script_that_differs_from_its_file_is_reported(
        folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    changed = dict(files["de"], name="Deutsch")
    (folder / "lang" / "de.js").write_text(
        language_file.script_text("de", json.dumps(changed)),
        encoding="utf-8")
    assert problems_of(folder) == [
        "lang/de.js: embedded JSON does not equal lang/de.json (first "
        "difference at name)"]


def test_a_script_must_be_equal_json_not_bytes(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    (folder / "lang" / "de.js").write_text(
        language_file.script_text("de", json.dumps(files["de"])),
        encoding="utf-8")
    assert problems_of(folder) == []


@pytest.mark.parametrize("script, problem", [
    ('window.KINETIC_MANIFEST = {"language": "de"};\n',
     "lang/de.js: must start with 'window.KINETIC_LANGUAGES[\"de\"] = '"),
    ('window.KINETIC_LANGUAGES["fr"] = {"language": "de"};\n',
     "lang/de.js: must start with 'window.KINETIC_LANGUAGES[\"de\"] = '"),
    ('window.KINETIC_LANGUAGES["de"] = {"language": "de"}\n',
     'lang/de.js: must be window.KINETIC_LANGUAGES["de"] = <language file '
     'JSON>; with nothing after the semicolon'),
    ('window.KINETIC_LANGUAGES["de"] = {"language": };\n',
     "lang/de.js: embedded JSON is invalid at line 1 column 14: Expecting "
     "value"),
])
def test_a_malformed_script_is_reported(folder: Path, script: str,
                                        problem: str) -> None:
    add_languages(folder, "de")
    write_language(folder, {"language": "de"})
    (folder / "lang" / "de.js").write_text(script, encoding="utf-8")
    assert problems_of(folder) == [problem]


def test_language_not_its_file_name_is_reported(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    write_language(folder, dict(files["de"], language="fr"), tag="de")
    assert problems_of(folder) == [
        "lang/de.json: language: must be 'de', the file's name (found 'fr')"]


def test_invalid_language_file_json_is_reported(folder: Path) -> None:
    add_languages(folder, "de")
    (folder / "lang" / "de.json").write_text("{", encoding="utf-8")
    problems = problems_of(folder)
    assert problems[0].startswith("lang/de.json: invalid JSON at line 1")
    assert len(problems) == 1, problems


@pytest.mark.parametrize("change, location", [
    (lambda d: d.update(font="Serif"), "<root>"),
    (lambda d: d.pop("language"), "<root>"),
    (lambda d: d.update(language="Deutsch"), "language"),
    (lambda d: d.update(name=""), "name"),
    (lambda d: d["items"]["text-thought"].update(thought=True),
     "items.text-thought"),
    (lambda d: d["items"]["text-speech"].update({"from": "ABCDEF12"}),
     "items.text-speech.from"),
    (lambda d: d["items"]["text-speech"].update({"from": "abc"}),
     "items.text-speech.from"),
    (lambda d: d["items"].update({"text-speech": "Gesprochen"}),
     "items.text-speech"),
    (lambda d: d["items"].update({"bad id!": {"text": "x"}}), "items"),
    (lambda d: d["speakers"].update(Mei=""), "speakers.Mei"),
    (lambda d: d.update(keepOriginalVoice="yes"), "keepOriginalVoice"),
    (lambda d: d.update(title={"text": "x" * 201}), "title.text"),
    (lambda d: d.update(version={"text": "x" * 41}), "version.text"),
    (lambda d: d["decisions"]["outer"].update(label={"text": "x"}),
     "decisions.outer"),
])
def test_a_language_file_breaking_its_schema_is_reported(
        folder: Path, change: Any, location: str) -> None:
    _manifest, files = add_languages(folder, "de")
    data = files["de"]
    change(data)
    write_language(folder, data, tag="de")
    problems = problems_of(folder)
    assert problems, data
    assert all(p.startswith("lang/de.json: ") for p in problems), problems
    assert problems[0].startswith(f"lang/de.json: {location}: "), problems


@pytest.mark.parametrize("text", ["", "   "])
def test_an_empty_text_is_reported(folder: Path, text: str) -> None:
    _manifest, files = add_languages(folder, "de")
    files["de"]["items"]["text-speech"]["text"] = text
    write_language(folder, files["de"])
    assert problems_of(folder) == [
        "lang/de.json: items.text-speech.text: must hold at least one "
        f"non-space character (found {text!r})"]


def test_an_unknown_item_is_reported(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    files["de"]["items"]["no-such-item"] = {"text": "Hallo"}
    write_language(folder, files["de"])
    assert problems_of(folder) == [
        "lang/de.json: items.no-such-item: no item has id 'no-such-item'"]


def test_an_item_without_base_text_is_reported(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    files["de"]["items"]["text-bare"] = {"text": "Ein Bild"}
    write_language(folder, files["de"])
    assert problems_of(folder) == [
        "lang/de.json: items.text-bare: item 'text-bare' has no text to "
        "translate"]


def test_an_unknown_speaker_is_reported(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    files["de"]["speakers"]["mei"] = "Mei"  # speakers match exactly
    write_language(folder, files["de"])
    assert problems_of(folder) == [
        "lang/de.json: speakers.mei: no item with text has speaker 'mei'"]


def test_an_unknown_decision_is_reported(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    files["de"]["decisions"]["route1"] = {"prompt": {"text": "Wohin?"}}
    write_language(folder, files["de"])
    assert problems_of(folder) == [
        "lang/de.json: decisions.route1: no decision has id 'route1'"]


def test_a_route_of_another_decision_is_reported(folder: Path) -> None:
    """Route ids are unique only within their decision."""
    _manifest, files = add_languages(folder, "de")
    files["de"]["decisions"]["nested"]["routes"]["route1"] = {"text": "x"}
    write_language(folder, files["de"])
    assert problems_of(folder) == [
        "lang/de.json: decisions.nested.routes.route1: decision 'nested' has "
        "no route 'route1'"]


@pytest.mark.parametrize("length, ok", [(199, True), (200, False)])
def test_a_translated_prompt_keeps_the_branch_limit(
        folder: Path, length: int, ok: bool) -> None:
    _manifest, files = add_languages(folder, "de")
    files["de"]["decisions"]["outer"]["prompt"] = {"text": "ü" * length}
    write_language(folder, files["de"])
    assert problems_of(folder) == ([] if ok else [
        "lang/de.json: decisions.outer.prompt.text: must be shorter than "
        "200 characters (found 200)"])


@pytest.mark.parametrize("length, ok", [(119, True), (120, False)])
def test_a_translated_label_keeps_the_branch_limit(
        folder: Path, length: int, ok: bool) -> None:
    _manifest, files = add_languages(folder, "de")
    files["de"]["decisions"]["outer"]["routes"]["route2"] = {
        "text": "語" * length}
    write_language(folder, files["de"])
    assert problems_of(folder) == ([] if ok else [
        "lang/de.json: decisions.outer.routes.route2.text: must be shorter "
        "than 120 characters (found 120)"])


def test_an_unlisted_language_file_warns(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    write_language(folder, dict(files["de"], language="fr"), tag="fr")
    assert problems_of(folder) == []
    assert lang_warnings(folder) == [
        "warning: lang/fr.json: <root>: not listed in manifest.json "
        "languages, so the player never loads it"]


def test_an_unlisted_language_file_warns_without_languages(
        folder: Path) -> None:
    write_language(folder, {"language": "fr"})
    assert problems_of(folder) == []
    assert len(lang_warnings(folder)) == 1


def test_each_missing_string_warns(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de", version="Episode 1")
    data = files["de"]
    del data["title"], data["version"]
    del data["speakers"]["Theo"]
    del data["items"]["floor-2"]
    del data["decisions"]["nested"]["prompt"]
    del data["decisions"]["outer"]["routes"]["route2"]
    write_language(folder, data)
    assert problems_of(folder) == []
    assert lang_warnings(folder) == [
        "warning: lang/de.json: title: no translation (base: 'Kinetic "
        "demo')",
        "warning: lang/de.json: version: no translation (base: 'Episode 1')",
        "warning: lang/de.json: speakers.Theo: no translation of speaker "
        "'Theo'",
        "warning: lang/de.json: items.floor-2: no translation (base: 'Short "
        "line two.')",
        "warning: lang/de.json: decisions.nested.prompt: no translation "
        "(base: 'Nested decision inside Route 1:')",
        "warning: lang/de.json: decisions.outer.routes.route2: no "
        "translation (base: 'Route 2: an ending')",
    ]
    assert coverage_of(folder) == [
        "de: 77 of 83 strings (92.7%), 0 stale, 0 unchecked"]


def test_missing_strings_are_listed_up_to_the_cap(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    files["de"]["items"] = {}
    write_language(folder, files["de"])
    warnings = lang_warnings(folder)
    assert len(warnings) == validate_content.LIST_MAX + 1
    assert warnings[-1] == ("warning: lang/de.json: <root>: and 39 more "
                            "strings without a translation")
    assert coverage_of(folder) == [
        "de: 23 of 82 strings (28.0%), 0 stale, 0 unchecked"]


def test_a_stale_translation_warns(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    old = language_file.base_hash("An earlier wording.")
    files["de"]["items"]["floor-3"]["from"] = old
    write_language(folder, files["de"])
    assert problems_of(folder) == []
    now = language_file.base_hash("Line three waits.")
    assert lang_warnings(folder) == [
        f"warning: lang/de.json: items.floor-3.from: stale: translated from a "
        f"text hashing to {old!r}, the base now hashes to {now!r} (base: "
        "'Line three waits.')"]
    assert coverage_of(folder) == [
        "de: 82 of 82 strings (100%), 1 stale, 0 unchecked"]


def test_a_stale_label_warns(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    files["de"]["decisions"]["outer"]["routes"]["route1"]["from"] = "00000000"
    write_language(folder, files["de"])
    warnings = lang_warnings(folder)
    assert len(warnings) == 1
    assert warnings[0].startswith(
        "warning: lang/de.json: decisions.outer.routes.route1.from: stale: ")


def test_the_hash_is_of_the_exact_base_bytes() -> None:
    """No normalisation: a trailing space or another case is another
    base text."""
    assert language_file.base_hash("Hello") == \
        __import__("hashlib").sha256(b"Hello").hexdigest()[:8]
    assert language_file.base_hash("Hello ") != language_file.base_hash(
        "Hello")
    assert language_file.base_hash("café") == \
        __import__("hashlib").sha256("café".encode()).hexdigest()[:8]


def test_a_translation_without_from_is_unchecked_not_warned(
        folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    del files["de"]["items"]["floor-3"]["from"]
    del files["de"]["decisions"]["outer"]["prompt"]["from"]
    write_language(folder, files["de"])
    assert problems_of(folder) == []
    assert lang_warnings(folder) == []
    assert coverage_of(folder) == [
        "de: 82 of 82 strings (100%), 0 stale, 2 unchecked"]


def test_a_text_over_one_and_a_half_times_its_base_warns(
        folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    base = "Line three waits."           # 17 code points
    files["de"]["items"]["floor-3"]["text"] = "ü" * 25   # within 1.5x
    write_language(folder, files["de"])
    assert lang_warnings(folder) == []
    files["de"]["items"]["floor-3"]["text"] = "ü" * 26   # over 25.5
    write_language(folder, files["de"])
    assert len(base) == 17
    assert lang_warnings(folder) == [
        "warning: lang/de.json: items.floor-3.text: 26 characters, over 1.5 "
        "times its base text's 17"]


def test_a_text_longer_than_the_longest_base_text_warns(
        folder: Path) -> None:
    manifest, files = add_languages(folder, "de")
    longest = max(len(item.get("text") or "") for item in manifest["items"])
    assert longest == 181
    files["de"]["items"]["after-end"]["text"] = "x" * 182
    write_language(folder, files["de"])
    assert lang_warnings(folder) == [
        "warning: lang/de.json: items.after-end.text: 182 characters, longer "
        "than the game's longest base text (181)"]
    files["de"]["items"]["floor-3"]["text"] = "x" * 182
    write_language(folder, files["de"])
    assert lang_warnings(folder)[0] == (
        "warning: lang/de.json: items.floor-3.text: 182 characters, over 1.5 "
        "times its base text's 17 and longer than the game's longest base "
        "text (181)")


def test_translation_warnings_print_with_a_count(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    del files["de"]["items"]["floor-2"]
    write_language(folder, files["de"])
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == ""
    assert proc.stderr.splitlines() == [
        "warning: lang/de.json: items.floor-2: no translation (base: 'Short "
        "line two.')",
        f"{folder}: 1 translation warning",
    ]


# The validator as a gate (docs/plan.md Phase 57 item 11b): silent when
# clean, `--strict` fails on warnings, `--json` for a program to read.

def add_one_warning(folder: Path) -> None:
    """A full German translation but for one missing line: a
    translation warning and no problem."""
    _manifest, files = add_languages(folder, "de")
    del files["de"]["items"]["floor-2"]
    write_language(folder, files["de"])


def add_one_problem(folder: Path) -> None:
    """The one-warning folder, plus a problem: an item's fps of 0."""
    add_one_warning(folder)
    manifest = read_manifest(folder)
    animation = next(item for item in manifest["items"]
                     if item["type"] == "animation")
    animation["fps"] = 0
    write_manifest(folder, manifest)


def run_json(folder: Path, *args: str
             ) -> tuple[subprocess.CompletedProcess[str], dict[str, Any]]:
    proc = run_cli(folder, "--json", *args)
    assert proc.stderr == ""
    return proc, json.loads(proc.stdout)


def test_a_clean_language_folder_prints_nothing(folder: Path) -> None:
    """Complete coverage in two languages: no coverage line, nothing on
    either stream, plain or strict, through both entry points."""
    add_languages(folder, "de", "ja", version="Episode 1")
    for args in ((), ("--strict",)):
        proc = run_cli(folder, *args)
        assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")
    proc = subprocess.run(
        [sys.executable, "-m", "kinetic_extract.kinetic_cli", "validate",
         str(folder), "--strict"], capture_output=True, text=True)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_a_matching_ledger_prints_nothing(folder: Path) -> None:
    proc = run_with_ledger(folder, matching_ledger(read_manifest(folder)))
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_warnings_alone_exit_0_plain_and_3_strict(folder: Path) -> None:
    add_one_warning(folder)
    plain = run_cli(folder)
    assert (plain.returncode, plain.stdout) == (0, "")
    assert plain.stderr.splitlines()[-1] == f"{folder}: 1 translation warning"
    strict = run_cli(folder, "--strict")
    assert (strict.returncode, strict.stdout, strict.stderr) == (
        3, "", plain.stderr)


def strict_codes(folder: Path, *args: str) -> tuple[int, int]:
    """(plain, --strict) exit status; asserts no problem."""
    _proc, report = run_json(folder, *args)
    assert report["problems"] == [], report["problems"]
    return (run_cli(folder, *args).returncode,
            run_cli(folder, "--strict", *args).returncode)


def test_strict_fails_on_an_unreachable_item(branch_folder: Path) -> None:
    insert_gap(branch_folder, "home-009")
    assert strict_codes(branch_folder) == (0, 3)


def test_strict_fails_on_an_audio_warning(folder: Path) -> None:
    manifest = with_audio(folder)
    manifest["audio"]["tracks"]["spare"] = {"file": AUDIO_FILES["door"],
                                            "durationSeconds": 1.5}
    write_manifest(folder, manifest)
    assert strict_codes(folder) == (0, 3)


def test_strict_fails_on_a_poster_warning(folder: Path) -> None:
    manifest = read_manifest(folder)
    ledger = matching_ledger(manifest)
    poster_entry(ledger, manifest, RANGE_B)["steps"][0]["startSeconds"] = 0.0
    assert strict_codes(folder, "--ledger",
                        str(write_ledger(folder, ledger))) == (0, 3)


def test_problems_exit_1_with_or_without_strict(folder: Path) -> None:
    add_one_problem(folder)
    for args in ((), ("--strict",)):
        proc = run_cli(folder, *args)
        assert proc.returncode == 1
        assert "items[" in proc.stdout and ".fps" in proc.stdout
        assert "1 translation warning" in proc.stderr


def test_json_shape(folder: Path) -> None:
    add_one_warning(folder)
    proc, report = run_json(folder)
    assert proc.returncode == 0
    assert list(report) == ["problems", "warnings", "coverage", "exitStatus"]
    assert list(report["warnings"]) == list(validate_content.WARNING_KINDS)
    assert list(report["warnings"]) == [
        "unreachable", "backdrop", "filler", "continues", "audio", "voice",
        "character", "textTag", "translation", "poster"]
    assert report["problems"] == []
    assert report["warnings"]["translation"] == [
        "warning: lang/de.json: items.floor-2: no translation (base: 'Short "
        "line two.')"]
    assert all(lines == [] for kind, lines in report["warnings"].items()
               if kind != "translation")
    assert report["coverage"] == {"de": {
        "strings": 82, "translated": 81, "missing": 1, "stale": 0,
        "unchecked": 0, "long": 0, "percent": 98.7}}
    assert report["exitStatus"] == 0


def test_json_exit_status_follows_strict_and_problems(folder: Path) -> None:
    add_one_warning(folder)
    proc, report = run_json(folder, "--strict")
    assert proc.returncode == report["exitStatus"] == 3
    add_one_problem(folder)
    for args in ((), ("--strict",)):
        proc, report = run_json(folder, *args)
        assert proc.returncode == report["exitStatus"] == 1
        assert len(report["problems"]) == 1
        assert ".fps" in report["problems"][0]
        assert len(report["warnings"]["translation"]) == 1


def test_json_on_a_clean_folder(demo: Path) -> None:
    proc, report = run_json(demo, "--strict")
    assert proc.returncode == 0
    assert report == {"problems": [],
                      "warnings": {kind: [] for kind
                                   in validate_content.WARNING_KINDS},
                      "coverage": {}, "exitStatus": 0}


def test_json_carries_poster_warnings(folder: Path) -> None:
    manifest = read_manifest(folder)
    ledger = matching_ledger(manifest)
    poster_entry(ledger, manifest, RANGE_B)["steps"][0]["startSeconds"] = 0.0
    proc, report = run_json(folder, "--ledger",
                            str(write_ledger(folder, ledger)))
    assert proc.returncode == 0
    assert report["warnings"]["poster"] == [
        "warning: manifest.json: items[15].poster: startSeconds 1.0, "
        "poster startSeconds 0.0 (poster made at another start)"]


def test_json_counts_long_translations(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    files["de"]["items"]["floor-3"]["text"] = "x" * 200
    write_language(folder, files["de"])
    _proc, report = run_json(folder)
    assert report["coverage"]["de"]["long"] == 1
    assert len(report["warnings"]["translation"]) == 1


def test_json_bad_arguments_exit_2_with_nothing_on_stdout(
        tmp_path: Path) -> None:
    proc = run_cli(tmp_path / "missing", "--json")
    assert (proc.returncode, proc.stdout) == (2, "")
    assert "not a directory" in proc.stderr


def test_coverage_rounds_down_so_only_complete_reads_100() -> None:
    assert validate_content.percent_text(999, 1000) == "99.9%"
    assert validate_content.percent_text(9999, 10000) == "99.9%"
    assert validate_content.percent_text(1000, 1000) == "100%"
    assert validate_content.percent_text(0, 0) == "100%"


def test_language_checks_survive_malformed_manifests(tmp_path: Path) -> None:
    for manifest in (None, [], {"languages": "de"}, {"languages": [3, None]},
                     {"language": 7, "languages": ["de"]},
                     {"languages": ["de"], "items": "x", "branches": 3}):
        assert isinstance(validate_content.language_problems(
            tmp_path, manifest), list)
        assert isinstance(validate_content.language_warnings(
            manifest, tmp_path), list)
        assert isinstance(validate_content.language_coverage(
            manifest, tmp_path), dict)


# A language file's own recorded lines, `voice` (docs/plan.md Phase 56
# item 6): tracks under a manifest track's rules, and items naming them.

def add_voice(folder: Path, data: dict[str, Any], lines: dict[str, str],
              tag: str = "de", ext: str = "webm") -> dict[str, Any]:
    """Give the language file `data` a recorded line per item id of
    `lines` (item id -> track id), each file under lang/<tag>/lines/ with
    its script; write it and return it."""
    tracks = {}
    for item_id, track_id in lines.items():
        file = f"lang/{tag}/lines/{track_id}.{ext}"
        (folder / file).parent.mkdir(parents=True, exist_ok=True)
        (folder / file).write_bytes(DUMMY)
        audio_format.write_script(folder, file)
        tracks[track_id] = {"file": file, "durationSeconds": 1.5}
    data["voice"] = {"tracks": tracks, "items": dict(lines)}
    write_language(folder, data)
    return data


def test_lang_voice_lines_pass(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    add_voice(folder, files["de"], {"text-speech": "de-1",
                                    "text-narration": "de-2"})
    assert problems_of(folder) == []
    assert lang_warnings(folder) == []


def test_lang_voice_track_ids_are_their_own(folder: Path) -> None:
    """A language file's track id may equal a manifest track's."""
    manifest = read_manifest(folder)
    manifest["audio"] = {"tracks": {"de-1": {"file": "theo.wav",
                                             "durationSeconds": 1}}}
    (folder / "theo.wav").write_bytes(DUMMY)
    audio_format.write_script(folder, "theo.wav")
    manifest["items"][1]["audio"] = {"voice": "de-1"}
    write_manifest(folder, manifest)
    _manifest, files = add_languages(folder, "de")
    add_voice(folder, files["de"], {"text-speech": "de-1"})
    assert problems_of(folder) == []


def test_lang_voice_track_file_and_script_problems(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    data = add_voice(folder, files["de"], {"text-speech": "de-1",
                                           "text-narration": "de-2",
                                           "text-thought": "de-3"})
    (folder / "lang/de/lines/de-1.webm").unlink()
    (folder / "lang/de/lines/de-1.webm.js").unlink()
    (folder / "lang/de/lines/de-2.webm.js").unlink()
    (folder / "lang/de/lines/de-3.webm.js").write_bytes(
        audio_format.script_bytes("lang/de/lines/de-3.webm", b"other"))
    data["voice"]["tracks"]["de-2"]["startSeconds"] = 2
    write_language(folder, data)
    problems = problems_of(folder)
    assert "lang/de.json: voice.tracks.de-1.file: media file " \
        "'lang/de/lines/de-1.webm' does not exist in the folder, nor its " \
        "script 'lang/de/lines/de-1.webm.js'" in problems
    assert any(p.startswith("lang/de.json: voice.tracks.de-2.file: no script "
                            "'lang/de/lines/de-2.webm.js' beside it")
               for p in problems), problems
    assert any(p.startswith("lang/de.json: voice.tracks.de-3.file: script "
                            "'lang/de/lines/de-3.webm.js' does not match it")
               for p in problems), problems
    assert "lang/de.json: voice.tracks.de-2.startSeconds: must be less than " \
        "durationSeconds 1.5 (found 2)" in problems
    assert len(problems) == 4, problems


@pytest.mark.parametrize(("change", "where"), [
    (lambda v: v["tracks"]["de-1"].update(file="../outside.webm"),
     "voice.tracks.de-1.file"),
    (lambda v: v["tracks"]["de-1"].update(file="lang/de/lines/x.aiff"),
     "voice.tracks.de-1.file"),
    (lambda v: v["tracks"]["de-1"].pop("durationSeconds"),
     "voice.tracks.de-1"),
    (lambda v: v["tracks"]["de-1"].update(durationSeconds=0),
     "voice.tracks.de-1.durationSeconds"),
    (lambda v: v["tracks"]["de-1"].update(gain=2), "voice.tracks.de-1"),
    (lambda v: v.update(extra=1), "voice"),
    (lambda v: v["items"].update({"text-speech": 3}),
     "voice.items.text-speech"),
    (lambda v: v.update(tracks=[]), "voice.tracks"),
])
def test_lang_voice_schema_problems(folder: Path, change: Any,
                                    where: str) -> None:
    _manifest, files = add_languages(folder, "de")
    data = add_voice(folder, files["de"], {"text-speech": "de-1"})
    change(data["voice"])
    write_language(folder, data)
    problems = problems_of(folder)
    assert problems, "expected a problem"
    assert all(p.startswith(f"lang/de.json: {where}") for p in problems), \
        problems


def test_lang_voice_items_name_an_item_with_text_and_a_track(
        folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    data = add_voice(folder, files["de"], {"text-speech": "de-1"})
    data["voice"]["items"].update({"nowhere": "de-1", "text-bare": "de-1",
                                   "text-thought": "missing"})
    write_language(folder, data)
    assert problems_of(folder) == [
        "lang/de.json: voice.items.nowhere: no item has id 'nowhere'",
        "lang/de.json: voice.items.text-bare: item 'text-bare' has no text "
        "to speak",
        "lang/de.json: voice.items.text-thought: no track in voice.tracks "
        "has id 'missing'",
    ]


def test_lang_voice_for_an_untranslated_item_is_a_warning(
        folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    data = add_voice(folder, files["de"], {"text-speech": "de-1"})
    del data["items"]["text-speech"]
    write_language(folder, data)
    assert problems_of(folder) == []
    warnings = lang_warnings(folder)
    assert "warning: lang/de.json: voice.items.text-speech: this file has no " \
        "text for the item, so its voice line never plays (the item shows " \
        "the base text)" in warnings
    assert "warning: lang/de.json: items.text-speech: no translation " \
        "(base: \"Spoken dialogue: the speaker's name sits above the line.\")" \
        in warnings or any("items.text-speech: no translation" in w
                           for w in warnings)


def test_lang_voice_track_warnings(folder: Path) -> None:
    """An Ogg file and a track no item names warn, as in a manifest."""
    _manifest, files = add_languages(folder, "de")
    data = add_voice(folder, files["de"], {"text-speech": "de-1"},
                     ext="ogg")
    file = "lang/de/lines/spare.webm"
    (folder / file).write_bytes(DUMMY)
    audio_format.write_script(folder, file)
    data["voice"]["tracks"]["spare"] = {"file": file, "durationSeconds": 1}
    write_language(folder, data)
    assert problems_of(folder) == []
    warnings = lang_warnings(folder)
    assert any(w.startswith("warning: lang/de.json: voice.tracks.de-1.file: "
                            "Ogg audio 'lang/de/lines/de-1.ogg'")
               for w in warnings), warnings
    assert "warning: lang/de.json: voice.tracks.spare: no item uses this " \
        "track" in warnings


def test_lang_schema_track_matches_the_manifest_s() -> None:
    """lang.schema.json copies the manifest schema's track and path
    rules; they must stay the same."""
    content = json.loads(SCHEMA.read_text(encoding="utf-8"))["$defs"]
    lang = json.loads(LANG_SCHEMA.read_text(encoding="utf-8"))["$defs"]
    for name in ("track", "path", "audioPath", "imagePath"):
        assert lang[name] == content[name], name


# Per-language pictures (docs/content-format.md, "Per-language pictures";
# docs/plan.md Phase 61 item 6): a language file's `files` maps a picture
# path of the manifest to its replacement under lang/<tag>/.

def add_pictures(folder: Path, data: dict[str, Any],
                 files: dict[str, str], make: bool = True) -> None:
    """Give language file `data` the `files` table `files`, writing each
    replacement as a copy of the demo's chain-still.jpg unless `make` is
    false."""
    if make:
        for value in files.values():
            target = folder / value
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(folder / "chain-still.jpg", target)
    data["files"] = files
    write_language(folder, data)


def test_lang_pictures_pass(folder: Path) -> None:
    """An image's file, an animation frame and a video's poster replaced
    by pictures under lang/de/media/: valid, and no warning."""
    _manifest, files = add_languages(folder, "de")
    add_pictures(folder, files["de"], {
        "text-speech.jpg": "lang/de/media/text-speech-de.jpg",
        "anim-orbit.f001.jpg": "lang/de/media/orbit-1.png",
        "video-chain.poster.jpg": "lang/de/media/poster.jpg"})
    assert problems_of(folder) == []
    assert lang_warnings(folder) == []


def test_lang_picture_keys_must_be_pictures_the_manifest_uses(
        folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["audio"] = {"tracks": {"rain": {"file": "rain.wav",
                                             "durationSeconds": 1}}}
    manifest["items"][0]["audio"] = {"music": "rain"}
    write_manifest(folder, manifest)
    put_track(folder, "rain.wav")
    _manifest, files = add_languages(folder, "de")
    add_pictures(folder, files["de"], {
        "video-chain.mp4": "lang/de/media/a.jpg",
        "rain.wav": "lang/de/media/b.jpg",
        "nowhere.jpg": "lang/de/media/c.jpg"})
    assert problems_of(folder) == [
        "lang/de.json: files.video-chain.mp4: 'video-chain.mp4' is a "
        "video's file: only pictures are replaced (its poster and lastFrame "
        "may be)",
        "lang/de.json: files.rain.wav: 'rain.wav' is an audio file: only "
        "pictures are replaced",
        "lang/de.json: files.nowhere.jpg: no item uses the picture "
        "'nowhere.jpg' (an image's file, an animation frame, a video's "
        "poster or lastFrame, an item's layer, a route's picture or a text "
        "box's bubble)"]


def test_lang_picture_replacements_exist_under_their_language(
        folder: Path) -> None:
    _manifest, files = add_languages(folder, "de", "ja")
    (folder / "lang" / "de" / "media" / "dir.jpg").mkdir(parents=True)
    (folder / "lang" / "ja").mkdir()
    shutil.copyfile(folder / "chain-still.jpg",
                    folder / "lang" / "ja" / "theirs.jpg")
    add_pictures(folder, files["de"], {
        "text-speech.jpg": "lang/de/media/missing.jpg",
        "intro-title.jpg": "lang/de/media/dir.jpg",
        "chain-still.jpg": "lang/ja/theirs.jpg",
        "text-bare.jpg": "text-speech.jpg"}, make=False)
    assert problems_of(folder) == [
        "lang/de.json: files.text-speech.jpg: replacement "
        "'lang/de/media/missing.jpg' does not exist in the folder",
        "lang/de.json: files.intro-title.jpg: 'lang/de/media/dir.jpg' is a "
        "directory, not a file",
        "lang/de.json: files.chain-still.jpg: replacement "
        "'lang/ja/theirs.jpg' must be under lang/de/",
        "lang/de.json: files.text-bare.jpg: replacement 'text-speech.jpg' "
        "must be under lang/de/"]


def test_lang_picture_replacement_must_be_a_picture_path(
        folder: Path) -> None:
    """A video, sound or malformed path as the replacement is the
    schema's to report, once."""
    _manifest, files = add_languages(folder, "de")
    add_pictures(folder, files["de"], {
        "text-speech.jpg": "lang/de/media/clip.mp4",
        "intro-title.jpg": "lang/de/../x.jpg"}, make=False)
    found = problems_of(folder)
    assert ("lang/de.json: files.text-speech.jpg: must be a picture file: "
            "png, jpg, jpeg, webp, gif or jxl (found "
            "'lang/de/media/clip.mp4')") in found
    assert ("lang/de.json: files.intro-title.jpg: invalid media path "
            "'lang/de/../x.jpg': path must contain no \"..\" segments"
            ) in found
    assert len(found) == 2, found


def test_lang_pictures_must_be_an_object_of_paths(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    files["de"]["files"] = ["text-speech.jpg"]
    write_language(folder, files["de"])
    assert problems_of(folder) == [
        "lang/de.json: files: must be of type object"]


# Pictures on choice rows (docs/content-format.md, "Branches"; docs/plan.md
# Phase 61 item 7): a route's optional `picture`, drawn on its row of the
# choice screen beside its label. The demo's `outer` decision is
# branches[1].

def set_route_pictures(folder: Path, pictures: dict[int, Any],
                       decision: int = 1) -> dict[str, Any]:
    """Give routes of the demo's decision `decision` a `picture`, by
    route index; the manifest written."""
    manifest = read_manifest(folder)
    for route, picture in pictures.items():
        manifest["branches"][decision]["routes"][route]["picture"] = picture
    write_manifest(folder, manifest)
    return manifest


def test_route_pictures_pass(folder: Path) -> None:
    """One route with a picture and one without: valid, and no warning.
    Not every route of a decision needs one."""
    set_route_pictures(folder, {0: "route1-start.jpg"})
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stderr == ""


def test_route_picture_must_exist(folder: Path) -> None:
    set_route_pictures(folder, {1: "media/ab/missing.png"})
    assert problems_of(folder) == [
        "manifest.json: branches[1].routes[1].picture: media file "
        "'media/ab/missing.png' does not exist in the folder"]


def test_route_picture_must_be_a_picture_path(folder: Path) -> None:
    """A video and a malformed path are the schema's to report, once."""
    set_route_pictures(folder, {0: "video-chain.mp4", 1: "../x.jpg"})
    found = problems_of(folder)
    assert ("manifest.json: branches[1].routes[0].picture: must be a "
            "picture file: png, jpg, jpeg, webp, gif or jxl (found "
            "'video-chain.mp4')") in found, found
    assert any(p.startswith("manifest.json: branches[1].routes[1].picture: "
                            "invalid media path '../x.jpg'")
               for p in found), found
    assert len(found) == 2, found


def test_only_routes_have_pictures(folder: Path) -> None:
    """A shared span and the decision itself take no picture: the return
    row and a span are no choice row of their own."""
    manifest = read_manifest(folder)
    outer = manifest["branches"][1]
    outer["picture"] = "route1-start.jpg"
    write_manifest(folder, manifest)
    found = problems_of(folder)
    assert any("branches[1]" in p and "'picture' was unexpected" in p
               for p in found), found
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))["$defs"]
    assert "picture" not in schema["sharedSpan"]["properties"]
    assert schema["sharedSpan"]["additionalProperties"] is False
    assert schema["route"]["properties"]["picture"] == {
        "$ref": "#/$defs/imagePath",
        "description": schema["route"]["properties"]["picture"][
            "description"]}


def test_route_pictures_are_media_and_picture_paths(folder: Path) -> None:
    """folder_model names a route's picture among the media paths (so the
    validator checks the file, `kinetic report` counts it as used and
    `upgrade` links it) and among the picture paths a language may
    replace."""
    from kinetic_extract import folder_model
    manifest = set_route_pictures(folder, {1: "route2-start.jpg"})
    assert ("branches[1].routes[1].picture", "route2-start.jpg") in list(
        folder_model.iter_media_paths(manifest))
    assert ("branches[1].routes[1].picture", "route2-start.jpg") in list(
        folder_model.picture_locations(manifest))


def test_lang_picture_may_replace_a_route_picture(folder: Path) -> None:
    """A route picture used nowhere else is a key a language may replace;
    a path nothing uses names route pictures among the kinds."""
    picture = "media/rp/row.png"
    (folder / "media" / "rp").mkdir(parents=True)
    shutil.copyfile(folder / "route1-start.jpg", folder / picture)
    set_route_pictures(folder, {0: picture})
    _manifest, files = add_languages(folder, "de")
    add_pictures(folder, files["de"], {
        picture: "lang/de/media/row-de.png",
        "nowhere.jpg": "lang/de/media/c.jpg"})
    assert problems_of(folder) == [
        "lang/de.json: files.nowhere.jpg: no item uses the picture "
        "'nowhere.jpg' (an image's file, an animation frame, a video's "
        "poster or lastFrame, an item's layer, a route's picture or a text "
        "box's bubble)"]


# ---------------------------------------------------------------------------
# Layered pictures (docs/content-format.md, Layered pictures; docs/plan.md
# Phase 64 item 8)
# ---------------------------------------------------------------------------

def layer(file: str = "media/sprites/ines.png", **fields: Any
          ) -> dict[str, Any]:
    """A layer of the demo's 960x540 stage, partly past its left edge."""
    return {"file": file, "x": -40, "y": 30, "width": 240, "height": 510,
            **fields}


def add_sprites(folder: Path, *names: str) -> None:
    """Sprite pictures under media/sprites/ (copies of a demo picture:
    the validator reads no pixels)."""
    (folder / "media" / "sprites").mkdir(parents=True, exist_ok=True)
    for name in names:
        shutil.copyfile(folder / "chain-still.jpg",
                        folder / "media" / "sprites" / name)


def test_layers_on_an_image_pass(folder: Path) -> None:
    """Two layers, one partly past the stage's edge, one wholly inside,
    fractional numbers allowed: valid, and no warning."""
    add_sprites(folder, "ines.png", "mei.png")
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["layers"] = [
        layer(),
        layer("media/sprites/mei.png", x=600.5, y=0, width=300.25,
              height=540)]
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


@pytest.mark.parametrize("index", [ANIM, VIDEO])
def test_layers_on_a_video_or_animation_pass(folder: Path,
                                             index: int) -> None:
    """Since 1.20.0 an animation or a video item takes layers too, drawn
    over the playing media (Phase 65 item 2): valid, and no warning."""
    add_sprites(folder, "ines.png", "mei.png")
    manifest = read_manifest(folder)
    manifest["items"][index]["layers"] = [
        layer(), layer("media/sprites/mei.png", x=600, y=0, width=300,
                       height=540)]
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_layers_on_a_held_video_with_a_range_pass(folder: Path) -> None:
    """A video with a range that holds its last frame, and one with
    segments, take layers as any video does."""
    add_sprites(folder, "ines.png")
    manifest = read_manifest(folder)
    held = manifest["items"][RANGE_A]
    held.update(holdLastFrame=True, lastFrame=held["poster"],
                layers=[layer()])
    clip = next(i for i in manifest["items"] if i["id"] == "floor-clip")
    clip.update(segments=[{"startSeconds": 0, "endSeconds": 3},
                          {"startSeconds": 3, "endSeconds": 6}],
                layers=[layer()])
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


# A text item's sprites over the reader's picture (docs/content-format.md,
# Sprites over the reader's picture; docs/plan.md Phase 65 item 4b).

@pytest.mark.parametrize("fields", [
    {"layers": [layer(), layer("media/sprites/mei.png", x=600)]},
    {"layers": []},
    {"layers": [layer()], "keepLayers": True},
    {"layers": [], "keepLayers": True},
    {"layers": [layer()], "keepLayers": False,
     "transition": {"kind": "dissolve", "seconds": 0.5}},
    {"layers": [], "transition": {"kind": "fade", "out": 0.5, "hold": 0,
                                  "in": 0.5}},
])
def test_layers_on_a_text_item_pass(folder: Path,
                                    fields: dict[str, Any]) -> None:
    """Since 1.20.0 a text item takes `layers` (an empty list too),
    `keepLayers` and a `transition` with them: valid, and no warning."""
    add_sprites(folder, "ines.png", "mei.png")
    manifest = read_manifest(folder)
    manifest["items"][TEXT].update(fields)
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


@pytest.mark.parametrize(("fields", "loc", "reason"), [
    ({"keepLayers": True}, "keepLayers", 'must not be set without "layers"'),
    ({"transition": {"kind": "dissolve", "seconds": 1}}, "transition",
     'must not be set on a text item without "layers": a line shows the '
     "picture already on screen"),
    ({"layers": [layer("media/sprites/gone.png")]}, "layers[0].file",
     "media file 'media/sprites/gone.png' does not exist in the folder"),
    ({"layers": [layer(width=0)]}, "layers[0].width",
     "must be greater than 0 (found 0)"),
    ({"layers": {"file": "media/sprites/ines.png"}}, "layers",
     "must be of type array"),
    ({"layers": [], "keepLayers": "yes"}, "keepLayers",
     "must be of type boolean"),
])
def test_a_bad_text_items_layers_are_a_problem(
        folder: Path, fields: dict[str, Any], loc: str, reason: str) -> None:
    add_sprites(folder, "ines.png")
    manifest = read_manifest(folder)
    manifest["items"][TEXT].update(fields)
    assert only_problem(folder, manifest) == \
        f"manifest.json: items[{TEXT}].{loc}: {reason}"


def test_over_layers_problems_survive_malformed_manifests() -> None:
    assert validate_content.over_layers_problems(None) == []
    assert validate_content.over_layers_problems({"items": [
        "x", {"type": "text", "layers": "x", "keepLayers": 1},
        {"type": "image", "transition": {}}]}) == []


def test_keep_layers_on_a_picture_item_is_a_problem(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["keepLayers"] = True
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{IMAGE}]: Additional properties are not "
        "allowed ('keepLayers' was unexpected)")


def test_text_item_layer_files_are_media_and_picture_paths(
        folder: Path) -> None:
    """A text item's sprites are media paths (checked, used for `kinetic
    report`) and picture paths a language may replace; report counts the
    line apart from the layered pictures."""
    from kinetic_extract import folder_model, report
    add_sprites(folder, "ines.png", "unused.png")
    manifest = read_manifest(folder)
    manifest["items"][TEXT]["layers"] = [layer()]
    write_manifest(folder, manifest)
    loc = f"items[{TEXT}].layers[0].file"
    assert (loc, "media/sprites/ines.png") in list(
        folder_model.iter_media_paths(manifest))
    assert (loc, "media/sprites/ines.png") in list(
        folder_model.picture_locations(manifest))
    unused = report.unused_files(folder, manifest, [])
    assert "media/sprites/unused.png" in unused
    assert "media/sprites/ines.png" not in unused
    section = report.layers_section(manifest)
    assert section["lines"] == 1
    _manifest, files = add_languages(folder, "de")
    add_pictures(folder, files["de"], {
        "media/sprites/ines.png": "lang/de/media/ines-de.png"})
    assert problems_of(folder) == []


@pytest.mark.parametrize("index", [ANIM, VIDEO])
def test_a_bad_layer_on_a_video_or_animation_is_a_problem(
        folder: Path, index: int) -> None:
    """The layer rules hold on every item type that takes layers: a
    missing file, a box with no size, a video as a layer."""
    add_sprites(folder, "ines.png")
    manifest = read_manifest(folder)
    manifest["items"][index]["layers"] = [
        layer("media/sprites/gone.png"), layer(width=0),
        layer("video-chain.mp4")]
    write_manifest(folder, manifest)
    assert sorted(problems_of(folder)) == sorted([
        f"manifest.json: items[{index}].layers[0].file: media file "
        "'media/sprites/gone.png' does not exist in the folder",
        f"manifest.json: items[{index}].layers[1].width: must be greater "
        "than 0 (found 0)",
        f"manifest.json: items[{index}].layers[2].file: must be a picture "
        "file: png, jpg, jpeg, webp, gif or jxl (found 'video-chain.mp4')"])


def test_a_layers_missing_file_is_a_problem(folder: Path) -> None:
    add_sprites(folder, "ines.png")
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["layers"] = [
        layer(), layer("media/sprites/gone.png")]
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{IMAGE}].layers[1].file: media file "
        "'media/sprites/gone.png' does not exist in the folder")


@pytest.mark.parametrize(("fields", "loc", "reason"), [
    ({"width": 0}, "layers[0].width", "must be greater than 0 (found 0)"),
    ({"height": -2}, "layers[0].height",
     "must be greater than 0 (found -2)"),
    ({"x": "10"}, "layers[0].x", "must be of type number"),
    ({"y": None}, "layers[0].y", "must be of type number"),
    ({"x": True}, "layers[0].x", "must be of type number"),
    ({"zoom": 2}, "layers[0]",
     "Additional properties are not allowed ('zoom' was unexpected)"),
    ({"file": "video-chain.mp4"}, "layers[0].file",
     "must be a picture file: png, jpg, jpeg, webp, gif or jxl (found "
     "'video-chain.mp4')"),
    ({"file": "../outside.png"}, "layers[0].file",
     "invalid media path '../outside.png': path must contain no \"..\" "
     "segments"),
])
def test_a_bad_layer_is_a_problem(folder: Path, fields: dict[str, Any],
                                  loc: str, reason: str) -> None:
    add_sprites(folder, "ines.png")
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["layers"] = [layer(**fields)]
    assert only_problem(folder, manifest) == \
        f"manifest.json: items[{IMAGE}].{loc}: {reason}"


@pytest.mark.parametrize(("layers", "loc", "reason"), [
    ([], "layers", "must have at least 1 entries (found 0)"),
    ("ines.png", "layers", "must be of type array"),
    (["ines.png"], "layers[0]", "must be of type object"),
    ([{"file": "media/sprites/ines.png", "x": 0, "y": 0, "width": 9}],
     "layers[0]", "'height' is a required property"),
])
def test_a_malformed_layers_list_is_a_problem(folder: Path, layers: Any,
                                              loc: str, reason: str) -> None:
    add_sprites(folder, "ines.png")
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["layers"] = layers
    assert only_problem(folder, manifest) == \
        f"manifest.json: items[{IMAGE}].{loc}: {reason}"


def test_layer_files_are_media_and_picture_paths(folder: Path) -> None:
    """folder_model names each layer's file among the media paths (so the
    validator checks it, `kinetic report` counts it as used and `upgrade`
    links it) and among the picture paths a language may replace; a
    malformed layers list names nothing."""
    from kinetic_extract import folder_model, report
    add_sprites(folder, "ines.png", "mei.png", "unused.png")
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["layers"] = [
        layer(), layer("media/sprites/mei.png")]
    write_manifest(folder, manifest)
    want = [(f"items[{IMAGE}].layers[0].file", "media/sprites/ines.png"),
            (f"items[{IMAGE}].layers[1].file", "media/sprites/mei.png")]
    # The demo's own layered items aside.
    mine = f"items[{IMAGE}].layers["
    paths = list(folder_model.iter_media_paths(manifest))
    assert [p for p in paths if p[0].startswith(mine)] == want
    pictures = list(folder_model.picture_locations(manifest))
    assert [p for p in pictures if p[0].startswith(mine)] == want
    unused = report.unused_files(folder, manifest, [])
    assert "media/sprites/unused.png" in unused
    assert not {"media/sprites/ines.png", "media/sprites/mei.png"} \
        & set(unused)
    assert "media/sprites/mei.png" in report.media_files(folder, manifest)
    broken = {"items": [{"type": "image", "file": "a.jpg", "layers": "x"},
                        {"type": "image", "file": "b.jpg",
                         "layers": [None, {"x": 1}]}]}
    assert list(folder_model.iter_media_paths(broken)) == [
        ("items[0].file", "a.jpg"), ("items[1].file", "b.jpg")]


# Animated and nested layers (docs/content-format.md, Layered pictures;
# docs/plan.md Phase 65 item 8).

def animated(**fields: Any) -> dict[str, Any]:
    """An animated layer of two frames at 4 frames a second."""
    return {"frames": ["media/sprites/ines.png", "media/sprites/mei.png"],
            "fps": 4, "x": 700, "y": 20, "width": 200, "height": 120,
            **fields}


def group(*layers: dict[str, Any], **fields: Any) -> dict[str, Any]:
    """A layer holding ``layers`` and drawing no picture of its own."""
    return {"x": 0, "y": 0, "width": 960, "height": 540,
            "layers": list(layers), **fields}


@pytest.mark.parametrize("layers", [
    [animated()],
    [animated(fps=2, frameSeconds=[0.25, 1.5], loopCount=1,
              frameDissolveSeconds=[0, 0.2])],
    [animated(frameSeconds=[0.5, 0.5])],
    [group(layer(x=0, y=0), layer("media/sprites/mei.png", x=960, y=0))],
    [layer(layers=[animated(x=10, y=10, width=40, height=40)])],
    [group(group(group(layer(x=0, y=0))))],
    [group(layer(x=0, y=0, motion={"tracks": {"xoffset": {
        "from": 0, "steps": [{"to": -960, "seconds": 10}],
        "repeat": True}}}),
           motion={"tracks": {"alpha": {"from": 0, "steps": [
               {"to": 1, "seconds": 1}]}}})],
])
def test_animated_and_nested_layers_pass(folder: Path,
                                         layers: list[Any]) -> None:
    """Since 1.20.0 a layer may be an animation (`frames` in place of
    `file`, with the animation item's timing fields), may hold layers
    (with or without a picture of its own), and those may move: valid,
    and no warning, at any item type that takes layers."""
    add_sprites(folder, "ines.png", "mei.png")
    manifest = read_manifest(folder)
    for index in (IMAGE, ANIM, VIDEO, TEXT):
        manifest["items"][index]["layers"] = layers
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


@pytest.mark.parametrize(("layers", "loc", "reason"), [
    ([{"x": 0, "y": 0, "width": 9, "height": 9}], "layers[0]",
     'needs "file", "frames" or "layers": a layer draws a picture, an '
     "animation or layers of its own"),
    ([animated(file="media/sprites/ines.png")], "layers[0]",
     'must not set both "file" and "frames": a layer is a picture or an '
     "animation"),
    ([animated(fps=None)], "layers[0].fps", "must be of type number"),
    ([{k: v for k, v in animated().items() if k != "fps"}],
     "layers[0].frames", 'needs "fps" or "frameSeconds": the frames\' pace'),
    ([layer(fps=4)], "layers[0].fps",
     'must not be set without "frames": only an animated layer has it'),
    ([layer(loopCount=2)], "layers[0].loopCount",
     'must not be set without "frames": only an animated layer has it'),
    ([group(layer(x=0, y=0), frameSeconds=[1])], "layers[0].frameSeconds",
     'must not be set without "frames": only an animated layer has it'),
    ([animated(frameSeconds=[1])], "layers[0].frameSeconds",
     "must have one entry per frame, 2 (found 1)"),
    ([animated(frameDissolveSeconds=[0, 0.5])],
     "layers[0].frameDissolveSeconds[1]",
     "must be at most the frame's time 0.25 s (found 0.5)"),
    ([animated(frames=["media/sprites/ines.png"])], "layers[0].frames",
     "must have at least 2 entries (found 1)"),
    ([animated(loopCount=0)], "layers[0].loopCount",
     "must be at least 1 (found 0)"),
    ([group()], "layers[0].layers", "must have at least 1 entries (found 0)"),
    ([group(animated(frames=["media/sprites/ines.png",
                             "media/sprites/gone.png"]))],
     "layers[0].layers[0].frames[1]",
     "media file 'media/sprites/gone.png' does not exist in the folder"),
    ([group(layer(x=0, y=0, width=0))], "layers[0].layers[0].width",
     "must be greater than 0 (found 0)"),
    ([group(layer("video-chain.mp4"))], "layers[0].layers[0].file",
     "must be a picture file: png, jpg, jpeg, webp, gif or jxl (found "
     "'video-chain.mp4')"),
    ([group(animated(frames=["media/sprites/ines.png",
                             "video-chain.mp4"]))],
     "layers[0].layers[0].frames[1]",
     "must be a picture file: png, jpg, jpeg, webp, gif or jxl (found "
     "'video-chain.mp4')"),
    ([group(group(group(group(layer(x=0, y=0)))))],
     "layers[0].layers[0].layers[0].layers[0].layers[0]",
     "layers nest at most 4 deep: this one is 5 deep"),
    ([group(layer(motionContinues=True))], "layers[0].layers[0]"
     ".motionContinues", 'must not be set without "motion"'),
    ([group(layer(motion={"tracks": {"alpha": {"from": 1, "steps": [
        {"to": 0, "seconds": 0}], "repeat": True}}}))],
     "layers[0].layers[0].motion.tracks.alpha.repeat",
     None),
])
def test_a_bad_animated_or_nested_layer_is_a_problem(
        folder: Path, layers: list[Any], loc: str,
        reason: str | None) -> None:
    add_sprites(folder, "ines.png", "mei.png")
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["layers"] = layers
    problem = only_problem(folder, manifest)
    want = f"manifest.json: items[{IMAGE}].{loc}: "
    if reason is None:
        assert problem.startswith(want)
    else:
        assert problem == want + reason


def test_animated_layer_frame_sounds_resolve(folder: Path) -> None:
    """An animated layer's `frameSounds`, nested too, name tracks as an
    animation's do: a known one passes and counts as used, an unknown one
    is a problem, and without tracks they are refused."""
    add_sprites(folder, "ines.png", "mei.png")
    bare = read_manifest(folder)
    bare["items"][IMAGE]["layers"] = [animated(frameSounds=[["door"],
                                                            None])]
    problem = only_problem(folder, bare)
    assert problem.startswith(
        f"manifest.json: items[{IMAGE}].layers[0].frameSounds:")
    assert "audio.tracks" in problem
    manifest = with_audio(folder)
    manifest["audio"]["tracks"]["spare"] = {"file": AUDIO_FILES["door"],
                                            "durationSeconds": 1.5}
    manifest["items"][IMAGE]["layers"] = [
        group(animated(frameSounds=[["spare"], None]))]
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")
    manifest["items"][IMAGE]["layers"][0]["layers"][0]["frameSounds"] = [
        ["spare", "nope"], None]
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{IMAGE}].layers[0].layers[0]"
        ".frameSounds[0][1]: no track has id 'nope'")


def test_nested_and_animated_layer_files_are_media_and_picture_paths(
        folder: Path) -> None:
    """Each frame of an animated layer and each layer inside another are
    media paths and picture paths, in drawing order (a layer, then the
    layers it holds), and a language may replace any of them."""
    from kinetic_extract import folder_model, report
    add_sprites(folder, "ines.png", "mei.png", "unused.png")
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["layers"] = [
        layer(layers=[animated()]), group(layer("media/sprites/mei.png"))]
    write_manifest(folder, manifest)
    base = f"items[{IMAGE}].layers"
    want = [(f"{base}[0].file", "media/sprites/ines.png"),
            (f"{base}[0].layers[0].frames[0]", "media/sprites/ines.png"),
            (f"{base}[0].layers[0].frames[1]", "media/sprites/mei.png"),
            (f"{base}[1].layers[0].file", "media/sprites/mei.png")]
    paths = [p for p in folder_model.iter_media_paths(manifest)
             if p[0].startswith(base)]
    assert paths == want
    pictures = [p for p in folder_model.picture_locations(manifest)
                if p[0].startswith(base)]
    assert pictures == want
    unused = report.unused_files(folder, manifest, [])
    assert "media/sprites/unused.png" in unused
    assert "media/sprites/mei.png" not in unused
    _manifest, files = add_languages(folder, "de")
    add_pictures(folder, files["de"], {
        "media/sprites/mei.png": "lang/de/media/mei-de.png"})
    assert problems_of(folder) == []


def test_layer_problems_survive_malformed_manifests() -> None:
    assert validate_content.layer_problems(None) == []
    assert validate_content.layer_problems({"items": [
        "x", {"type": "image", "layers": "x"},
        {"type": "image", "layers": [None, {"layers": 3}]},
        {"type": "audio", "layers": [{"x": 1}]}]}) == []


@pytest.mark.parametrize("index", [ANIM, VIDEO])
def test_video_and_animation_layer_files_are_media_and_picture_paths(
        folder: Path, index: int) -> None:
    """An animation's or a video's layers are media paths (checked, used
    for `kinetic report`) and picture paths a language may replace, after
    the item's own pictures."""
    from kinetic_extract import folder_model, report
    add_sprites(folder, "ines.png", "unused.png")
    manifest = read_manifest(folder)
    manifest["items"][index]["layers"] = [layer()]
    write_manifest(folder, manifest)
    loc = f"items[{index}].layers[0].file"
    paths = list(folder_model.iter_media_paths(manifest))
    mine = [p for p in paths if p[0].startswith(f"items[{index}].")]
    assert mine[-1] == (loc, "media/sprites/ines.png")
    pictures = [p for p in folder_model.picture_locations(manifest)
                if p[0].startswith(f"items[{index}].")]
    assert pictures[-1] == (loc, "media/sprites/ines.png")
    unused = report.unused_files(folder, manifest, [])
    assert "media/sprites/unused.png" in unused
    assert "media/sprites/ines.png" not in unused
    _manifest, files = add_languages(folder, "de")
    add_pictures(folder, files["de"], {
        "media/sprites/ines.png": "lang/de/media/ines-de.png"})
    assert problems_of(folder) == []


# ---------------------------------------------------------------------------
# Playing on (docs/content-format.md, Playing on; docs/plan.md Phase 65
# item 3b)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("index", [ANIM, VIDEO])
@pytest.mark.parametrize("value", [True, False])
def test_continues_on_a_video_or_animation_passes(folder: Path, index: int,
                                                  value: bool) -> None:
    """`continues` on a video or an animation item, true or false: valid.
    True after an item showing other media is a continues warning (item
    3c), which leaves the exit status alone."""
    manifest = read_manifest(folder)
    item = manifest["items"][index]
    item["continues"] = value
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout) == (0, "")
    what = f"file {item['file']!r}" if index == VIDEO else "frames"
    assert proc.stderr == (
        f"warning: manifest.json: items[{index}].continues: "
        f"{item['type']} item {item['id']!r} plays on (continues) only "
        "from an item showing the same media, and no item leading into it "
        f"shows its {what}: it always starts from its start\n"
        f"{folder}: 1 continues warning\n" if value else "")


# `continues` that can never apply (docs/plan.md Phase 65 item 3c)

def _video(item_id: str, file: str = "media/street.mp4",
           **fields: Any) -> dict[str, Any]:
    return {"id": item_id, "type": "video", "file": file,
            "poster": "media/street.poster.jpg", "durationSeconds": 8,
            **fields}


def _image(item_id: str, file: str = "media/room.jpg",
           **fields: Any) -> dict[str, Any]:
    return {"id": item_id, "type": "image", "file": file, **fields}


def _line(item_id: str) -> dict[str, Any]:
    return {"id": item_id, "type": "text", "text": "A line."}


def _two_ways(first: dict[str, Any], second: dict[str, Any],
              join: dict[str, Any]) -> dict[str, Any]:
    """A decision off a line after a still, its routes ``first`` and
    ``second`` meeting at ``join``."""
    return {"items": [_image("intro"), _line("ask"), first, second, join],
            "branches": [{
                "id": "way", "after": "ask", "prompt": "Which way?",
                "routes": [
                    {"id": "a", "label": "A", "start": first["id"],
                     "end": first["id"], "result": "continue"},
                    {"id": "b", "label": "B", "start": second["id"],
                     "end": second["id"]}],
                "continuingRoute": "b", "continueAt": join["id"]}]}


def test_continues_with_no_item_leading_in_showing_its_media_is_warned_on(
        ) -> None:
    manifest = {"items": [_video("street"), _line("hums"),
                          _image("room"), _line("quiet"),
                          _video("street-again", continues=True)]}
    assert validate_content.continues_warnings(manifest) == [
        "warning: manifest.json: items[4].continues: video item "
        "'street-again' plays on (continues) only from an item showing the "
        "same media, and no item leading into it shows its file "
        "'media/street.mp4': it always starts from its start"]
    # Another range of the same file is other media too.
    manifest["items"][2] = _video("street-part", endSeconds=4)
    assert len(validate_content.continues_warnings(manifest)) == 1


def test_continues_after_the_same_media_is_not_warned_on() -> None:
    """The item before, or the picture a line before it shows (past a card
    that does not carry on), shows the same media; an animation the same
    frames at the same pace."""
    frames = ["media/a.f000.jpg", "media/a.f001.jpg"]
    manifest = {"items": [
        _video("street"), _line("hums"),
        _video("street-again", continues=True),
        _image("card", "media/card.jpg", carries=False), _line("on"),
        _video("street-more", continues=True),
        {"id": "flicker", "type": "animation", "frames": frames, "fps": 4},
        {"id": "flicker-2", "type": "animation", "frames": frames, "fps": 4,
         "continues": True}]}
    assert validate_content.continues_warnings(manifest) == []
    manifest["items"][7]["fps"] = 8
    assert [w.split(":")[2] for w in
            validate_content.continues_warnings(manifest)] == [
        " items[7].continues"]


def test_continues_at_a_routes_start_reads_from_the_menus_picture() -> None:
    """A route's first item is entered from the decision's `after` item, a
    line over the video, not from the item laid out before it."""
    manifest = _two_ways(_image("hall", "media/hall.jpg"),
                         _video("street-again", continues=True),
                         _image("after", "media/after.jpg"))
    manifest["items"][0] = _video("intro")
    assert validate_content.continues_warnings(manifest) == []
    manifest["items"][0] = _image("intro")
    assert len(validate_content.continues_warnings(manifest)) == 1


def test_continues_at_a_join_one_way_in_of_two_matching_is_not_warned_on(
        ) -> None:
    """The join is entered from the end of either route: one showing the
    same video is enough; neither is warned on."""
    manifest = _two_ways(_video("street"), _image("hall", "media/hall.jpg"),
                         _video("street-again", continues=True))
    assert validate_content.continues_warnings(manifest) == []
    manifest["items"][2] = _image("yard", "media/yard.jpg")
    assert len(validate_content.continues_warnings(manifest)) == 1


def test_continues_warnings_reach_the_cli_and_json(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["items"][VIDEO]["continues"] = True
    write_manifest(folder, manifest)
    _proc, report = run_json(folder)
    assert len(report["warnings"]["continues"]) == 1
    assert run_cli(folder, "--strict").returncode == 3


@pytest.mark.parametrize("kind", ["image", "text"])
def test_continues_on_another_item_type_is_a_problem(folder: Path,
                                                     kind: str) -> None:
    manifest = read_manifest(folder)
    index = IMAGE if kind == "image" else next(
        i for i, it in enumerate(manifest["items"]) if it["type"] == "text")
    manifest["items"][index]["continues"] = True
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{index}]: Additional properties are not "
        "allowed ('continues' was unexpected)")


@pytest.mark.parametrize("index", [ANIM, VIDEO])
def test_continues_not_a_boolean_is_a_problem(folder: Path,
                                              index: int) -> None:
    manifest = read_manifest(folder)
    manifest["items"][index]["continues"] = "yes"
    problem = only_problem(folder, manifest)
    assert problem.startswith(f"manifest.json: items[{index}].continues:")
    assert "boolean" in problem


def test_lang_picture_may_replace_a_layer(folder: Path) -> None:
    """A language replaces a layer's file by path as it replaces a
    picture."""
    add_sprites(folder, "ines.png")
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["layers"] = [layer()]
    write_manifest(folder, manifest)
    _manifest, files = add_languages(folder, "de")
    add_pictures(folder, files["de"], {
        "media/sprites/ines.png": "lang/de/media/ines-de.png"})
    assert problems_of(folder) == []


# ---------------------------------------------------------------------------
# Text boxes (docs/content-format.md, Text boxes; docs/plan.md Phase 64
# item 10)
# ---------------------------------------------------------------------------

def bubble(file: str = "media/chat/in.png", **fields: Any) -> dict[str, Any]:
    """A bubble picture with 12-pixel corners."""
    return {"file": file,
            "border": {"left": 12, "top": 12, "right": 12, "bottom": 12},
            **fields}


def phone_box(**fields: Any) -> dict[str, Any]:
    """A box over the right of the demo's 960x540 stage, every field
    set."""
    return {"x": 600, "y": 40, "width": 300, "height": 460, "size": 18,
            "color": "#1a1a1a", "nameColor": "#5a5a5a", "align": "left",
            "valign": "bottom", "names": True, "history": True, "gap": 6.5,
            "shade": 0.25, "maxLines": 12, "shadeArea": "stage",
            "throughBand": True,
            "padding": {"left": 10, "top": 12, "right": 10, "bottom": 12},
            "bubbles": {
                "in": bubble(padding={"left": 14, "top": 8, "right": 14,
                                      "bottom": 8}, maxWidth=240),
                "out": bubble("media/chat/out.png", color="#ffffff")},
            **fields}


def add_bubbles(folder: Path, *names: str) -> None:
    """Bubble pictures under media/chat/ (copies of a demo picture)."""
    (folder / "media" / "chat").mkdir(parents=True, exist_ok=True)
    for name in names:
        shutil.copyfile(folder / "chain-still.jpg",
                        folder / "media" / "chat" / name)


def boxed(folder: Path, box: dict[str, Any] | None = None
          ) -> dict[str, Any]:
    """The demo's manifest with a `phone` box (its bubble files made)
    and the text item TEXT drawn in it on the out side."""
    add_bubbles(folder, "in.png", "out.png")
    manifest = read_manifest(folder)
    manifest["boxes"] = {"phone": phone_box() if box is None else box}
    manifest["items"][TEXT].update(box="phone", side="out")
    return manifest


def test_a_box_and_its_lines_pass(folder: Path) -> None:
    """A box with every field, an image item's line and a text item's
    line in it, one starting a new run: valid, and no warning."""
    manifest = boxed(folder)
    manifest["boxes"]["plain"] = {"x": 0, "y": 0, "width": 960,
                                  "height": 540}
    manifest["items"][IMAGE].update(text="Hello there.", box="plain",
                                    side="in", boxClear=True)
    manifest["items"][TEXT]["boxClear"] = False
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_a_line_naming_no_box_is_a_problem(folder: Path) -> None:
    manifest = boxed(folder)
    manifest["items"][TEXT]["box"] = "tablet"
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{TEXT}].box: no box named 'tablet' in boxes")
    del manifest["boxes"]
    # The demo's own chat lines leave the box too, so TEXT's is the one.
    for item in manifest["items"]:
        for field in ("box", "side", "boxClear"):
            item.pop(field, None)
    manifest["items"][TEXT]["box"] = "phone"
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{TEXT}].box: no box named 'phone' in boxes")


def test_a_box_without_text_is_a_problem(folder: Path) -> None:
    manifest = boxed(folder)
    manifest["items"][IMAGE].pop("text", None)
    manifest["items"][IMAGE]["box"] = "phone"
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{IMAGE}].box: must not be set without "
        'non-empty "text"')


@pytest.mark.parametrize("field,value", [("side", "in"), ("boxClear", True)])
def test_side_or_clear_without_a_box_is_a_problem(
        folder: Path, field: str, value: Any) -> None:
    manifest = boxed(folder)
    manifest["items"][IMAGE][field] = value
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{IMAGE}].{field}: must not be set without "
        '"box"')


@pytest.mark.parametrize(("fields", "reason"), [
    ({"x": 700}, "must lie inside the stage: x + width is 1000, past the "
                 "manifest's width 960"),
    ({"y": 100, "height": 450.5}, "must lie inside the stage: y + height "
                                  "is 550.5, past the manifest's height "
                                  "540"),
])
def test_a_box_past_the_stage_is_a_problem(folder: Path,
                                           fields: dict[str, Any],
                                           reason: str) -> None:
    manifest = boxed(folder, phone_box(**fields))
    assert only_problem(folder, manifest) == \
        f"manifest.json: boxes.phone: {reason}"


@pytest.mark.parametrize(("fields", "loc", "reason"), [
    ({"width": 0}, "width", "must be greater than 0 (found 0)"),
    ({"x": -1}, "x", "must be at least 0 (found -1)"),
    ({"size": 0}, "size", "must be greater than 0 (found 0)"),
    ({"shade": 1.5}, "shade", "must be at most 1 (found 1.5)"),
    ({"color": "white"}, "color", None),
    ({"align": "justify"}, "align", None),
    ({"history": "yes"}, "history", "must be of type boolean"),
    ({"maxLines": 0}, "maxLines", "must be at least 1 (found 0)"),
    ({"maxLines": 2.5}, "maxLines", "must be of type integer"),
    ({"shadeArea": "screen"}, "shadeArea", None),
    ({"throughBand": 1}, "throughBand", "must be of type boolean"),
    ({"padding": {"left": 1, "top": 1, "right": 1}}, "padding",
     "'bottom' is a required property"),
    ({"padding": {"left": -2, "top": 1, "right": 1, "bottom": 1}},
     "padding.left", "must be at least 0 (found -2)"),
    ({"font": "Comic"}, "",
     "Additional properties are not allowed ('font' was unexpected)"),
    ({"bubbles": {"in": bubble("video-chain.mp4")}}, "bubbles.in.file",
     "must be a picture file: png, jpg, jpeg, webp, gif or jxl (found "
     "'video-chain.mp4')"),
    ({"bubbles": {"in": bubble("media/chat/gone.png")}}, "bubbles.in.file",
     "media file 'media/chat/gone.png' does not exist in the folder"),
    ({"bubbles": {"side": bubble()}}, "bubbles",
     "Additional properties are not allowed ('side' was unexpected)"),
    ({"bubbles": {"in": {"file": "media/chat/in.png"}}}, "bubbles.in",
     "'border' is a required property"),
    ({"bubbles": {"in": bubble(border={"left": 1, "top": 1, "right": 1})}},
     "bubbles.in.border", "'bottom' is a required property"),
    ({"bubbles": {"in": bubble(border={"left": -1, "top": 1, "right": 1,
                                       "bottom": 1})}},
     "bubbles.in.border.left", "must be at least 0 (found -1)"),
])
def test_a_bad_box_is_a_problem(folder: Path, fields: dict[str, Any],
                                loc: str, reason: str | None) -> None:
    manifest = boxed(folder, phone_box(**fields))
    problem = only_problem(folder, manifest)
    where = f"boxes.phone.{loc}" if loc else "boxes.phone"
    assert problem.startswith(f"manifest.json: {where}: "), problem
    if reason is not None:
        assert problem == f"manifest.json: {where}: {reason}"


@pytest.mark.parametrize(("padding", "reason"), [
    ({"left": 150, "top": 0, "right": 150, "bottom": 0},
     "must leave the box some room: left + right is 300, not less than "
     "its width 300"),
    ({"left": 0, "top": 400, "right": 0, "bottom": 60.5},
     "must leave the box some room: top + bottom is 460.5, not less than "
     "its height 460"),
])
def test_a_padding_leaving_no_room_is_a_problem(folder: Path,
                                                padding: dict[str, Any],
                                                reason: str) -> None:
    manifest = boxed(folder, phone_box(padding=padding))
    assert only_problem(folder, manifest) == \
        f"manifest.json: boxes.phone.padding: {reason}"


def test_a_bad_box_name_or_side_is_a_problem(folder: Path) -> None:
    manifest = boxed(folder)
    manifest["items"][TEXT]["side"] = "left"
    problem = only_problem(folder, manifest)
    assert problem.startswith(f"manifest.json: items[{TEXT}].side: "), problem
    manifest = boxed(folder)
    manifest["boxes"]["a phone"] = manifest["boxes"].pop("phone")
    manifest["items"][TEXT]["box"] = "a phone"
    problems = (write_manifest(folder, manifest), problems_of(folder))[1]
    assert any(p.startswith("manifest.json: boxes: ") for p in problems), \
        problems


def test_bubble_files_are_media_and_picture_paths(folder: Path) -> None:
    """folder_model names each bubble's file among the media paths (so the
    validator checks it, `kinetic report` counts it as used and `upgrade`
    links it) and among the picture paths a language may replace."""
    from kinetic_extract import folder_model, report
    manifest = boxed(folder)
    add_bubbles(folder, "unused.png")
    write_manifest(folder, manifest)
    want = [("boxes.phone.bubbles.in.file", "media/chat/in.png"),
            ("boxes.phone.bubbles.out.file", "media/chat/out.png")]
    paths = list(folder_model.iter_media_paths(manifest))
    assert [p for p in paths if p[0].startswith("boxes.")] == want
    pictures = list(folder_model.picture_locations(manifest))
    assert [p for p in pictures if p[0].startswith("boxes.")] == want
    unused = report.unused_files(folder, manifest, [])
    assert "media/chat/unused.png" in unused
    assert not {"media/chat/in.png", "media/chat/out.png"} & set(unused)
    assert "media/chat/out.png" in report.media_files(folder, manifest)
    broken = {"items": [], "boxes": {"a": None, "b": {"bubbles": "x"},
                                     "c": {"bubbles": {"in": {"x": 1}}}}}
    assert list(folder_model.iter_media_paths(broken)) == []


def test_lang_picture_may_replace_a_bubble(folder: Path) -> None:
    """A language replaces a bubble's picture by path, and translates a
    boxed line as any line."""
    write_manifest(folder, boxed(folder))
    _manifest, files = add_languages(folder, "de")
    add_pictures(folder, files["de"], {
        "media/chat/out.png": "lang/de/media/out-de.png"})
    assert problems_of(folder) == []


# ---------------------------------------------------------------------------
# Presentation (docs/content-format.md, Characters, Transitions and Text
# tags; docs/plan.md Phase 57 item 1)
# ---------------------------------------------------------------------------

def test_demo_has_characters_transitions_and_tags_and_warns_nothing(
        demo: Path) -> None:
    manifest = read_manifest(demo)
    assert manifest["characters"]
    assert any("transition" in item for item in manifest["items"])
    assert validate_content.character_warnings(manifest) == []
    assert validate_content.text_tag_warnings(manifest, demo) == []


def test_contrast_ratio_is_wcag_s() -> None:
    assert validate_content.contrast_ratio("#000000", "#FFFFFF") == 21
    assert validate_content.contrast_ratio("#777777", "#777777") == 1
    # WCAG's own example pair: #777 on white is just under 4.5:1.
    assert round(validate_content.contrast_ratio("#777777", "#ffffff"),
                 2) == 4.48


def test_band_background_is_the_players_band_over_white() -> None:
    """The reference colour is the band's black at its opacity over a
    white picture; the opacity is the one player/index.html draws."""
    html = (REPO_ROOT / "player" / "index.html").read_text(encoding="utf-8")
    band = re.search(r"\.overlay \{.*?rgba\(0, 0, 0, ([0-9.]+)\) 35%", html,
                     re.S)
    assert band is not None
    level = round(255 * (1 - float(band.group(1))))
    assert validate_content.BAND_BACKGROUND == "#" + f"{level:02x}" * 3


def test_characters_in_either_case_pass(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["characters"] = {"Mei": {"nameColor": "#E6B566",
                                      "textColor": "#f4efe6"},
                              "Theo": {}}
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    assert validate_content.character_warnings(manifest) == []


@pytest.mark.parametrize(("change", "loc", "reason"), [
    ({"Mei": {"nameColor": "red"}}, "characters.Mei.nameColor",
     "must be a colour written #rrggbb (found 'red')"),
    ({"Mei": {"textColor": "#fff"}}, "characters.Mei.textColor",
     "must be a colour written #rrggbb (found '#fff')"),
    ({"Mei": {"textColor": "#ffffffaa"}}, "characters.Mei.textColor",
     "must be a colour written #rrggbb (found '#ffffffaa')"),
    ({"Mei": {"color": "#ffffff"}}, "characters.Mei",
     "Additional properties are not allowed ('color' was unexpected)"),
    ({"Mei": "#ffffff"}, "characters.Mei", "must be of type object"),
    ({"": {}}, "characters", "'' should be non-empty"),
])
def test_a_badly_shaped_character_is_a_problem(folder: Path, change: Any,
                                               loc: str, reason: str) -> None:
    manifest = read_manifest(folder)
    manifest["characters"] = change
    assert only_problem(folder, manifest) == f"manifest.json: {loc}: {reason}"


def test_an_unused_character_and_a_dim_colour_warn_only(folder: Path
                                                        ) -> None:
    manifest = read_manifest(folder)
    manifest["characters"] = {"Mei": {"nameColor": "#000080",
                                      "textColor": "#f4efe6"},
                              "Ines": {"nameColor": "#7fd6c2"},
                              "Nobody": {"textColor": "#3a3a3a"}}
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout) == (0, ""), proc.stderr
    assert warning_lines(proc) == [
        "warning: manifest.json: characters.Mei.nameColor: '#000080' has a "
        "contrast ratio of 1.10:1 with the text band (#292929), below 4.5:1, "
        "so it may be hard to read",
        "warning: manifest.json: characters.Nobody: no item's speaker is "
        "'Nobody'",
        "warning: manifest.json: characters.Nobody.textColor: '#3a3a3a' has "
        "a contrast ratio of 1.27:1 with the text band (#292929), below "
        "4.5:1, so it may be hard to read",
    ]
    assert proc.stderr.endswith(f"{folder}: 3 character warnings\n")


def test_character_warnings_survive_malformed_manifests() -> None:
    assert validate_content.character_warnings(None) == []
    assert validate_content.character_warnings({"characters": "x"}) == []
    assert validate_content.character_warnings({
        "characters": {"A": "x", "B": {"nameColor": 7}},
        "items": "x"}) == [
        "warning: manifest.json: characters.A: no item's speaker is 'A'",
        "warning: manifest.json: characters.B: no item's speaker is 'B'"]


def test_a_contrast_just_at_the_line_does_not_warn() -> None:
    """The limit is 4.5:1 itself: the palest grey at or above it passes
    and the next darker one warns."""
    def warns(color: str) -> bool:
        return bool(validate_content.character_warnings({
            "characters": {"A": {"textColor": color}},
            "items": [{"speaker": "A"}]}))
    greys = [f"#{v:02x}{v:02x}{v:02x}" for v in range(256)]
    first = next(g for g in greys
                 if validate_content.contrast_ratio(
                     g, validate_content.BAND_BACKGROUND) >= 4.5
                 and int(g[1:3], 16) > 0x29)
    previous = greys[greys.index(first) - 1]
    assert not warns(first) and warns(previous)


TRANSITIONS = {
    "dissolve": {"kind": "dissolve", "seconds": 1},
    "longest dissolve": {"kind": "dissolve", "seconds": 5},
    "fade": {"kind": "fade", "out": 0.5, "hold": 0.25, "in": 0.5},
    "fade in only": {"kind": "fade", "out": 0, "hold": 0, "in": 5},
    "fade out only": {"kind": "fade", "out": 0.1, "hold": 5, "in": 0},
    # Since 1.20.0 (Phase 65 item 11).
    "white fade": {"kind": "fade", "out": 0.1, "hold": 0, "in": 0.5,
                   "color": "#FFFFFF"},
    "wipe": {"kind": "wipe", "direction": "right", "seconds": 1},
    "slide": {"kind": "slide", "direction": "up", "seconds": 1},
    "slideaway": {"kind": "slideaway", "direction": "left", "seconds": 1},
    "push": {"kind": "push", "direction": "down", "seconds": 5},
    "iris in": {"kind": "iris", "direction": "in", "seconds": 1},
    "iris out": {"kind": "iris", "direction": "out", "seconds": 1},
    "zoom in": {"kind": "zoom", "direction": "in", "seconds": 0.5},
    "zoom out at the centre": {"kind": "zoom", "direction": "out",
                               "seconds": 0.5, "origin": [0.5, 0.5]},
    "zoom inout at a corner": {"kind": "zoom", "direction": "inout",
                               "seconds": 0.5, "origin": [0, 1]},
    "one in an array": [{"kind": "dissolve", "seconds": 1}],
    "a strobe": [{"kind": "fade", "out": 0.1, "hold": 0, "in": 0.1,
                  "color": "#ffffff"}] * 16,
    "a punch's flash then a wipe": [
        {"kind": "fade", "out": 0.1, "hold": 0, "in": 0.2,
         "color": "#ffffff"},
        {"kind": "wipe", "direction": "left", "seconds": 1}],
}


@pytest.mark.parametrize("index", [IMAGE, ANIM, VIDEO])
@pytest.mark.parametrize("name", list(TRANSITIONS))
def test_a_transition_on_a_visual_item_passes(folder: Path, index: int,
                                              name: str) -> None:
    manifest = read_manifest(folder)
    manifest["items"][index]["transition"] = TRANSITIONS[name]
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


@pytest.mark.parametrize(("transition", "loc", "reason"), [
    ({"kind": "dissolve", "seconds": 0}, "transition.seconds",
     "must be greater than 0 (found 0)"),
    ({"kind": "dissolve", "seconds": 5.5}, "transition.seconds",
     "must be at most 5 (found 5.5)"),
    ({"kind": "dissolve"}, "transition", "'seconds' is a required property"),
    ({"kind": "dissolve", "seconds": 1, "in": 1}, "transition",
     "Additional properties are not allowed ('in' was unexpected)"),
    ({"kind": "fade", "out": -1, "hold": 0, "in": 1}, "transition.out",
     "must be at least 0 (found -1)"),
    ({"kind": "fade", "out": 1, "hold": 6, "in": 1}, "transition.hold",
     "must be at most 5 (found 6)"),
    ({"kind": "fade", "out": 1, "hold": 0}, "transition",
     "'in' is a required property"),
    ({"kind": "fade", "out": 0, "hold": 2, "in": 0}, "transition",
     'a fade needs "out" or "in" above 0'),
    ({"kind": "ripple", "seconds": 1}, "transition.kind",
     "must be one of ['dissolve', 'fade', 'wipe', 'slide', 'slideaway', "
     "'push', 'iris', 'zoom', 'imageDissolve', 'squares', 'blinds', "
     "'pixellate'] (found 'ripple')"),
    ({"seconds": 1}, "transition", "'kind' is a required property"),
    ("dissolve", "transition", "must be of type object"),
    # Since 1.20.0 (Phase 65 item 11).
    ({"kind": "fade", "out": 1, "hold": 0, "in": 1, "color": "white"},
     "transition.color", "must be a colour written #rrggbb (found 'white')"),
    ({"kind": "wipe", "seconds": 1}, "transition",
     "'direction' is a required property"),
    ({"kind": "slide", "direction": "in", "seconds": 1},
     "transition.direction",
     "must be one of ['left', 'right', 'up', 'down'] (found 'in')"),
    ({"kind": "push", "direction": "left"}, "transition",
     "'seconds' is a required property"),
    ({"kind": "slideaway", "direction": "up", "seconds": 0},
     "transition.seconds", "must be greater than 0 (found 0)"),
    ({"kind": "wipe", "direction": "up", "seconds": 1, "origin": [0, 0]},
     "transition",
     "Additional properties are not allowed ('origin' was unexpected)"),
    ({"kind": "iris", "direction": "left", "seconds": 1},
     "transition.direction", "must be one of ['in', 'out'] (found 'left')"),
    ({"kind": "zoom", "direction": "up", "seconds": 1},
     "transition.direction",
     "must be one of ['in', 'out', 'inout'] (found 'up')"),
    ({"kind": "zoom", "direction": "in", "seconds": 6},
     "transition.seconds", "must be at most 5 (found 6)"),
    ({"kind": "zoom", "direction": "in", "seconds": 1, "origin": [0.5, 2]},
     "transition.origin[1]", "must be at most 1 (found 2)"),
    ({"kind": "zoom", "direction": "in", "seconds": 1, "origin": [0.5]},
     "transition.origin", "must have at least 2 entries (found 1)"),
    ([], "transition", "must have at least 1 entries (found 0)"),
    ([{"kind": "dissolve", "seconds": 1}] * 17, "transition",
     "must have at most 16 entries (found 17)"),
    ([{"kind": "dissolve", "seconds": 1},
      {"kind": "push", "direction": "up", "seconds": 9}],
     "transition[1].seconds", "must be at most 5 (found 9)"),
    ([[{"kind": "dissolve", "seconds": 1}]], "transition[0]",
     "must be of type object"),
    ([{"kind": "dissolve", "seconds": 1},
      {"kind": "fade", "out": 0, "hold": 1, "in": 0}],
     "transition[1]", 'a fade needs "out" or "in" above 0'),
])
def test_a_bad_transition_is_a_problem(folder: Path, transition: Any,
                                       loc: str, reason: str) -> None:
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["transition"] = transition
    assert only_problem(folder, manifest) == \
        f"manifest.json: items[{IMAGE}].{loc}: {reason}"


def test_a_transition_on_a_text_item_is_a_problem(folder: Path) -> None:
    """A line shows the picture on screen: only with sprites over it
    (`layers`, Phase 65 item 4b) does it take a transition."""
    manifest = read_manifest(folder)
    manifest["items"][TEXT]["transition"] = TRANSITIONS["dissolve"]
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{TEXT}].transition: must not be set on a "
        'text item without "layers": a line shows the picture already on '
        "screen")


def test_transition_problems_survive_malformed_manifests() -> None:
    assert validate_content.transition_problems(None) == []
    assert validate_content.transition_problems({"items": [
        "x", {"transition": "x"}, {"transition": {"kind": "fade"}},
        {"transition": {"kind": "fade", "out": "0", "in": 0}},
        {"transition": ["x", None, [], {"kind": "fade"}]}]}) == []


# Mask and tile kinds (Phase 65 item 11b). `media/masks/sweep.png` is
# written into the folder by `add_mask`.
MASK = "media/masks/sweep.png"
MASK_TRANSITIONS = {
    "imageDissolve": {"kind": "imageDissolve", "mask": MASK, "seconds": 1},
    "imageDissolve soft, reversed": {
        "kind": "imageDissolve", "mask": MASK, "seconds": 5, "ramp": 256,
        "reverse": True},
    "imageDissolve, the sharpest ramp": {
        "kind": "imageDissolve", "mask": MASK, "seconds": 1, "ramp": 1,
        "reverse": False},
    "squares": {"kind": "squares", "seconds": 1},
    "blinds on larger tiles": {"kind": "blinds", "seconds": 1, "tile": 75},
    "pixellate": {"kind": "pixellate", "seconds": 1, "steps": 5},
    "pixellate, most steps": {"kind": "pixellate", "seconds": 1,
                              "steps": 16},
    "a mask in an array": [
        {"kind": "fade", "out": 0.1, "hold": 0, "in": 0.1,
         "color": "#ffffff"},
        {"kind": "imageDissolve", "mask": MASK, "seconds": 1}],
}


def add_mask(folder: Path) -> None:
    """A mask picture in the folder, and a video beside it for the case of
    a mask that is no picture (any bytes: the validator checks a file is
    there, not what it shows)."""
    target = folder / MASK
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"\x89PNG\r\n\x1a\n")
    target.with_suffix(".mp4").write_bytes(b"\x00")


@pytest.mark.parametrize("index", [IMAGE, ANIM, VIDEO])
@pytest.mark.parametrize("name", list(MASK_TRANSITIONS))
def test_a_mask_or_tile_transition_passes(folder: Path, index: int,
                                          name: str) -> None:
    add_mask(folder)
    manifest = read_manifest(folder)
    manifest["items"][index]["transition"] = MASK_TRANSITIONS[name]
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


@pytest.mark.parametrize(("transition", "loc", "reason"), [
    ({"kind": "imageDissolve", "mask": "media/masks/gone.png",
      "seconds": 1}, "transition.mask",
     "media file 'media/masks/gone.png' does not exist in the folder"),
    ([{"kind": "dissolve", "seconds": 1},
      {"kind": "imageDissolve", "mask": "media/masks/gone.png",
       "seconds": 1}], "transition[1].mask",
     "media file 'media/masks/gone.png' does not exist in the folder"),
    ({"kind": "imageDissolve", "mask": "media/masks/sweep.mp4",
      "seconds": 1}, "transition.mask",
     "must be a picture file: png, jpg, jpeg, webp, gif or jxl "
     "(found 'media/masks/sweep.mp4')"),
    ({"kind": "imageDissolve", "seconds": 1}, "transition",
     "'mask' is a required property"),
    ({"kind": "imageDissolve", "mask": MASK}, "transition",
     "'seconds' is a required property"),
    ({"kind": "imageDissolve", "mask": MASK, "seconds": 1, "ramp": 0},
     "transition.ramp", "must be at least 1 (found 0)"),
    ({"kind": "imageDissolve", "mask": MASK, "seconds": 1, "ramp": 512},
     "transition.ramp", "must be at most 256 (found 512)"),
    ({"kind": "imageDissolve", "mask": MASK, "seconds": 1, "ramp": 8.5},
     "transition.ramp", "must be of type integer"),
    ({"kind": "imageDissolve", "mask": MASK, "seconds": 1,
      "reverse": "yes"}, "transition.reverse", "must be of type boolean"),
    ({"kind": "imageDissolve", "mask": MASK, "seconds": 1,
      "direction": "in"}, "transition",
     "Additional properties are not allowed ('direction' was unexpected)"),
    ({"kind": "squares", "seconds": 6}, "transition.seconds",
     "must be at most 5 (found 6)"),
    ({"kind": "squares", "seconds": 1, "ramp": 8}, "transition",
     "Additional properties are not allowed ('ramp' was unexpected)"),
    ({"kind": "blinds", "seconds": 1, "tile": 1}, "transition.tile",
     "must be at least 2 (found 1)"),
    ({"kind": "blinds", "seconds": 1, "mask": MASK}, "transition",
     "Additional properties are not allowed ('mask' was unexpected)"),
    ({"kind": "pixellate", "seconds": 1}, "transition",
     "'steps' is a required property"),
    ({"kind": "pixellate", "seconds": 1, "steps": 0}, "transition.steps",
     "must be at least 1 (found 0)"),
    ({"kind": "pixellate", "seconds": 1, "steps": 17}, "transition.steps",
     "must be at most 16 (found 17)"),
    ({"kind": "pixellate", "seconds": 1, "steps": 2.5}, "transition.steps",
     "must be of type integer"),
])
def test_a_bad_mask_or_tile_transition_is_a_problem(
        folder: Path, transition: Any, loc: str, reason: str) -> None:
    add_mask(folder)
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["transition"] = transition
    assert only_problem(folder, manifest) == \
        f"manifest.json: items[{IMAGE}].{loc}: {reason}"


def test_a_mask_counts_as_a_file_the_folder_uses() -> None:
    """folder_model names each imageDissolve mask, in an array too, so
    the validator checks it is there and `kinetic report` counts it as
    referenced; a language's `files` never replaces it."""
    step = {"kind": "imageDissolve", "mask": MASK, "seconds": 1}
    manifest = {"items": [
        {"id": "a", "type": "image", "file": "a.jpg", "transition": step},
        {"id": "b", "type": "image", "file": "b.jpg",
         "transition": [{"kind": "dissolve", "seconds": 1}, step]},
        {"id": "c", "type": "image", "file": "c.jpg",
         "transition": {"kind": "squares", "seconds": 1}},
    ]}
    paths = list(folder_model.iter_media_paths(manifest))
    assert ("items[0].transition.mask", MASK) in paths
    assert ("items[1].transition[1].mask", MASK) in paths
    assert [loc for loc, _ in paths if "transition" in loc] == [
        "items[0].transition.mask", "items[1].transition[1].mask"]
    assert MASK not in folder_model.picture_paths(manifest)
    assert list(folder_model.transition_masks(
        {"transition": ["x", None, {"kind": "imageDissolve"}]}, "i")) == []


def tag_warnings(folder: Path) -> list[str]:
    return validate_content.text_tag_warnings(read_manifest(folder), folder)


def test_tags_in_texts_prompts_and_labels_warn_only(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["text"] = "A {shake}word{/shake}."
    manifest["items"][TEXT]["text"] = "{i}Leaning {b}and bold{/i}{/b}"
    branch = manifest["branches"][1]
    branch["prompt"] = "Which {u}route?"
    branch["routes"][0]["label"] = "Route 1{/s} {oops"
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout) == (0, ""), proc.stderr
    assert warning_lines(proc) == [
        f"warning: manifest.json: items[{IMAGE}].text: unknown text tag "
        "'{shake}': the player leaves out the tag and shows its text",
        f"warning: manifest.json: items[{IMAGE}].text: unknown text tag "
        "'{/shake}': the player leaves out the tag and shows its text",
        f"warning: manifest.json: items[{TEXT}].text: '{{/i}}' closes "
        "'{i}' while '{b}', opened after it, is still open",
        "warning: manifest.json: branches[1].prompt: '{u}' is never closed",
        "warning: manifest.json: branches[1].routes[0].label: '{/s}' closes "
        "a tag that is not open: the player leaves it out",
        "warning: manifest.json: branches[1].routes[0].label: '{oops' "
        "starts a text tag that never ends: the player shows it as text",
    ]
    assert proc.stderr.endswith(f"{folder}: 6 text tag warnings\n")


def test_well_formed_tags_do_not_warn(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["text"] = (
        "{i}a{/i} {b}b{/b} {u}u{/u} {s}s{/s}{w} {w=1}{nw}{fast}{p}"
        "{cps=10}c{/cps} {size=+2}big{/size} {{literal} }} {#note}")
    write_manifest(folder, manifest)
    assert tag_warnings(folder) == []


def test_a_pause_with_no_time_in_seconds_warns_only(folder: Path) -> None:
    """Phase 66 item 6: `{w=N}` and `{p=N}` pace a line in the player; a
    value that is no time in seconds waits for a key, with a warning."""
    manifest = read_manifest(folder)
    manifest["items"][TEXT]["text"] = "Wait{w=abc} now{p=1.5} and{w=.5} go."
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    assert tag_warnings(folder) == [
        f"warning: manifest.json: items[{TEXT}].text: '{{w=abc}}' gives no "
        "time in seconds: the player waits for a key there"]


def test_a_pause_in_a_prompt_or_label_warns_only(folder: Path) -> None:
    """Phase 66 item 8: only an item's line is shown in parts, so a tag
    that paces a line in a prompt or a route label, which the player
    shows whole, warns; in an item's text it does not."""
    manifest = read_manifest(folder)
    manifest["items"][TEXT]["text"] = "Wait.{w} Go.{w=1}{nw}"
    branch = manifest["branches"][1]
    branch["prompt"] = "Which{w} route?{nw}"
    branch["routes"][0]["label"] = "Route 1{p=0.5}on {{w}}"
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    assert tag_warnings(folder) == [
        "warning: manifest.json: branches[1].prompt: '{w}' paces only an "
        "item's line: a prompt or a route label shows whole, so the player "
        "leaves it out",
        "warning: manifest.json: branches[1].prompt: '{nw}' paces only an "
        "item's line: a prompt or a route label shows whole, so the player "
        "leaves it out",
        "warning: manifest.json: branches[1].routes[0].label: '{p=0.5}' "
        "paces only an item's line: a prompt or a route label shows whole, "
        "so the player shows it as a line break"]


def test_a_pause_in_a_translated_prompt_or_label_warns_only(
        folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    data = files["de"]
    data["items"]["text-speech"]["text"] = "Gesprochen.{w} Weiter."
    data["decisions"]["outer"]["prompt"]["text"] = "Welche Route?{w=2}"
    data["decisions"]["outer"]["routes"]["route2"]["text"] = "Ende{nw}"
    data["speakers"]["Mei"] = "{i}Mei{/i}"
    write_language(folder, data)
    assert problems_of(folder) == []
    assert tag_warnings(folder) == [
        "warning: lang/de.json: decisions.outer.prompt.text: '{w=2}' paces "
        "only an item's line: a prompt or a route label shows whole, so the "
        "player leaves it out",
        "warning: lang/de.json: decisions.outer.routes.route2.text: '{nw}' "
        "paces only an item's line: a prompt or a route label shows whole, "
        "so the player leaves it out",
        "warning: lang/de.json: speakers.Mei: speaker name '{i}Mei{/i}' "
        "holds text tags: a speaker name is drawn as written, so the player "
        "shows them as text"]


def test_a_tag_in_a_speaker_name_warns_only(folder: Path) -> None:
    """Phase 66 item 8: a speaker name is drawn as written, so a tag in
    it (a pause, or a game's `{color}` in a Character's name) shows as
    text: one warning per name, at its first item, and per translated
    name; a plain name does not warn."""
    manifest = read_manifest(folder)
    speakers = [i for i, item in enumerate(manifest["items"])
                if item.get("speaker")]
    first, second = speakers[:2]
    for index in speakers:
        if manifest["items"][index]["speaker"] == \
                manifest["items"][first]["speaker"]:
            manifest["items"][index]["speaker"] = "{color=#f00}Mei{/color}"
    manifest["items"][second]["speaker"] = "Wa{w}it"
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    assert tag_warnings(folder) == [
        f"warning: manifest.json: items[{first}].speaker: speaker name "
        "'{color=#f00}Mei{/color}' holds text tags: a speaker name is drawn "
        "as written, so the player shows them as text",
        f"warning: manifest.json: items[{second}].speaker: speaker name "
        "'Wa{w}it' holds text tags: a speaker name is drawn as written, so "
        "the player shows them as text"]


def test_tags_in_language_files_warn_only(folder: Path) -> None:
    _manifest, files = add_languages(folder, "de")
    data = files["de"]
    data["items"]["text-speech"]["text"] = "Gesprochen, {i}kursiv."
    data["decisions"]["outer"]["prompt"]["text"] = "Welche {foo}Route?"
    data["decisions"]["outer"]["routes"]["route2"]["text"] = "Ende{/b}"
    write_language(folder, data)
    assert problems_of(folder) == []
    assert tag_warnings(folder) == [
        "warning: lang/de.json: items.text-speech.text: '{i}' is never "
        "closed",
        "warning: lang/de.json: decisions.outer.prompt.text: unknown text "
        "tag '{foo}': the player leaves out the tag and shows its text",
        "warning: lang/de.json: decisions.outer.routes.route2.text: '{/b}' "
        "closes a tag that is not open: the player leaves it out",
    ]


def test_tag_warnings_are_listed_up_to_the_cap(folder: Path) -> None:
    manifest = read_manifest(folder)
    texts = [item for item in manifest["items"] if item.get("text")]
    for item in texts:
        item["text"] += " {glow}"
    write_manifest(folder, manifest)
    warnings = tag_warnings(folder)
    assert len(warnings) == validate_content.LIST_MAX + 1
    assert warnings[-1] == (
        f"warning: manifest.json: <root>: and "
        f"{len(texts) - validate_content.LIST_MAX} more text tag warnings")


def test_tag_warnings_survive_malformed_input(tmp_path: Path) -> None:
    assert validate_content.text_tag_warnings(None, tmp_path) == []
    assert validate_content.text_tag_warnings({
        "items": [None, {"text": 7}], "branches": [
            None, {"prompt": 3, "routes": [None, {"label": None}]}]},
        tmp_path) == []


# ---------------------------------------------------------------------------
# A picture that does not carry on (`carries: false`, docs/plan.md Phase 61
# item 2): the schema takes it on picture items, and a text item following
# such a picture directly in the same route is a warning
# ---------------------------------------------------------------------------

def carries_story(routes: bool = True) -> dict[str, Any]:
    """A manifest whose route `a` ends on a flagged card (joining in a
    line), whose route `c` holds a line straight after a flagged card,
    and whose main line has one too."""
    def image(item_id: str, **more: Any) -> dict[str, Any]:
        return {"id": item_id, "type": "image", "file": "text-bare.jpg",
                **more}

    def line(item_id: str) -> dict[str, Any]:
        return {"id": item_id, "type": "text", "text": f"Line {item_id}."}

    manifest: dict[str, Any] = {
        "schemaVersion": 1, "width": 960, "height": 540,
        "items": [
            image("open"),
            image("main-card", carries=False),
            line("main-line"),
            image("d"),
            line("a-1"),
            image("a-card", carries=False),
            image("c-1"),
            image("c-card", carries=False),
            line("c-2"),
            line("join"),
            image("last", carries=True),
        ],
    }
    if routes:
        manifest["branches"] = [{
            "id": "pick", "after": "d", "prompt": "Which?",
            "routes": [
                {"id": "a", "label": "A", "start": "a-1", "end": "a-card",
                 "result": "continue"},
                {"id": "c", "label": "C", "start": "c-1", "end": "c-2"},
            ],
            "continuingRoute": "c", "continueAt": "join",
        }]
    return manifest


def test_carries_passes_the_schema_on_every_picture_item(
        folder: Path) -> None:
    manifest = read_manifest(folder)
    for index in (IMAGE, ANIM, VIDEO):
        manifest["items"][index]["carries"] = False
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


def test_carries_must_be_a_boolean(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["carries"] = "no"
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert problems and all(f"items[{IMAGE}]" in p for p in problems)
    assert any("carries" in p for p in problems)


def test_carries_is_refused_on_a_text_item(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["items"][TEXT]["carries"] = False
    write_manifest(folder, manifest)
    problems = problems_of(folder)
    assert problems and all(f"items[{TEXT}]" in p for p in problems)


def test_a_line_straight_after_a_flagged_picture_in_its_route_warns() -> None:
    """The main line's and route c's lines follow their cards in the same
    route; route a's card ends the route, so the join after it is fine."""
    assert validate_content.backdrop_warnings(carries_story()) == [
        "warning: manifest.json: items[2]: text item 'main-line' follows "
        "'main-card' directly, which does not carry on (carries false): "
        "it shows the picture before 'main-card'",
        "warning: manifest.json: items[8]: text item 'c-2' follows "
        "'c-card' directly, which does not carry on (carries false): it "
        "shows the picture before 'c-card'",
    ]


def test_without_decisions_every_line_after_a_card_warns() -> None:
    manifest = carries_story(routes=False)
    manifest["items"].insert(6, {"id": "x", "type": "text", "text": "X."})
    lines = validate_content.backdrop_warnings(manifest)
    assert [line.split(": ")[2] for line in lines] == [
        "items[2]", "items[6]", "items[9]"]
    # With route a ending on its card and the line opening route c, that
    # line does not warn.
    manifest["branches"] = carries_story()["branches"]
    manifest["branches"][0]["routes"][1]["start"] = "x"
    lines = validate_content.backdrop_warnings(manifest)
    assert [line.split(": ")[2] for line in lines] == [
        "items[2]", "items[9]"]


def test_a_card_before_a_route_start_or_a_span_does_not_warn() -> None:
    manifest = carries_story()
    # The card is the decision's `after` item: the line is route a's first.
    manifest["items"][3]["carries"] = False
    manifest["items"][7].pop("carries")
    manifest["items"][1].pop("carries")
    assert validate_content.backdrop_warnings(manifest) == []
    # A route ending on a card, then, next in the array, a shared span
    # opening with a line.
    manifest = carries_story()
    manifest["items"][1].pop("carries")
    manifest["items"][7].pop("carries")
    branch = manifest["branches"][0]
    branch["routes"][0]["then"] = "tail"
    branch["routes"][0].pop("result")
    manifest["items"].insert(6, {"id": "t-1", "type": "text", "text": "T."})
    branch["shared"] = [{"id": "tail", "start": "t-1", "end": "t-1",
                         "result": "continue"}]
    assert validate_content.backdrop_warnings(manifest) == []


def cover_at_a_join(night: str = "night.jpg") -> dict[str, Any]:
    """As the converter writes a covering picture shown at a join of
    routes that left different pictures (docs/plan.md Phase 67 items 8
    and 8b): route `a` keeps the yard, route `b` shows ``night``; the
    cover's items do not carry on and the line after its `hide` is a
    `text` item over each reader's own picture."""
    def image(item_id: str, file: str, **more: Any) -> dict[str, Any]:
        return {"id": item_id, "type": "image", "file": file, **more}

    return {
        "schemaVersion": 1, "width": 960, "height": 540,
        "items": [
            image("yard", "yard.jpg", text="The yard."),
            {"id": "a-1", "type": "text", "text": "Still the yard."},
            image("b-1", night, text="Night."),
            image("cover-1", "cover.jpg", carries=False, text="Covered."),
            image("cover-2", "cover.jpg", carries=False, text="Again."),
            {"id": "back", "type": "text", "text": "Back.", "layers": []},
        ],
        "branches": [{
            "id": "pick", "after": "yard", "prompt": "Which?",
            "routes": [
                {"id": "a", "label": "A", "start": "a-1", "end": "a-1",
                 "result": "continue"},
                {"id": "b", "label": "B", "start": "b-1", "end": "b-1",
                 "result": "continue"},
            ],
            "continuingRoute": "b", "continueAt": "cover-1",
        }],
    }


def test_a_line_after_a_cover_over_each_readers_picture_does_not_warn(
        ) -> None:
    """The line after the cover shows the yard to a reader through `a`
    and the night to one through `b`: no picture item could, so the flag
    is meant."""
    assert validate_content.backdrop_warnings(cover_at_a_join()) == []


def test_a_line_after_a_cover_over_one_picture_still_warns() -> None:
    """The same shape where every reader's path back past the cover finds
    one picture: route `b` shows the yard again (the same file), or a
    picture on the main line after the join, then a card and a line,
    stands between the cover and the lines after it. Those lines show one
    picture the author could have given them, so they still warn."""
    same = validate_content.backdrop_warnings(cover_at_a_join("yard.jpg"))
    assert [line.split(": ")[2] for line in same] == ["items[5]"]
    manifest = cover_at_a_join()
    manifest["items"][4:4] = [
        {"id": "seen", "type": "image", "file": "street.jpg"},
        {"id": "card", "type": "image", "file": "card.jpg",
         "carries": False},
        {"id": "after-card", "type": "text", "text": "After the card."},
    ]
    lines = validate_content.backdrop_warnings(manifest)
    assert [line.split(": ")[2] for line in lines] == ["items[6]", "items[8]"]
    # Different sprites over one picture are different pictures.
    manifest = cover_at_a_join("yard.jpg")
    manifest["items"][2]["layers"] = [
        {"file": "eve.png", "x": 0, "y": 0, "width": 10, "height": 20}]
    assert validate_content.backdrop_warnings(manifest) == []


def test_backdrop_warnings_reach_the_cli_and_json(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["items"][VIDEO]["carries"] = False
    write_manifest(folder, manifest)
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout) == (0, "")
    expected = (f"warning: manifest.json: items[{TEXT}]: text item "
                f"'video-chain-2' follows 'video-chain' directly, which does "
                f"not carry on (carries false): it shows the picture before "
                f"'video-chain'")
    assert proc.stderr == f"{expected}\n{folder}: 1 backdrop warning\n"
    assert run_cli(folder, "--strict").returncode == 3
    _proc, report = run_json(folder)
    assert report["warnings"]["backdrop"] == [expected]


def test_backdrop_warnings_survive_malformed_manifests() -> None:
    assert validate_content.backdrop_warnings(None) == []
    assert validate_content.backdrop_warnings({"items": "x"}) == []
    assert validate_content.backdrop_warnings({"items": [
        None, {"type": "image", "carries": False}, {"type": "text"},
        {"type": "video", "carries": "no"}, {"type": "text"}],
        "branches": "x"}) == [
        "warning: manifest.json: items[2]: text item None follows None "
        "directly, which does not carry on (carries false): it shows the "
        "picture before None"]


# ---------------------------------------------------------------------------
# Chapters (docs/content-format.md, "Chapters"; docs/plan.md Phase 61 item
# 3): the optional top-level `chapters` and a language file's `chapters`
# table
# ---------------------------------------------------------------------------

DEMO_CHAPTERS = [
    {"id": "ch-open", "label": "The Opening", "start": "intro-title"},
    {"id": "ch-looks", "label": "Looks and Floors", "start": "look-dissolve"},
    {"id": "ch-choice", "label": "A Choice", "start": "branch-decide"},
    {"id": "ch-after", "label": "Afterwards", "start": "after-start"},
]


def with_chapters(folder: Path, chapters: Any) -> dict[str, Any]:
    manifest = read_manifest(folder)
    manifest["chapters"] = chapters
    write_manifest(folder, manifest)
    return manifest


def test_chapters_on_the_main_line_pass(folder: Path) -> None:
    """Starts on the main line, one on a decision's `after` item and one
    on its `continueAt`, pass; so does an empty list."""
    with_chapters(folder, DEMO_CHAPTERS)
    assert problems_of(folder) == []
    with_chapters(folder, [])
    assert problems_of(folder) == []


@pytest.mark.parametrize("chapter, location", [
    ({"id": "c", "label": "A"}, "chapters[0]"),
    ({"id": "c", "start": "intro-title"}, "chapters[0]"),
    ({"label": "A", "start": "intro-title"}, "chapters[0]"),
    ({"id": "c", "label": "", "start": "intro-title"}, "chapters[0].label"),
    ({"id": "c", "label": "   ", "start": "intro-title"},
     "chapters[0].label"),
    ({"id": "c", "label": 7, "start": "intro-title"}, "chapters[0].label"),
    ({"id": "-c", "label": "A", "start": "intro-title"}, "chapters[0].id"),
    ({"id": "c", "label": "A", "start": "intro-title", "page": 1},
     "chapters[0]"),
])
def test_a_chapter_breaking_the_schema_is_reported(
        folder: Path, chapter: dict[str, Any], location: str) -> None:
    with_chapters(folder, [chapter])
    problems = problems_of(folder)
    assert problems, chapter
    assert problems[0].startswith(f"manifest.json: {location}: "), problems


def test_chapters_must_be_an_array(folder: Path) -> None:
    with_chapters(folder, {"id": "c"})
    problems = problems_of(folder)
    assert problems and problems[0].startswith("manifest.json: chapters: ")


def test_a_chapter_id_is_unique_and_apart_from_items_and_decisions(
        folder: Path) -> None:
    with_chapters(folder, [
        {"id": "ch", "label": "A", "start": "intro-title"},
        {"id": "ch", "label": "B", "start": "text-bare"},
        {"id": "floor-2", "label": "C", "start": "floor-title"},
        {"id": "outer", "label": "D", "start": "branch-title"},
    ])
    assert problems_of(folder) == [
        "manifest.json: chapters[1].id: duplicate id 'ch' (first used by "
        "chapters[0])",
        "manifest.json: chapters[2].id: duplicate id 'floor-2' (already "
        "used by an item)",
        "manifest.json: chapters[3].id: duplicate id 'outer' (already used "
        "by a decision)",
    ]


@pytest.mark.parametrize("length, ok", [(119, True), (120, False)])
def test_a_chapter_label_is_shorter_than_120(folder: Path, length: int,
                                             ok: bool) -> None:
    with_chapters(folder, [{"id": "c", "label": "ü" * length,
                            "start": "intro-title"}])
    assert problems_of(folder) == ([] if ok else [
        "manifest.json: chapters[0].label: must be shorter than 120 "
        "characters (found 120)"])


def test_a_chapter_start_must_name_an_item(folder: Path) -> None:
    with_chapters(folder, [{"id": "c", "label": "A", "start": "nowhere"},
                           {"id": "d", "label": "B", "start": "text-bare"}])
    assert problems_of(folder) == [
        "manifest.json: chapters[0].start: no item has id 'nowhere'"]


@pytest.mark.parametrize("start", [
    "route1-start", "route2-end",
    # Inside a nested decision's route.
    "nest-continue",
])
def test_a_chapter_may_start_in_a_route(folder: Path, start: str) -> None:
    """A chapter is an author's bookmark (docs/plan.md Phase 63 item 1):
    its start may lie in a route, a nested one included."""
    with_chapters(folder, [{"id": "c", "label": "A", "start": start}])
    assert problems_of(folder) == []


def region_story() -> dict[str, Any]:
    """A pure choice with a shared span, an item in its region in no route
    (never shown), and a tail past the region."""
    items = [{"id": i, "type": "image", "file": "a.jpg"} for i in (
        "open", "ask", "a-1", "gap", "b-1", "tail-1", "past")]
    return {
        "schemaVersion": 1, "width": 960, "height": 540, "items": items,
        "branches": [{
            "id": "pick", "after": "ask", "prompt": "Which?",
            "routes": [
                {"id": "a", "label": "A", "start": "a-1", "end": "a-1",
                 "then": "tail"},
                {"id": "b", "label": "B", "start": "b-1", "end": "b-1"},
            ],
            "shared": [{"id": "tail", "start": "tail-1", "end": "tail-1"}],
        }],
    }


@pytest.mark.parametrize("start", ["open", "ask", "a-1", "tail-1", "gap",
                                   "past"])
def test_a_chapter_may_start_anywhere(start: str) -> None:
    """On the main line, in a route, in a shared span, even in a region
    gap no route covers (no reading shows it: the reachability warning
    says so)."""
    manifest = region_story()
    manifest["chapters"] = [{"id": "c", "label": "A", "start": start}]
    assert validate_content.chapter_problems(manifest) == []


def test_chapters_may_come_in_any_order_and_repeat_a_label(
        folder: Path) -> None:
    """The order rule is gone, and two chapters may share a label (one per
    route, say)."""
    with_chapters(folder, [
        {"id": "c1", "label": "Part 3", "start": "route2-start"},
        {"id": "c2", "label": "Part 3", "start": "route1-start"},
        {"id": "c3", "label": "Opening", "start": "intro-title"},
    ])
    assert problems_of(folder) == []


def test_one_chapter_per_start_item(folder: Path) -> None:
    with_chapters(folder, [
        {"id": "c1", "label": "A", "start": "text-bare"},
        {"id": "c2", "label": "B", "start": "intro-title"},
        {"id": "c3", "label": "C", "start": "intro-title"},
    ])
    assert problems_of(folder) == [
        "manifest.json: chapters[2].start: items[0] 'intro-title' already "
        "starts chapters[1]: one chapter per item"]


def test_duplicate_chapter_ids_are_still_refused_in_routes(
        folder: Path) -> None:
    with_chapters(folder, [
        {"id": "c", "label": "Part 3", "start": "route1-start"},
        {"id": "c", "label": "Part 3", "start": "route2-start"},
    ])
    assert problems_of(folder) == [
        "manifest.json: chapters[1].id: duplicate id 'c' (first used by "
        "chapters[0])"]


def test_chapter_problems_survive_malformed_manifests() -> None:
    assert validate_content.chapter_problems(None) == []
    assert validate_content.chapter_problems({"chapters": "x"}) == []
    assert validate_content.chapter_problems({
        "items": "x", "branches": 3,
        "chapters": [None, 7, {"id": 3, "label": None, "start": 4},
                     {"id": "c", "label": "A", "start": "x"}]}) == [
        "manifest.json: chapters[3].start: no item has id 'x'"]


def test_resolve_chapters_keeps_what_the_player_shows() -> None:
    """The player's reading (folder_model.resolve_chapters): entries that
    break a rule are skipped, so the rest still read."""
    from kinetic_extract import folder_model
    manifest = region_story()
    manifest["chapters"] = [
        {"id": "c1", "label": "One", "start": "open"},
        {"id": "c1", "label": "Again", "start": "ask"},
        {"id": "c2", "label": "  ", "start": "ask"},
        {"id": "c3", "label": "Span", "start": "tail-1"},
        {"id": "c4", "label": "Two", "start": "ask"},
        {"id": "c5", "label": "Back", "start": "open"},
        {"id": "c6", "label": "Three", "start": "past"},
        "x",
    ]
    chapters = folder_model.resolve_chapters(manifest)
    # In story order of their starts; one per start, the first kept.
    assert [(c.id, c.start, c.index) for c in chapters] == [
        ("c1", 0, 0), ("c4", 1, 4), ("c3", 5, 3), ("c6", 6, 6)]
    assert folder_model.chapter_at(chapters, 0).id == "c1"
    assert folder_model.chapter_at(chapters, 3).id == "c4"  # in a route
    assert folder_model.chapter_at(chapters, 5).id == "c3"  # in the span
    assert folder_model.chapter_at(chapters, 6).id == "c6"
    # With none at the opening, it is in none.
    manifest["chapters"][0]["start"] = "ask"
    manifest["chapters"][5]["start"] = "past"
    chapters = folder_model.resolve_chapters(manifest)
    assert folder_model.chapter_at(chapters, 0) is None
    assert folder_model.resolve_chapters(None) == []
    assert folder_model.resolve_chapters({"chapters": [], "items": 3}) == []


def test_a_language_file_translates_chapter_labels(folder: Path) -> None:
    with_chapters(folder, DEMO_CHAPTERS)
    add_languages(folder, "de")
    assert problems_of(folder) == []
    assert lang_warnings(folder) == []
    # 73 strings and the four labels
    assert coverage_of(folder) == [
        "de: 80 of 80 strings (100%), 0 stale, 0 unchecked"]


def test_a_missing_or_stale_chapter_label_warns(folder: Path) -> None:
    with_chapters(folder, DEMO_CHAPTERS)
    _manifest, files = add_languages(folder, "de")
    del files["de"]["chapters"]["ch-open"]
    files["de"]["chapters"]["ch-after"]["from"] = "00000000"
    write_language(folder, files["de"])
    assert problems_of(folder) == []
    now = language_file.base_hash("Afterwards")
    assert lang_warnings(folder) == [
        "warning: lang/de.json: chapters.ch-open: no translation (base: "
        "'The Opening')",
        f"warning: lang/de.json: chapters.ch-after.from: stale: translated "
        f"from a text hashing to '00000000', the base now hashes to {now!r} "
        "(base: 'Afterwards')",
    ]


def test_a_language_file_names_only_chapters_the_manifest_has(
        folder: Path) -> None:
    with_chapters(folder, DEMO_CHAPTERS)
    _manifest, files = add_languages(folder, "de")
    files["de"]["chapters"]["ch-gone"] = {"text": "Weg"}
    write_language(folder, files["de"])
    assert problems_of(folder) == [
        "lang/de.json: chapters.ch-gone: no chapter has id 'ch-gone'"]


@pytest.mark.parametrize("length, ok", [(119, True), (120, False)])
def test_a_translated_chapter_label_keeps_the_limit(
        folder: Path, length: int, ok: bool) -> None:
    with_chapters(folder, DEMO_CHAPTERS)
    _manifest, files = add_languages(folder, "de")
    files["de"]["chapters"]["ch-open"] = {"text": "語" * length}
    write_language(folder, files["de"])
    assert problems_of(folder) == ([] if ok else [
        "lang/de.json: chapters.ch-open.text: must be shorter than 120 "
        "characters (found 120)"])


@pytest.mark.parametrize("entry", [{"text": "  "}, {"from": "00000000"},
                                   "Kapitel", {"text": "x", "extra": 1}])
def test_a_chapter_translation_breaking_the_schema_is_reported(
        folder: Path, entry: Any) -> None:
    with_chapters(folder, DEMO_CHAPTERS)
    _manifest, files = add_languages(folder, "de")
    files["de"]["chapters"]["ch-open"] = entry
    write_language(folder, files["de"])
    problems = problems_of(folder)
    assert problems and problems[0].startswith(
        "lang/de.json: chapters.ch-open"), problems


# Motion (docs/content-format.md, Motion; docs/plan.md Phase 65 item 6).

PUSH_IN = {"tracks": {"zoom": {"from": 1, "steps": [
    {"to": 1.2, "seconds": 25, "ease": "linear"}]}}}
KEN_BURNS = {"tracks": {
    "zoom": {"from": 1.1},
    "xalign": {"from": 0.5, "steps": [
        {"to": 0, "seconds": 8, "ease": "ease"},
        {"to": 1, "seconds": 8, "ease": "easein"}], "repeat": True}},
    "leave": {"tracks": {"alpha": {"from": 1, "steps": [
        {"to": 0, "seconds": 1}]}}}}
# A fade-in, then a sway repeating for ever (Phase 65 item 7c).
LEAD_IN = {"tracks": {
    "alpha": {"from": 0, "steps": [{"to": 1, "seconds": 2}]},
    "xalign": {"from": 0.5, "steps": [
        {"seconds": 2}, {"to": 0.4, "seconds": 4, "ease": "ease"},
        {"to": 0.6, "seconds": 4, "ease": "ease"}],
        "repeat": True, "loopFrom": 1},
    "zoom": {"from": 1, "steps": [
        {"to": 1.1, "seconds": 1}, {"to": 1.2, "seconds": 1},
        {"to": 1.1, "seconds": 1}], "repeat": 3, "loopFrom": 1}}}
GREY = [0.3, 0.59, 0.11, 0, 0, 0.3, 0.59, 0.11, 0, 0,
        0.3, 0.59, 0.11, 0, 0, 0, 0, 0, 1, 0]
EVERY_PROPERTY = {"tracks": {
    "zoom": {"from": 0}, "xzoom": {"from": -1}, "yzoom": {"from": 2},
    "xalign": {"from": 1.2}, "yalign": {"from": -0.1},
    "xoffset": {"from": -30.5}, "yoffset": {"from": 12},
    "rotate": {"from": 0, "steps": [{"to": 360, "seconds": 2}],
               "repeat": 3},
    "alpha": {"from": 0.5, "steps": [{"seconds": 1}, {"to": 1,
                                                       "seconds": 0}]},
    "blur": {"from": 4, "steps": [{"to": 0, "seconds": 1,
                                   "ease": [0, 0.7, 1.1, 1]}]},
    "color": {"from": GREY, "steps": [{"to": GREY, "seconds": 1,
                                       "ease": "easeout"}]}}}


@pytest.mark.parametrize("index", [IMAGE, ANIM, VIDEO])
@pytest.mark.parametrize("motion", [PUSH_IN, KEN_BURNS, EVERY_PROPERTY,
                                    LEAD_IN])
def test_motion_on_a_picture_item_passes(folder: Path, index: int,
                                         motion: dict[str, Any]) -> None:
    """Since 1.20.0 an image, animation or video item takes `motion`:
    valid, and no warning."""
    manifest = read_manifest(folder)
    manifest["items"][index]["motion"] = motion
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_motion_on_layers_passes(folder: Path) -> None:
    """A layer takes `motion`, a text item's sprites too; a motion may be a
    leave alone."""
    add_sprites(folder, "ines.png")
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["layers"] = [{**layer(), "motion": KEN_BURNS}]
    manifest["items"][TEXT]["layers"] = [{**layer(), "motion": {
        "leave": KEN_BURNS["leave"]}}]
    write_manifest(folder, manifest)
    assert problems_of(folder) == []


@pytest.mark.parametrize(("motion", "loc", "reason"), [
    ({"tracks": {"spin": {"from": 0}}}, "motion.tracks",
     "Additional properties are not allowed ('spin' was unexpected)"),
    ({"tracks": {}}, "motion.tracks", "{} should be non-empty"),
    ({}, "motion", "{} should be non-empty"),
    ({"tracks": {"zoom": {"steps": [{"to": 1, "seconds": 1}]}}},
     "motion.tracks.zoom", "'from' is a required property"),
    ({"tracks": {"alpha": {"from": 1.5}}}, "motion.tracks.alpha.from",
     "must be at most 1 (found 1.5)"),
    ({"tracks": {"alpha": {"from": 1, "steps": [{"to": -0.5,
                                                  "seconds": 1}]}}},
     "motion.tracks.alpha.steps[0].to", "must be at least 0 (found -0.5)"),
    ({"tracks": {"zoom": {"from": -1}}}, "motion.tracks.zoom.from",
     "must be at least 0 (found -1)"),
    ({"tracks": {"blur": {"from": -2}}}, "motion.tracks.blur.from",
     "must be at least 0 (found -2)"),
    ({"tracks": {"color": {"from": [1, 0, 0]}}}, "motion.tracks.color.from",
     "must have at least 20 entries (found 3)"),
    ({"tracks": {"xalign": {"from": [0.5]}}}, "motion.tracks.xalign.from",
     "must be of type number"),
    ({"tracks": {"zoom": {"from": 1, "steps": [{"to": 2}]}}},
     "motion.tracks.zoom.steps[0]", "'seconds' is a required property"),
    ({"tracks": {"zoom": {"from": 1, "steps": [{"to": 2,
                                                 "seconds": -1}]}}},
     "motion.tracks.zoom.steps[0].seconds", "must be at least 0 (found -1)"),
    ({"tracks": {"zoom": {"from": 1, "steps": []}}},
     "motion.tracks.zoom.steps", "must have at least 1 entries (found 0)"),
    ({"tracks": {"zoom": {"from": 1, "steps": [
        {"to": 2, "seconds": 1, "ease": "bounce"}]}}},
     "motion.tracks.zoom.steps[0].ease",
     "must be one of ['linear', 'ease', 'easein', 'easeout'] or an array "
     "of samples (found 'bounce')"),
    ({"tracks": {"zoom": {"from": 1, "steps": [
        {"to": 2, "seconds": 1, "ease": []}]}}},
     "motion.tracks.zoom.steps[0].ease",
     "samples must be at least two numbers"),
    ({"tracks": {"zoom": {"from": 1, "steps": [
        {"to": 2, "seconds": 1, "ease": [0, 0.5, 0.9]}]}}},
     "motion.tracks.zoom.steps[0].ease",
     "samples must run from 0 to 1: the first 0 and the last 1 "
     "(found 0 .. 0.9)"),
    ({"tracks": {"zoom": {"from": 1, "steps": [
        {"seconds": 1, "ease": "ease"}]}}},
     "motion.tracks.zoom.steps[0].ease",
     'a pause (a step with no "to") takes no ease'),
    ({"tracks": {"zoom": {"from": 1, "repeat": True}}},
     "motion.tracks.zoom.repeat", "needs steps taking more than 0 seconds"),
    ({"tracks": {"zoom": {"from": 1, "steps": [{"to": 2, "seconds": 0}],
                          "repeat": 2}}},
     "motion.tracks.zoom.repeat", "needs steps taking more than 0 seconds"),
    ({"tracks": {"zoom": {"from": 1, "steps": [{"to": 2, "seconds": 1}],
                          "repeat": 0}}},
     "motion.tracks.zoom.repeat",
     "must be true or a count of at least 1 (found 0)"),
    ({"tracks": {"zoom": {"from": 1, "steps": [{"to": 2, "seconds": 1}],
                          "repeat": False}}},
     "motion.tracks.zoom.repeat",
     "must be true or a count of at least 1 (found False)"),
    ({"tracks": {"zoom": {"from": 1, "steps": [{"to": 2, "seconds": 1}],
                          "repeat": 1.5}}},
     "motion.tracks.zoom.repeat", "must be of type ['boolean', 'integer']"),
    ({"leave": {"tracks": {"alpha": {"from": 1, "steps": [
        {"to": 0, "seconds": 1}], "repeat": True}}}},
     "motion.leave.tracks.alpha.repeat",
     "a leave track must end: it never repeats for ever"),
    ({"leave": {}}, "motion.leave", "'tracks' is a required property"),
    ({"tracks": {"zoom": {"from": 1, "steps": [{"to": 2, "seconds": 1}],
                          "loopFrom": 0}}},
     "motion.tracks.zoom.loopFrom", 'must not be set without "repeat"'),
    ({"tracks": {"zoom": {"from": 1, "steps": [{"to": 2, "seconds": 1},
                                                {"to": 1, "seconds": 1}],
                          "repeat": True, "loopFrom": 2}}},
     "motion.tracks.zoom.loopFrom",
     "must name a step: an index below 2 (found 2)"),
    ({"tracks": {"zoom": {"from": 1, "steps": [{"to": 2, "seconds": 1}],
                          "repeat": True, "loopFrom": -1}}},
     "motion.tracks.zoom.loopFrom", "must be at least 0 (found -1)"),
    ({"tracks": {"zoom": {"from": 1, "steps": [{"to": 2, "seconds": 1}],
                          "repeat": True, "loopFrom": 0.5}}},
     "motion.tracks.zoom.loopFrom", "must be of type integer"),
    ({"tracks": {"zoom": {"from": 1, "steps": [{"to": 2, "seconds": 1},
                                                {"to": 1, "seconds": 0}],
                          "repeat": True, "loopFrom": 1}}},
     "motion.tracks.zoom.repeat",
     "needs steps taking more than 0 seconds from loopFrom on"),
    ({"leave": {"tracks": {"alpha": {"from": 1, "steps": [
        {"to": 0.5, "seconds": 1}, {"to": 0, "seconds": 1}],
        "repeat": True, "loopFrom": 1}}}},
     "motion.leave.tracks.alpha.repeat",
     "a leave track must end: it never repeats for ever"),
])
def test_a_bad_motion_is_a_problem(folder: Path, motion: dict[str, Any],
                                   loc: str, reason: str) -> None:
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["motion"] = motion
    assert only_problem(folder, manifest) == \
        f"manifest.json: items[{IMAGE}].{loc}: {reason}"


def test_a_bad_layer_motion_is_a_problem(folder: Path) -> None:
    add_sprites(folder, "ines.png")
    manifest = read_manifest(folder)
    manifest["items"][TEXT]["layers"] = [{**layer(), "motion": {
        "tracks": {"alpha": {"from": 1, "steps": [
            {"seconds": 1, "ease": "ease"}]}}}}]
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{TEXT}].layers[0].motion.tracks.alpha"
        '.steps[0].ease: a pause (a step with no "to") takes no ease')


def test_motion_on_a_text_item_is_a_problem(folder: Path) -> None:
    """A text item has no picture of its own to move."""
    manifest = read_manifest(folder)
    manifest["items"][TEXT]["motion"] = PUSH_IN
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{TEXT}]: Additional properties are not "
        "allowed ('motion' was unexpected)")


def test_motion_continues_passes_with_motion(folder: Path) -> None:
    """`motionContinues` (since 1.20.0) on a picture item and on a layer,
    each with its `motion`."""
    add_sprites(folder, "ines.png")
    manifest = read_manifest(folder)
    for index in (IMAGE, ANIM, VIDEO):
        manifest["items"][index].update(motion=PUSH_IN, motionContinues=True)
    manifest["items"][IMAGE]["layers"] = [
        {**layer(), "motion": KEN_BURNS, "motionContinues": True}]
    manifest["items"][TEXT]["layers"] = [
        {**layer(), "motion": KEN_BURNS, "motionContinues": True}]
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_motion_continues_without_motion_is_a_problem(folder: Path) -> None:
    add_sprites(folder, "ines.png")
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["motionContinues"] = True
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{IMAGE}].motionContinues: must not be set "
        'without "motion"')
    del manifest["items"][IMAGE]["motionContinues"]
    manifest["items"][TEXT]["layers"] = [{**layer(), "motionContinues": True}]
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{TEXT}].layers[0].motionContinues: must not "
        'be set without "motion"')


def test_motion_continues_on_a_text_item_is_a_problem(folder: Path) -> None:
    manifest = read_manifest(folder)
    manifest["items"][TEXT]["motionContinues"] = True
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{TEXT}]: Additional properties are not "
        "allowed ('motionContinues' was unexpected)")


def test_motion_problems_survive_malformed_manifests() -> None:
    assert validate_content.motion_problems(None) == []
    assert validate_content.motion_problems({"items": [
        "x", {"type": "image", "motion": "x"},
        {"type": "image", "motion": {"tracks": "x", "leave": []}},
        {"type": "image", "motion": {"tracks": {"zoom": "x"}}},
        {"type": "image", "motion": {"tracks": {"zoom": {
            "steps": ["x", {"to": 1, "seconds": "y", "ease": 3}]}}}},
        {"type": "image", "layers": ["x", {"motion": 1}]}]}) == []


# Shakes (docs/content-format.md, "Shakes"; Phase 65 item 10): Ren'Py's
# hpunch, a path (any Move) and the cookbook Shake, a seeded random wave.
HPUNCH = {"axis": "x", "amplitude": 15, "seconds": 0.275, "period": 0.1}
SAW = {"path": [[15, 0], [-15, 0]], "seconds": 0.5, "period": 0.1,
       "decay": "linear"}
COOKBOOK = {"amplitude": 15, "axis": "both", "wave": "random", "seed": 7,
            "decay": "linear", "seconds": 1, "period": 0.0167}


@pytest.mark.parametrize("index", [IMAGE, ANIM, VIDEO, TEXT])
@pytest.mark.parametrize("shake", [HPUNCH, SAW, COOKBOOK])
def test_a_shake_on_any_item_passes(folder: Path, index: int,
                                    shake: dict[str, Any]) -> None:
    """Since 1.20.0 every item type takes `shake`, a text item's line with
    no picture change among them: valid, and no warning."""
    manifest = read_manifest(folder)
    manifest["items"][index]["shake"] = shake
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


@pytest.mark.parametrize(("shake", "loc", "reason"), [
    ({"amplitude": 15, "period": 0.1}, "shake",
     "'seconds' is a required property"),
    ({"amplitude": 15, "seconds": 1}, "shake",
     "'period' is a required property"),
    ({**HPUNCH, "seconds": 0}, "shake.seconds",
     "must be greater than 0 (found 0)"),
    ({**HPUNCH, "seconds": 12}, "shake.seconds",
     "must be at most 10 (found 12)"),
    ({**HPUNCH, "period": 0.001}, "shake.period",
     "must be at least 0.01 (found 0.001)"),
    ({**HPUNCH, "amplitude": 0}, "shake.amplitude",
     "must be greater than 0 (found 0)"),
    ({**HPUNCH, "axis": "z"}, "shake.axis",
     "must be one of ['x', 'y', 'both'] (found 'z')"),
    ({**HPUNCH, "wave": "sine"}, "shake.wave",
     "must be one of ['triangle', 'random'] (found 'sine')"),
    ({**HPUNCH, "decay": "fast"}, "shake.decay",
     "must be one of ['none', 'linear'] (found 'fast')"),
    ({**COOKBOOK, "seed": -1}, "shake.seed", "must be at least 0 (found -1)"),
    ({**COOKBOOK, "seed": 1.5}, "shake.seed", "must be of type integer"),
    ({**HPUNCH, "strength": 2}, "shake",
     "Additional properties are not allowed ('strength' was unexpected)"),
    ({**SAW, "path": [[1, 0]]}, "shake.path",
     "must have at least 2 entries (found 1)"),
    ({**SAW, "path": [[1, 0], [1, 0, 0]]}, "shake.path[1]",
     "must have at most 2 entries (found 3)"),
    ({**SAW, "path": [[1, 0], ["a", 0]]}, "shake.path[1][0]",
     "must be of type number"),
    ({"seconds": 1, "period": 0.1}, "shake",
     'needs "amplitude" (a wave) or "path" (offsets)'),
    ({**SAW, "amplitude": 4}, "shake",
     'takes "amplitude" or "path", not both'),
    ({**SAW, "axis": "x"}, "shake.axis",
     'must not be set with "path": it shapes a wave of "amplitude"'),
    ({**SAW, "wave": "random"}, "shake.wave",
     'must not be set with "path": it shapes a wave of "amplitude"'),
    ({**HPUNCH, "seed": 3}, "shake.seed",
     'is allowed only with "wave": "random"'),
    ({**HPUNCH, "wave": "triangle", "seed": 3}, "shake.seed",
     'is allowed only with "wave": "random"'),
])
def test_a_bad_shake_is_a_problem(folder: Path, shake: dict[str, Any],
                                  loc: str, reason: str) -> None:
    manifest = read_manifest(folder)
    manifest["items"][TEXT]["shake"] = shake
    assert only_problem(folder, manifest) == \
        f"manifest.json: items[{TEXT}].{loc}: {reason}"


@pytest.mark.parametrize("delay", [0, 0.5, 2])
def test_a_shake_after_its_transition_passes(folder: Path,
                                             delay: float) -> None:
    """Since 1.22.0 a shake may start `delay` seconds after the item shows
    (Ren'Py's `show x with dissolve`, then `with hpunch`): valid, and no
    warning (docs/plan.md Phase 67 item 10)."""
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["transition"] = {"kind": "dissolve",
                                              "seconds": 0.5}
    manifest["items"][IMAGE]["shake"] = {**HPUNCH, "delay": delay}
    write_manifest(folder, manifest)
    assert problems_of(folder) == []
    proc = run_cli(folder)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


@pytest.mark.parametrize(("delay", "reason"), [
    (-0.1, "must be at least 0 (found -0.1)"),
    ("0.5", "must be of type number"),
    (None, "must be of type number"),
    (True, "must be of type number"),
])
def test_a_bad_shake_delay_is_a_problem(folder: Path, delay: Any,
                                        reason: str) -> None:
    manifest = read_manifest(folder)
    manifest["items"][TEXT]["shake"] = {**HPUNCH, "delay": delay}
    assert only_problem(folder, manifest) == \
        f"manifest.json: items[{TEXT}].shake.delay: {reason}"


def test_a_shake_on_a_layer_is_a_problem(folder: Path) -> None:
    """The stage shakes, not a layer: a layer moves by its `motion`."""
    add_sprites(folder, "ines.png")
    manifest = read_manifest(folder)
    manifest["items"][IMAGE]["layers"] = [{**layer(), "shake": HPUNCH}]
    assert only_problem(folder, manifest) == (
        f"manifest.json: items[{IMAGE}].layers[0]: Additional properties "
        "are not allowed ('shake' was unexpected)")


def test_shake_problems_survive_malformed_manifests() -> None:
    assert validate_content.shake_problems(None) == []
    assert validate_content.shake_problems({"items": "x"}) == []
    assert validate_content.shake_problems({"items": [
        "x", {"shake": "x"}, {"shake": None}, {"shake": [1]}]}) == []
