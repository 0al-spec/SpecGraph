"""Generate the Python graph-health corpus from this checkout's canonical graph."""

import json
import sys

from supervisor import (
    inspect_canonical_graph_health,
    load_specs,
    presence_state,
    relation_ids,
)

TOPOLOGY_FIELDS = (
    "source_spec_id",
    "source_title",
    "diagnostic_outcome",
    "subtree_spec_ids",
    "historical_descendant_ids",
)


def main() -> None:
    specs = load_specs()
    nodes = []
    cases = []
    for spec in specs:
        kind = str(spec.data.get("kind", ""))
        refines = spec.data.get("refines")
        nodes.append(
            {
                "id": spec.id,
                "title": spec.title,
                "kind": kind,
                "depends_on": spec.depends_on,
                "refines": [str(item) for item in refines] if isinstance(refines, list) else [],
                "supersedes": relation_ids(spec.data, "supersedes"),
                "superseded_by": relation_ids(spec.data, "superseded_by"),
                "presence_state": presence_state(spec.data),
                "gate_state": spec.gate_state,
                "last_outcome": str(spec.data.get("last_outcome", "")),
            }
        )
        if spec.id and kind.strip() == "spec":
            report = inspect_canonical_graph_health(node=spec, specs=specs)
            missing_targets = next(
                (
                    observation["details"]
                    for observation in report["graph_health"]["observations"]
                    if observation["kind"] == "missing_dependency_target"
                ),
                [],
            )
            cases.append(
                {
                    "target": spec.id,
                    "expected": {key: report[key] for key in TOPOLOGY_FIELDS},
                    "missing_dependency_target_ids": missing_targets,
                }
            )
    if not cases:
        raise SystemExit("Expected canonical spec targets. Run from the checkout root.")
    json.dump({"nodes": nodes, "cases": cases}, sys.stdout, ensure_ascii=True)
    print(
        f"Generated graph-health replay for {len(cases)} specs ({len(nodes)} nodes)",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
