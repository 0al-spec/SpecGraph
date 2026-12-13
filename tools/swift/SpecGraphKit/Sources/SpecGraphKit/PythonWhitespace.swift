extension String {
    var pythonTrimmed: String {
        let remainder = unicodeScalars.drop(while: Self.isPythonWhitespace)
        guard let end = remainder.lastIndex(where: { !Self.isPythonWhitespace($0) }) else { return "" }
        return String(remainder[...end])
    }

    private static func isPythonWhitespace(_ scalar: Unicode.Scalar) -> Bool {
        scalar.properties.isWhitespace || (0x1c...0x1f).contains(scalar.value)
    }
}
