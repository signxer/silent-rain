// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "MoistenNative",
    platforms: [.macOS("26.0")],
    targets: [
        .executableTarget(
            name: "MoistenNative",
            path: "App",
            swiftSettings: [
                .swiftLanguageMode(.v5)
            ]
        ),
        .testTarget(
            name: "WorkspaceTests",
            dependencies: ["MoistenNative"],
            path: "Tests"
        )
    ]
)
