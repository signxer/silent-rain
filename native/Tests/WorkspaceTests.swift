import XCTest
@testable import MoistenNative

final class WorkspaceTests: XCTestCase {
    func testSetupResumesOnlyMissingSteps() {
        var config = WorkspaceConfiguration()
        var account = AccountSettings()
        XCTAssertEqual(InitialSetup(config, account).remaining, [.browser, .account, .learning])
        config.fields = ["workers": 3, "central_source": "required"]
        XCTAssertEqual(InitialSetup(config, account).remaining, [.account])
        account = AccountSettings(["username": "demo", "auto_login": false])
        XCTAssertTrue(InitialSetup(config, account).remaining.isEmpty)
        config.fields["mode"] = "manual"
        XCTAssertEqual(InitialSetup(config, account).remaining, [.learning])
        config.fields["manual_urls"] = ["https://u.ccb.com/course/"]
        XCTAssertTrue(InitialSetup(config, account).remaining.isEmpty)
        config.fields.removeValue(forKey: "workers")
        XCTAssertEqual(InitialSetup(config, account).remaining, [.browser])
    }

    func testParticleMorphRetargetsWithoutJumping() {
        let start = Date()
        let first = FluxMorph(target: .key, start: start, source: [.book: 1])
        let change = start.addingTimeInterval(FluxMorph.duration * 0.5)
        let midpoint = first.weights(at: change)
        XCTAssertEqual(midpoint[.book] ?? 0, 0.5, accuracy: 0.0001)
        let next = FluxMorph(target: .scan, start: change, source: midpoint)
        XCTAssertEqual(next.weights(at: change)[.key], midpoint[.key])
        XCTAssertEqual(next.weights(at: change)[.book], midpoint[.book])
        XCTAssertEqual(next.weights(at: change.addingTimeInterval(0.1)).values.reduce(0, +), 1, accuracy: 0.0001)
        XCTAssertEqual(next.weights(at: change.addingTimeInterval(1)), [.scan: 1])
    }

    func testPatternsFitEvenTheCompactParticleGrid() {
        for shape in FluxSymbol.allCases where shape != .book {
            let points = shape.points
            XCTAssertGreaterThan(points.count, 300)
            XCTAssertLessThanOrEqual(points.count, 2 * 39 * 53)
            XCTAssertTrue(points.allSatisfy { abs($0.x) <= 135 && abs($0.y) <= 110 })
        }
    }

    func testSavedPasswordWaitsForLoginChoice() {
        let saved = ["username": "demo", "has_password": true] as [String: Any]
        XCTAssertTrue(AccountSettings(saved).needsLoginChoice)
        XCTAssertFalse(AccountSettings(saved.merging(["unlocked": true]) { _, new in new }).needsLoginChoice)
        XCTAssertFalse(AccountSettings(["username": "demo", "auto_login": false]).needsLoginChoice)
        XCTAssertFalse(AccountSettings().needsLoginChoice)
    }

    @MainActor
    func testStagesFollowEventsAcrossCoursePoolsAndStop() {
        let model = WorkspaceModel()
        XCTAssertNil(model.taskStage)
        model.receive("engine.stage", ["phase": "manual_login"])
        XCTAssertEqual(model.taskStage, .login)
        for phase in ["central", "online", "manual"] {
            model.receive("engine.stage", ["phase": phase])
            XCTAssertEqual(model.taskStage, .collect)
            model.receive("engine.progress", ["wid": 1, "course": "-", "status": "等待"])
            XCTAssertEqual(model.taskStage, .collect)
            model.receive("engine.progress", ["wid": 1, "course": "课程", "status": "加载中"])
            XCTAssertEqual(model.taskStage, .study)
        }
        model.receive("engine.finished", ["status": "stopped"])
        XCTAssertEqual(model.taskStage, .study)
        XCTAssertEqual(model.status, .stopped)
        XCTAssertEqual(model.fluxSymbol, .pause)
        model.receive("engine.finished", ["status": "incomplete"])
        XCTAssertEqual(model.fluxSymbol, .warning)
        model.receive("engine.finished", ["status": "completed"])
        XCTAssertEqual(model.taskStage, .finish)
        XCTAssertEqual(model.fluxSymbol, .check)
    }

    @MainActor
    func testNoStudyIfAlreadyAtGoal() {
        let model = WorkspaceModel()
        model.receive("engine.stage", ["phase": "syncing"])
        model.receive("engine.finished", ["status": "goal_reached"])
        XCTAssertEqual(model.taskStage, .finish)
        XCTAssertTrue(model.syncOnly)
    }

    func testNativeDownloadsStayOnTheSelectedRelease() {
        let url = "https://github.com/signxer/Moisten/releases/download/v2.5.0/Moisten-2.5.0-native-macOS.zip"
        XCTAssertEqual(UpdateInstaller.nativeArchive(url, version: "2.5.0")?.absoluteString, url)
        XCTAssertNil(UpdateInstaller.nativeArchive(url, version: "2.5.1"))
        for wrong in [url + "?redirect", url.replacingOccurrences(of: "native-", with: ""),
                      url.replacingOccurrences(of: "signxer", with: "other")] {
            XCTAssertNil(UpdateInstaller.nativeArchive(wrong, version: "2.5.0"))
        }
    }

