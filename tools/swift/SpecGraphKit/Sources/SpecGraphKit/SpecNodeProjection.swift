public enum SpecNodeMode: String, Sendable {
    case canonical, draft
}

public enum SpecNodeField: String, Equatable, Sendable {
    case id, title, kind, status
    case draftStatus = "draft_status"
}

public enum YAMLFieldValue: Equatable, Sendable {
    case string(String)
    case null
    case scalar(tag: String, text: String)
    case collection(tag: String)

    var string: String? {
        if case let .string(value) = self { return value }
        return nil
    }
}

public struct YAMLPosition: Equatable, Sendable {
    public let line: Int
    public let column: Int
}

public struct CanonicalStatusObservation: Equatable, Sendable {
    public enum Verdict: String, Equatable, Sendable {
        case known, unknown
    }

    public enum Source: String, Equatable, Sendable {
        case authored, trimmed, null
        case defaultMissing = "default_missing"
        case nonString = "non_string"
    }

    public enum Diagnostic: String, Equatable, Sendable {
        case unsupportedCanonicalStatus = "unsupported_canonical_status"

        public var field: SpecNodeField { .status }
    }

    public let effectiveValue: String?
    public let source: Source
    public let verdict: Verdict
    public let rawVerdict: Verdict

    public var diagnostic: Diagnostic? {
        verdict == .unknown ? .unsupportedCanonicalStatus : nil
    }
}

public enum SpecNodeObservation: Equatable, Sendable {
    case canonical(status: CanonicalStatusObservation, missingRequiredFields: [SpecNodeField])
    case draft(failedIdentityFields: [SpecNodeField])
}

public struct SpecNodeProjection: Equatable, Sendable {
    public let fields: [SpecNodeField: YAMLFieldValue]
    public let statusLocation: YAMLPosition?
    public let observation: SpecNodeObservation
}

public struct SpecNodeParseError: Error, Equatable, Sendable {
    public enum Kind: String, Equatable, Sendable {
        case invalidUTF8 = "invalid_utf8"
        case emptyDocument = "empty_document"
        case malformedYAML = "malformed_yaml"
        case nonMappingRoot = "non_mapping_root"
        case duplicateKeys = "duplicate_keys"
        case unsupportedMergeKey = "unsupported_merge_key"
    }

    public let kind: Kind
    public let location: YAMLPosition?
    public let duplicateKeys: [String]

    init(_ kind: Kind, location: YAMLPosition? = nil, duplicateKeys: [String] = []) {
        self.kind = kind
        self.location = location
        self.duplicateKeys = duplicateKeys
    }
}
