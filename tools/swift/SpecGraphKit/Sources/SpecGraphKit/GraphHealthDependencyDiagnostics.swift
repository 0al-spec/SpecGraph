public enum GraphHealthDependencyDiagnostics {
    /// Report absent dependency targets in their declared order, including any repeats.
    /// Historical nodes still resolve in the canonical index.
    public static func missingTargets(
        for node: GraphHealthTopology.Node, among nodes: [GraphHealthTopology.Node]
    ) -> [String] {
        let ids = nodes.lazy.map { $0.id.pythonTrimmed }.filter { !$0.isEmpty }
        let targetExists = CanonicalDependencyTargetSpecification(
            nodeIDs: Set(ids.map(ExactGraphKey.init))
        )
        return (node.dependsOn ?? []).filter { !targetExists.isSatisfiedBy(ExactGraphKey($0)) }
    }
}
