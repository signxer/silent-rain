@testable import MoistenNative
import Foundation

/// Fetch bounded ranges so a stalled connection only costs one block. A server
/// that ignores Range is accepted only on the initial request with the full size.
enum ArchiveTransfer {
    static let chunk = 1 << 20
    struct Block: Sendable {
        let offset: Int
        let bytes: Data
    }

    static func validate(_ response: HTTPURLResponse, data: Data, offset: Int, size: Int) throws -> Block {
        let end = min(offset + chunk, size) - 1
        guard response.url?.scheme == "https" else { throw URLError(.secureConnectionFailed) }
        if response.statusCode == 200, offset == 0, data.count == size {
            return Block(offset: 0, bytes: data)
        }
        guard response.statusCode == 206,
              response.value(forHTTPHeaderField: "Content-Range") == "bytes \(offset)-\(end)/\(size)",
              data.count == end - offset + 1 else {
            throw NativeRelease.Failure(message: "\(response.url?.host ?? "GitHub") · HTTP \(response.statusCode)，更新包分段不完整")
        }
        return Block(offset: offset, bytes: data)
    }

    // Some networks serialize all HTTP/2 requests on a single slow connection.
    // Run the system fallback off the cooperative pool, with the same range and TLS checks.
    private static func systemFetch(_ url: URL, offset: Int, size: Int) async throws -> Block {
        try await withCheckedThrowingContinuation { continuation in
            DispatchQueue.global(qos: .utility).async {
                let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
                defer { try? FileManager.default.removeItem(at: file) }
                do {
                    let process = Process()
                    let output = Pipe()
                    process.executableURL = URL(fileURLWithPath: "/usr/bin/curl")
                    process.arguments = [
                        "-q", "-fsSL", "--proto", "=https", "--proto-redir", "=https", "--http1.1",
                        "--connect-timeout", "15", "--max-time", "100", "--max-filesize", String(size),
                        "--range", "\(offset)-\(min(offset+chunk, size)-1)", "-o", file.path,
                        "--write-out", "%{response_code}\n%header{content-range}", url.absoluteString
                    ]
                    process.standardOutput = output
                    process.standardError = FileHandle.nullDevice
                    try process.run()
                    let summary = output.fileHandleForReading.readDataToEndOfFile()
                    process.waitUntilExit()
                    let fields = String(decoding: summary, as: UTF8.self).components(separatedBy: "\n")
                    guard process.terminationStatus == 0, let code = Int(fields[0]),
                          let response = HTTPURLResponse(url: url, statusCode: code, httpVersion: nil,
                              headerFields: ["Content-Range": fields.last ?? ""]) else {
                        throw NativeRelease.Failure(message: "GitHub · 下载中断（curl \(process.terminationStatus)，HTTP \(fields[0])）")
                    }
                    let block = try validate(response, data: Data(contentsOf: file), offset: offset, size: size)
                    continuation.resume(returning: block)
                } catch {
                    continuation.resume(throwing: error)
                }
            }
        }
    }

