import SpecificationCore

struct DirectGraphRefactorSpecification: Specification {
    func isSatisfiedBy(_ candidate: GraphRefactorSelectionContext) -> Swift.Bool {
        candidate.item.workItemType == "graph_refactor"
            && candidate.item.queueSignal.isActiveRefactor
            && candidate.node.gateState.pendingPriority == nil
            && !candidate.hasMatchingActiveProposal
            && candidate.item.queueSignal.signal != "retrospective_refactor_candidate"
            && !candidate.subtreeShapeSignals.contains(candidate.item.queueSignal.signal)
    }
}
