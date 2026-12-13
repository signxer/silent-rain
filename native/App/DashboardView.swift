import SwiftUI

struct DashboardView: View {
    @EnvironmentObject private var model: WorkspaceModel
    @Environment(\.controlActiveState) private var windowState
    @Namespace private var controls
    @State private var confirmStop = false
    @State private var selected: Int?
    @State private var pointer: CGPoint = .zero
    let reducedMotion: Bool

    var body: some View {
        GeometryReader { geometry in
            let width = geometry.size.width
            let compact = width < 800
            VStack(spacing: 0) {
                ScrollView {
                    VStack(spacing: 0) {
                        hero(width: width, compact: compact, short: geometry.size.height < 650)
                        summary(compact: compact)
                            .padding(.horizontal, compact ? 16 : 28)
                            .padding(.top, -34)
                        workerPanel(compact: compact)
                            .padding(.horizontal, compact ? 22 : 36)
                            .padding(.top, 23)
                    }
                    .padding(.bottom, 22)
                    .frame(maxWidth: 1200)
                    .frame(maxWidth: .infinity)
                }
                .mask {
                    VStack(spacing: 0) {
                        Color.black
                        if model.showLogs {
                            LinearGradient(colors: [.black, .clear], startPoint: .top, endPoint: .bottom)
                                .frame(height: 14)
                        }
                    }
                }
                .task(id: rotate) {
                    while rotate && !Task.isCancelled {
                        do { try await Task.sleep(for: .milliseconds(6500)) }
                        catch { return }
                        let list = candidates
                        if let first = list.first, let current = focused {
                            selected = list.first(where: { $0.id > current.id })?.id ?? first.id
                        }
                    }
                }
                .onChange(of: model.phase) { selected = nil }
                if model.showLogs {
                    LogsPanel(availableHeight: geometry.size.height, reducedMotion: reducedMotion)
                        .padding(.horizontal, compact ? 16 : 28)
                        .padding(.top, 6)
                        .padding(.bottom, compact ? 12 : 18)
                        .frame(maxWidth: 1200)
                        .transition(reducedMotion ? .opacity : .move(edge: .bottom).combined(with: .opacity))
                }
            }
        }
        .alert("停止学习？", isPresented: $confirmStop) {
            Button("继续学习", role: .cancel) {}
            Button("停止", role: .destructive) { Task { await model.stop() } }
        } message: {
            Text("当前任务会在安全检查点停止，已完成的学习进度会保留。")
        }
    }

    private var candidates: [WorkerSnapshot] {
        let idle = ["等待下一门", "检查课程队列", "空闲", "目标达成", "已停止"]
        return model.workers.values.filter { $0.active && $0.progress != 100 && !idle.contains($0.status) }
            .sorted { $0.id < $1.id }
    }

    private var rotate: Bool {
        !reducedMotion && windowState == .key && model.isLearning && model.prompts.isEmpty
            && !confirmStop && candidates.count > 1
    }

    private var focused: WorkerSnapshot? {
        guard model.isLearning else { return nil }
        let list = candidates
        return list.first { $0.id == selected } ?? list.first ?? model.focusWorker
    }

    private var title: String {
        if let worker = focused { return worker.title }
        return model.status == .running ? model.phaseTitle : model.status.title
    }

    private var statusTint: Color {
        switch model.status {
        case .incomplete, .stopping: .orange
        case .failed: .red
        default: Tide.accent
        }
    }

    private func hero(width: CGFloat, compact: Bool, short: Bool) -> some View {
        let moving = model.status == .running && !confirmStop && model.prompts.isEmpty
        let inset: CGFloat = compact ? 24 : 36
        return VStack(spacing: 0) {
            heroContent(width: width, compact: compact, short: short, moving: moving, inset: inset)
            TaskProgressRail(reducedMotion: reducedMotion)
                .padding(.horizontal, inset)
                .padding(.bottom, 44)
        }
        .background {
            FluxField(running: moving, completed: model.status == .completed, reducedMotion: reducedMotion,
                      focus: focused?.id, pointer: pointer)
                .overlay(alignment: .bottom) {
                    LinearGradient(colors: [.clear, Tide.fog.opacity(0.9), Tide.fog],
                                   startPoint: .top, endPoint: .bottom)
                        .frame(height: 100)
                }
        }
        .onContinuousHover { phase in
            guard moving, !reducedMotion else { return }
            switch phase {
            case .active(let point):
                let x = point.x / max(1, min(1200, width)) * 2 - 1
                let y = point.y / 155 - 1
                if abs(x - pointer.x) + abs(y - pointer.y) > 0.05 { pointer = CGPoint(x: x, y: y) }
            case .ended: pointer = .zero
            }
        }
    }

