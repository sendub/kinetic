"""The framework adapters a free-roam game is read by (docs/plan.md
Phase 68 items 13 to 15; docs/extracting.md, "Free-roam games: the
hints file").

An adapter is how the converter learns a free-roam game's scenes, gates
and effects. The default reads them from what the game writes: its
screens, labels, `if` chains and the Python the hub stage reads (items 7
to 14). The hints file's `adapter` names one; a name not in ADAPTERS is
refused (exit 2). A new adapter (item 15's run-time hook engine) is one
more ``register`` call.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Adapter:
    """One adapter: its name, what it reads in words, and whether the
    hub stage lays free-roam worlds out with it (``unfold``)."""

    name: str
    about: str
    unfold: bool = True


ADAPTERS: dict[str, Adapter] = {}
DEFAULT = "screens"


def register(adapter: Adapter) -> Adapter:
    """Add ``adapter`` to ADAPTERS (a later one of the same name wins)."""
    ADAPTERS[adapter.name] = adapter
    return adapter


register(Adapter(
    DEFAULT, "the game's screens, labels, if chains and the Python the "
    "hub stage reads, as the game writes them (the default)"))
register(Adapter(
    "none", "no free-roam world laid out: every hub and dispatcher left "
    "as the walk reads it, as for a linear game", unfold=False))


def named(name: str | None) -> Adapter:
    """The adapter ``name`` (the default for None)."""
    return ADAPTERS[name or DEFAULT]
