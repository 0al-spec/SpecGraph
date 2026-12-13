struct GraphSelectionContext {
    let node: GraphNode
    let dependencyStatuses: [GraphNode.Status?]
    let hasActiveHandoff: Bool

    var isGateBlocking: Bool { node.gateState.pendingPriority != nil }

    var dependenciesAreReady: Bool {
        dependencyStatuses.allSatisfy { $0?.isReadyDependency == true }
    }
}
