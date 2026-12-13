import SpecificationCore

struct LinkedContinuationSpecification: Specification {
    func isSatisfiedBy(_ candidate: GraphSelectionContext) -> Swift.Bool {
        let node = candidate.node
        guard node.status == .linked, !candidate.isGateBlocking, !candidate.hasActiveHandoff else {
            return false
        }
        if ["retry", "blocked", "split_required"].contains(node.lastOutcome.pythonTrimmed) {
            return true
        }
        // Fresh approval and maturity 1.0 suppress weak linkage alone.
        // The latent maturity threshold only adds a reason to an already eligible node.
        return !candidate.dependenciesAreReady && node.maturity < 1
            && !hasFreshApproval(node)
    }

    private func hasFreshApproval(_ node: GraphNode) -> Bool {
        guard node.lastGateDecision.pythonTrimmed.lowercased() == "approve",
              let gateAt = node.lastGateAt, let runAt = node.lastRunAt else {
            return false
        }
        return gateAt >= runAt
    }
}
