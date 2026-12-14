import XCTest
@testable import MoistenNative

final class UpdateTests: XCTestCase {
    func testSparkleUsesMirrorThenOneDirectRetry() throws {
        let url = try XCTUnwrap(URL(string: "https://github.com/signxer/Moisten/releases/download/v2.7.9/Moisten-2.7.9-native-macOS.zip"))
        var route = UpdateRoute()
        XCTAssertEqual(route.destination(for: url, version: "2.7.9").absoluteString,
                       "https://v4.gh-proxy.org/" + url.absoluteString)
        XCTAssertTrue(route.downloadFailed(URLError(.timedOut)))
        XCTAssertEqual(route.destination(for: url, version: "2.7.9"), url)
        XCTAssertFalse(route.downloadFailed(URLError(.cannotConnectToHost)))
        XCTAssertNotEqual(route.destination(for: url, version: "2.7.9"), url)
        XCTAssertFalse(route.downloadFailed(URLError(.cancelled)))
        XCTAssertNotEqual(route.destination(for: url, version: "2.7.9"), url)
        XCTAssertFalse(route.downloadFailed(CancellationError()))
        XCTAssertEqual(route.destination(for: url, version: "2.8.0"), url)
    }

    @MainActor
    func testInstallationGatesNewTasks() async {
        let model = WorkspaceModel()
        model.prepareForInstall()
        XCTAssertTrue(model.installationRequested)
        model.finishInstallation()
        XCTAssertFalse(model.installationRequested)
    }

    func testDigestAndLength() throws {
        let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: file) }
        try Data("abc".utf8).write(to: file)
        let sha = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        XCTAssertNoThrow(try LegacyInstaller.verifyArchive(file, digest: sha, size: 3))
        XCTAssertThrowsError(try LegacyInstaller.verifyArchive(file, digest: sha, size: 4))
        XCTAssertThrowsError(try LegacyInstaller.verifyArchive(file, digest: "wrong", size: 3))
    }

    func testPackagedUpgradeAndRollback() throws {
        let environment = ProcessInfo.processInfo.environment
        guard let path = environment["MOISTEN_UPGRADE_ARCHIVE"],
              let version = environment["MOISTEN_UPGRADE_VERSION"] else {
            throw XCTSkip("Run with the packaged native ZIP in the release pipeline")
        }
        let zip = URL(fileURLWithPath: path)
        let fm = FileManager.default
        let workspace = fm.temporaryDirectory.appendingPathComponent("模拟 安装 " + UUID().uuidString)
        defer { try? fm.removeItem(at: workspace) }
        let installed = workspace.appendingPathComponent("Moisten.app")
        let marker = installed.appendingPathComponent("original")
        try fm.createDirectory(at: installed, withIntermediateDirectories: true)
        try Data("old".utf8).write(to: marker)
        XCTAssertTrue(LegacyInstaller.isWritableInstallation(installed))
        XCTAssertThrowsError(try LegacyInstaller.replaceApp(at: installed, with: zip,
            expectedVersion: "999.99.99", relaunch: { _ in XCTFail("wrong version launched") }))
        XCTAssertTrue(fm.fileExists(atPath: marker.path))
        var attempted = false
        XCTAssertThrowsError(try LegacyInstaller.replaceApp(at: installed, with: zip,
            expectedVersion: version, relaunch: { app in
                attempted = true
                XCTAssertFalse(fm.fileExists(atPath: marker.path))
                throw CocoaError(.fileWriteUnknown)
            }))
        XCTAssertTrue(attempted)
        XCTAssertTrue(fm.fileExists(atPath: marker.path))
        try LegacyInstaller.replaceApp(at: installed, with: zip, expectedVersion: version) { app in
            XCTAssertEqual(app.path, installed.path)
            XCTAssertTrue(fm.isExecutableFile(atPath: app.appendingPathComponent("Contents/MacOS/MoistenNative").path))
        }
        XCTAssertFalse(fm.fileExists(atPath: marker.path))
    }
}

extension UpdateTests {
    func testSelectHighestCompleteStableRelease() throws {
        func asset(_ version: String, prerelease: Bool = false, name: String = "native-macOS.zip") -> [String: Any] {
            ["tag_name": "v" + version, "prerelease": prerelease, "assets": [[
                "name": "Moisten-\(version)-" + name, "size": 42,
                "digest": "sha256:" + String(repeating: "d", count: 64)
            ]]]
        }
        let data = try JSONSerialization.data(withJSONObject: [
            asset("2.9.0"), asset("2.10.0"), asset("3.1.0", prerelease: true),
            asset("3.2.0", name: "macOS.zip"), asset("3.3.0", name: "native-macOS.dmg")
        ])
        let result = try XCTUnwrap(NativeRelease.parse(data, current: "2.9.0"))
        XCTAssertTrue(result.needsUpdate)
        XCTAssertEqual(result.latest, "2.10.0")
        XCTAssertEqual(result.size, 42)
        XCTAssertEqual(result.digest, String(repeating: "d", count: 64))
        XCTAssertEqual(try NativeRelease.parse(data, current: "2.10.0")?.needsUpdate, false)
    }

