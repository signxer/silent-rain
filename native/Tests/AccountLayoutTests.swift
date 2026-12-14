import XCTest
@testable import MoistenNative

final class AccountLayoutTests: XCTestCase {
    @MainActor
    func testManualLoginDoesNotUseBrowserMenuAsIdentity() async {
        let model = WorkspaceModel()
        model.receive("engine.identity", ["name": "陈一"])
        XCTAssertEqual(model.identity, "陈一")
        model.receive("engine.stage", ["phase": "manual_login"])
        XCTAssertTrue(model.identity.isEmpty)
        for text in ["熔炉账号", "个人中心", "登录", "陈一\n我的课程\n退出登录",
                     "李四\u{2028}其他内容", "切换用户", String(repeating: "字", count: 200)] {
            model.receive("engine.identity", ["name": text])
            XCTAssertTrue(model.identity.isEmpty)
            XCTAssertTrue(model.account.username.isEmpty)
        }
        model.receive("engine.identity", ["name": "  王小明  "])
        XCTAssertEqual(model.identity, "王小明")
        XCTAssertTrue(model.account.username.isEmpty)
        XCTAssertEqual(AccountSettings.displayName("阿依·古丽"), "阿依·古丽")
        XCTAssertEqual(AccountSettings.displayName("Alex Lee"), "Alex Lee")
    }
}
