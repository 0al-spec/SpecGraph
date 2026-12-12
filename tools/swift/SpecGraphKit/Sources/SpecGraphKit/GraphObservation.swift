public struct GraphObservation: Encodable, Sendable {
    public enum SelectionMode: String, Encodable, Sendable {
        case defaultRefine = "default_refine"
        case ancestorReconcile = "ancestor_reconcile"
        case linkedContinuation = "linked_continuation"
    }

    public struct PendingGate: Encodable, Sendable {
        public let specID: String
        public let gateState: GraphGateState

        private enum CodingKeys: String, CodingKey {
            case specID = "spec_id"
            case gateState = "gate_state"
        }
    }

    public let selectedID: String?
    public let selectionMode: SelectionMode?
    public let pendingGates: [PendingGate]
    public let missingDependencies: [String: [String]]
    public let missingInputs: [String: [String]]

    private enum CodingKeys: String, CodingKey {
        case selectedID = "selected_id"
        case selectionMode = "selection_mode"
        case pendingGates = "pending_gates"
        case missingDependencies = "missing_dependencies"
        case missingInputs = "missing_inputs"
    }

    public func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(selectedID, forKey: .selectedID)
        try container.encode(selectionMode, forKey: .selectionMode)
        try container.encode(pendingGates, forKey: .pendingGates)
        try container.encode(missingDependencies, forKey: .missingDependencies)
        try container.encode(missingInputs, forKey: .missingInputs)
    }
}
