import SpecificationCore

struct AncestorReconciliationSpecification: Specification {
    func isSatisfiedBy(_ candidate: GraphSelectionContext) -> Swift.Bool {
        candidate.node.status == .specified
            && !candidate.isGateBlocking
            && !candidate.dependencyStatuses.isEmpty
            && candidate.dependencyStatuses.allSatisfy { $0 != nil }
    }
}
