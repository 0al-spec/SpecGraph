"""Classify one installation from observed content, independent of filesystem access."""

from specification_core import PredicateSpec

from .skill_copy import SkillCopy, Status

RECOGNIZED = PredicateSpec[SkillCopy](
    lambda copy: copy.exists and copy.digest in copy.known, name="skill_sync.recognized"
)


def classify(copy: SkillCopy) -> Status:
    if not copy.exists:
        return "missing"
    if copy.matches:
        return "current"
    return "outdated" if RECOGNIZED.is_satisfied_by(copy) else "modified"
