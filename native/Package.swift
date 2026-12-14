// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "MoistenNative",
    platforms: [.macOS("26.0")],
    dependencies: [
        .package(url: "https://github.com/sparkle-project/Sparkle", exact: "2.11.0")
    ],
    targets: [
        .executableTarget(
            name: "MoistenNative",
            dependencies: [.product(name: "Sparkle", package: "Sparkle")],
            path: "App",
            swiftSettings: [
                .swiftLanguageMode(.v5)
            ],
            linkerSettings: [
                .unsafeFlags(["-Xlinker", "-rpath", "-Xlinker", "@executable_path/../Frameworks"])
            ]
        ),
        .testTarget(
            name: "WorkspaceTests",
            dependencies: ["MoistenNative"],
            path: "Tests"
        )
    ]
)
