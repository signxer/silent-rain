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

    static func download(_ url: URL, size: Int, destination: URL,
                         progress: @Sendable (Double) async -> Void) async throws {
        guard size > 0, size <= 1024 * chunk else { throw URLError(.dataLengthExceedsMaximum) }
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
