public enum GraphNextQuery {
    public static func observe(_ snapshot: GraphSnapshot) -> GraphObservation {
        let index = Dictionary(uniqueKeysWithValues: snapshot.nodes.map { (ExactGraphKey($0.id), $0) })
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
            let unresolved = Set(node.dependsOn.map(ExactGraphKey.init).filter { index[$0] == nil })
            let unavailable = Set(node.inputs.map(ExactGraphKey.init)).subtracting(snapshot.availableInputs)
            if !unresolved.isEmpty { missingDependencies[node.id] = unresolved.map(\.value).sorted(by: idPrecedes) }
            if !unavailable.isEmpty { missingInputs[node.id] = unavailable.map(\.value).sorted(by: idPrecedes) }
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

    private static func selectRefactor(from queue: GraphWorkQueue, index: [ExactGraphKey: GraphNode]) -> GraphRefactorItem? {
        // Python compares exact code points, including for canonically equivalent signals.
        let activeProposals = Dictionary(grouping: queue.proposals.filter(\.isActiveProposal)) { ExactGraphKey($0.specID) }
            .mapValues { Set($0.map { ExactGraphKey($0.signal) }) }
        let candidates = queue.refactors.compactMap { item -> (GraphRefactorItem, GraphNode, Int, Int)? in
            let signal = item.queueSignal
            let target = ExactGraphKey(signal.specID)
            guard let node = index[target] else { return nil }
            let context = GraphRefactorSelectionContext(
                item: item,
                node: node,
                hasMatchingActiveProposal: activeProposals[target]?.contains(ExactGraphKey(signal.signal)) == true,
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
            if !leftNode.id.utf8.elementsEqual(rightNode.id.utf8) { return precedes(leftNode, rank: leftDepth, rightNode, rank: rightDepth) }
            return idPrecedes(leftItem.id, rightItem.id)
        }?.0
    }

    private static func isDirectRefactor(_ context: GraphRefactorSelectionContext) -> Swift.Bool {
        let specification = DirectGraphRefactorSpecification()
        return specification.isSatisfiedBy(context)
    }

    private static func select(
        from nodes: [GraphNode], index: [ExactGraphKey: GraphNode], activeHandoffs: Set<ExactGraphKey>
    ) -> (id: String, mode: GraphObservation.SelectionMode)? {
        var candidates: [GraphObservation.SelectionMode: [GraphNode]] = [:]
        var counts: [ExactGraphKey: Int] = [:]
        for node in nodes {
            for dependencyID in node.dependsOn {
                counts[ExactGraphKey(dependencyID), default: 0] += 1
            }
            let context = GraphSelectionContext(
                node: node,
                dependencyStatuses: node.dependsOn.map { index[ExactGraphKey($0)]?.status },
                hasActiveHandoff: activeHandoffs.contains(ExactGraphKey(node.id))
            )
            if let mode = selectionMode(for: context) {
                candidates[mode, default: []].append(node)
            }
        }

        let dependencyCount = { (node: GraphNode) in transitiveDependencyCount(node, index: index) }
        if let node = first(candidates[.ancestorReconcile] ?? [], rankedBy: dependencyCount) {
            return (node.id, .ancestorReconcile)
        }
        if let node = first(candidates[.defaultRefine] ?? [], rankedBy: { counts[ExactGraphKey($0.id), default: 0] }) {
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

    private static func transitiveDependencyCount(_ node: GraphNode, index: [ExactGraphKey: GraphNode]) -> Int {
        var pending = node.dependsOn
        var visited: Set<ExactGraphKey> = []
        while let dependencyID = pending.popLast() {
            let id = ExactGraphKey(dependencyID)
            if visited.insert(id).inserted, let dependency = index[id] {
                pending.append(contentsOf: dependency.dependsOn)
            }
        }
        return visited.count
    }
}
