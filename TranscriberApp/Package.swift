// swift-tools-version:6.0
import PackageDescription

let package = Package(
    name: "TranscriberApp",
    platforms: [.macOS(.v15)],
    products: [
        .library(name: "TranscriberCore", targets: ["TranscriberCore"]),
        .executable(name: "transcriber-bench", targets: ["TranscriberBench"]),
    ],
    dependencies: [
        .package(url: "https://github.com/FluidInference/FluidAudio.git", from: "0.18.8"),
    ],
    targets: [
        .target(
            name: "TranscriberCore",
            dependencies: [.product(name: "FluidAudio", package: "FluidAudio")]
        ),
        .executableTarget(name: "TranscriberBench", dependencies: ["TranscriberCore"]),
        .testTarget(name: "TranscriberCoreTests", dependencies: ["TranscriberCore"]),
    ]
)
