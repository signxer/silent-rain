import AppKit
import SwiftUI
import XCTest
@testable import MoistenNative

final class SidebarTests: XCTestCase {
    @MainActor
    func testSidebarHitTargets() async throws {
        _ = NSApplication.shared
        let model = WorkspaceModel()
        let window = NSWindow(contentRect: NSRect(x: 120, y: 120, width: 180, height: 430),
                              styleMask: [.titled], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false
        defer { window.close() }
        for (compact, hasUpdate) in [(false, false), (true, true), (false, true)] {
            let host = NSHostingView(rootView: SidebarPages(
                selection: Binding(get: { model.page }, set: { page in
                    withAnimation(Tide.pageSwitch) { model.page = page }
                }),
                compact: compact, hasUpdate: hasUpdate
            ).padding(.horizontal, 10))
            window.contentView = host
            window.setContentSize(NSSize(width: compact ? 58 : 180, height: host.fittingSize.height))
            window.makeKeyAndOrderFront(nil)
            try await Task.sleep(for: .milliseconds(100))
            let bounds = host.convert(host.bounds, to: nil)
            let height = host.fittingSize.height
            let width = compact ? 38.0 : bounds.width - 20
            // Start at the bottom row, independent of the system section header font.
            let rowHeight: CGFloat = 36
            let stride = rowHeight + (compact ? 6 : 3)
            let pages = WorkspacePage.allCases
            let extra = height - rowHeight - CGFloat(pages.count - 1) * stride
            let sectionGap = compact ? extra : (extra + 12) / 2
            var bottom = bounds.midY - height / 2
            for page in pages.reversed() {
                if page == .learning { bottom += sectionGap }
                let row = NSRect(x: bounds.midX - width / 2, y: bottom, width: width, height: rowHeight)
                bottom += stride
                let locations = compact ? [row.midX] : [row.minX + 18, row.midX, row.maxX - 9]
                for x in locations {
                    model.page = page == .dashboard ? .appearance : .dashboard
                    let location = NSPoint(x: x, y: row.midY)
                    func mouse(_ type: NSEvent.EventType) -> NSEvent {
                        NSEvent.mouseEvent(with: type, location: location, modifierFlags: [],
                                          timestamp: ProcessInfo.processInfo.systemUptime,
                                          windowNumber: window.windowNumber, context: nil,
                                          eventNumber: 1, clickCount: 1, pressure: 1)!
                    }
                    window.sendEvent(mouse(.leftMouseDown))
                    window.sendEvent(mouse(.leftMouseUp))
                    try await Task.sleep(for: .milliseconds(25))
                    XCTAssertEqual(model.page, page, "Click at \(location) in \(row)")
                }
            }
        }
    }
}
