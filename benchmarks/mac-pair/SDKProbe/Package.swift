// swift-tools-version: 6.2
import PackageDescription
let package = Package(name: "NanoPublicAPI", platforms: [.macOS(.v14)],
 dependencies: [.package(path: "../FluidAudio")],
 targets: [.executableTarget(name: "SDKProbe", dependencies: [.product(name: "FluidAudio", package:"FluidAudio")], swiftSettings: [.swiftLanguageMode(.v5)])])