    func testManifestAndNetworkDiagnostic() throws {
        let url = URL(string: NativeRelease.feeds[0])!
        let message = NativeRelease.diagnostic(URLError(.cannotConnectToHost), response: nil, url: url)
        XCTAssertTrue(message.contains("signxer.github.io"))
        XCTAssertTrue(message.contains("-1004"))
        let values: [String: Any] = ["tag": "v2.6.0", "assets": [[
            "name": "native-macOS-zip", "file": "Moisten-2.6.0-native-macOS.zip",
            "size": 100, "sha256": String(repeating: "b", count: 64)
        ]]]
        let data = try JSONSerialization.data(withJSONObject: values)
        XCTAssertEqual(try NativeRelease.parse(data, current: "2.5.0")?.latest, "2.6.0")
        XCTAssertNil(try NativeRelease.parse(Data("{}".utf8), current: "2.5.0"))
    }

    @MainActor
    func testPublicUpdateService() async throws {
        guard let expected = ProcessInfo.processInfo.environment["MOISTEN_CHECK_PUBLIC_VERSION"] else {
            throw XCTSkip("Opt in to checking the live release service")
        }
        let info = try await NativeRelease.check(current: "2.4.41")
        XCTAssertEqual(info.latest, expected)
        XCTAssertTrue(info.needsUpdate)
        XCTAssertTrue(info.preferredDownloadURL?.hasSuffix("-native-macOS.zip") == true)
    }
}

extension UpdateTests {
    func testRejectMisplacedOrTruncatedRange() throws {
        let start = ArchiveTransfer.chunk
        let count = start + 3
        let url = URL(string: "https://github.com/")!
        let response = HTTPURLResponse(url: url, statusCode: 206, httpVersion: nil,
            headerFields: ["Content-Range": "bytes \(start)-\(start+2)/\(count)"])!
        let data = Data("abc".utf8)
        XCTAssertNoThrow(try ArchiveTransfer.validate(response, data: data, offset: start, size: count))
        XCTAssertThrowsError(try ArchiveTransfer.validate(response, data: data, offset: 0, size: count))
        XCTAssertThrowsError(try ArchiveTransfer.validate(response, data: Data(), offset: start, size: count))
        let full = HTTPURLResponse(url: url, statusCode: 200, httpVersion: nil, headerFields: [:])!
        XCTAssertNoThrow(try ArchiveTransfer.validate(full, data: data, offset: 0, size: 3))
        XCTAssertThrowsError(try ArchiveTransfer.validate(full, data: data, offset: start, size: count))
    }

    func testBadMirrorIsDiscardedBeforeDirectDownload() async throws {
        let destination = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: destination) }
        let digest = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        for invalid in ["x", "bad"] {
            var mirrorTemp: URL?
            let result = try await ArchiveTransfer.verifiedDownload(size: 3, digest: digest, destination: destination) {
                source, temp in
                switch source {
                case .mirror:
                    mirrorTemp = temp
                    try Data(invalid.utf8).write(to: temp)
                case .direct:
                    let old = try XCTUnwrap(mirrorTemp)
                    XCTAssertFalse(FileManager.default.fileExists(atPath: old.path))
                    try Data("abc".utf8).write(to: temp)
                }
            }
            XCTAssertEqual(result, .direct)
            XCTAssertEqual(try Data(contentsOf: destination), Data("abc".utf8))
            try FileManager.default.removeItem(at: destination)
        }
    }

    func testCancelledMirrorDoesNotRetryOrPublish() async throws {
        let destination = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        do {
            _ = try await ArchiveTransfer.verifiedDownload(size: 3, digest: "", destination: destination) { source, _ in
                XCTAssertEqual(source, .mirror)
                throw CancellationError()
            }
            XCTFail("Cancellation was ignored")
        } catch is CancellationError {}
        XCTAssertFalse(FileManager.default.fileExists(atPath: destination.path))
    }

    @MainActor
    func testLiveArchiveTransfer() async throws {
        guard let output = ProcessInfo.processInfo.environment["MOISTEN_DOWNLOAD_TEST_ZIP"] else {
            throw XCTSkip("Opt in to downloading a real release")
        }
        let info = try await NativeRelease.check(current: "2.4.41")
        let link = try XCTUnwrap(info.preferredDownloadURL.flatMap(URL.init(string:)))
        let temp = URL(fileURLWithPath: output)
        print(link.absoluteString)
        let failMirror = ProcessInfo.processInfo.environment["MOISTEN_TEST_MIRROR_FAILURE"] == "1"
        let source: ArchiveTransfer.Source
        if failMirror {
            source = try await ArchiveTransfer.download(link, size: info.size, digest: info.digest,
                destination: temp, mirrorPrefix: "https://127.0.0.1:1/") { source, fraction in
                    if fraction == 0 { print("Starting \(source.rawValue)") }
                }
            XCTAssertEqual(source, .direct)
        } else {
            source = try await ArchiveTransfer.download(link, size: info.size, digest: info.digest,
                destination: temp) { source, fraction in
                    if fraction == 0 { print("Starting \(source.rawValue)") }
                }
            XCTAssertEqual(source, .mirror)
        }
        print("Verified \(source.rawValue) · \(info.size) bytes · \(info.digest)")
        try LegacyInstaller.verifyArchive(temp, digest: info.digest, size: info.size)
    }
}
