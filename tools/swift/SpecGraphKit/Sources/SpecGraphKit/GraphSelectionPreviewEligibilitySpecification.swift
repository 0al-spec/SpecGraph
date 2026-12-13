import SpecificationCore

struct GraphSelectionPreviewContext {
    let dependencyCycles: [[String]]
}

struct GraphSelectionPreviewEligibilitySpecification: Specification {
    func isSatisfiedBy(_ candidate: GraphSelectionPreviewContext) -> Swift.Bool {
        candidate.dependencyCycles.isEmpty
    }
}