    func testGoalStopModeAndEstimatedHours() async {
        await MainActor.run {
            XCTAssertEqual(WorkspaceConfiguration().stopMode, "network")
            XCTAssertEqual(WorkspaceConfiguration(fields: ["goal_stop_mode": "internal"]).stopMode, "internal")
            let model = WorkspaceModel()
            model.receive("engine.hours", ["central": 20.0, "online": 16.0])
            model.receive("engine.hours", ["central": 20.25, "online": 16.0, "internal": true])
            XCTAssertEqual(model.earnedHours, 0.25)
            XCTAssertTrue(model.internalHours)
            model.receive("engine.hours", ["central": 20.25, "online": 16.0])
            XCTAssertFalse(model.internalHours)
        }
    }

    func testSavedLegacyGoalAndNewSettings() {
        var settings = WorkspaceConfiguration(fields: ["study_goal": 8.5, "goal_type": "central"])
        XCTAssertEqual(settings.goal(.central).value, 8.5)
        XCTAssertTrue(settings.configured)
        XCTAssertFalse(settings.hasRuntimeSettings)
        settings.fields["workers"] = 22
        settings.fields["online_source"] = "required"
        XCTAssertEqual(settings.workers, 20)
        XCTAssertFalse(settings.goal(.central).isEnabled)
        XCTAssertTrue(settings.goal(.online).isEnabled)
    }

    func testGoalRoundTripAndSkippedPhase() {
        let settings = WorkspaceConfiguration(fields: ["central_goal": 2.25, "central_mode": "remain"])
        let restored = WorkspaceConfiguration(fields: settings.goal(.central).patch(.central))
        XCTAssertEqual(restored.goal(.central).value, 2.25)
        XCTAssertEqual(restored.goal(.central).mode, .remain)
        XCTAssertFalse(restored.goal(.online).isEnabled)
    }

    func testManualStartupRequiresLinksAndCorrectLoginMode() {
        var settings = WorkspaceConfiguration(fields: ["mode": "manual", "central_goal": 8])
        XCTAssertFalse(settings.configured)
        settings.fields["manual_urls"] = ["https://u.ccb.com/course/#/course?id=abc"]
        XCTAssertTrue(settings.configured)
        XCTAssertFalse(AccountSettings(["username": "demo"]).configured)
        XCTAssertTrue(AccountSettings(["username": "demo", "auto_login": false]).configured)
        XCTAssertTrue(AccountSettings(["username": "demo", "has_password": true]).configured)
    }

    func testWorkerKeepsReportedETAAndResetsEstimatesForNextCourse() throws {
        let first = try XCTUnwrap(WorkerSnapshot(["wid": 1, "course": "A", "progress": "42.5%", "eta": "剩 3 分钟"], previous: nil))
        XCTAssertEqual(first.progress, 42.5)
        XCTAssertEqual(first.eta, "剩 3 分钟")
        let next = try XCTUnwrap(WorkerSnapshot(["wid": 1, "course": "B", "status": "学习中"], previous: first))
        XCTAssertNil(next.progress)
        XCTAssertEqual(next.eta, "计算中")
        XCTAssertNil(numeric("NaN"))
        XCTAssertEqual(numeric(0), 0)
    }

    func testInterleavedWorkerEventsAndLogBadge() async {
        await MainActor.run {
            let model = WorkspaceModel()
            model.receive("engine.hours", ["central": 20.0, "online": 16.0])
            model.receive("engine.goal", ["phase": "central", "target": 24.0, "baseline": 20.0])
            model.receive("engine.goal", ["phase": "online", "target": 0.0, "baseline": 16.0])
            model.receive("engine.hours", ["central": 22.5, "online": 16.0])
            XCTAssertNil(model.goals[.online])
            XCTAssertEqual(model.progress, 0.625)
            XCTAssertEqual(model.earnedHours, 2.5)
            model.receive("engine.progress", ["wid": 0, "course": "A", "progress": "68%"])
            model.receive("engine.progress", ["run_id": "stale", "wid": 0, "course": "B"])
            XCTAssertEqual(model.focusWorker?.title, "A")
            XCTAssertEqual(model.progress, 0.625)
            model.receive("engine.log", ["text": "sample"])
            XCTAssertEqual(model.unreadLogs, 1)
            model.showLogs = true
            XCTAssertEqual(model.unreadLogs, 0)
            model.page = .account
            model.receive("engine.log", ["text": "next"])
            XCTAssertEqual(model.unreadLogs, 1)
            model.page = .dashboard
            XCTAssertEqual(model.unreadLogs, 0)
        }
    }
}
