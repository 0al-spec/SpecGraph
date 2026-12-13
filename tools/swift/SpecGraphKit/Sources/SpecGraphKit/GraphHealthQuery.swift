public enum GraphHealthQuery {
    public struct Request: Decodable {
        let target: String
        let nodes: [GraphHealthTopology.Node]
    }

    public struct Report: Encodable {
        let topology: GraphHealthTopology
        let missingDependencyTargetIDs: [String]

        private enum CodingKeys: String, CodingKey {
            case topology
            case missingDependencyTargetIDs = "missing_dependency_target_ids"
        }
    }

    public static func observe(_ request: Request) throws -> Report {
        let topology = try GraphHealthTopology.inspect(nodes: request.nodes, target: request.target)
        let target = ExactGraphKey(topology.sourceSpecID)
        guard let source = request.nodes.first(where: { ExactGraphKey($0.id.pythonTrimmed) == target }) else {
            throw GraphHealthTopology.InputError.missingTarget
        }
        return Report(
            topology: topology,
            missingDependencyTargetIDs: GraphHealthDependencyDiagnostics.missingTargets(
                for: source, among: request.nodes
            )
        )
    }
}
