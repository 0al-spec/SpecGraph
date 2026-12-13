import Foundation
import XCTest
@testable import SpecGraphKit

final class GraphHealthTopologyTests: XCTestCase {
    private struct Corpus: Decodable {
        struct Example: Decodable {
            let target: String
            let expected: GraphHealthTopology?
            let error: String?
        }

        let nodes: [GraphHealthTopology.Node]
        let cases: [Example]
    }

    private func corpus() throws -> Corpus {
        let url = try XCTUnwrap(Bundle.module.url(
            forResource: "graph-health-topology", withExtension: "json", subdirectory: "Fixtures"
        ))
        return try JSONDecoder().decode(Corpus.self, from: Data(contentsOf: url))
    }

    func testPythonGraphHealthTopologyCorpus() throws {
        let fixture = try corpus()
        for example in fixture.cases {
            if let expected = example.expected {
                XCTAssertEqual(
                    try GraphHealthTopology.inspect(nodes: fixture.nodes, target: example.target),
                    expected,
                    example.target
                )
            } else {
                XCTAssertThrowsError(
                    try GraphHealthTopology.inspect(nodes: fixture.nodes, target: example.target),
                    example.target
                ) { error in
                    XCTAssertEqual((error as? GraphHealthTopology.InputError)?.rawValue, example.error)
                }
            }
        }
    }

    func testCanonicalGraphHealthTopologyFromPython() throws {
        let variable = "SPECGRAPH_KIT_GRAPH_HEALTH_SNAPSHOT"
        guard let path = ProcessInfo.processInfo.environment[variable] else {
            throw XCTSkip("Provide a Python snapshot with \(variable) to replay the canonical graph.")
        }
        let data = try Data(contentsOf: URL(fileURLWithPath: path))
        let snapshot = try JSONDecoder().decode(Corpus.self, from: data)
        XCTAssertFalse(snapshot.cases.isEmpty, "Expected canonical spec targets")
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys]
        for example in snapshot.cases {
            let expected = try XCTUnwrap(example.expected, example.target)
            let actual = try GraphHealthTopology.inspect(nodes: snapshot.nodes, target: example.target)
            XCTAssertTrue(
                try encoder.encode(actual) == encoder.encode(expected),
                "\(example.target)\nPython: \(expected)\nSwift: \(actual)"
            )
        }
    }

    func testRepeatedIdentityIsRejected() throws {
        let nodes = try corpus().nodes
        XCTAssertThrowsError(try GraphHealthTopology.inspect(nodes: nodes + nodes, target: "SG-SPEC-0001")) {
            XCTAssertEqual($0 as? GraphHealthTopology.InputError, .duplicateNodeID)
        }
    }
}
