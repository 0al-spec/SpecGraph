import Foundation
import SpecGraphKit
import XCTest

final class GraphNextQueryTests: XCTestCase {
    func testAncestorPrecedesRefinementAndRanksDistinctTransitiveDependencies() throws {
        let result = try observe([
            node("default", "outlined", maturity: 0),
            node("deep", "specified", maturity: 0, dependencies: ["mid"]),
            node("mid", "linked", dependencies: ["leaf", "absent"]),
            node("leaf", "stub"),
            node("shallow", "specified", maturity: 1, dependencies: ["leaf", "leaf"]),
            node("unresolved", "specified", dependencies: ["absent"]),
        ])

        XCTAssertEqual(result.selectedID, "shallow")
        XCTAssertEqual(result.selectionMode, .ancestorReconcile)
        XCTAssertEqual(result.missingDependencies, ["mid": ["absent"], "unresolved": ["absent"]])
    }

    func testAncestorTraversalToleratesCyclesAndUsesMaturityThenID() throws {
        let result = try observe([
            node("b", "specified", maturity: 0.2, dependencies: ["a"]),
            node("a", "specified", maturity: 0.2, dependencies: ["b"]),
            node("0", "specified", maturity: 0.3, dependencies: ["a"]),
        ])

        XCTAssertEqual(result.selectedID, "a")
        XCTAssertEqual(result.selectionMode, .ancestorReconcile)
    }

