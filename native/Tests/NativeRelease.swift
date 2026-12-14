@testable import MoistenNative
import Foundation

/// Use the app's own network context (system proxy, trust store and network filters).
/// Only metadata is read here. Download URLs are built from the release identity.
enum NativeRelease {
    static let feeds = [
        "https://signxer.github.io/Moisten/releases.json",
        "https://raw.githubusercontent.com/signxer/Moisten/main/releases.json",
        "https://api.github.com/repos/signxer/Moisten/releases?per_page=10"
    ]

    struct Failure: LocalizedError {
        let message: String
        var errorDescription: String? { message }
    }

    static func diagnostic(_ error: Error?, response: URLResponse?, url: URL) -> String {
        let host = response?.url?.host ?? url.host ?? "GitHub"
        if let error = error as? NSError {
            return "\(host) · \(error.localizedDescription)（\(error.domain) \(error.code)）"
        }
        if let http = response as? HTTPURLResponse, http.statusCode != 200 {
            return "\(host) · HTTP \(http.statusCode)"
        }
        return "\(host) · 未获取到可校验的原生更新包"
    }

    static func parse(_ data: Data, current: String) throws -> UpdateInfo? {
        typealias Object = [String: Any]
        let payload = try JSONSerialization.jsonObject(with: data)
        let releases = (payload as? [Object]) ?? (payload as? Object).map { [$0] } ?? []
        var matches = [UpdateInfo]()
        for release in releases {
            guard release["draft"] as? Bool != true, release["prerelease"] as? Bool != true,
                  let tag = (release["tag"] ?? release["tag_name"]) as? String,
                  let list = release["assets"] as? [Object] else { continue }
            let version = String(tag.dropFirst(tag.hasPrefix("native-v") ? 8 : 1))
            for asset in list {
                guard asset["state"] as? String ?? "uploaded" == "uploaded",
                      let file = (asset["file"] ?? asset["name"]) as? String,
                      let size = asset["size"] as? Int, size > 0,
                      var digest = (asset["sha256"] ?? asset["digest"]) as? String else { continue }
                if digest.hasPrefix("sha256:") { digest.removeFirst(7) }
                let link = "https://github.com/signxer/Moisten/releases/download/\(tag)/\(file)"
                guard UpdateRoute.nativeArchive(link, version: version) != nil,
                      digest.range(of: "^[a-f0-9]{64}$", options: .regularExpression) != nil else { continue }
                let notes = (release["notes"] ?? release["body"]) as? String ?? ""
                matches.append(UpdateInfo(from: [
                    "current": current, "latest": version, "notes": notes,
                    "needs_update": version.compare(current, options: .numeric) == .orderedDescending,
                    "assets": [["name": "macOS-zip", "url": link, "size": size, "sha256": digest]]
                ]))
            }
        }
        return newest(matches)
    }

    static func newest(_ candidates: [UpdateInfo]) -> UpdateInfo? {
        candidates.max { $0.latest.compare($1.latest, options: .numeric) == .orderedAscending }
    }

    static func check(current: String) async throws -> UpdateInfo {
        try await withThrowingTaskGroup(of: Result<UpdateInfo, Failure>.self) { group in
            for endpoint in feeds {
                group.addTask {
                    let url = URL(string: endpoint)!
                    var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 10)
                    request.setValue("no-cache", forHTTPHeaderField: "Cache-Control")
                    request.setValue("Moisten", forHTTPHeaderField: "User-Agent")
                    do {
                        let (data, response) = try await URLSession.shared.data(for: request)
                        guard (response as? HTTPURLResponse)?.statusCode == 200, response.url?.scheme == "https",
                              let update = try? parse(data, current: current) else {
                            return .failure(Failure(message: diagnostic(nil, response: response, url: url)))
                        }
                        return .success(update)
                    } catch {
                        return .failure(Failure(message: diagnostic(error, response: nil, url: url)))
                    }
                }
            }
            var candidates = [UpdateInfo]()
            var errors = [String]()
            for try await result in group {
                switch result {
                case .success(let info): candidates.append(info)
                case .failure(let failure): errors.append(failure.message)
                }
            }
            guard let best = newest(candidates) else { throw Failure(message: errors.sorted().joined(separator: "\n")) }
            return best
        }
    }
}
