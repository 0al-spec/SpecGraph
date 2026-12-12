// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "SpecGraphKit",
    products: [
        .library(name: "SpecGraphKit", targets: ["SpecGraphKit"]),
        .executable(name: "s1-reader", targets: ["s1-reader"]),
    ],
    dependencies: [
        .package(url: "https://github.com/jpsim/Yams.git", exact: "6.2.2"),
    ],
    targets: [
        .target(
            name: "SpecGraphKit",
            dependencies: [.product(name: "Yams", package: "Yams")]
        ),
        .executableTarget(name: "s1-reader", dependencies: ["SpecGraphKit"]),
        .testTarget(name: "SpecGraphKitTests", dependencies: ["SpecGraphKit"]),
    ]
)
