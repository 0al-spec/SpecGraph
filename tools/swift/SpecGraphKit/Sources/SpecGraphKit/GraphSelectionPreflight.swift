public enum GraphSelectionPreflight {
    public struct DependencyCycle: Error, Encodable {
        public let error = "dependency_cycle"
        public let cycles: [[String]]
    }

    public static func observe(_ snapshot: GraphSnapshot) throws -> GraphObservation {
        let context = GraphSelectionPreviewContext(dependencyCycles: DependencyCycles.find(in: snapshot.nodes))
        if canPreview(context) {
            return GraphNextQuery.observe(snapshot)
        }
        throw DependencyCycle(cycles: context.dependencyCycles)
    }

    private static func canPreview(_ context: GraphSelectionPreviewContext) -> Swift.Bool {
        let eligibility = GraphSelectionPreviewEligibilitySpecification()
        return eligibility.isSatisfiedBy(context)
    }
}
