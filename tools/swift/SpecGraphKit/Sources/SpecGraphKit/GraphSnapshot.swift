public struct GraphSnapshot: Decodable, Sendable {
    public enum ValidationError: String, Error {
        case unsupportedVersion = "unsupported_schema_version"
        case nonemptyQueue = "nonempty_queue"
        case emptyGraph = "empty_graph"
        case duplicateNodeID = "duplicate_node_id"
    }

    let nodes: [GraphNode]
    let availableInputs: Set<ExactGraphKey>
    let queue: GraphWorkQueue?

    private enum CodingKeys: String, CodingKey {
        case schemaVersion = "schema_version"
        case refactorQueue = "refactor_queue"
        case proposalQueue = "proposal_queue"
        case queuePolicy = "queue_policy"
        case availableInputs = "available_inputs"
        case nodes
    }

    public init(from decoder: Decoder) throws {
        let container = try decoder.snapshotContainer(keyedBy: CodingKeys.self)
        switch try container.decode(Int.self, forKey: .schemaVersion) {
        case 1:
            guard !container.contains(.queuePolicy) else {
                throw DecodingError.dataCorruptedError(
                    forKey: .queuePolicy, in: container, debugDescription: "Unknown snapshot key"
                )
            }
            let refactors = try container.nestedUnkeyedContainer(forKey: .refactorQueue)
            let proposals = try container.nestedUnkeyedContainer(forKey: .proposalQueue)
            guard refactors.isAtEnd, proposals.isAtEnd else { throw ValidationError.nonemptyQueue }
            queue = nil
        case 2:
            let refactors = try container.decode([GraphRefactorItem].self, forKey: .refactorQueue)
            guard Set(refactors.map({ ExactGraphKey($0.id) })).count == refactors.count else {
                throw DecodingError.dataCorruptedError(
                    forKey: .refactorQueue, in: container, debugDescription: "Duplicate refactor ID"
                )
            }
            queue = try GraphWorkQueue(
                refactors: refactors,
                proposals: container.decode([GraphQueueSignal].self, forKey: .proposalQueue),
                policy: container.decode(GraphQueuePolicy.self, forKey: .queuePolicy)
            )
        default:
            throw ValidationError.unsupportedVersion
        }

        let inputs = try container.decode([String].self, forKey: .availableInputs)
        availableInputs = Set(inputs.map(ExactGraphKey.init))
        nodes = try container.decode([GraphNode].self, forKey: .nodes)
        guard !nodes.isEmpty else { throw ValidationError.emptyGraph }
        // The public report uses String keys. Reject ambiguous declarations before indexing.
        guard Set(nodes.map(\.id)).count == nodes.count else { throw ValidationError.duplicateNodeID }
    }
}

struct GraphNode: Decodable, Sendable {
    enum Status: String, Sendable {
        case outlined, specified, linked, reviewed, frozen, otherCanonical

        var isReadyDependency: Bool { self == .reviewed || self == .frozen }
    }

    let id: String
    let status: Status
    let gateState: GraphGateState
    let maturity: Double
    let dependsOn: [String]
    let inputs: [String]
    let lastOutcome: String
    let lastGateDecision: String
    let lastGateAt: Int64?
    let lastRunAt: Int64?

    private enum CodingKeys: String, CodingKey {
        case id, status, maturity, inputs
        case gateState = "gate_state"
        case dependsOn = "depends_on"
        case lastOutcome = "last_outcome"
        case lastGateDecision = "last_gate_decision"
        case lastGateAt = "last_gate_at_us"
        case lastRunAt = "last_run_at_us"
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.snapshotContainer(keyedBy: CodingKeys.self)
        id = try container.decode(String.self, forKey: .id)
        guard !id.isEmpty else {
            throw DecodingError.dataCorruptedError(forKey: .id, in: container, debugDescription: "Empty node ID")
        }
        let statusName = try container.decode(String.self, forKey: .status)
        guard CanonicalStatusVocabularySpecification().isSatisfiedBy(statusName) else {
            throw DecodingError.dataCorruptedError(forKey: .status, in: container, debugDescription: "Unknown status")
        }
        status = Status(rawValue: statusName) ?? .otherCanonical
        gateState = try container.decode(GraphGateState.self, forKey: .gateState)
        maturity = try container.decode(Double.self, forKey: .maturity)
        guard maturity.isFinite else {
            throw DecodingError.dataCorruptedError(forKey: .maturity, in: container, debugDescription: "Nonfinite maturity")
        }
        dependsOn = try container.decode([String].self, forKey: .dependsOn)
        inputs = try container.decode([String].self, forKey: .inputs)
        lastOutcome = try container.decode(String.self, forKey: .lastOutcome)
        lastGateDecision = try container.decode(String.self, forKey: .lastGateDecision)
        lastGateAt = try container.decodeIfPresent(Int64.self, forKey: .lastGateAt)
        lastRunAt = try container.decodeIfPresent(Int64.self, forKey: .lastRunAt)
    }
}

public enum GraphGateState: String, Codable, Sendable {
    case none, blocked, redirected, escalated
    case retryPending = "retry_pending"
    case reviewPending = "review_pending"
    case splitRequired = "split_required"

    // tools/supervisor_policy.json selection_priorities.gate_action_priority
    var pendingPriority: Int? {
        switch self {
        case .reviewPending: return 0
        case .splitRequired: return 1
        case .blocked: return 2
        case .redirected: return 3
        case .escalated: return 4
        case .none, .retryPending: return nil
        }
    }
}

// A typed keyed container alone hides unknown fields.
private struct SnapshotKey: CodingKey {
    let stringValue: String
    var intValue: Int? { nil }

    init(stringValue: String) { self.stringValue = stringValue }
    init?(intValue: Int) { return nil }
}

extension Decoder {
    func snapshotContainer<Key: CodingKey>(keyedBy keys: Key.Type) throws -> KeyedDecodingContainer<Key> {
        let untyped = try container(keyedBy: SnapshotKey.self)
        for key in untyped.allKeys where Key(stringValue: key.stringValue) == nil {
            throw DecodingError.dataCorruptedError(forKey: key, in: untyped, debugDescription: "Unknown snapshot key")
        }
        return try container(keyedBy: keys)
    }
}
