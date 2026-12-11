import SwiftUI

// MARK: - 仪表盘

struct DashboardView: View {
    @EnvironmentObject private var engine: EngineClient
    @State private var hours: StudyHours?
    @State private var loading = false
    @State private var errorText: String?

    private func fmt(_ v: Double) -> String {
        v == v.rounded() ? String(format: "%.0f", v) : String(format: "%.2f", v)
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: DS.gap) {

                PageHeader("仪表盘",
                           subtitle: "曹书恒 · 2026 年度培训进度") {
                    HStack(spacing: 8) {
                        if loading { ProgressView().controlSize(.small) }
                        GlassButton(title: "刷新", icon: "arrow.clockwise") {
                            Task { await refresh() }
                        }
                        .disabled(loading || engine.state != .ready)
                    }
                }

                statGroup

                heroCard

                HStack(alignment: .top, spacing: DS.gap) {
                    weekChart.frame(maxWidth: .infinity)
                    compositionCard.frame(width: 340)
                }

                courseTable
            }
            .padding(.horizontal, DS.padX)
            .padding(.bottom, 26)
        }
        // 引擎就绪后自动同步一次学时（不需要用户手动点刷新）
        .task {
            // 等引擎握手完成
            for _ in 0..<40 {
                if engine.state == .ready { break }
                if engine.state == .failed { return }
                try? await Task.sleep(for: .milliseconds(250))
            }
            guard engine.state == .ready else { return }
            await refresh()
        }
    }

    // MARK: 指标卡组

    private var statGroup: some View {
        StatGroup {
            StatColumn(
                label: "集中培训",
                tint: DS.C.orange,
                value: hours.map { fmt($0.central) } ?? "—",
                unit: "学时",
                foot: hours.map { "应训 \(fmt($0.requiredCentral)) 学时" } ?? "点击刷新同步",
                spark: [40, 52, 48, 66, 72, 80, 78, 92],
                barLeft: hours.map {
                    $0.central > $0.requiredCentral
                    ? "已超出目标 \(fmt($0.central - $0.requiredCentral)) 学时"
                    : "还需 \(fmt($0.requiredCentral - $0.central)) 学时"
                } ?? "未同步"
            )
            StatDivider()
            StatColumn(
                label: "网络自学",
                tint: DS.C.yellow,
                value: hours.map { fmt($0.online) } ?? "—",
                unit: "学时",
                foot: hours.map { "应训 \(fmt($0.requiredOnline)) 学时" } ?? "点击刷新同步",
                spark: [12, 18, 16, 24, 30, 36, 42, 51],
                barLeft: hours.map {
                    $0.online > $0.requiredOnline
                    ? "已超出目标 \(fmt($0.online - $0.requiredOnline)) 学时"
                    : "还需 \(fmt($0.requiredOnline - $0.online)) 学时"
                } ?? "未同步"
            )
            StatDivider()
            StatColumn(
                label: "本次已学",
                tint: DS.C.green,
                value: "—",
                unit: "学时",
                foot: "尚未开始 · 点击开始学习任务",
                barLeft: errorText ?? "等待中",
                showViewAll: false
            )
        }
    }

    // MARK: Hero

    private var heroCard: some View {
        GlassCard(cornerRadius: DS.rCard, padding: 18,
                  tint: DS.Brand.primary.opacity(0.10)) {
            HStack(spacing: 16) {
                RoundedRectangle(cornerRadius: 11, style: .continuous)
                    .fill(.white.opacity(0.75))
                    .frame(width: 44, height: 44)
                    .overlay(
                        Image(systemName: "book.closed")
                            .font(.system(size: 19))
                            .foregroundStyle(DS.Brand.primary)
                    )

                VStack(alignment: .leading, spacing: 2) {
                    Text("当前任务")
                        .font(.system(size: 11.5, weight: .semibold))
                        .foregroundStyle(DS.Brand.primaryDeep)
                    Text(engine.state == .ready ? "已就绪，等待开始" : "正在准备学习任务…")
                        .font(.system(size: 18, weight: .semibold))
                        .tracking(-0.3)
                    Text(engine.state == .ready
                         ? "在「学习方式」页配置任务后开始"
                         : "正在启动浏览器并读取课程列表")
                        .font(.system(size: 12.5))
                        .foregroundStyle(DS.C.text2)
                }

                Spacer()
                GlassButton(title: "开始学习", kind: .primary) { }
            }
        }
    }

    // MARK: 近 7 天

    private var weekChart: some View {
        GlassCard {
            VStack(alignment: .leading, spacing: 14) {
                PanelHead("近 7 天学习", subtitle: "每日累计学时") {
                    HStack(spacing: 5) {
                        Text("本周").font(.system(size: 12.5))
                        Image(systemName: "chevron.down").font(.system(size: 9))
                    }
                    .foregroundStyle(DS.C.text2)
                }

                let values: [Double] = [0.38, 0.62, 0.88, 0.54, 0.71, 0.96, 0.44]
                let labels = ["周三", "周四", "周五", "周六", "周日", "周一", "今天"]
                HStack(alignment: .bottom, spacing: 6) {
                    ForEach(Array(values.enumerated()), id: \.offset) { i, v in
                        VStack(spacing: 7) {
                            RoundedRectangle(cornerRadius: 4, style: .continuous)
                                .fill(v > 0.8 ? DS.C.blue.opacity(0.85)
                                              : DS.C.blue.opacity(0.16))
                                .frame(height: 130 * v)
                            Text(labels[i])
                                .font(.system(size: 10.5))
                                .foregroundStyle(DS.C.text3)
                        }
                        .frame(maxWidth: .infinity)
                    }
                }
                .frame(height: 148, alignment: .bottom)
            }
        }
    }

    // MARK: 学时构成

    private var compositionCard: some View {
        GlassCard {
            VStack(alignment: .leading, spacing: 14) {
                PanelHead("学时构成",
                          subtitle: "今年已完成 \(hours.map { fmt($0.total) } ?? "—") 学时")
                HStack(spacing: 18) {
                    DRing(value: hours?.progress ?? 0,
                          size: 92, tint: DS.C.orange, tint2: DS.C.yellow)
                    VStack(spacing: 10) {
                        legendRow(color: DS.C.orange, name: "集中培训",
                                  value: hours.map { fmt($0.central) } ?? "—")
                        legendRow(color: DS.C.yellow, name: "网络自学",
                                  value: hours.map { fmt($0.online) } ?? "—")
                        legendRow(color: Color.primary.opacity(0.10), name: "待完成",
                                  value: "—")
                    }
                }
            }
        }
    }

    private func legendRow(color: Color, name: String, value: String) -> some View {
        HStack(spacing: 8) {
            RoundedRectangle(cornerRadius: 2).fill(color).frame(width: 8, height: 8)
            Text(name).font(.system(size: 13))
            Spacer()
            Text(value)
                .font(.system(size: 13, weight: .semibold).monospacedDigit())
        }
    }

    // MARK: 课程表

    private var courseTable: some View {
        GlassCard(padding: 0) {
            VStack(alignment: .leading, spacing: 0) {
                PanelHead("课程进度", subtitle: "共 \(courses.count) 门课程，1 门已完成") {
                    HStack(spacing: 5) {
                        Text("全部").font(.system(size: 12.5))
                        Image(systemName: "chevron.down").font(.system(size: 9))
                    }
                    .foregroundStyle(DS.C.text2)
                }
                .padding(.horizontal, 18)
                .padding(.top, 16)
                .padding(.bottom, 14)

                Grid(alignment: .leading, horizontalSpacing: 10, verticalSpacing: 0) {
                    GridRow {
                        Text("课程").frame(maxWidth: .infinity, alignment: .leading)
                        Text("状态").frame(width: 78, alignment: .leading)
                        Text("进度").frame(width: 56, alignment: .trailing)
                        Text("用时").frame(width: 76, alignment: .trailing)
                    }
                    .font(.system(size: 12))
                    .foregroundStyle(DS.C.text3)
                    .padding(.horizontal, 18)
                    .padding(.bottom, 9)

                    ForEach(Array(courses.enumerated()), id: \.offset) { _, c in
                        Rectangle()
                            .fill(DS.C.lineSoft)
                            .frame(height: 1)
                            .padding(.horizontal, 18)
                        GridRow {
                            HStack(spacing: 8) {
                                Circle().fill(c.dot).frame(width: 7, height: 7)
                                Text(c.title).font(.system(size: 13))
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                            DChip(text: c.stateText, kind: c.chip)
                                .frame(width: 78, alignment: .leading)
                            Text(c.progressText)
                                .font(.system(size: 13).monospacedDigit())
                                .foregroundStyle(c.dim ? DS.C.text3 : DS.C.text)
                                .frame(width: 56, alignment: .trailing)
                            Text(c.timeText)
                                .font(.system(size: 13).monospacedDigit())
                                .foregroundStyle(c.dim ? DS.C.text3
                                                 : (c.done ? DS.C.green : DS.C.text2))
                                .frame(width: 76, alignment: .trailing)
                        }
                        .padding(.horizontal, 18)
                        .padding(.vertical, 9)
                    }
                }
                .padding(.bottom, 10)
            }
        }
    }

    private struct Course {
        let title: String
        let dot: Color
        let stateText: String
        let chip: DChip.Kind
        let progressText: String
        let timeText: String
        let dim: Bool
        var done: Bool = false
    }

    private var courses: [Course] {
        [
            Course(title: "数据安全概述", dot: DS.C.green,
                   stateText: "已完成", chip: .ok,
                   progressText: "100%", timeText: "12 分钟", dim: false, done: true),
            Course(title: "个人信息保护实务", dot: DS.Brand.primary,
                   stateText: "学习中", chip: .live,
                   progressText: "46%", timeText: "剩 18 分钟", dim: false),
            Course(title: "客户信息合规要点", dot: Color.primary.opacity(0.18),
                   stateText: "等待中", chip: .wait,
                   progressText: "—", timeText: "—", dim: true),
            Course(title: "关键岗位风险防范", dot: Color.primary.opacity(0.18),
                   stateText: "等待中", chip: .wait,
                   progressText: "—", timeText: "—", dim: true),
        ]
    }

    // MARK: 数据

    private func refreshIfReady() async {
        guard engine.state == .ready else { return }
        await refresh()
    }

    private func refresh() async {
        guard engine.state == .ready else { return }
        loading = true
        errorText = nil
        defer { loading = false }

        await withCheckedContinuation { (c: CheckedContinuation<Void, Never>) in
            engine.initLearner(headless: true, browser: "chrome") { result in
                if case .failure(let e) = result { errorText = e.localizedDescription }
                c.resume()
            }
        }
        guard errorText == nil else { return }

        await withCheckedContinuation { (c: CheckedContinuation<Void, Never>) in
            engine.fetchStudyHours { result in
                switch result {
                case .success(let h): hours = h
                case .failure(let e): errorText = e.localizedDescription
                }
                c.resume()
            }
        }
    }
}