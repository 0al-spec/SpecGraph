"""RFC 0246: compare one explicit call obligation with a provider report."""

from dataclasses import dataclass

from specification_core import FirstMatch, PredicateSpec


@dataclass(frozen=True)
class Call:
    actor: str
    call_site: str
    effect: str


@dataclass(frozen=True)
class ObservationFacts:
    expected: Call
    observed: Call
    operation_id: str
    source: str
    witness_operation_id: str
    witness_effect: str
    witness_source: str


SCENARIO_OBSERVATION_SPEC: FirstMatch[ObservationFacts, str | None] = FirstMatch.with_fallback(
    (
        (
            PredicateSpec(lambda f: f.expected.actor != f.observed.actor, name="scenario.actor"),
            "actor_mismatch",
        ),
        (
            PredicateSpec(
                lambda f: f.expected.call_site != f.observed.call_site, name="scenario.call_site"
            ),
            "call_site_mismatch",
        ),
        (
            PredicateSpec(lambda f: f.expected.effect != f.observed.effect, name="scenario.effect"),
            "effect_mismatch",
        ),
        (
            PredicateSpec(
                lambda f: f.operation_id != f.witness_operation_id, name="scenario.same_operation"
            ),
            "witness_operation_mismatch",
        ),
        (
            PredicateSpec(
                lambda f: f.observed.effect != f.witness_effect, name="scenario.witness_effect"
            ),
            "witness_effect_mismatch",
        ),
        (
            PredicateSpec(lambda f: f.source == f.witness_source, name="scenario.reused_source"),
            "witness_source_reused",
        ),
    ),
    None,
    name="scenario.first_observation_gap",
)
