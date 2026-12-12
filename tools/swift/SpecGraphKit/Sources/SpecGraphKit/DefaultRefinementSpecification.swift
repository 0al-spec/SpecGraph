import SpecificationCore

struct DefaultRefinementSpecification: Specification {
    func isSatisfiedBy(_ candidate: GraphSelectionContext) -> Swift.Bool {
        (candidate.node.status == .outlined || candidate.node.status == .specified)
            && !candidate.isGateBlocking
            && candidate.dependenciesAreReady
    }
}
