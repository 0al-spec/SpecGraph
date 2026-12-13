struct GraphRefactorSelectionContext {
    let item: GraphRefactorItem
    let node: GraphNode
    let hasMatchingActiveProposal: Bool
    let subtreeShapeSignals: Set<String>
}
