import SwiftUI
import TranscriberCore

/// Central area: record and import, with the spider web behind them.
struct HomeView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette

    var body: some View {
        @Bindable var model = model
        ZStack {
            SpiderWebView(level: model.phase == .recording ? model.recordingLevel : 0)
                .accessibilityHidden(true)

            VStack(spacing: 16) {
                Button(action: model.toggleRecording) {
                    Label(model.phase == .recording ? "Stop" : "Record",
                          systemImage: model.phase == .recording ? "stop.fill" : "mic.fill")
                        .frame(minWidth: 150)
                }
                .buttonStyle(AccentButtonStyle())
                .disabled(isProcessing)
                .keyboardShortcut("r", modifiers: .command)
                .accessibilityHint(model.phase == .recording ? "Stops and transcribes the recording." : "Starts recording from the microphone.")

                Group {
                    if model.phase == .recording {
                        Text("Recording \(elapsed) · \(model.microphoneName ?? "microphone")")
                            .monospacedDigit()
                    } else {
                        Text(model.microphoneName.map { "Microphone: \($0)" } ?? "No microphone found. You can still import a file.")
                    }
                }
                .font(.callout)
                .foregroundStyle(palette.muted)

                HStack(spacing: 10) {
                    Button("Import File…", action: model.chooseFile)
                        .disabled(model.isBusy)
                    if let file = model.selectedFile, model.phase != .recording {
                        Text("\(file.lastPathComponent) · \(file.pathExtension.uppercased())")
                            .lineLimit(1).truncationMode(.middle)
                            .foregroundStyle(palette.muted)
                        Button("Transcribe", action: model.transcribeSelected)
                            .buttonStyle(.borderedProminent)
                            .disabled(model.isBusy)
                    }
                }

                OptionsRow()
            }
            .padding(24)
            .background(palette.panel.opacity(0.88), in: RoundedRectangle(cornerRadius: 16))
            .overlay(RoundedRectangle(cornerRadius: 16).stroke(palette.border))
        }
        .frame(minHeight: 340)
    }

    private var isProcessing: Bool {
        if case .processing = model.phase { return true }
        return false
    }

    private var elapsed: String {
        let total = Int(model.recordingSeconds)
        return String(format: "%d min %02d s", total / 60, total % 60)
    }
}

private struct OptionsRow: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette

    var body: some View {
        @Bindable var model = model
        VStack(alignment: .leading, spacing: 8) {
            Picker("Speech model", selection: $model.speechModel) {
                ForEach(SpeechModel.allCases, id: \.self) { option in
                    Text(option.displayName + (model.installedModels.contains(option) ? "" : " (downloads on first use)"))
                        .tag(option)
                }
            }
            .disabled(model.isBusy)
            Text(model.speechModel.summary).font(.caption).foregroundStyle(palette.muted)
            Toggle("Identify speakers", isOn: $model.identifySpeakers)
                .disabled(model.isBusy)
            Text("Speaker labels are estimates and may be wrong. Names you assign are never inferred or verified.")
                .font(.caption).foregroundStyle(palette.muted)
                .fixedSize(horizontal: false, vertical: true)
        }
        .frame(maxWidth: 460)
    }
}
