import SpecificationCore

struct LinkedContinuationSpecification: Specification {
    func isSatisfiedBy(_ candidate: GraphSelectionContext) -> Swift.Bool {
        let node = candidate.node
        guard node.status == .linked, !candidate.isGateBlocking else { return false }
        if ["retry", "blocked", "split_required"].contains(trimmed(node.lastOutcome)) {
            return true
        }
        // Fresh approval and maturity 1.0 suppress weak linkage alone.
        // The latent maturity threshold only adds a reason to an already eligible node.
        return !candidate.dependenciesAreReady && node.maturity < 1
            && !hasFreshApproval(node)
    }

    private func hasFreshApproval(_ node: GraphNode) -> Bool {
        guard trimmed(node.lastGateDecision).lowercased() == "approve",
              let gateAt = node.lastGateAt, let runAt = node.lastRunAt else {
            return false
        }
        return gateAt >= runAt
    }

    private func trimmed(_ value: String) -> String {
        let remainder = value.unicodeScalars.drop(while: isPythonWhitespace)
        guard let end = remainder.lastIndex(where: { !isPythonWhitespace($0) }) else { return "" }
        return String(remainder[...end])
    }

    private func isPythonWhitespace(_ scalar: Unicode.Scalar) -> Bool {
        scalar.properties.isWhitespace || (0x1c...0x1f).contains(scalar.value)
    }
}
