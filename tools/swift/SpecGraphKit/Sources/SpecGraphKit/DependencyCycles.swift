enum DependencyCycles {
    private struct Frame {
        let nodeIndex: Int
        var nextDependency = 0
    }

    static func find(in nodes: [GraphNode]) -> [[String]] {
        // Python matches node IDs by exact spelling. Swift Strings compare by canonical equivalence.
        let index = Dictionary(uniqueKeysWithValues: nodes.enumerated().map { (ExactGraphKey($0.element.id), $0.offset) })
        var visited = Array(repeating: false, count: nodes.count)
        var pathPositions = Array<Int?>(repeating: nil, count: nodes.count)
        var path: [Frame] = []
        var cycles: [[String]] = []

        for root in nodes.indices where !visited[root] {
            visited[root] = true
            pathPositions[root] = 0
            path.append(Frame(nodeIndex: root))

            while let frame = path.last {
                let node = nodes[frame.nodeIndex]
                guard frame.nextDependency < node.dependsOn.count else {
                    pathPositions[frame.nodeIndex] = nil
                    path.removeLast()
                    continue
                }
                path[path.count - 1].nextDependency += 1
                let dependencyID = node.dependsOn[frame.nextDependency]
                guard let dependency = index[ExactGraphKey(dependencyID)] else { continue }

                if let start = pathPositions[dependency] {
                    cycles.append(path[start...].map { nodes[$0.nodeIndex].id } + [dependencyID])
                } else if !visited[dependency] {
                    visited[dependency] = true
                    pathPositions[dependency] = path.count
                    path.append(Frame(nodeIndex: dependency))
                }
            }
        }
        return cycles
    }
}
