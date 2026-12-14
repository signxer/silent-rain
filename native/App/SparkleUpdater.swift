import AppKit
import Combine
import Sparkle

struct UpdateRoute {
    static let mirror = "https://v4.gh-proxy.org/"
    private var mirrored: URL?
    private var retryDirect: URL?

    static func nativeArchive(_ url: String, version: String) -> URL? {
        guard version.range(of: #"^[0-9]+(?:\.[0-9]+){1,2}$"#, options: .regularExpression) != nil else { return nil }
        let root = "https://github.com/signxer/Moisten/releases/download/"
        let file = "Moisten-\(version)-native-macOS.zip"
        guard ["v", "native-v"].contains(where: { url == root + $0 + version + "/" + file }) else { return nil }
        return URL(string: url)
    }

    mutating func destination(for url: URL, version: String) -> URL {
        mirrored = nil
        defer { retryDirect = nil }
        guard url != retryDirect, Self.nativeArchive(url.absoluteString, version: version) != nil,
              let mirror = URL(string: Self.mirror + url.absoluteString) else { return url }
        mirrored = url
        return mirror
    }

    mutating func downloadFailed(_ error: Error) -> Bool {
        defer { mirrored = nil }
        guard let mirrored, (error as? URLError)?.code != .cancelled, !(error is CancellationError) else { return false }
        retryDirect = mirrored
        return true
    }
}

@MainActor
final class SparkleUpdater: NSObject, ObservableObject, SPUUpdaterDelegate {
    @Published private(set) var started = false
    @Published private(set) var canCheck = false
    @Published private(set) var automatic = false
    @Published private(set) var availableVersion: String?
    @Published private(set) var status = "请使用安装版检查更新。"
    @Published private(set) var failed = false

    private weak var model: WorkspaceModel?
    private var updater: SPUUpdater?
    private var pendingRelaunch: AnyCancellable?
    private var route = UpdateRoute()
    private var retryDownload = false
    private var alternateFeed: String?
    private var loadedFeed = false
    private var feedVersion: String?
    private var completed = false
    private var failureCode: Int?

    func start(model: WorkspaceModel? = nil) {
        guard updater == nil else { return }
        guard Bundle.main.object(forInfoDictionaryKey: "SUPublicEDKey") != nil,
              Bundle.main.object(forInfoDictionaryKey: "SUFeedURL") != nil else {
            failed = true
            return
        }
        self.model = model
        let driver = SPUStandardUserDriver(hostBundle: .main, delegate: nil)
        let service = SPUUpdater(hostBundle: .main, applicationBundle: .main, userDriver: driver, delegate: self)
        do {
            try service.start()
        } catch {
            failed = true
            status = "无法启动更新服务，请重新安装润物。"
            return
        }
        updater = service
        started = true
        service.publisher(for: \.canCheckForUpdates).assign(to: &$canCheck)
        service.publisher(for: \.automaticallyChecksForUpdates).assign(to: &$automatic)
        if model == nil || service.automaticallyChecksForUpdates {
            status = "正在检查更新…"
            service.checkForUpdateInformation()
        } else {
            status = "可随时手动检查新版本。"
        }
    }

    func setAutomatic(_ enabled: Bool) {
        updater?.automaticallyChecksForUpdates = enabled
    }

    func check() {
        guard let updater, updater.canCheckForUpdates, model?.installationRequested != true else { return }
        failed = false
        status = "正在检查更新…"
        updater.checkForUpdates()
    }

    func feedURLString(for updater: SPUUpdater) -> String? {
        alternateFeed
    }

    func updater(_ updater: SPUUpdater, didFinishLoading appcast: SUAppcast) {
        loadedFeed = true
        feedVersion = appcast.items.first?.versionString
    }

    func updater(_ updater: SPUUpdater, didFindValidUpdate item: SUAppcastItem) {
        failed = false
        availableVersion = item.versionString
        status = "可更新至 \(item.versionString)"
    }

    func updaterDidNotFindUpdate(_ updater: SPUUpdater, error: Error) {
        failed = false
        availableVersion = nil
        status = "已是最新可用版本。"
    }

