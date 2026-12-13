struct GraphWorkQueue: Sendable {
    let refactors: [GraphRefactorItem]
    let proposals: [GraphQueueSignal]
    let policy: GraphQueuePolicy

    var activeHandoffs: Set<ExactGraphKey> {
        let signals = policy.subtreeShapeSignals.union(policy.lowerBoundaryHandoffSignals)
        let activeRefactors = refactors.map(\.queueSignal).filter(\.isActiveRefactor)
        let activeProposals = proposals.filter(\.isActiveProposal)
        let handoffs = (activeRefactors + activeProposals).filter { signals.contains($0.signal) }
        return Set(handoffs.map { ExactGraphKey($0.specID) })
    }
}

struct GraphQueuePolicy: Decodable, Sendable {
    let refactorSignalPriority: [String: Int]
    let subtreeShapeSignals: Set<String>
    let lowerBoundaryHandoffSignals: Set<String>

    private enum CodingKeys: String, CodingKey {
        case refactorSignalPriority = "refactor_signal_priority"
        case subtreeShapeSignals = "subtree_shape_signals"
        case lowerBoundaryHandoffSignals = "lower_boundary_handoff_signals"
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.snapshotContainer(keyedBy: CodingKeys.self)
        refactorSignalPriority = try container.decode([String: Int].self, forKey: .refactorSignalPriority)
        subtreeShapeSignals = Set(try container.decode([String].self, forKey: .subtreeShapeSignals))
        lowerBoundaryHandoffSignals = Set(try container.decode([String].self, forKey: .lowerBoundaryHandoffSignals))
    }
}

struct GraphQueueSignal: Decodable, Sendable {
    let specID: String
    let signal: String
    let status: String

    var isActiveRefactor: Bool { status == "proposed" || status == "retry_pending" }

    var isActiveProposal: Bool { ["proposed", "review_pending", "pending_review"].contains(status) }

    private enum CodingKeys: String, CodingKey {
        case specID = "spec_id"
        case signal, status
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.snapshotContainer(keyedBy: CodingKeys.self)
        try self.init(
            specID: container.decodeQueueString(forKey: .specID),
            signal: container.decodeQueueString(forKey: .signal),
            status: container.decodeQueueString(forKey: .status)
        )
    }

    init(specID: String, signal: String, status: String) {
        self.specID = specID
        self.signal = signal
        self.status = status
    }
}

struct GraphRefactorItem: Decodable, Sendable {
    let id: String
    let priorityKey: String
    let queueSignal: GraphQueueSignal
    let workItemType: String
    let refactorKind: String

    var selectionMode: GraphObservation.SelectionMode {
        refactorKind == "split_oversized_spec" ? .splitRefactorProposal : .graphRefactor
    }

    private enum CodingKeys: String, CodingKey {
        case id
        case specID = "spec_id"
        case signal, status
        case workItemType = "work_item_type"
        case refactorKind = "refactor_kind"
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.snapshotContainer(keyedBy: CodingKeys.self)
        id = try container.decodeQueueString(forKey: .id, opaque: true)
        // Supervisor ranks the original spelling but matches proposals after stripping.
        priorityKey = try container.decodeQueueString(forKey: .signal, opaque: true)
        queueSignal = try GraphQueueSignal(
            specID: container.decodeQueueString(forKey: .specID),
            signal: priorityKey.pythonTrimmed,
            status: container.decodeQueueString(forKey: .status)
        )
        workItemType = try container.decodeQueueString(forKey: .workItemType)
        refactorKind = try container.decode(String.self, forKey: .refactorKind).pythonTrimmed
    }
}

private extension KeyedDecodingContainer {
    func decodeQueueString(forKey key: Key, opaque: Bool = false) throws -> String {
        let value = try decode(String.self, forKey: key)
        let trimmed = value.pythonTrimmed
        guard !trimmed.isEmpty else {
            throw DecodingError.dataCorruptedError(forKey: key, in: self, debugDescription: "Blank queue field")
        }
        return opaque ? value : trimmed
    }
}
