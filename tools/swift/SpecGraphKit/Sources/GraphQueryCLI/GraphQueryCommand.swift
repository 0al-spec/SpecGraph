import Foundation
import SpecGraphKit

private func emit(_ value: some Encodable) throws {
    let encoder = JSONEncoder()
    encoder.outputFormatting = [.sortedKeys]
    var data = try encoder.encode(value)
    data.append(0x0a)
    try FileHandle.standardOutput.write(contentsOf: data)
}

private func fail(_ code: String) -> Never {
    try? emit(["error": code])
    exit(2)
}

private func readSnapshot<T: Decodable>(_ type: T.Type) throws -> T {
    guard let bytes = try FileHandle.standardInput.readToEnd(), !bytes.isEmpty else { fail("no_input") }
    return try JSONDecoder().decode(type, from: bytes)
}

package func runGraphQuery(_ observe: (GraphSnapshot) throws -> GraphObservation) {
    guard CommandLine.arguments.count == 1 else { fail("invalid_arguments") }
    do {
        let snapshot = try readSnapshot(GraphSnapshot.self)
        try emit(observe(snapshot))
    } catch let error as GraphSelectionPreflight.DependencyCycle {
        do {
            try emit(error)
            exit(1)
        } catch {
            exit(2)
        }
    } catch let error as GraphSnapshot.ValidationError {
        fail(error.rawValue)
    } catch {
        fail("invalid_snapshot")
    }
}

package func runGraphHealthQuery() {
    guard CommandLine.arguments.count == 1 else { fail("invalid_arguments") }
    do {
        let request = try readSnapshot(GraphHealthQuery.Request.self)
        try emit(GraphHealthQuery.observe(request))
    } catch let error as GraphHealthTopology.InputError {
        fail(error.rawValue)
    } catch {
        fail("invalid_snapshot")
    }
}
