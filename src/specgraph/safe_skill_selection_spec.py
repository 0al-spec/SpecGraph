"""A single local modification vetoes the entire selection."""

from specification_core import PredicateSpec

from .skill_copy import Selection

SAFE_SELECTION = PredicateSpec[Selection](
    lambda selection: all(s in ("current", "missing", "outdated") for s in selection.statuses),
    name="skill_sync.safe_selection",
)