    func updater(_ updater: SPUUpdater, willDownloadUpdate item: SUAppcastItem, with request: NSMutableURLRequest) {
        guard let original = request.url else { return }
        request.url = route.destination(for: original, version: item.versionString)
        status = request.url == original ? "正在从 GitHub 下载…" : "正在从镜像下载…"
    }

    func updater(_ updater: SPUUpdater, failedToDownloadUpdate item: SUAppcastItem, error: Error) {
        retryDownload = route.downloadFailed(error)
    }

    func userDidCancelDownload(_ updater: SPUUpdater) {
        retryDownload = false
        status = "已取消下载。"
    }

    func updater(_ updater: SPUUpdater, shouldPostponeRelaunchForUpdate item: SUAppcastItem,
                 untilInvokingBlock installHandler: @escaping () -> Void) -> Bool {
        guard let model else { return false }
        status = "正在停止学习，随后将重启润物…"
        model.prepareForInstall()
        // Leave the Swift task before AppKit enters its nested termination loop.
        // If the engine ignores cancellation, hand over to the bounded quit
        // handler in MoistenAppDelegate instead of leaving Sparkle suspended.
        pendingRelaunch = model.$status.filter { $0 != .running && $0 != .stopping }
            .map { _ in () }
            .merge(with: Just(()).delay(for: .seconds(30), scheduler: DispatchQueue.main))
            .first()
            .receive(on: DispatchQueue.main)
            .sink { _ in installHandler() }
        return true
    }

    func updater(_ updater: SPUUpdater, didFinishUpdateCycleFor updateCheck: SPUUpdateCheck, error: Error?) {
        // Sparkle uses SUDownloadError for both the feed and the archive.
        // A bad signature, user cancellation or failed retry must end the cycle.
        let fetched = loadedFeed
        loadedFeed = false
        if !fetched, alternateFeed == nil, let error,
           (error as NSError).code == SUError.downloadError.rawValue,
           let feed = Bundle.main.object(forInfoDictionaryKey: "SUFeedURL") as? String,
           feed.hasPrefix("https://github.com/signxer/Moisten/releases/") {
            alternateFeed = UpdateRoute.mirror + feed
            status = "GitHub 连接失败，正在通过镜像检查更新…"
            DispatchQueue.main.async {
                switch updateCheck {
                case .updateInformation: updater.checkForUpdateInformation()
                case .updatesInBackground: updater.checkForUpdatesInBackground()
                case .updates: updater.checkForUpdates()
                @unknown default: updater.checkForUpdateInformation()
                }
            }
            return
        }
        alternateFeed = nil
        completed = true
        if retryDownload {
            retryDownload = false
            status = "镜像下载失败，改用 GitHub 直连…"
            DispatchQueue.main.async { [weak self] in self?.check() }
            return
        }
        guard let error else { return }
        let code = (error as NSError).code
        if code == SUError.noUpdateError.rawValue { return }
        pendingRelaunch = nil
        model?.finishInstallation()
        if code == SUError.installationCanceledError.rawValue {
            status = "已取消安装。"
            return
        }
        failed = true
        failureCode = code
        // Preserve Sparkle’s detailed message in its own dialog. Underlying
        // networking errors can otherwise appear in English in Settings.
        switch code {
        case Int(SUError.downloadError.rawValue):
            status = "更新下载失败，请检查网络后重试。"
        case Int(SUError.appcastParseError.rawValue):
            status = "无法验证更新清单，请稍后重试。"
        default:
            status = "更新未完成，请重试或手动下载。"
        }
    }

    // Exercise the same signed feed in the packaged binary without starting the engine.
    static func probe() async -> Int32 {
        NSApplication.shared.setActivationPolicy(.prohibited)
        let service = SparkleUpdater()
        service.start()
        for _ in 0..<600 {
            if !service.started || service.completed { break }
            try? await Task.sleep(for: .milliseconds(50))
        }
        guard service.completed, !service.failed, let latest = service.feedVersion,
              let current = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String else {
            let diagnostic = service.failureCode.map { "Sparkle error=\($0) " } ?? ""
            FileHandle.standardError.write(Data((diagnostic + service.status + "\n").utf8))
            return 1
        }
        print("current=\(current) latest=\(latest) needs_update=\(service.availableVersion != nil)")
        return 0
    }
}
