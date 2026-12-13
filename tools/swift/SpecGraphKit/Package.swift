// swift-tools-version:6.1
import PackageDescription

let package = Package(
    name: "SpecGraphKit",
    platforms: [.macOS("10.15.4")],
    products: [
        .library(name: "SpecGraphKit", targets: ["SpecGraphKit"]),
        .executable(name: "s1-reader", targets: ["s1-reader"]),
        .executable(name: "s3-next", targets: ["s3-next"]),
        .executable(name: "s4-preflight", targets: ["s4-preflight"]),
        .executable(name: "s4-graph-health", targets: ["s4-graph-health"]),
    ],
    dependencies: [
        .package(url: "https://github.com/jpsim/Yams.git", exact: "6.2.2"),
        .package(
            url: "https://github.com/SoundBlaster/SpecificationCore.git",
            exact: "2.1.0",
            traits: []
        ),
    ],
    targets: [
        .target(
            name: "SpecGraphKit",
            dependencies: [
                .product(name: "Yams", package: "Yams"),
                .product(name: "SpecificationCore", package: "SpecificationCore"),
            ]
        ),
        .executableTarget(name: "s1-reader", dependencies: ["SpecGraphKit"]),
        .target(name: "GraphQueryCLI", dependencies: ["SpecGraphKit"]),
        .executableTarget(name: "s3-next", dependencies: ["GraphQueryCLI", "SpecGraphKit"]),
        .executableTarget(name: "s4-preflight", dependencies: ["GraphQueryCLI", "SpecGraphKit"]),
        .executableTarget(name: "s4-graph-health", dependencies: ["GraphQueryCLI"]),
        .testTarget(
            name: "SpecGraphKitTests", dependencies: ["SpecGraphKit"],
            resources: [.copy("Fixtures")]
        ),
    ]
)
