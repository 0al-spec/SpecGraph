import SpecificationCore

struct CanonicalDependencyTargetSpecification: Specification {
    let nodeIDs: Set<ExactGraphKey>

    func isSatisfiedBy(_ candidate: ExactGraphKey) -> Swift.Bool {
        nodeIDs.contains(candidate)
    }
}
