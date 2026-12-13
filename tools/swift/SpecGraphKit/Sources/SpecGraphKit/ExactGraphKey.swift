/// Use the original UTF-8 spelling for Python graph lookups and diagnostics.
/// Swift String equality would collapse distinct canonically equivalent references.
struct ExactGraphKey: Hashable, Sendable {
    private let bytes: [UInt8]

    init(_ value: String) {
        bytes = Array(value.utf8)
    }

    var value: String { String(decoding: bytes, as: UTF8.self) }
}
