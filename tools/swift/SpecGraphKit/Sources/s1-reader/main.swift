import Foundation
import SpecGraphKit

private func jsonPosition(_ position: YAMLPosition) -> [String: Int] {
    ["line": position.line, "column": position.column]
}

private func jsonValue(_ value: YAMLFieldValue) -> Any {
    switch value {
    case .string(let text): return text
    case .null: return NSNull()
    case .scalar(let tag, let text): return ["yaml_tag": tag, "scalar": text]
    case .collection(let tag): return ["yaml_tag": tag]
    }
}

private func inspect(_ arguments: [String]) -> (json: [String: Any], exitCode: Int32) {
    var json: [String: Any] = [
        "parse": "not_attempted",
        "canonical_status": "not_requested",
        "draft_identity": "not_requested",
        "fields": [String: Any](),
    ]
    guard arguments.count == 2, let mode = SpecNodeMode(rawValue: arguments[0]),
          arguments[1].hasPrefix("/"), (arguments[1] as NSString).pathExtension == "yaml" else {
        json["error"] = "expected s1-reader canonical|draft /absolute/path/to/ID.yaml"
        return (json, 2)
    }
    let path = arguments[1]
    let bytes: Data
    do {
        bytes = try Data(contentsOf: URL(fileURLWithPath: path))
    } catch {
        json["parse"] = "input_error"
        return (json, 2)
    }
    let stem = ((path as NSString).lastPathComponent as NSString).deletingPathExtension

    switch SpecNodeReader.inspect(bytes, filenameStem: stem, mode: mode) {
    case .failure(let failure):
        json["parse"] = failure.kind.rawValue
        if !failure.duplicateKeys.isEmpty { json["duplicate_keys"] = failure.duplicateKeys }
        if failure.kind == .unsupportedMergeKey { json["error"] = "YAML merge keys are unsupported" }
        if let location = failure.location { json["location"] = jsonPosition(location) }
        return (json, 2)
    case .success(let projection):
        json["parse"] = "ok"
        json["fields"] = Dictionary(uniqueKeysWithValues: projection.fields.map { ($0.rawValue, jsonValue($1)) })
        if let location = projection.statusLocation { json["status_location"] = jsonPosition(location) }
        switch projection.observation {
        case .canonical(let status, let missingFields):
            json["canonical_status"] = status.verdict.rawValue
            json["raw_canonical_status"] = status.rawVerdict.rawValue
            json["effective_status"] = status.effectiveValue as Any? ?? NSNull()
            json["effective_status_source"] = status.source.rawValue
            json["missing_required_fields"] = missingFields.map(\.rawValue)
            if let diagnostic = status.diagnostic {
                json["status_diagnostic"] = ["code": diagnostic.rawValue, "field": diagnostic.field.rawValue]
            }
        case .draft(let failedFields):
            json["draft_identity"] = failedFields.isEmpty ? "pass" : "fail"
            if !failedFields.isEmpty { json["draft_identity_fields"] = failedFields.map(\.rawValue) }
        }
        return (json, 0)
    }
}

let result = inspect(Array(CommandLine.arguments.dropFirst()))
let output = try JSONSerialization.data(withJSONObject: result.json, options: [.sortedKeys])
FileHandle.standardOutput.write(output)
FileHandle.standardOutput.write(Data([0x0a]))
exit(result.exitCode)