    private static func fetch(_ url: URL, offset: Int, size: Int, preferSystem: Bool = false) async throws -> Block {
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 45)
        request.setValue("bytes=\(offset)-\(min(offset+chunk, size)-1)", forHTTPHeaderField: "Range")
        request.setValue("identity", forHTTPHeaderField: "Accept-Encoding")
        var attempt = 0
        while true {
            try Task.checkCancellation()
            do {
                if attempt == 1 || (preferSystem && attempt == 0) {
                    return try await systemFetch(url, offset: offset, size: size)
                }
                let (data, response) = try await URLSession.shared.data(for: request)
                guard let http = response as? HTTPURLResponse else { throw URLError(.badServerResponse) }
                return try validate(http, data: data, offset: offset, size: size)
            } catch {
                attempt += 1
                if attempt >= 3 {
                    if error is NativeRelease.Failure { throw error }
                    throw NativeRelease.Failure(message: NativeRelease.diagnostic(error, response: nil, url: url))
                }
                try await Task.sleep(for: .seconds(attempt))
            }
        }
    }

    enum Source: String, Sendable {
        case mirror = "镜像"
        case direct = "GitHub 直连"
    }

    // The caller validates the canonical GitHub URL. Mirror only the bytes, never the digest.
    @discardableResult
    static func download(_ origin: URL, size: Int, digest: String, destination: URL,
                         mirrorPrefix: String = "https://v4.gh-proxy.org/",
                         progress: @Sendable (Source, Double) async -> Void) async throws -> Source {
        guard size > 0, size <= 1024 * chunk else { throw URLError(.dataLengthExceedsMaximum) }
        guard let mirror = URL(string: mirrorPrefix + origin.absoluteString),
              mirror.scheme == "https" else { throw URLError(.badURL) }
        return try await verifiedDownload(size: size, digest: digest, destination: destination) { source, temp in
            await progress(source, 0)
            switch source {
            case .mirror:
                try await mirrorDownload(mirror, size: size, destination: temp) { await progress(source, $0) }
            case .direct:
                try await directDownload(origin, size: size, destination: temp) { await progress(source, $0) }
            }
        }
    }

    static func verifiedDownload(size: Int, digest: String, destination: URL,
                                 receive: (Source, URL) async throws -> Void) async throws -> Source {
        var errors = [String]()
        for source in [Source.mirror, .direct] {
            try Task.checkCancellation()
            let temp = destination.deletingLastPathComponent().appendingPathComponent(UUID().uuidString)
            defer { try? FileManager.default.removeItem(at: temp) }
            do {
                try await receive(source, temp)
                try Task.checkCancellation()
                try LegacyInstaller.verifyArchive(temp, digest: digest, size: size)
            } catch {
                try Task.checkCancellation()
                if error is CancellationError { throw error }
                errors.append("\(source.rawValue) · \(error.localizedDescription)")
                continue
            }
            try Task.checkCancellation()
            try FileManager.default.moveItem(at: temp, to: destination)
            return source
        }
        throw NativeRelease.Failure(message: errors.joined(separator: "\n"))
    }

    // A single streaming GET avoids the mirror's per-range latency. Keep progress
    // ordered so late mirror callbacks cannot overwrite the direct download UI.
    private final class MirrorProgress: NSObject, URLSessionDownloadDelegate {
        let size: Int64
        let updates: AsyncStream<Double>.Continuation

        init(size: Int, updates: AsyncStream<Double>.Continuation) {
            self.size = Int64(size)
            self.updates = updates
        }

        func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask,
                        didFinishDownloadingTo location: URL) {}

        func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask,
                        didWriteData bytesWritten: Int64, totalBytesWritten: Int64,
                        totalBytesExpectedToWrite: Int64) {
            if totalBytesWritten > size || (totalBytesExpectedToWrite > 0 && totalBytesExpectedToWrite != size) {
                downloadTask.cancel()
            } else if totalBytesWritten < size {
                updates.yield(Double(totalBytesWritten) / Double(size))
            }
        }
    }

    private static func mirrorDownload(_ url: URL, size: Int, destination: URL,
                                       progress: @Sendable (Double) async -> Void) async throws {
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 15)
        request.setValue("identity", forHTTPHeaderField: "Accept-Encoding")
        let (events, updates) = AsyncStream<Double>.makeStream(bufferingPolicy: .bufferingNewest(1))
        let delegate = MirrorProgress(size: size, updates: updates)
        async let report: Void = {
            var last = 0
            for await fraction in events where Int(fraction * 100) > last {
                last = Int(fraction * 100)
                await progress(fraction)
            }
        }()
        defer { updates.finish() }
        let (file, response) = try await URLSession.shared.download(for: request, delegate: delegate)
        defer { try? FileManager.default.removeItem(at: file) }
        guard let http = response as? HTTPURLResponse, http.statusCode == 200, http.url?.scheme == "https"
        else { throw URLError(.badServerResponse) }
        try FileManager.default.moveItem(at: file, to: destination)
        updates.finish()
        await report
        await progress(1)
    }

    private static func directDownload(_ url: URL, size: Int, destination: URL,
                                       progress: @Sendable (Double) async -> Void) async throws {
        let start = ContinuousClock.now
        let first = try await fetch(url, offset: 0, size: size)
        let slowConnection = start.duration(to: .now) > .seconds(5)
        try first.bytes.write(to: destination, options: .withoutOverwriting)
        var written = first.bytes.count
        await progress(Double(written) / Double(size))
        if written == size { return }
        let handle = try FileHandle(forWritingTo: destination)
        defer { try? handle.close() }
        try await withThrowingTaskGroup(of: Block.self) { group in
            var offsets = stride(from: chunk, to: size, by: chunk).makeIterator()
            for _ in 0..<6 {
                if let next = offsets.next() {
                    group.addTask { try await fetch(url, offset: next, size: size, preferSystem: slowConnection) }
                }
            }
            for try await block in group {
                try handle.seek(toOffset: UInt64(block.offset))
                try handle.write(contentsOf: block.bytes)
                written += block.bytes.count
                await progress(Double(written) / Double(size))
                if let next = offsets.next() {
                    group.addTask { try await fetch(url, offset: next, size: size, preferSystem: slowConnection) }
                }
            }
        }
    }
}
