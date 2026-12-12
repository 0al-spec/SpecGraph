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
        XCTAssertEqual(output["pending_gates"] as? [String], [])
        XCTAssertEqual(output["missing_dependencies"] as? [String: [String]], [:])
        XCTAssertEqual(output["missing_inputs"] as? [String: [String]], [:])
    }

    func testInvalidSchemaGraphAndQueuesAreRejected() {
        let valid = node("candidate", "specified")
        let cases: [(String, Any, GraphSnapshot.ValidationError)] = [
            ("schema_version", 2, .unsupportedVersion),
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
