"""Only absent installations and recognized older copies need a write."""

from specification_core import PredicateSpec

from .skill_copy import Status

WRITABLE = PredicateSpec[Status](
    lambda status: status in ("missing", "outdated"), name="skill_sync.writable"
)
