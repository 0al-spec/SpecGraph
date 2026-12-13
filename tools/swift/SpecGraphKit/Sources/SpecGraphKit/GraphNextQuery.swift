public enum GraphNextQuery {
    public static func observe(_ snapshot: GraphSnapshot) -> GraphObservation {
        let index = Dictionary(uniqueKeysWithValues: snapshot.nodes.map { ($0.id, $0) })
        let refactor = snapshot.queue.flatMap { selectRefactor(from: $0, index: index) }
        let selected = refactor.map { (id: $0.queueSignal.specID, mode: $0.selectionMode) }
            ?? select(from: snapshot.nodes, index: index, activeHandoffs: snapshot.queue?.activeHandoffs ?? [])

        let pendingGates: [GraphObservation.PendingGate] = snapshot.nodes
            .compactMap { node in node.gateState.pendingPriority.map { (node: node, priority: $0) } }
            .sorted { precedes($0.node, rank: $0.priority, $1.node, rank: $1.priority) }
            .map { .init(specID: $0.node.id, gateState: $0.node.gateState) }

        var missingDependencies: [String: [String]] = [:]
        var missingInputs: [String: [String]] = [:]
        for node in snapshot.nodes {
            let unresolved = Set(node.dependsOn.filter { index[$0] == nil })
            let unavailable = Set(node.inputs).subtracting(snapshot.availableInputs)
            if !unresolved.isEmpty { missingDependencies[node.id] = unresolved.sorted(by: idPrecedes) }
            if !unavailable.isEmpty { missingInputs[node.id] = unavailable.sorted(by: idPrecedes) }
        }
        return GraphObservation(
            selectedID: selected?.id,
            selectedWorkItemID: refactor?.id,
            selectionMode: selected?.mode,
            pendingGates: pendingGates,
            missingDependencies: missingDependencies,
            missingInputs: missingInputs
        )
    }

    private static func selectRefactor(from queue: GraphWorkQueue, index: [String: GraphNode]) -> GraphRefactorItem? {
        // Python compares exact code points, including for canonically equivalent signals.
        let activeProposals = Dictionary(grouping: queue.proposals.filter(\.isActiveProposal), by: \.specID)
            .mapValues { Set($0.map { Array($0.signal.utf8) }) }
        let candidates = queue.refactors.compactMap { item -> (GraphRefactorItem, GraphNode, Int, Int)? in
            let signal = item.queueSignal
            guard let node = index[signal.specID] else { return nil }
            let context = GraphRefactorSelectionContext(
                item: item,
                node: node,
                hasMatchingActiveProposal: activeProposals[node.id]?.contains(Array(signal.signal.utf8)) == true,
                subtreeShapeSignals: queue.policy.subtreeShapeSignals
            )
            guard isDirectRefactor(context) else { return nil }
            return (item, node, queue.policy.refactorSignalPriority[item.priorityKey] ?? 9,
                    transitiveDependencyCount(node, index: index))
        }
        return candidates.min { left, right in
            let (leftItem, leftNode, leftPriority, leftDepth) = left
            let (rightItem, rightNode, rightPriority, rightDepth) = right
            if leftPriority != rightPriority { return leftPriority < rightPriority }
            if leftNode.id != rightNode.id { return precedes(leftNode, rank: leftDepth, rightNode, rank: rightDepth) }
            return idPrecedes(leftItem.id, rightItem.id)
        }?.0
    }

    private static func isDirectRefactor(_ context: GraphRefactorSelectionContext) -> Swift.Bool {
        let specification = DirectGraphRefactorSpecification()
        return specification.isSatisfiedBy(context)
    }

    private static func select(
        from nodes: [GraphNode], index: [String: GraphNode], activeHandoffs: Set<String>
    ) -> (id: String, mode: GraphObservation.SelectionMode)? {
        var candidates: [GraphObservation.SelectionMode: [GraphNode]] = [:]
        var counts: [String: Int] = [:]
        for node in nodes {
            for dependencyID in node.dependsOn {
                counts[dependencyID, default: 0] += 1
            }
            let context = GraphSelectionContext(
                node: node,
                dependencyStatuses: node.dependsOn.map { index[$0]?.status },
                hasActiveHandoff: activeHandoffs.contains(node.id)
            )
            if let mode = selectionMode(for: context) {
                candidates[mode, default: []].append(node)
            }
        }

        let dependencyCount = { (node: GraphNode) in transitiveDependencyCount(node, index: index) }
        if let node = first(candidates[.ancestorReconcile] ?? [], rankedBy: dependencyCount) {
            return (node.id, .ancestorReconcile)
        }
        if let node = first(candidates[.defaultRefine] ?? [], rankedBy: { counts[$0.id, default: 0] }) {
            return (node.id, .defaultRefine)
        }
        return first(candidates[.linkedContinuation] ?? [], rankedBy: dependencyCount)
            .map { ($0.id, .linkedContinuation) }
    }

    private static func selectionMode(for context: GraphSelectionContext) -> GraphObservation.SelectionMode? {
        let ancestor = AncestorReconciliationSpecification()
        if ancestor.isSatisfiedBy(context) { return .ancestorReconcile }
        let refinement = DefaultRefinementSpecification()
        if refinement.isSatisfiedBy(context) { return .defaultRefine }
        let continuation = LinkedContinuationSpecification()
        return continuation.isSatisfiedBy(context) ? .linkedContinuation : nil
    }

    private static func first(_ nodes: [GraphNode], rankedBy rank: (GraphNode) -> Int) -> GraphNode? {
        nodes.map { (node: $0, rank: rank($0)) }
            .min { precedes($0.node, rank: $0.rank, $1.node, rank: $1.rank) }?.node
    }

    private static func precedes(_ left: GraphNode, rank leftRank: Int, _ right: GraphNode, rank rightRank: Int) -> Bool {
        if leftRank != rightRank { return leftRank < rightRank }
        if left.maturity != right.maturity { return left.maturity < right.maturity }
        return idPrecedes(left.id, right.id)
    }

    private static func idPrecedes(_ left: String, _ right: String) -> Bool {
        left.utf8.lexicographicallyPrecedes(right.utf8)
    }

    private static func transitiveDependencyCount(_ node: GraphNode, index: [String: GraphNode]) -> Int {
        var pending = node.dependsOn
        var visited: Set<String> = []
        while let id = pending.popLast() {
            if visited.insert(id).inserted, let dependency = index[id] {
                pending.append(contentsOf: dependency.dependsOn)
            }
        }
        return visited.count
    }
}
