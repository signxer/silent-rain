import SwiftUI

private enum LogKind: String, CaseIterable {
    case info = "信息", success = "成功", warning = "警告", error = "错误"

    init(_ level: String) {
        let name = level.lowercased()
        if name.contains("red") || name == "error" { self = .error }
        else if name.contains("yellow") || name.hasPrefix("warn") { self = .warning }
        else if name.contains("green") || name == "success" { self = .success }
        else { self = .info }
    }

    var tint: Color {
        switch self {
        case .info: Tide.blue
        case .success: Tide.accent
        case .warning: .orange
        case .error: .red
        }
    }

    var symbol: String {
        switch self {
        case .info: "info.circle"
        case .success: "checkmark.circle.fill"
        case .warning: "exclamationmark.triangle.fill"
        case .error: "exclamationmark.octagon.fill"
        }
    }
}

struct LogsPanel: View {
    @EnvironmentObject private var model: WorkspaceModel
    @Environment(\.accessibilityReduceTransparency) private var opaque
    @State private var follow = true
    @State private var expanded = false
    @State private var query = ""
    @State private var kind: LogKind?
    @State private var copied = false
    @State private var searching = false
    @FocusState private var searchFocused: Bool
    let availableHeight: CGFloat
    let reducedMotion: Bool

    private var entries: [LearningLog] {
        let term = query.trimmingCharacters(in: .whitespacesAndNewlines)
        if term.isEmpty && kind == nil { return model.logs }
        return model.logs.filter { entry in
            (kind == nil || LogKind(entry.level) == kind)
                && (term.isEmpty || entry.text.localizedCaseInsensitiveContains(term))
        }
    }

    private var motion: Animation { reducedMotion ? Tide.dissolve : Tide.spring }

    var body: some View {
        let visible = entries
        VStack(spacing: 0) {
            header(visible)
            if searching {
                HStack(spacing: 8) {
                    Image(systemName: "magnifyingglass").foregroundStyle(Tide.muted)
                    TextField("搜索日志", text: $query)
                        .textFieldStyle(.plain)
                        .focused($searchFocused)
                        .onExitCommand { closeSearch() }
                    Button("完成") { closeSearch() }.buttonStyle(.borderless)
                }
                .padding(.horizontal, 18)
                .frame(height: 34)
                .transition(.opacity)
            }
            Divider()
            if visible.isEmpty {
                HStack(spacing: 9) {
                    Image(systemName: model.logs.isEmpty ? "text.alignleft" : "magnifyingglass")
                    Text(model.logs.isEmpty ? "等待第一条运行记录" : "没有匹配的日志")
                    if !model.logs.isEmpty {
                        Button("清除筛选") { kind = nil; query = "" }.buttonStyle(.borderless)
                    }
                }
                .foregroundStyle(Tide.muted)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                timeline(visible)
            }
        }
        .frame(height: expanded ? availableHeight * 0.72 : min(254, max(174, availableHeight * 0.27)))
        .background(Tide.surface)
        .clipShape(.rect(cornerRadius: 22))
        .overlay { RoundedRectangle(cornerRadius: 22).strokeBorder(Tide.edge, lineWidth: 0.7) }
        .shadow(color: .black.opacity(0.075), radius: 12, y: 4)
        .task(id: copied) {
            guard copied else { return }
            try? await Task.sleep(for: .milliseconds(1400))
            if !Task.isCancelled { copied = false }
        }
    }

