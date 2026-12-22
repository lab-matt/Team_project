import SwiftUI
import TranscriberCore

/// The result: source details, playback timeline, speaker controls and editable segments.
struct ResultView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            header
            if model.record != nil {
                PlaybackBar()
                if !model.speakers.isEmpty { SpeakerControls() }
            }
            TranscriptList()
        }
        .padding(18)
        .background(palette.panel, in: RoundedRectangle(cornerRadius: 14))
        .overlay(RoundedRectangle(cornerRadius: 14).stroke(palette.border))
    }

    private var header: some View {
        HStack(alignment: .firstTextBaseline) {
            VStack(alignment: .leading, spacing: 4) {
                Text("Transcript").font(.title3.bold())
                if let record = model.record {
                    Text(details(record)).font(.caption).foregroundStyle(palette.muted)
                } else {
                    Text("Preview. Saving when processing finishes.").font(.caption).foregroundStyle(palette.muted)
                }
            }
            Spacer()
            if model.record != nil {
                Button("Restore Original", action: model.restoreOriginal)
                    .help("Put back the transcript text as first produced")
                Button("Save Transcript and Speakers", action: model.saveEdits)
                    .buttonStyle(.borderedProminent)
                    .disabled(!model.hasUnsavedChanges)
                Button("Export…", action: model.export)
            }
        }
    }

    private func details(_ record: ResultRecord) -> String {
        let speakers = record.options["identify_speakers"] == .bool(true) ? "on" : "off"
        let modelName: String
        if case .string(let raw)? = record.options["model"], let m = SpeechModel(rawValue: raw) {
            modelName = m.displayName
        } else {
            modelName = "Cohere Transcribe 2 Nano"
        }
        let unsaved = model.hasUnsavedChanges ? " · Unsaved edits" : ""
        return "Source: \(record.sourceName) (\(record.sourceType)) · Speaker identification \(speakers) · \(modelName)\(unsaved)"
    }
}

private struct PlaybackBar: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 12) {
                Button(action: model.togglePlayback) {
                    Label(model.isPlaying ? "Pause" : "Play", systemImage: model.isPlaying ? "pause.fill" : "play.fill")
                }
                .disabled(model.player == nil)
                .keyboardShortcut(.space, modifiers: [])
                Text("\(clock(model.playhead)) of \(clock(model.duration))")
                    .monospacedDigit().font(.callout).foregroundStyle(palette.muted)
                    .accessibilityLabel("Position \(clock(model.playhead)) of \(clock(model.duration))")
            }
            TimelineBar()
            if let message = model.playbackMessage {
                Text(message).font(.caption).foregroundStyle(.orange)
            }
        }
    }
}

/// Speaker turns colored by speaker, segment ticks, and a draggable playhead.
private struct TimelineBar: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette

    var body: some View {
        GeometryReader { geo in
            let duration = max(model.duration, 0.001)
            let x = { (t: Double) in CGFloat(t / duration) * geo.size.width }
            ZStack(alignment: .leading) {
                RoundedRectangle(cornerRadius: 6).fill(palette.surface)
                ForEach(model.segments) { segment in
                    Rectangle()
                        .fill(model.color(segment.speaker).opacity(segment.speaker == nil ? 0.35 : 0.8))
                        .frame(width: max(2, x(segment.end) - x(segment.start)))
                        .offset(x: x(segment.start))
                }
                Rectangle().fill(palette.text).frame(width: 2).offset(x: x(model.playhead))
            }
            .contentShape(Rectangle())
            .gesture(DragGesture(minimumDistance: 0).onChanged { value in
                model.seek(to: Double(value.location.x / geo.size.width) * duration)
            })
        }
        .frame(height: 28)
        .accessibilityElement()
        .accessibilityLabel("Audio timeline")
        .accessibilityValue("\(clock(model.playhead)) of \(clock(model.duration))")
        .accessibilityAdjustableAction { direction in
            let step = max(1, model.duration / 20)
            model.seek(to: model.playhead + (direction == .increment ? step : -step))
        }
    }
}

private struct SpeakerControls: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette

    var body: some View {
        @Bindable var model = model
        VStack(alignment: .leading, spacing: 8) {
            Text("Speakers").font(.headline)
            ForEach(model.speakers, id: \.self) { speaker in
                HStack(spacing: 10) {
                    ColorPicker("", selection: colorBinding(speaker), supportsOpacity: false)
                        .labelsHidden()
                        .accessibilityLabel("Color for \(model.displayName(speaker))")
                    TextField("Name", text: nameBinding(speaker))
                        .textFieldStyle(.roundedBorder)
                        .frame(maxWidth: 260)
                        .accessibilityLabel("Name for \(speaker)")
                    Text("Detected as \(speaker)").font(.caption).foregroundStyle(palette.muted)
                }
            }
        }
    }

    private func nameBinding(_ speaker: String) -> Binding<String> {
        Binding(
            get: { model.speakerNames[speaker] ?? speaker },
            set: { model.speakerNames[speaker] = $0; model.markEdited() })
    }

    private func colorBinding(_ speaker: String) -> Binding<Color> {
        Binding(
            get: { model.color(speaker) },
            set: { model.speakerColors[speaker] = $0.hexString; model.markEdited() })
    }
}

private struct TranscriptList: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette

    var body: some View {
        @Bindable var model = model
        LazyVStack(alignment: .leading, spacing: 6) {
            ForEach($model.segments) { $segment in
                let active = model.activeSegmentID == segment.id && model.player != nil
                HStack(alignment: .firstTextBaseline, spacing: 10) {
                    Button(clock(segment.start)) { model.seek(to: segment.start) }
                        .buttonStyle(.link)
                        .monospacedDigit()
                        .frame(width: 70, alignment: .leading)
                        .accessibilityLabel("Play from \(clock(segment.start))")
                    if let speaker = segment.speaker {
                        Text(model.displayName(speaker))
                            .font(.callout.bold())
                            .foregroundStyle(model.color(speaker))
                            .frame(width: 110, alignment: .leading)
                            .lineLimit(1)
                    }
                    TextField("Segment text", text: $segment.text, axis: .vertical)
                        .textFieldStyle(.plain)
                        .disabled(model.record == nil)
                        .onChange(of: segment.text) { model.markEdited() }
                        .accessibilityLabel("Segment at \(clock(segment.start))")
                }
                .padding(.vertical, 6)
                .padding(.horizontal, 8)
                .background(active ? palette.accent.opacity(0.14) : .clear, in: RoundedRectangle(cornerRadius: 6))
                .contentShape(Rectangle())
                .onTapGesture { model.seek(to: segment.start) }
            }
        }
    }
}

func clock(_ seconds: Double) -> String {
    let total = max(0, Int(seconds.rounded(.down)))
    return String(format: "%d:%02d", total / 60, total % 60)
}
