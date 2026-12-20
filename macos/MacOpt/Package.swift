// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "MacOpt",
    platforms: [
        .macOS(.v14),
    ],
    products: [
        .executable(name: "MacOpt", targets: ["MacOpt"]),
    ],
    targets: [
        .executableTarget(
            name: "MacOpt",
            path: "Sources/MacOpt"
        ),
        .testTarget(
            name: "MacOptTests",
            dependencies: ["MacOpt"],
            path: "Tests/MacOptTests"
        ),
    ]
)
