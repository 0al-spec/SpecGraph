"""Only observations of the requested, unchanged selection inputs can be returned."""

from dataclasses import dataclass

from specification_core import PredicateSpec


@dataclass(frozen=True, slots=True)
class PreviewFreshness:
    captured: str
    current: str
    expected: str | None


PREVIEW_FRESH_SPEC = PredicateSpec[PreviewFreshness](
    lambda facts: (
        facts.current == facts.captured
        and (facts.expected is None or facts.expected == facts.captured)
    ),
    name="selection_preview.same_inputs",
)
