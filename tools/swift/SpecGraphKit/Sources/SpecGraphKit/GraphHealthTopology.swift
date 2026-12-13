/// The topology and outcome fields from the read-only graph-health report.
/// Its caller supplies an ordered projection of the already loaded graph.
public struct GraphHealthTopology: Codable, Equatable, Sendable {
    public struct Node: Decodable, Sendable {
        let id: String
        let title: String
        let kind: String
        let dependsOn: [String]?
        let refines: [String]?
        let supersedes: [String]?
        let supersededBy: [String]?
        let presenceState: String?
        let gateState: String?
        let lastOutcome: String?

        private enum CodingKeys: String, CodingKey {
            case id, title, kind, refines, supersedes
            case dependsOn = "depends_on"
            case supersededBy = "superseded_by"
            case presenceState = "presence_state"
            case gateState = "gate_state"
            case lastOutcome = "last_outcome"
        }

        fileprivate var historicallyMarked: Bool {
            switch presenceState?.pythonTrimmed.lowercased() {
            case "active": return false
            case "historical", "historical_lineage_only": return true
            default: return supersededBy?.contains { !$0.pythonTrimmed.isEmpty } ?? false
            }
        }

        fileprivate var outcome: String {
            if let outcome = lastOutcome?.pythonTrimmed, !outcome.isEmpty { return outcome }
            switch gateState?.pythonTrimmed {
            case "split_required": return "split_required"
            case "blocked": return "blocked"
            case "retry_pending": return "retry"
            default: return "done"
            }
        }
    }

    public enum InputError: String, Error, Sendable {
        case missingTarget = "missing_target"
        case targetNotSpec = "target_not_spec"
        case duplicateNodeID = "duplicate_node_id"
    }

    public let sourceSpecID: String
    public let sourceTitle: String
    public let diagnosticOutcome: String
    public let subtreeSpecIDs: [String]
    public let historicalDescendantIDs: [String]

    private enum CodingKeys: String, CodingKey {
        case sourceSpecID = "source_spec_id"
        case sourceTitle = "source_title"
        case diagnosticOutcome = "diagnostic_outcome"
        case subtreeSpecIDs = "subtree_spec_ids"
        case historicalDescendantIDs = "historical_descendant_ids"
    }

    /// Project ordered, normalized string fields. Duplicate IDs are outside this pilot's input.
    public static func inspect(nodes: [Node], target: String) throws -> Self {
        var byID: [ExactGraphKey: Node] = [:]
        var children: [ExactGraphKey: [ExactGraphKey]] = [:]
        var excluded = Set<ExactGraphKey>()
        for node in nodes {
            let id = ExactGraphKey(node.id.pythonTrimmed)
            if !id.value.isEmpty {
                if byID.updateValue(node, forKey: id) != nil { throw InputError.duplicateNodeID }
                for parent in Set((node.refines ?? []).map({ ExactGraphKey($0.pythonTrimmed) })) {
                    children[parent, default: []].append(id)
                }
                if node.historicallyMarked { excluded.insert(id) }
            }
            excluded.formUnion((node.supersedes ?? []).map { ExactGraphKey($0.pythonTrimmed) })
        }
        let root = ExactGraphKey(target.pythonTrimmed)
        guard let node = byID[root] else { throw InputError.missingTarget }
        guard node.kind.pythonTrimmed == "spec" else { throw InputError.targetNotSpec }

        let active = descendants(from: root, children: children, excluding: excluded)
        let activeIDs = Set(active)
        let historical = descendants(from: root, children: children, excluding: [])
            .filter { !activeIDs.contains($0) }
        return Self(
            sourceSpecID: root.value,
            sourceTitle: node.title.pythonTrimmed,
            diagnosticOutcome: node.outcome,
            subtreeSpecIDs: active.map(\.value),
            historicalDescendantIDs: historical.map(\.value)
        )
    }

    private static func descendants(
        from root: ExactGraphKey, children: [ExactGraphKey: [ExactGraphKey]],
        excluding excluded: Set<ExactGraphKey>
    ) -> [ExactGraphKey] {
        var pending = [root]
        var seen = Set<ExactGraphKey>()
        var ordered: [ExactGraphKey] = []
        while let node = pending.popLast() {
            guard seen.insert(node).inserted else { continue }
            ordered.append(node)
            pending.append(contentsOf: (children[node] ?? []).reversed().filter { !excluded.contains($0) })
        }
        return ordered
    }
}