    private func header(_ visible: [LearningLog]) -> some View {
        HStack(spacing: 9) {
            Image(systemName: "terminal.fill")
                .font(.system(size: 17)).foregroundStyle(Tide.accent)
            Text("运行日志").font(.system(size: 15, weight: .semibold))
                .foregroundStyle(Tide.ink).accessibilityAddTraits(.isHeader)
            Text("\(visible.count)")
                .monospacedDigit().font(.system(size: 11, weight: .medium))
                .foregroundStyle(Tide.muted)
                .padding(.horizontal, 6).padding(.vertical, 2)
                .background(Tide.edge, in: .capsule)
            Spacer(minLength: 0)
            Menu {
                Picker("日志级别", selection: $kind) {
                    Text("全部").tag(nil as LogKind?)
                    ForEach(LogKind.allCases, id: \.self) { option in
                        Label(option.rawValue, systemImage: option.symbol).tag(Optional(option))
                    }
                }
            } label: {
                Label(kind?.rawValue ?? "全部", systemImage: "line.3.horizontal.decrease")
                    .font(.system(size: 12, weight: .medium))
            }
            .menuStyle(.borderlessButton)
            .fixedSize()
            .help("按日志级别筛选")
            GlassEffectContainer(spacing: 5) {
                HStack(spacing: 4) {
                    control("搜索日志", symbol: "magnifyingglass", active: searching) {
                        if searching { closeSearch() }
                        else {
                            withAnimation(motion) { searching = true }
                            searchFocused = true
                        }
                    }
                    control(follow ? "暂停跟随" : "跟随最新日志", symbol: "arrow.down.to.line", active: follow) {
                        follow.toggle()
                    }
                    control(copied ? "已复制" : "复制当前日志", symbol: copied ? "checkmark" : "doc.on.doc") {
                        let lines = visible.map { entry in
                            let time = entry.date.formatted(date: .omitted, time: .standard)
                            return "\(time)  [\(LogKind(entry.level).rawValue)]  \(entry.text)"
                        }
                        NSPasteboard.general.clearContents()
                        copied = NSPasteboard.general.setString(lines.joined(separator: "\n"), forType: .string)
                    }
                    .disabled(visible.isEmpty)
                    control(expanded ? "还原日志" : "展开日志",
                            symbol: expanded ? "arrow.down.right.and.arrow.up.left" : "arrow.up.left.and.arrow.down.right") {
                        withAnimation(motion) { expanded.toggle() }
                    }
                    control("关闭日志", symbol: "xmark") {
                        withAnimation(motion) { model.showLogs = false }
                    }
                }
            }
        }
        .padding(.horizontal, 16)
        .frame(height: 50)
        .background {
            ZStack {
                LinearGradient(colors: [Tide.sea.opacity(0.10), Tide.blue.opacity(0.045), .clear],
                               startPoint: .leading, endPoint: .trailing)
                FluxRibbon().opacity(opaque ? 0 : 0.55)
                    .mask(LinearGradient(colors: [.clear, .clear, .white, .clear, .clear],
                                         startPoint: .leading, endPoint: .trailing))
            }
        }
    }

    private func control(_ title: String, symbol: String, active: Bool = false,
                         action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: symbol).font(.system(size: 12, weight: .medium))
                .foregroundStyle(active ? Tide.accent : Tide.ink)
                .frame(width: 30, height: 30)
                .contentShape(.circle)
                .glassEffect(active ? .regular.tint(Tide.sea.opacity(0.22)).interactive() : .regular.interactive(), in: .circle)
        }
        .buttonStyle(.plain)
        .help(title).accessibilityLabel(title)
    }

    private func closeSearch() {
        withAnimation(motion) { query = ""; searching = false }
    }

    private func timeline(_ entries: [LearningLog]) -> some View {
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 0) {
                    ForEach(entries) { entry in
                        LogRow(entry: entry)
                    }
                }
                .padding(.horizontal, 18)
                .padding(.vertical, 6)
            }
            .onScrollPhaseChange { _, phase in
                if phase == .interacting { follow = false }
            }
            .onChange(of: entries.last?.id, initial: true) {
                if follow, let last = entries.last { proxy.scrollTo(last.id, anchor: .bottom) }
            }
            .onChange(of: follow) {
                if follow, let last = entries.last { proxy.scrollTo(last.id, anchor: .bottom) }
            }
            .onChange(of: expanded) {
                if follow, let last = entries.last { proxy.scrollTo(last.id, anchor: .bottom) }
            }
        }
    }
}

private struct LogRow: View {
    let entry: LearningLog

    var body: some View {
        let kind = LogKind(entry.level)
        HStack(alignment: .top, spacing: 11) {
            Text(entry.date, format: .dateTime.hour(.twoDigits(amPM: .omitted)).minute().second())
                .font(.system(size: 11, design: .monospaced))
                .foregroundStyle(Tide.muted).frame(width: 61, height: 20, alignment: .leading)
            SignalDot(tint: kind.tint).frame(height: 20)
            Label(kind.rawValue, systemImage: kind.symbol)
                .font(.system(size: 11, weight: .medium))
                .foregroundStyle(kind == .info ? Tide.muted : kind.tint)
                .frame(width: 55, height: 20)
                .background(kind.tint.opacity(0.09), in: .capsule)
            Text(entry.text)
                .font(.system(size: 12))
                .foregroundStyle(Tide.ink)
                .textSelection(.enabled)
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, minHeight: 20, alignment: .leading)
        }
        .padding(.vertical, 5)
        .background(alignment: .leading) {
            Rectangle().fill(Tide.edge).frame(width: 1).padding(.leading, 79)
        }
    }
}
