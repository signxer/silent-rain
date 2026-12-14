import Foundation
import CryptoKit
@testable import MoistenNative

// Snapshot of the 2.7.8 ZIP checks and swap. Old clients must be able to
// cross the migration boundary. Never compile this installer into the app.
enum LegacyInstaller {
    static func isWritableInstallation(_ url: URL) -> Bool {
        let values = try? url.resourceValues(forKeys: [.volumeIsReadOnlyKey, .isSymbolicLinkKey])
        return values?.volumeIsReadOnly == false && values?.isSymbolicLink == false
            && !url.pathComponents.contains("AppTranslocation")
            && FileManager.default.isWritableFile(atPath: url.deletingLastPathComponent().path)
    }

    static func verifyArchive(_ file: URL, digest: String, size: Int) throws {
        let data = try Data(contentsOf: file, options: .mappedIfSafe)
        guard size > 0, data.count == size,
              SHA256.hash(data: data).map({ String(format: "%02x", $0) }).joined() == digest else {
            throw EngineClient.RPCError(message: "文件大小或 SHA-256 校验失败，原有应用未更改。请重新下载。")
        }
    }

    static func replaceApp(at currentApp: URL, with archive: URL,
                                       expectedVersion: String,
                                       relaunch: (URL) throws -> Void) throws {
        let fm = FileManager.default
        let work = try fm.url(for: .itemReplacementDirectory, in: .userDomainMask,
                              appropriateFor: currentApp, create: true)
        var retainBackup = false
        defer { if !retainBackup { try? fm.removeItem(at: work) } }

        try runProcess("/usr/bin/ditto", ["-x", "-k", archive.path, work.path])
        let contents = try fm.contentsOfDirectory(at: work, includingPropertiesForKeys: [.isSymbolicLinkKey])
        let apps = contents.filter { $0.pathExtension == "app" }
        guard apps.count == 1, let newApp = apps.first,
              try newApp.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink == false,
              let bundle = Bundle(url: newApp),
              bundle.bundleIdentifier == "com.moisten.native",
              bundle.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String == expectedVersion,
              fm.isExecutableFile(atPath: newApp.appendingPathComponent("Contents/MacOS/MoistenNative").path),
              fm.isExecutableFile(atPath: newApp.appendingPathComponent("Contents/Resources/engine/MoistenEngine").path) else {
            throw EngineClient.RPCError(message: "更新包中的原生应用不完整或版本不匹配")
        }
        try runProcess("/usr/bin/codesign", ["--verify", "--deep", "--strict", newApp.path])

        // Swap on the same volume. There is no interval with a missing Moisten.app.
        try exchange(currentApp, newApp)
        do {
            try relaunch(currentApp)
        } catch {
            do {
                try exchange(currentApp, newApp)
            } catch {
                retainBackup = true
                throw EngineClient.RPCError(message: "还原失败。原有应用保存在 \(newApp.path)")
            }
            throw error
        }
    }

    private static func exchange(_ installed: URL, _ backup: URL) throws {
        let result = installed.withUnsafeFileSystemRepresentation { a in
            backup.withUnsafeFileSystemRepresentation { b in
                renamex_np(a, b, UInt32(RENAME_SWAP))
            }
        }
        if result != 0 { throw POSIXError(POSIXErrorCode(rawValue: errno) ?? .EIO) }
    }

    private static func runProcess(_ path: String, _ args: [String]) throws {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: path)
        p.arguments = args
        try p.run()
        p.waitUntilExit()
        if p.terminationStatus != 0 {
            throw NSError(domain: "Moisten", code: Int(p.terminationStatus),
                          userInfo: [NSLocalizedDescriptionKey: "\(path) 退出码 \(p.terminationStatus)"])
        }
    }

}

/// 更新信息（对应引擎 update.check 的返回）
struct UpdateInfo {
    var current: String = ""
    var latest: String = ""
    var needsUpdate: Bool = false
    var notes: String = ""
    var digest = ""
    var size = 0
    var preferredDownloadURL: String?

    init(from dict: [String: Any]) {
        current = dict["current"] as? String ?? ""
        latest = dict["latest"] as? String ?? ""
        needsUpdate = dict["needs_update"] as? Bool ?? false
        notes = dict["notes"] as? String ?? ""
        if let list = dict["assets"] as? [[String: Any]],
           let zip = list.first(where: { $0["name"] as? String == "macOS-zip" }),
           let url = zip["url"] as? String, let sha = zip["sha256"] as? String,
           let bytes = zip["size"] as? Int, bytes > 0, sha.count == 64,
           UpdateRoute.nativeArchive(url, version: latest) != nil {
            preferredDownloadURL = url
            digest = sha
            size = bytes
        }
    }
}
