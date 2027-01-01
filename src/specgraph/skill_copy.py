"""Immutable observations for one managed skill and its selection."""

from dataclasses import dataclass
from typing import Literal

Status = Literal["missing", "current", "outdated", "modified"]


@dataclass(frozen=True, slots=True)
class SkillCopy:
    exists: bool
    matches: bool
    digest: str
    known: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Selection:
    statuses: tuple[Status, ...]
