import SpecificationCore

struct CanonicalStatusVocabularySpecification: Specification {
    // SG-SPEC-0001 specification.lifecycle.statuses defines this vocabulary.
    private static let statuses: Set<String> = [
        "idea", "stub", "outlined", "specified", "linked", "reviewed", "frozen",
    ]

    func isSatisfiedBy(_ candidate: Swift.String) -> Swift.Bool {
        Self.statuses.contains(candidate)
    }
}
