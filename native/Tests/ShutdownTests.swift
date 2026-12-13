import AppKit
import XCTest
@testable import MoistenNative

final class ShutdownTests: XCTestCase {
    @MainActor
    func testDockForceQuitIsAvailableWithoutAnEngine() async throws {
        let delegate = MoistenAppDelegate()
        let app = NSApplication.shared
        let menu = try XCTUnwrap(delegate.applicationDockMenu(app))
        let action = try XCTUnwrap(menu.item(withTitle: "强制退出润物"))
        XCTAssertTrue(action.target === delegate)
        XCTAssertTrue(delegate.responds(to: try XCTUnwrap(action.action)))
        XCTAssertEqual(delegate.applicationShouldTerminate(app), .terminateNow)
    }

    @MainActor
    func testUnresponsiveEngineGetsBoundedGracePeriod() async throws {
        let child = Process()
        let input = Pipe(), output = Pipe()
        child.executableURL = URL(fileURLWithPath: "/bin/sh")
        // Stay in the shell's own read builtin. No descendant process is created.
        child.arguments = ["-c", "trap '' TERM; printf R; read line"]
        child.standardInput = input
        child.standardOutput = output
        try child.run()
        defer {
            try? input.fileHandleForWriting.close()
            if child.isRunning { Darwin.kill(child.processIdentifier, SIGKILL) }
        }
        XCTAssertEqual(try output.fileHandleForReading.read(upToCount: 1), Data("R".utf8))
        let start = ContinuousClock.now
        let shutdown = EngineShutdown(child, start: start)
        XCTAssertFalse(shutdown.finished(at: start))
        XCTAssertFalse(shutdown.finished(at: start.advanced(by: .seconds(10))))
        XCTAssertTrue(child.isRunning)
        XCTAssertTrue(shutdown.finished(at: start.advanced(by: .seconds(11))))
        for _ in 0..<100 where child.isRunning {
            try await Task.sleep(for: .milliseconds(20))
        }
        XCTAssertFalse(child.isRunning)
        if !child.isRunning {
            XCTAssertEqual(child.terminationReason, .uncaughtSignal)
            XCTAssertEqual(child.terminationStatus, SIGKILL)
        }
    }
}
