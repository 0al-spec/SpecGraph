"""Bounded setup checks. No inference of approval, graph health or UI state."""

from dataclasses import dataclass

from specification_core import PredicateSpec


@dataclass(frozen=True)
class AdoptionChecks:
    statuses: tuple[str, ...]
    node_count: int
    issues: tuple[str, ...]


SETUP_CHECKS_PASS = PredicateSpec[AdoptionChecks](
    lambda facts: (
        facts.node_count > 0
        and not facts.issues
        and bool(facts.statuses)
        and all(status == "current" for status in facts.statuses)
    ),
    name="adoption.setup_checks_pass",
)
