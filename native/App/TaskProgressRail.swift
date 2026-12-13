import SwiftUI

/// A single row on the Flux background. Only the live segment has a display clock.
struct TaskProgressRail: View {
    @EnvironmentObject private var model: WorkspaceModel
    @Environment(\.controlActiveState) private var window
    @State private var visible = true
    let reducedMotion: Bool

    private var stages: [TaskStage] {
        model.syncOnly ? [.login, .collect, .finish] : TaskStage.allCases
    }

    private var interrupted: Bool {
        [.stopping, .stopped, .incomplete, .failed].contains(model.status)
    }

    private var running: Bool {
        model.status == .running && model.prompts.isEmpty
    }

    private func label(_ stage: TaskStage) -> String {
        let name = model.syncOnly && stage == .collect ? "同步" : stage.rawValue
        guard stage == model.taskStage else { return name }
        switch model.status {
        case .stopped: return name + " · 已停止"
        case .stopping: return name + " · 停止中"
        case .failed: return name + " · 异常"
        case .incomplete: return name + " · 未完成"
        case .completed: return "已结束"
        case .running:
            if !model.prompts.isEmpty { return name + " · 待确认" }
            if model.phase == "manual_login" { return "等待登录" }
            if model.phase == "browser" { return "启动浏览器" }
            if model.phase == "syncing" { return "同步学时" }
            if model.phase == "final_sync" { return "同步结果" }
            return name + "中"
        default: return name
        }
    }

    var body: some View {
        let steps = stages
        let current = steps.firstIndex { $0 == model.taskStage } ?? -1
        let finished = model.taskStage == .finish && !model.active && !interrupted
        HStack(spacing: 9) {
            ForEach(steps, id: \.self) { step in
                let index = steps.firstIndex(of: step) ?? 0
                let selected = current == index && !finished
                let done = index < current || finished
                let tint = selected && interrupted ? Color.orange : Tide.sea
                HStack(spacing: 6) {
                    Image(systemName: done ? "checkmark.circle.fill" : selected
                          ? (interrupted ? "pause.circle.fill" : "circle.inset.filled") : "circle")
                        .font(.system(size: 12, weight: .semibold))
                        .foregroundStyle(done || selected ? tint : Tide.muted.opacity(0.6))
                        .shadow(color: selected ? tint.opacity(0.75) : .clear, radius: 4)
                        .accessibilityHidden(true)
                    Text(label(step))
                        .font(.system(size: 12, weight: selected ? .bold : .medium))
                        .foregroundStyle(selected ? Tide.ink : done ? Tide.accent : Tide.muted)
                        .fixedSize()
                }
                .accessibilityElement(children: .combine)
                .accessibilityValue(done ? "已完成" : selected ? "当前阶段" : "待开始")
                if step != .finish {
                    PhaseLink(filled: done, active: selected && running,
                              animate: visible && !reducedMotion && window == .key)
                }
            }
        }
        .frame(height: 26)
        .animation(reducedMotion ? nil : Tide.spring, value: model.taskStage)
        .onScrollVisibilityChange(threshold: 0.1) { visible = $0 }
        .accessibilityElement(children: .contain)
        .accessibilityLabel(model.syncOnly ? "同步进度" : "学习进度")
    }
}

private struct PhaseLink: View {
    let filled: Bool
    let active: Bool
    let animate: Bool

    var body: some View {
        Capsule()
            .fill(Tide.muted.opacity(0.19))
            .frame(height: 1)
            .overlay {
                if filled || active {
                    Capsule()
                        .fill(LinearGradient(colors: [Tide.sea, active ? Tide.blue.opacity(0.3) : Tide.cyan],
                                             startPoint: .leading, endPoint: .trailing))
                        .frame(height: 1.5)
                        .shadow(color: Tide.sea.opacity(0.6), radius: 2)
                }
            }
            .frame(height: 24)
            .overlay {
                if active {
                    TimelineView(.animation(minimumInterval: 1 / 24.0, paused: !animate)) { tick in
                        let t = animate ? tick.date.timeIntervalSinceReferenceDate : 0.9
                        Canvas { context, size in
                            let phase = (t / 2.4).truncatingRemainder(dividingBy: 1)
                            let x = size.width * phase
                            let y = size.height * 0.5
                            let alpha = min(1, min(phase, 1 - phase) * 9)
                            context.opacity = alpha
                            let center = CGPoint(x: x, y: y)
                            context.fill(Path(ellipseIn: CGRect(x: x - 12, y: y - 12, width: 24, height: 24)),
                                         with: .radialGradient(Gradient(colors: [Tide.cyan, Tide.cyan.opacity(0)]),
                                                               center: center, startRadius: 0, endRadius: 12))
                            for i in 0..<26 {
                                let f = Double(i) / 26
                                let px = x - min(62, size.width * 0.6) * f
                                guard px > 0 else { continue }
                                let py = y + sin(t * 4 + Double(i) * 2.4) * (1 + 7 * f)
                                let radius = i == 0 ? 2.2 : 1.35 - f
                                context.opacity = alpha * (1 - f)
                                context.fill(Path(ellipseIn: CGRect(x: px - radius, y: py - radius,
                                                                    width: radius * 2, height: radius * 2)),
                                             with: .color(i == 0 ? .white : i.isMultiple(of: 3) ? Tide.blue : Tide.sea))
                            }
                        }
                    }
                }
            }
            .accessibilityHidden(true)
    }
}