    private func heroContent(width: CGFloat, compact: Bool, short: Bool, moving: Bool, inset: CGFloat) -> some View {
        let span = min(width, 1200) * (compact ? 0.58 : 0.50)
        return VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 7) {
                Image(systemName: moving ? "waveform" : (model.status == .completed ? "checkmark.circle" : "circle.dotted"))
                    .symbolEffect(.variableColor.iterative, options: .repeating, isActive: moving && !reducedMotion && windowState == .key)
                Text(model.activityTitle)
                if model.isLearning {
                    Text("·")
                    Text(model.configuration.mode.title)
                    if let phase = model.currentPhase { Text("·"); Text(phase.title) }
                }
            }
            .font(.system(size: 13, weight: .semibold))
            .foregroundStyle(statusTint)
            .lineLimit(1)
            Text(title)
                .font(.system(size: compact ? 24 : 32, weight: .semibold))
                .tracking(-0.55)
                .lineLimit(1)
                .help(title)
                .foregroundStyle(Tide.ink)
                .id(title)
                .transition(reducedMotion ? .opacity : .offset(y: 5).combined(with: .opacity))
                .padding(.top, 10)
                .accessibilityIdentifier("task-headline")
                .accessibilityAddTraits(.isHeader)
            if let percent = focused?.progress {
                progress(percent, large: true)
                    .frame(maxWidth: 350)
                    .padding(.top, 12)
                    .accessibilityLabel("当前课程进度")
                    .accessibilityValue("\(hoursText(percent))%")
            }
            Text(heroDetail)
                .font(.system(size: 13))
                .foregroundStyle(Tide.muted)
                .lineLimit(2)
                .help(heroDetail)
                .padding(.top, 8)
                .accessibilityIdentifier("task-detail")
            actions.padding(.top, short ? 14 : 20)
        }
        .animation(reducedMotion ? nil : .easeOut(duration: 0.2), value: title)
        .frame(width: max(260, span - inset), alignment: .leading)
        .padding(.leading, inset)
        .padding(.vertical, short ? 14 : 22)
        .frame(maxWidth: .infinity, minHeight: short ? 193 : (compact ? 214 : 236), alignment: .leading)
    }

    private var heroDetail: String {
        if let message = model.message { return message }
        if model.status == .stopping { return "正在保存进度、结束当前任务" }
        if let worker = focused {
            return ["当前课程", "线程 \(worker.id + 1)", worker.status, worker.eta]
                .filter { !$0.isEmpty && $0 != "-" }
                .joined(separator: " · ")
        }
        if model.active { return "浏览器和学习进度会在这里实时更新" }
        if !model.account.configured { return "保存账号后即可开始学习" }
        if !model.configuration.configured { return "设置培训目标，或粘贴要学习的链接" }
        if model.account.needsLoginChoice { return "开始时可选择使用已存密码，或在浏览器中手动登录。" }
        if model.configuration.mode == .manual {
            return "手动链接 · \(model.configuration.urls.count) 个已保存"
        }
        let configured = TrainingPhase.allCases.filter { model.configuration.goal($0).isEnabled }
        return configured.map(\.title).joined(separator: " · ")
    }

    private var actions: some View {
        GlassEffectContainer(spacing: 9) {
            HStack(spacing: 9) {
                if model.status == .stopping {
                    Label("正在停止", systemImage: "hourglass")
                        .font(.system(size: 13, weight: .semibold))
                        .padding(.horizontal, 13)
                        .frame(height: 38)
                        .modifier(HeroGlass(highlighted: false))
                        .glassEffectID("task", in: controls)
                } else {
                    let (title, icon) = mainAction
                    Button {
                        if model.active {
                            confirmStop = true
                        } else {
                            Task {
                                if model.connected { await model.start() }
                                else { await model.bootstrap() }
                            }
                        }
                    } label: {
                        Label(title, systemImage: icon)
                            .font(.system(size: 13, weight: .semibold))
                            .padding(.horizontal, 13)
                            .frame(height: 38)
                            .modifier(HeroGlass(highlighted: !model.active))
                            .glassEffectID("task", in: controls)
                    }
                    .buttonStyle(.plain)
                    .disabled(model.status == .starting || model.installationRequested)
                    .accessibilityIdentifier("task-action")
                }

                Button { model.page = .learning } label: {
                    Label("学习设置", systemImage: "slider.horizontal.3")
                        .font(.system(size: 13, weight: .medium))
                        .padding(.horizontal, 14)
                        .frame(height: 38)
                        .modifier(HeroGlass(highlighted: false))
                        .glassEffectID("settings", in: controls)
                }
                .buttonStyle(.plain)
            }
        }
        .animation(reducedMotion ? Tide.dissolve : Tide.spring, value: model.status)
    }

    private var mainAction: (String, String) {
        if model.active { return ("停止学习", "stop.fill") }
        if model.status == .failed && !model.connected { return ("重连引擎", "arrow.clockwise") }
        if !model.account.configured { return ("设置账号", "person.crop.circle") }
        if !model.configuration.configured { return ("配置学习", "slider.horizontal.3") }
        if model.status == .stopped { return ("继续学习", "play.fill") }
        return ("开始学习", "play.fill")
    }

    private var hoursTrend: some View {
        let samples = model.hoursHistory
        return Canvas { context, size in
            guard let first = samples.first, let last = samples.last else { return }
            let values = samples.map(\.hours)
            guard let minimum = values.min(), let maximum = values.max() else { return }
            let range = max(0.01, maximum - minimum)
            let span = max(0.01, last.at.timeIntervalSince(first.at))
            var line = Path()
            for (index, sample) in samples.enumerated() {
                let x = 1 + sample.at.timeIntervalSince(first.at) / span * (size.width - 2)
                let y = size.height - 2 - (sample.hours - minimum) / range * (size.height - 4)
                if index == 0 { line.move(to: CGPoint(x: x, y: y)) }
                else { line.addLine(to: CGPoint(x: x, y: y)) }
            }
            var area = line
            area.addLine(to: CGPoint(x: size.width - 1, y: size.height))
            area.addLine(to: CGPoint(x: 1, y: size.height))
            area.closeSubpath()
            context.fill(area, with: .linearGradient(Gradient(colors: [Tide.sea.opacity(0.3), .clear]),
                                                     startPoint: .zero, endPoint: CGPoint(x: 0, y: size.height)))
            context.stroke(line, with: .color(Tide.sea),
                           style: StrokeStyle(lineWidth: 1.5, lineCap: .round, lineJoin: .round))
        }
        .frame(width: 66, height: 32)
        .accessibilityLabel("本次学时趋势")
        .help("本次学习累计学时")
    }

    private func elapsed(at now: Date) -> String {
        guard let start = model.startedAt else { return "—" }
        let elapsed = max(0, Int((model.endedAt ?? now).timeIntervalSince(start)))
        return Duration.seconds(elapsed).formatted(.time(pattern: .hourMinuteSecond))
    }

    private func summary(compact: Bool) -> some View {
        HStack(spacing: 0) {
            ForEach(TrainingPhase.allCases) { phase in
                hourCard(phase, compact: compact)
                Divider()
            }
            metric("本次已学", "clock", model.earnedHours, Tide.accent, sessionNote, compact) {
                if model.hoursHistory.count > 1 { hoursTrend }
            }
        }
        .fixedSize(horizontal: false, vertical: true)
        .padding(.vertical, compact ? 16 : 20)
        .background(Tide.surface, in: .rect(cornerRadius: 22))
        .overlay { RoundedRectangle(cornerRadius: 22).strokeBorder(Tide.edge, lineWidth: 0.5) }
        .shadow(color: .black.opacity(0.045), radius: 10, y: 5)
    }

    private var sessionNote: String {
        if model.manualTotal > 0 { return "已处理 \(model.manualDone) / \(model.manualTotal) 项" }
        guard let progress = model.progress else { return model.startedAt == nil ? "尚未开始" : "等待目标数据" }
        return "本次目标 \(hoursText(progress * 100))%"
    }

    private func metric<Graphic: View>(_ name: String, _ symbol: String, _ value: Double?, _ tint: Color,
                                       _ note: String, _ compact: Bool, @ViewBuilder graphic: () -> Graphic) -> some View {
        HStack(spacing: 6) {
            VStack(alignment: .leading, spacing: 5) {
                HStack(spacing: 6) {
                    Image(systemName: symbol).foregroundStyle(tint)
                    Text(name)
                }
                .font(.system(size: 13, weight: .medium))
                HStack(alignment: .firstTextBaseline, spacing: 5) {
                    Text(value.map(hoursText) ?? "—")
                        .font(.system(size: compact ? 26 : 33, weight: .medium))
                        .monospacedDigit()
                        .tracking(-1)
                        .contentTransition(reducedMotion ? .identity : .numericText())
                    Text("学时").font(.system(size: 12)).foregroundStyle(Tide.muted)
                }
                .lineLimit(1).minimumScaleFactor(0.68)
                Text(note).font(.system(size: compact ? 11 : 12)).foregroundStyle(Tide.muted)
                    .lineLimit(2).help(note)
            }
            .layoutPriority(1)
            Spacer(minLength: 0)
            if !compact {
                ViewThatFits(in: .horizontal) {
                    graphic()
                    Color.clear.frame(width: 0, height: 0)
                }
            }
        }
        .padding(.horizontal, compact ? 13 : 23)
        .frame(maxWidth: .infinity, alignment: .leading)
        .foregroundStyle(Tide.ink)
        .animation(reducedMotion ? nil : Tide.spring, value: value)
        .accessibilityElement(children: .combine)
    }

    private func hourCard(_ phase: TrainingPhase, compact: Bool) -> some View {
        let value = model.hours[phase]
        let target = model.goals[phase]?.target ?? model.required[phase]
        let tint = phase == .central ? Tide.sea : Tide.blue
        let label = model.goals[phase] == nil ? "应训" : "目标"
        let prefix = target.map { "\(label) \(hoursText($0)) · " } ?? ""
        let note = prefix + hourDescription(current: value, target: target)
        return metric(phase.title, phase.icon, value, tint, note, compact) {
            if let value, let target, target > 0 {
                ZStack {
                    Circle().stroke(Tide.edge, lineWidth: 4)
                    Circle().trim(from: 0, to: max(0, min(1, value / target)))
                        .stroke(tint, style: StrokeStyle(lineWidth: 4, lineCap: .round))
                        .rotationEffect(.degrees(-90))
                }
                .frame(width: 46, height: 46)
                .accessibilityHidden(true)
            }
        }
    }

    private func hourDescription(current: Double?, target: Double?) -> String {
        guard let current else { return "等待同步学时" }
        guard let target, target > 0 else { return "累计已训学时" }
        if current == target { return "已达标" }
        if current > target { return "已超出 \(hoursText(current - target)) 学时" }
        return "还需 \(hoursText(target - current)) 学时"
    }

    private func workerPanel(compact: Bool) -> some View {
        VStack(spacing: 0) {
            HStack(spacing: 9) {
                Text("学习线程").foregroundStyle(Tide.ink).font(.system(size: 18, weight: .semibold)).accessibilityAddTraits(.isHeader)
                Text(model.workers.isEmpty ? "\(model.configuration.workers) 可用" : "\(model.workers.count)")
                    .padding(.horizontal, 7).padding(.vertical, 3)
                    .background(Tide.edge, in: .rect(cornerRadius: 7))
                Spacer()
                if model.isLearning, model.startedAt != nil {
                    TimelineView(.periodic(from: .now, by: 1)) { time in
                        HStack(spacing: 12) {
                            if let eta = model.sessionETA { Text(eta == "即将完成" ? eta : "预计剩余 \(eta)") }
                            Text("已运行 \(elapsed(at: time.date))").monospacedDigit()
                        }
                    }
                } else if model.startedAt != nil {
                    Text("已运行 \(elapsed(at: .now))").monospacedDigit()
                }
                if model.internalHours {
                    Text("内部计数 · 估算")
                } else if model.cachedHours {
                    Text("上次同步数据")
                } else if let last = model.lastHoursUpdate {
                    Text("同步于 \(last.formatted(date: .omitted, time: .shortened))")
                }
            }
            .foregroundStyle(Tide.muted)
            .font(.system(size: compact ? 11 : 12))
            .padding(.bottom, 9)

            if model.workers.isEmpty {
                EmptyPanel(icon: "list.bullet.rectangle", title: model.active ? "正在准备课程" : "等待学习任务",
                           detail: "课程名称、进度和预计剩余时间将在这里更新。")
            } else {
                ForEach(model.workers.values.sorted(by: { $0.id < $1.id })) { worker in
                    workerRow(worker, compact: compact)
                    Divider()
                }
            }
        }
    }

    private func progress(_ percent: Double, large: Bool = false) -> some View {
        HStack(spacing: 10) {
            GeometryReader { proxy in
                Capsule().fill(Tide.edge)
                    .overlay(alignment: .leading) {
                        Capsule().fill(LinearGradient(colors: [Tide.accent, Tide.sea],
                                                      startPoint: .leading, endPoint: .trailing))
                            .frame(width: proxy.size.width * percent / 100)
                    }
            }
            .frame(height: 5)
            Text(percent / 100, format: .percent.precision(.fractionLength(0)))
                .font(.system(size: large ? 15 : 13, weight: large ? .semibold : .medium))
                .monospacedDigit().frame(width: large ? 48 : 43, alignment: .trailing)
        }
        .animation(reducedMotion ? nil : .easeOut(duration: 0.25), value: percent)
    }

    private func workerRow(_ worker: WorkerSnapshot, compact: Bool) -> some View {
        let done = worker.progress == 100
        let color = done ? Color.green : (worker.id.isMultiple(of: 2) ? Tide.accent : Tide.blue)
        return Button {
            selected = worker.id
        } label: {
            HStack(spacing: compact ? 8 : 13) {
                Image(systemName: done ? "checkmark.circle" : "play.fill")
                    .foregroundStyle(color)
                    .frame(width: 33, height: 33)
                    .background(color.opacity(0.10), in: .rect(cornerRadius: 11))
                Text(String(format: "%02d", worker.id + 1))
                    .font(.system(size: 11, design: .monospaced))
                    .foregroundStyle(Tide.muted)
                Text(worker.title)
                    .font(.system(size: 13, weight: .medium)).lineLimit(1).help(worker.title)
                    .frame(maxWidth: .infinity, alignment: .leading)
                if let percent = worker.progress {
                    progress(percent).frame(width: compact ? 103 : 196)
                }
                Text(model.isLearning ? worker.eta : "")
                    .foregroundStyle(Tide.muted).frame(width: compact ? 76 : 100, alignment: .trailing)
                Text(model.status == .stopped && !done ? "已停止" : worker.status)
                    .foregroundStyle(color).frame(width: compact ? 66 : 86, alignment: .trailing)
            }
            .font(.system(size: 12)).foregroundStyle(Tide.ink)
            .lineLimit(2)
            .frame(minHeight: 59)
            .contentShape(.rect)
        }
        .buttonStyle(WorkerStyle())
        .disabled(!model.isLearning || done || !worker.active)
        .accessibilityElement(children: .combine)
        .accessibilityHint("在顶部查看这门课程")
    }
}

private struct WorkerStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .background(configuration.isPressed ? Tide.sea.opacity(0.10) : .clear, in: .rect(cornerRadius: 10))
    }
}

private struct HeroGlass: ViewModifier {
    @Environment(\.accessibilityReduceTransparency) private var reducedTransparency
    let highlighted: Bool

    func body(content: Content) -> some View {
        let label = content.foregroundStyle(highlighted ? Color.white : Tide.ink)
        if reducedTransparency {
            label.background(highlighted ? Color(red: 0.04, green: 0.39, blue: 0.44) : Tide.surface, in: .capsule)
        } else {
            label.glassEffect(highlighted ? .regular.tint(Color(red: 0.02, green: 0.42, blue: 0.49)).interactive() : .regular.interactive(), in: .capsule)
        }
    }
}
