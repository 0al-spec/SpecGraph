import Foundation
import Yams

public enum SpecNodeReader {
    /// Inspects one caller-supplied document and logical filename stem.
    public static func inspect(
        _ bytes: Data, filenameStem: String, mode: SpecNodeMode
    ) -> Result<SpecNodeProjection, SpecNodeParseError> {
        guard let yaml = String(data: bytes, encoding: .utf8) else {
            return .failure(.init(.invalidUTF8))
        }
        do {
            let parser = try Parser(yaml: yaml)
            // Yams nodes retain anchors weakly. Hold the parser's anchors while traversing aliases.
            defer { withExtendedLifetime(parser) {} }
            guard let root = try parser.singleRoot() else {
                return .failure(.init(.emptyDocument))
            }
            if let merge = mergeKey(in: root) {
                return .failure(.init(.unsupportedMergeKey, location: merge.mark.map(position)))
            }
            guard let mapping = root.mapping else {
                return .failure(.init(.nonMappingRoot))
            }
            return .success(projection(of: mapping, filenameStem: filenameStem, mode: mode))
        } catch YamlError.duplicatedKeysInMapping(let keys, let context) {
            return .failure(.init(.duplicateKeys, location: position(context.mark), duplicateKeys: keys))
        } catch {
            return .failure(.init(.malformedYAML))
        }
    }

    private static func mergeKey(in root: Node) -> Node? {
        var pending = [root]
        var visitedAnchors = Set<ObjectIdentifier>()
        while let node = pending.popLast() {
            if let anchor = node.anchor, !visitedAnchors.insert(ObjectIdentifier(anchor)).inserted {
                continue
            }
            // Visit an aliased subtree once and avoid recursive expansion of a shared subtree.
            if let mapping = node.mapping {
                for (key, value) in mapping.reversed() {
                    if key.tag == Tag(.merge) { return key }
                    pending.append(value)
                    pending.append(key)
                }
            } else if let sequence = node.sequence {
                pending.append(contentsOf: sequence.reversed())
            }
        }
        return nil
    }

    private static func projection(
        of mapping: Node.Mapping, filenameStem: String, mode: SpecNodeMode
    ) -> SpecNodeProjection {
        let canonicalFields: [SpecNodeField] = [.id, .title, .kind, .status]
        let selectedFields = mode == .draft ? canonicalFields + [.draftStatus] : canonicalFields
        var fields: [SpecNodeField: YAMLFieldValue] = [:]
        for field in selectedFields {
            if let node = mapping[field.rawValue] {
                fields[field] = value(of: node)
            }
        }

        let observation: SpecNodeObservation
        switch mode {
        case .canonical:
            // The spec_node_yaml artifact in the 0050 policy requires these keys.
            let required: [SpecNodeField] = [.id, .title, .status]
            observation = .canonical(
                status: canonicalStatus(fields[.status]),
                missingRequiredFields: required.filter { fields[$0] == nil }
            )
        case .draft:
            var failures: [SpecNodeField] = []
            if fields[.id]?.string?.utf8.elementsEqual(filenameStem.utf8) != true {
                failures.append(.id)
            }
            if fields[.kind]?.string != "spec" { failures.append(.kind) }
            for field: SpecNodeField in [.status, .draftStatus] {
                if let value = fields[field], value.string == nil { failures.append(field) }
            }
            observation = .draft(failedIdentityFields: failures)
        }

        return SpecNodeProjection(
            fields: fields, statusLocation: mapping["status"]?.mark.map(position), observation: observation
        )
    }

    private static func position(_ mark: Mark) -> YAMLPosition {
        YAMLPosition(line: mark.line, column: mark.column)
    }

    private static func value(of node: Node) -> YAMLFieldValue {
        let tag = node.tag
        if let scalar = node.scalar {
            if tag == Tag(.str) { return .string(scalar.string) }
            if tag == Tag(.null) { return .null }
            return .scalar(tag: tag.rawValue, text: scalar.string)
        }
        return .collection(tag: tag.rawValue)
    }

    // SG-SPEC-0001 specification.lifecycle.statuses defines this vocabulary.
    private static let canonicalStatuses: Set<String> = [
        "idea", "stub", "outlined", "specified", "linked", "reviewed", "frozen",
    ]

    // Python str.strip() whitespace, including ASCII information separators.
    private static let pythonWhitespace = CharacterSet(charactersIn:
        "\u{0009}\u{000A}\u{000B}\u{000C}\u{000D}\u{001C}\u{001D}\u{001E}\u{001F}\u{0020}" +
        "\u{0085}\u{00A0}\u{1680}\u{2000}\u{2001}\u{2002}\u{2003}\u{2004}\u{2005}\u{2006}\u{2007}" +
        "\u{2008}\u{2009}\u{200A}\u{2028}\u{2029}\u{202F}\u{205F}\u{3000}"
    )

    private static func canonicalStatus(_ value: YAMLFieldValue?) -> CanonicalStatusObservation {
        let effective: String?
        let source: CanonicalStatusObservation.Source
        switch value {
        case nil:
            (effective, source) = ("stub", .defaultMissing)
        case .some(.string(let raw)):
            let trimmed = raw.trimmingCharacters(in: pythonWhitespace)
            (effective, source) = (trimmed, trimmed == raw ? .authored : .trimmed)
        case .some(.null):
            (effective, source) = (nil, .null)
        case .some:
            (effective, source) = (nil, .nonString)
        }
        return CanonicalStatusObservation(
            effectiveValue: effective,
            source: source,
            verdict: effective.map(canonicalStatuses.contains) == true ? .known : .unknown,
            rawVerdict: value?.string.map(canonicalStatuses.contains) == true ? .known : .unknown
        )
    }
}
