import SwiftUI
import TranscriberCore

struct ContentView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.colorScheme) private var systemScheme

    var body: some View {
        @Bindable var model = model
        let palette = model.theme.palette(for: model.theme.colorScheme ?? systemScheme)

        NavigationSplitView {
            HistoryPanel()
                .navigationSplitViewColumnWidth(min: 220, ideal: 260, max: 340)
        } detail: {
            VStack(spacing: 0) {
                Header()
                Divider().overlay(palette.border)
                ScrollView {
                    VStack(spacing: 20) {
                        HomeView()
                        StatusBar()
                        if !model.segments.isEmpty { ResultView() }
                    }
                    .padding(24)
                    .frame(maxWidth: 1000)
                    .frame(maxWidth: .infinity)
                }
            }
            .background(palette.background)
        }
        .environment(\.palette, palette)
        .preferredColorScheme(model.theme.colorScheme)
        .foregroundStyle(palette.text)
        .tint(palette.accent)
        .confirmationDialog(
            "Discard unsaved transcript edits?", isPresented: $model.showingConfirmDiscard, titleVisibility: .visible
        ) {
            Button("Discard Edits", role: .destructive) { model.confirmDiscard() }
            Button("Keep Editing", role: .cancel) {}
        } message: {
            Text("Your edits to the current result have not been saved.")
        }
    }
}

struct Header: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette

    var body: some View {
        @Bindable var model = model
        HStack(spacing: 12) {
            Image(systemName: "waveform.badge.mic")
                .font(.title2)
                .foregroundStyle(palette.accent)
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 2) {
                Text("Local Transcriber").font(.title2.bold())
                Text("Speech to text on this Mac. Nothing is uploaded.")
                    .font(.caption).foregroundStyle(palette.muted)
            }
            Spacer()
            Picker("Theme", selection: $model.theme) {
                ForEach(AppTheme.allCases) { Text($0.rawValue).tag($0) }
            }
            .frame(maxWidth: 280)
            .accessibilityHint("Changes colors only; transcripts are not affected.")
        }
        .padding(.horizontal, 24)
        .padding(.vertical, 14)
        .background(palette.panel)
    }
}

struct StatusBar: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            switch model.phase {
            case .processing:
                ProgressView().controlSize(.small)
            case .failed:
                Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(.orange)
                    .accessibilityLabel("Error")
            case .recording:
                Image(systemName: "record.circle").foregroundStyle(.red).accessibilityLabel("Recording")
            case .idle:
                Image(systemName: "info.circle").foregroundStyle(palette.muted).accessibilityHidden(true)
            }
            Text(model.status)
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
            if case .processing = model.phase {
                Button("Cancel") { model.cancelJob() }
            }
            if case .failed = model.phase {
                if model.selectedFile != nil { Button("Retry") { model.transcribeSelected() } }
                Button("Choose Another File") { model.chooseFile() }
            }
        }
        .padding(12)
        .background(palette.surface, in: RoundedRectangle(cornerRadius: 10))
        .accessibilityElement(children: .contain)
        .accessibilityLabel("Status")
    }
}
