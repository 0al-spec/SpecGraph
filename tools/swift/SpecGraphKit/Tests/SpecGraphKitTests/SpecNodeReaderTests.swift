import Foundation
import SpecGraphKit
import XCTest

final class SpecNodeReaderTests: XCTestCase {
    func testCanonicalKeepsAuthoredStatusAndUsesEffectiveStatus() throws {
        let projection = try read(#"""
            id: NODE
            title: Café
            kind: spec
            status: "\u00A0\tlinked \n"
            """#, mode: .canonical).get()

        guard case let .canonical(status, missing) = projection.observation else {
            return XCTFail("Expected a canonical observation")
        }
        XCTAssertEqual(projection.fields[.title], .string("Café"))
        XCTAssertEqual(projection.fields[.status], .string("\u{00A0}\tlinked \n"))
        XCTAssertEqual(projection.statusLocation?.line, 4)
        XCTAssertEqual(status.rawVerdict, .unknown)
        XCTAssertEqual(status.verdict, .known)
        XCTAssertEqual(status.effectiveValue, "linked")
        XCTAssertEqual(status.source, .trimmed)
        XCTAssertNil(status.diagnostic)
        XCTAssertTrue(missing.isEmpty)
    }

    func testMissingFieldsRemainVisibleEvenWhenCanonicalStatusDefaults() throws {
        let projection = try read("kind: spec", mode: .canonical).get()
        guard case let .canonical(status, missing) = projection.observation else {
            return XCTFail("Expected a canonical observation")
        }
        XCTAssertNil(projection.fields[.status])
        XCTAssertEqual(missing, [.id, .title, .status])
        XCTAssertEqual(status.effectiveValue, "stub")
        XCTAssertEqual(status.source, .defaultMissing)
        XCTAssertEqual(status.verdict, .known)
        XCTAssertNil(status.diagnostic)
    }

    func testNullAndOtherNonStringsStayVisibleWithoutDefaulting() throws {
        let cases: [(String, YAMLFieldValue, CanonicalStatusObservation.Source)] = [
            ("null", .null, .null),
            ("on", .scalar(tag: "tag:yaml.org,2002:bool", text: "on"), .nonString),
        ]
        for (yaml, raw, source) in cases {
            let projection = try read("id: NODE\ntitle: Example\nstatus: \(yaml)", mode: .canonical).get()
            guard case let .canonical(status, missing) = projection.observation else {
                return XCTFail("Expected a canonical observation")
            }
            XCTAssertEqual(projection.fields[.status], raw)
            XCTAssertNil(status.effectiveValue)
            XCTAssertEqual(status.source, source)
            XCTAssertEqual(status.verdict, .unknown)
            XCTAssertEqual(status.diagnostic, .unsupportedCanonicalStatus)
            XCTAssertTrue(missing.isEmpty)
        }
    }

    func testUnknownCanonicalStatusKeepsItsSourceAndPointsAtStatus() throws {
        let projection = try read("id: NODE\nkind: spec\nstatus: ' draft '", mode: .canonical).get()
        guard case let .canonical(status, _) = projection.observation else {
            return XCTFail("Expected a canonical observation")
        }
        XCTAssertEqual(projection.fields[.status], .string(" draft "))
        XCTAssertEqual(projection.statusLocation?.line, 3)
        XCTAssertEqual(projection.statusLocation?.column, 9)
        XCTAssertEqual(status.effectiveValue, "draft")
        XCTAssertEqual(status.source, .trimmed)
        XCTAssertEqual(status.rawVerdict, .unknown)
        XCTAssertEqual(status.verdict, .unknown)
        XCTAssertEqual(status.diagnostic?.rawValue, "unsupported_canonical_status")
        XCTAssertEqual(status.diagnostic?.field, .status)
    }

    func testDraftIdentityUsesAuthoredFieldsAndAllowsMissingStatuses() throws {
        let header = "id: NODE\nkind: spec\n"
        let missing = try read(header, mode: .draft).get()
        XCTAssertEqual(missing.observation, .draft(failedIdentityFields: []))
        let authored = try read(header + "status: ' draft '\ndraft_status: 'on'", mode: .draft).get()
        XCTAssertEqual(authored.observation, .draft(failedIdentityFields: []))
        XCTAssertEqual(authored.fields[.status], .string(" draft "))
        XCTAssertEqual(authored.fields[.draftStatus], .string("on"))
        let mismatches = try read("id: WRONG\nkind: other\ndraft_status: null", mode: .draft).get()
        XCTAssertEqual(mismatches.observation, .draft(failedIdentityFields: [.id, .kind, .draftStatus]))
    }

    func testMalformedDocumentsCannotProduceAnObservation() {
        for mode in [SpecNodeMode.canonical, .draft] {
            assertFailure("status: [linked", mode: mode, expected: .malformedYAML)
            assertFailure("status: linked\n---\nstatus: draft\n", mode: mode, expected: .malformedYAML)
            assertFailure("field: {status: linked, 'status': draft}", mode: mode, expected: .duplicateKeys)
            assertFailure("loop: &loop [*loop]", mode: mode, expected: .malformedYAML)
        }
    }

    func testMergeTagIsRejectedInNestedSequencesAndQuotedKeyIsAllowed() throws {
        assertFailure("""
            base: &base {status: idea}
            extension:
              - <<: *base
            """, mode: .draft, expected: .unsupportedMergeKey)
        let ordinaryKey = try read("""
            id: NODE
            kind: spec
            '<<': value
            """, mode: .draft).get()
        XCTAssertEqual(ordinaryKey.observation, .draft(failedIdentityFields: []))
    }

    func testRepeatedAliasesUseSharedSubtrees() throws {
        var yaml = "id: NODE\nkind: spec\nbase: &base draft\nstatus: *base\nn0: &n0 [*base]\n"
        for index in 1...40 {
            yaml += "n\(index): &n\(index) [*n\(index - 1), *n\(index - 1)]\n"
        }
        let projection = try read(yaml, mode: .draft).get()
        XCTAssertEqual(projection.fields[.status], .string("draft"))
        XCTAssertEqual(projection.observation, .draft(failedIdentityFields: []))
    }

    private func read(
        _ text: String, mode: SpecNodeMode
    ) -> Result<SpecNodeProjection, SpecNodeParseError> {
        SpecNodeReader.inspect(Data(text.utf8), filenameStem: "NODE", mode: mode)
    }

    private func assertFailure(
        _ text: String, mode: SpecNodeMode, expected: SpecNodeParseError.Kind,
        file: StaticString = #filePath, line: UInt = #line
    ) {
        guard case .failure(let error) = read(text, mode: mode) else {
            return XCTFail("Expected \(expected)", file: file, line: line)
        }
        XCTAssertEqual(error.kind, expected, file: file, line: line)
    }
}
