# ``SpecGraph``

SpecGraph makes product intent executable. People and AI agents share a graph
that connects the author’s goals to requirements, code and observed outcomes.

## Overview

Start with a quotation in SpecDraft. Agree on observable acceptance criteria
before handing a specification to a coding agent through Supervisor. For a
configured verification run, follow the feature's implementation and test
bindings to the recorded outcome. Review the saved observation, the availability
of its underlying inputs and evidence admission separately.

The README.md walkthrough shows why a passing test can leave a product
question unanswered. Start with <doc:SpecDraftDistribution> for a local sketch
or <doc:NativeRuntime> for a product workspace.

The runtime implementation remains in the Python tooling under `tools/`. This
DocC catalog is the hosted technical documentation surface for operators and
downstream consumers.

Repository methodology is contract-first: preserve documented CLI behavior,
artifact shapes, viewer surfaces, and Makefile targets while extracting clearer
package boundaries behind stable façades. `AGENTS.md` and `CONTRIBUTING.md`
define the source-of-truth engineering method, code style, and review heuristics
for artifact readiness, producer lifecycle states, and gate behavior. New
supervisor package code under `src/specgraph/supervisor/` is guarded by the
`architecture-style` gate, while `architecture-metrics` provides report-only
code-shape and EO-inspired trend metrics. The long-running supervisor refactor
roadmap is tracked in `docs/supervisor_refactor_roadmap.md` as engineering
governance rather than a SpecGraph semantic specification.

Proposal 0236 describes a constitutional amendment for human approval. Before
implementation or implementation pilots, the specification graph would need
to cover the agreed product scope. Each branch would end at a leaf with defined
behavior and explicit acceptance criteria. A decision in an ancestor or
dependency that can change a leaf must be resolved before it is ready.

The proposal calls for implementing leaves first, then composing their modules
to satisfy the parent specifications. Each project's specifications define its
module boundaries, interfaces, and dependencies. The repository's
`CONSTITUTION.md` is the authority for the adopted rule.

The lifecycle pilot also has a versioned state-classification contract. Its PR
report checks import direction and cycles, identifies unclassified lifecycle
modules, and measures branch structure in declared state classifiers, including
`PredicateSpec` lambdas. The approval decision is an operator action; the
classifier projects resulting evidence into lifecycle state. Artifact
producers create the evidence, and publication validation has a separate
responsibility. Repeated selector matches are review candidates, not automatic
failures; the AST branch-point proxy is not C901 or Cognitive Complexity.

The `LAC007` rule fails the gate when it finds literal reads of
policy-protected raw context inputs by sibling state classifiers. It excludes
the input's classifier module, report adapters, and modules with other roles.
Classifier modules use the first positional `PredicateSpec` argument as the
context predicate, and function parameters annotated `LifecycleStateContext`
are also context roots. The gate follows simple local aliases and direct calls
to named helpers in the same module when a context name is passed positionally
or by keyword. Computed artifact names, indirect or cross-module helper calls,
starred arguments, attribute dispatch, returned callables, and nested lambda
bodies, including immediately invoked nested lambdas, are outside its syntax
scope. A finding blocks the gate for the declared input boundary, but does not
prove that the read duplicates the classifier's semantics.

The ontology decision-state counts pilot centralizes three exact counting
predicates in `ontology_decision_state_spec.py`, with no approval or import
authority. CLI behavior and report fields are preserved. The conventional
extraction control gives the same local complexity reduction; SpecificationCore
additionally gives the predicates explicit names. The source experiment at
`docs/experiments/ontology_decision_counts.md` records the behavior matrix,
pinned benchmark tools, absolute clone counts, and change-footprint limits.

The controlled exercise in `docs/experiments/ontology_decision_change.md` uses
isolated source copies and a synthetic count alias. Both ordinary extraction and
SpecificationCore reduce the criterion's edit surface to one file; all three
counting consumers still change behavior. Refactoring experiments report edit
surface and behavioral impact scope separately and distinguish criterion-only
exercises from end-to-end taxonomy or schema changes. The application taxonomy
remains unchanged; the curated measurement includes digests and a missed-edit probe.

For SpecificationCore refactoring pilots, each newly introduced policy
specification lives in its own source module. Shared or substantial typed
decision context belongs in a separate context module so the policy boundary
and import direction stay visible in review.

The current public surfaces are:

- a GitHub Pages technical root;
- generated static artifacts for read-only consumers;
- proposal and runtime-evidence documentation under `docs/`;
- product landing content on the specgraph.tech static host.

Product landing and technical documentation are separate publication surfaces.
The specgraph.tech static host owns product-facing landing content. GitHub Pages
owns generated technical documentation and public artifact entrypoints.

## Source Documents

The canonical source files remain in the repository:

- `README.md`
- `CONTRIBUTING.md`
- `AGENTS.md`
- `docs/static_artifact_publish.md`
- `docs/supervisor_refactor_roadmap.md`
- `docs/product_workspace_graph_versioning_roadmap.md`
- `docs/product_workspace_stable_mode_guide.md`
- `docs/proposals/*.md`
- `tools/README.md`

## Topics

### Start Here

- <doc:GettingStarted>
- <doc:ArtifactPublishing>
- <doc:PublicationDeliveryPilot>
- <doc:PublicationTraceLinks>
- <doc:EvidenceProvider>
- <doc:ExecutorAdapterGateway>
- <doc:OntologyCAdapterReport>
- <doc:ProposalsAndRuntime>
- <doc:MechanicalSpecificationAuthoring>
- <doc:VerificationWorkflow>
- <doc:TraceabilityEvidenceProviders>
- <doc:ImplementationContractPack>
- <doc:ProductWorkspacePilots>
- <doc:ConversationNotes>
- <doc:SpecDraft>
- <doc:SpecDraftDistribution>
- <doc:NativeRuntime>

### Proposed composition comparison

- <doc:CompositionObservation>

### Proposed scenario contract

- <doc:BDDScenarioContract>

### Proposed live authoring

- <doc:SpecDraftLivePreview>

### Proposed Project Ontology Context

- <doc:VerifiedProjectOntologyContext>
- <doc:MetaDomainApplicability>