    func testPreflightKeepsAcyclicObservationsForBothSnapshotVersions() throws {
        let nodes = [
            node("candidate", "outlined", dependencies: ["left", "right"], inputs: ["unavailable"]),
            node("left", "reviewed", dependencies: ["shared"]),
            node("right", "reviewed", dependencies: ["shared"]),
            node("shared", "frozen", dependencies: ["missing"]),
            node("blocked", "outlined", gate: "blocked"),
        ]
        let documents = [
            snapshot(nodes),
            queueSnapshot(nodes, refactors: [
                refactor("complete", "candidate", signal: "ordinary", status: "completed"),
                refactor("blocked", "blocked", signal: "ordinary"),
                refactor("ready", "left", signal: "ordinary"),
            ]),
        ]
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys]
        for (document, expected) in zip(documents, ["candidate", "left"]) {
            let snapshot = try decode(document)
            let preview = try GraphSelectionPreflight.observe(snapshot)
            XCTAssertEqual(preview.selectedID, expected)
            XCTAssertEqual(preview.pendingGates.map(\.specID), ["blocked"])
            XCTAssertEqual(preview.missingDependencies, ["shared": ["missing"]])
            XCTAssertEqual(preview.missingInputs, ["candidate": ["unavailable"]])
            XCTAssertEqual(try encoder.encode(preview), try encoder.encode(GraphNextQuery.observe(snapshot)))
        }
    }

    func testPreflightReportsDisconnectedCyclePathsInTraversalOrderBeforeQueueSelection() throws {
        let snapshot = try decode(queueSnapshot([
            node("ready", "frozen"),
            node("B", "stub", dependencies: ["missing", "C", "B"]),
            node("C", "stub", dependencies: ["B", "C"]),
            node("A", "stub", dependencies: ["A", "C"]),
        ], refactors: [refactor("ready", "ready", signal: "ordinary")]))

        XCTAssertEqual(GraphNextQuery.observe(snapshot).selectedWorkItemID, "ready")
        XCTAssertThrowsError(try GraphSelectionPreflight.observe(snapshot)) { error in
            let failure = error as? GraphSelectionPreflight.DependencyCycle
            XCTAssertEqual(failure?.cycles, [["B", "C", "B"], ["C", "C"], ["B", "B"], ["A", "A"]])
        }
    }

    func testPreflightMatchesDependencyIDsByExactSpelling() throws {
        let snapshot = try decode(snapshot([
            node("\u{00e9}", "specified", dependencies: ["e\u{0301}"]),
        ]))

        let report = try GraphSelectionPreflight.observe(snapshot)
        XCTAssertNil(report.selectedID)
        XCTAssertNil(report.selectionMode)
        XCTAssertEqual(report.missingDependencies["\u{00e9}"], ["e\u{0301}"])
    }

    func testPreflightHandlesDeepTraversal() throws {
        let depth = 12_000
        let nodes = (0..<depth).map { index in
            node(String(index), "stub", dependencies: [String(min(index + 1, depth - 1))])
        }
        let snapshot = try decode(snapshot(nodes))

        XCTAssertThrowsError(try GraphSelectionPreflight.observe(snapshot)) { error in
            let failure = error as? GraphSelectionPreflight.DependencyCycle
            let lastID = String(depth - 1)
            XCTAssertEqual(failure?.cycles, [[lastID, lastID]])
        }
    }

    func testDefaultUsesReverseDependentsAndReadyStatuses() throws {
        let result = try observe([
            node("A", "outlined", maturity: 0.1),
            node("B", "outlined", gate: "retry_pending", maturity: 0.5, dependencies: ["ready", "frozen"]),
            node("C", "outlined", maturity: 0, dependencies: ["linked"]),
            node("D", "outlined", gate: "blocked", maturity: 0),
            node("ready", "reviewed"),
            node("frozen", "frozen"),
            node("linked", "linked"),
            node("other", "stub", dependencies: ["A"]),
        ])

        XCTAssertEqual(result.selectedID, "B")
        XCTAssertEqual(result.selectionMode, .defaultRefine)
        XCTAssertEqual(result.pendingGates.map(\.specID), ["D"])
    }

    func testFreshApprovalAndMaturitySuppressOnlyWeakLinkage() throws {
        let result = try observe([
            node("fresh", "linked", maturity: 0, dependencies: ["lost"],
                 decision: " APPROVE ", gateAt: 10, runAt: 10),
            node("mature", "linked", maturity: 1, dependencies: ["lost"]),
            node("unpressured", "linked", maturity: 0),
            node("stalled", "linked", maturity: 1, dependencies: ["lost"],
                 outcome: " \tretry ", decision: "approve", gateAt: 11, runAt: 4),
        ])

        XCTAssertEqual(result.selectedID, "stalled")
        XCTAssertEqual(result.selectionMode, .linkedContinuation)
    }

    func testStaleApprovalAndMissingTimestampsAllowWeakLinkedContinuation() throws {
        let result = try observe([
            node("stale", "linked", maturity: 0.2, dependencies: ["lost"],
                 decision: "approve", gateAt: 10, runAt: 11),
            node("noRun", "linked", maturity: 0.1, dependencies: ["lost"],
                 decision: "approve", gateAt: 10),
        ])

        XCTAssertEqual(result.selectedID, "noRun")
        XCTAssertEqual(result.selectionMode, .linkedContinuation)
    }

    func testGateOrderAndGapsAreIndependentOfSelection() throws {
        let result = try observe([
            node("select", "outlined", inputs: ["two", "available", "one", "two"]),
            node("escalated", "stub", gate: "escalated", maturity: 0, dependencies: ["z", "a", "z"]),
            node("blocked", "outlined", gate: "blocked", maturity: 0),
            node("redirected", "specified", gate: "redirected", maturity: 0),
            node("split", "outlined", gate: "split_required", maturity: 0.4),
            node("reviewZ", "outlined", gate: "review_pending", maturity: 0.8),
            node("reviewB", "outlined", gate: "review_pending", maturity: 0.1),
            node("reviewA", "reviewed", gate: "review_pending", maturity: 0.1),
        ], available: ["available"])

        XCTAssertEqual(result.selectedID, "select")
        XCTAssertEqual(result.pendingGates.map(\.specID), [
            "reviewA", "reviewB", "reviewZ", "split", "blocked", "redirected", "escalated",
        ])
        XCTAssertEqual(result.missingDependencies, ["escalated": ["a", "z"]])
        XCTAssertEqual(result.missingInputs, ["select": ["one", "two"]])
    }

    func testNoCandidateEncodesNullsAndEmptyCollections() throws {
        let observation = try observe([node("idea", "idea"), node("done", "frozen")])
        let encoded = try JSONEncoder().encode(observation)
        let output = try XCTUnwrap(JSONSerialization.jsonObject(with: encoded) as? [String: Any])
        XCTAssertTrue(output["selected_id"] is NSNull)
        XCTAssertTrue(output["selection_mode"] is NSNull)
        XCTAssertNil(output["selected_work_item_id"])
        XCTAssertEqual(output["pending_gates"] as? [String], [])
        XCTAssertEqual(output["missing_dependencies"] as? [String: [String]], [:])
        XCTAssertEqual(output["missing_inputs"] as? [String: [String]], [:])
    }

    func testInvalidSchemaGraphAndQueuesAreRejected() {
        let valid = node("candidate", "specified")
        let cases: [(String, Any, GraphSnapshot.ValidationError)] = [
            ("schema_version", 3, .unsupportedVersion),
            ("nodes", [[String: Any]](), .emptyGraph),
            ("nodes", [valid, valid], .duplicateNodeID),
            ("refactor_queue", [1], .nonemptyQueue),
            ("proposal_queue", [["anything": "unsupported"]], .nonemptyQueue),
        ]
        for (key, value, expected) in cases {
            var document = snapshot([valid])
            document[key] = value
            XCTAssertThrowsError(try decode(document), key) {
                XCTAssertEqual($0 as? GraphSnapshot.ValidationError, expected)
            }
        }
    }

    func testMalformedNodeFactsAndUnknownKeysAreRejected() {
        let cases: [(String, Any?)] = [
            ("buffer", "unexpected"),
            ("id", ""),
            ("status", "draft"),
            ("gate_state", "queued"),
            ("maturity", true),
            ("depends_on", [true]),
            ("inputs", nil),
            ("last_outcome", nil),
            ("last_gate_decision", 1),
            ("last_gate_at_us", 0.5),
        ]
        for (key, value) in cases {
            var invalid = node("candidate", "specified")
            invalid[key] = value
            XCTAssertThrowsError(try observe([invalid]), key)
        }
    }

    func testDirectRefactorsRankBeforeOrdinarySelectionAndEncodeOpaqueWinner() throws {
        let nodes = [
            node("ordinary", "outlined"), node("A", "frozen", maturity: 0.2),
            node("B", "stub", maturity: 0.2), node("C", "stub", maturity: 0.3),
            node("deep", "stub", maturity: 0, dependencies: ["B", "missing"], inputs: ["absent"]),
            node("gated", "stub", gate: "blocked", maturity: 0),
            node("unranked", "stub", maturity: 0),
        ]
        var document = queueSnapshot(nodes, refactors: [
            refactor("B", "B", signal: "ranked"),
            refactor("C", "C", signal: "ranked"),
            refactor("deep", "deep", signal: "ranked"),
            refactor("gated", "gated", signal: "urgent"),
            refactor("unranked", "unranked", signal: "unknown"),
            refactor("z-later", "A", signal: "ranked"),
            refactor("  winner  ", "A", signal: "ranked", status: "retry_pending", kind: "split_oversized_spec"),
        ])
        document["queue_policy"] = [
            "refactor_signal_priority": ["ranked": 5, "urgent": 0],
            "subtree_shape_signals": [String](),
            "lower_boundary_handoff_signals": ["ranked"],
        ]
        let result = GraphNextQuery.observe(try decode(document))
        XCTAssertEqual(result.selectedID, "A")
        XCTAssertEqual(result.selectionMode, .splitRefactorProposal)
        XCTAssertEqual(result.selectedWorkItemID, "  winner  ")
        XCTAssertEqual(result.pendingGates.map(\.specID), ["gated"])
        XCTAssertEqual(result.missingDependencies, ["deep": ["missing"]])
        XCTAssertEqual(result.missingInputs, ["deep": ["absent"]])
        let output = try XCTUnwrap(JSONSerialization.jsonObject(with: JSONEncoder().encode(result)) as? [String: Any])
        XCTAssertEqual(output["selected_work_item_id"] as? String, "  winner  ")
    }

    func testDirectRefactorsDeferForPolicyAndMatchingActiveProposals() throws {
        let candidates = ["shape", "retro", "proposal", "inactive", "governance", "wrong-signal"]
        let nodes = candidates.map { node($0, "stub", maturity: 0) } + [node("direct", "stub", maturity: 1)]
        let result = GraphNextQuery.observe(try decode(queueSnapshot(nodes, refactors: [
            refactor("shape", "shape", signal: "shape"),
            refactor("retro", "retro", signal: "retrospective_refactor_candidate"),
            refactor("paired", "proposal", signal: "ordinary"),
            refactor("inactive", "inactive", signal: "ordinary", status: "review_pending"),
            refactor("governance", "governance", signal: "ordinary", type: "governance_proposal"),
            refactor("missing-node", "missing", signal: "ordinary"),
            refactor("wrong-signal", "wrong-signal", signal: "other", status: "completed"),
            refactor("direct", "direct", signal: "ordinary"),
        ], proposals: [
            ["spec_id": "proposal", "signal": "ordinary", "status": "pending_review"],
            ["spec_id": "direct", "signal": "other", "status": "review_pending"],
            ["spec_id": "direct", "signal": "ordinary", "status": "applied"],
        ])))
        XCTAssertEqual(result.selectedID, "direct")
        XCTAssertEqual(result.selectionMode, .graphRefactor)
        XCTAssertEqual(result.selectedWorkItemID, "direct")
    }

    func testOnlyActiveHandoffSignalsSuppressContinuation() throws {
        let result = GraphNextQuery.observe(try decode(queueSnapshot([
            node("refactor", "linked", maturity: 0, outcome: "retry"),
            node("proposal", "linked", maturity: 0, outcome: "retry"),
            node("remaining", "linked", maturity: 1, outcome: "retry"),
        ], refactors: [
            refactor("shape", "refactor", signal: "shape", status: "retry_pending", type: "anything"),
            refactor("closed", "remaining", signal: "shape", status: "completed"),
        ], proposals: [
            ["spec_id": "proposal", "signal": "handoff", "status": "review_pending"],
            ["spec_id": "remaining", "signal": "handoff", "status": "applied"],
            ["spec_id": "remaining", "signal": "ordinary", "status": "proposed"],
        ])))
        XCTAssertEqual(result.selectedID, "remaining")
        XCTAssertEqual(result.selectionMode, .linkedContinuation)
        XCTAssertNil(result.selectedWorkItemID)
    }

    func testQueueSnapshotRejectsMalformedFieldsAndDuplicateIDs() {
        let valid = refactor("id", "node", signal: "signal")
        let invalidValues: [(String, Any?)] = [
            ("queue_policy", nil),
            ("queue_policy", ["refactor_signal_priority": ["signal": true],
                              "subtree_shape_signals": [], "lower_boundary_handoff_signals": []]),
            ("queue_policy", ["refactor_signal_priority": [:], "subtree_shape_signals": [],
                              "lower_boundary_handoff_signals": [], "unknown": "invalid"]),
            ("refactor_queue", [valid, valid]),
            ("refactor_queue", [valid.merging(["id": " \t"]) { _, new in new }]),
            ("refactor_queue", [valid.merging(["execution_policy": "direct_graph_update"]) { _, new in new }]),
            ("refactor_queue", [valid.filter { $0.key != "refactor_kind" }]),
            ("proposal_queue", [["spec_id": "node", "signal": "ordinary"]]),
            ("proposal_queue", [["spec_id": "node", "signal": "ordinary", "status": "proposed", "id": "extra"]]),
            ("schema_version", 1),
            ("unexpected", true),
        ]
        for (key, value) in invalidValues {
            var document = queueSnapshot([node("node", "outlined")])
            document[key] = value
            XCTAssertThrowsError(try decode(document), key)
        }
    }

    private func refactor(
        _ id: String, _ specID: String, signal: String, status: String = "proposed",
        type: String = "graph_refactor", kind: String = ""
    ) -> [String: String] {
        ["id": id, "spec_id": specID, "signal": signal, "status": status,
         "work_item_type": type, "refactor_kind": kind]
    }

    private func queueSnapshot(
        _ nodes: [[String: Any]], refactors: [[String: String]] = [], proposals: [[String: String]] = []
    ) -> [String: Any] {
        var document = snapshot(nodes)
        document["schema_version"] = 2
        document["refactor_queue"] = refactors
        document["proposal_queue"] = proposals
        document["queue_policy"] = [
            "refactor_signal_priority": [String: Int](),
            "subtree_shape_signals": ["shape"],
            "lower_boundary_handoff_signals": ["handoff"],
        ]
        return document
    }

    private func snapshot(_ nodes: [[String: Any]], available: [String] = []) -> [String: Any] {
        [
            "schema_version": 1,
            "refactor_queue": [String](),
            "proposal_queue": [String](),
            "available_inputs": available,
            "nodes": nodes,
        ]
    }

    private func decode(_ snapshot: [String: Any]) throws -> GraphSnapshot {
        let bytes = try JSONSerialization.data(withJSONObject: snapshot)
        return try JSONDecoder().decode(GraphSnapshot.self, from: bytes)
    }

    private func observe(_ nodes: [[String: Any]], available: [String] = []) throws -> GraphObservation {
        GraphNextQuery.observe(try decode(snapshot(nodes, available: available)))
    }

    private func node(
        _ id: String, _ status: String, gate: String = "none", maturity: Double = 0.5,
        dependencies: [String] = [], inputs: [String] = [], outcome: String = "",
        decision: String = "", gateAt: Int64? = nil, runAt: Int64? = nil
    ) -> [String: Any] {
        var fields: [String: Any] = [
            "id": id,
            "status": status,
            "gate_state": gate,
            "maturity": maturity,
            "depends_on": dependencies,
            "inputs": inputs,
            "last_outcome": outcome,
            "last_gate_decision": decision,
        ]
        if let gateAt { fields["last_gate_at_us"] = gateAt }
        if let runAt { fields["last_run_at_us"] = runAt }
        return fields
    }
}
