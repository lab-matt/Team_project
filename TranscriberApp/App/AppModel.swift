import AppKit
import AVFoundation
import Observation
import SwiftUI
import TranscriberCore
import UniformTypeIdentifiers

/// One editable transcript row.
struct EditableSegment: Identifiable, Equatable {
    let id = UUID()
    var start: Double
    var end: Double
    var text: String
    var speaker: String?
}

enum Phase: Equatable {
    case idle
    case recording
    case processing(ProcessingStage)
    case failed(String)
}

/// App state and actions. All UI-facing work happens on the main actor.
@MainActor
@Observable
final class AppModel {
    // Settings
    var theme: AppTheme { didSet { defaults.set(theme.rawValue, forKey: "theme") } }
    var speechModel: SpeechModel { didSet { defaults.set(speechModel.rawValue, forKey: "model"); warmUp() } }
    var identifySpeakers: Bool { didSet { defaults.set(identifySpeakers, forKey: "speakers"); warmUp() } }
    var srtFolder: URL { didSet { defaults.set(srtFolder.path, forKey: "srtFolder") } }

    // State
    var phase: Phase = .idle
    var status = "Ready. Record speech or import an audio or video file."
    var selectedFile: URL?
    var history: [ResultRecord] = []
    var installedModels: Set<SpeechModel> = []
    var microphoneName: String? = Recorder.defaultMicrophoneName
    var recordingLevel: Float = 0
    var recordingSeconds: Double = 0

    // Active result
    var record: ResultRecord?
    var segments: [EditableSegment] = []
    var speakerNames: [String: String] = [:]
    var speakerColors: [String: String] = [:]
    var hasUnsavedChanges = false
    var showingConfirmDiscard = false
    private var pendingAfterConfirm: (() -> Void)?

    // Playback
    var player: AVAudioPlayer?
    var playhead: Double = 0
    var isPlaying = false
    var playbackMessage: String?

    private let defaults = UserDefaults.standard
    private let service = TranscriptionService()
    private let recorder = Recorder()
    private var job: Task<Void, Never>?
    private var ticker: Timer?

    init() {
        theme = AppTheme(rawValue: defaults.string(forKey: "theme") ?? "") ?? .system
        speechModel = SpeechModel(rawValue: defaults.string(forKey: "model") ?? "") ?? .nano
        identifySpeakers = defaults.object(forKey: "speakers") as? Bool ?? true
        srtFolder = defaults.string(forKey: "srtFolder").map { URL(fileURLWithPath: $0) }
            ?? AppPaths.appSupport.appendingPathComponent("srt", isDirectory: true)
        refreshHistory()
        Task {
            await refreshInstalledModels()
            warmUp()
        }
    }

    /// Prepares the selected models in the background so the next job starts quickly.
    /// The first launch after installing compiles them for the Neural Engine (can take
    /// about a minute); later launches take under a second.
    func warmUp() {
        let model = speechModel
        let speakers = identifySpeakers
        Task {
            await service.engine.warmUp(model, speakers: speakers)
        }
    }

    var store: ResultStore { ResultStore(srtDirectory: srtFolder) }
    var isBusy: Bool {
        if case .processing = phase { return true }
        return phase == .recording
    }

    // MARK: Models

    func refreshInstalledModels() async {
        var installed: Set<SpeechModel> = []
        for model in SpeechModel.allCases where await service.engine.isInstalled(model) { installed.insert(model) }
        installedModels = installed
    }

    // MARK: Import, record, transcribe

    func chooseFile() {
        guarded { [self] in
            let panel = NSOpenPanel()
            panel.allowedContentTypes = ["wav", "mp3", "m4a", "mp4", "mov"].compactMap { UTType(filenameExtension: $0) }
            panel.allowsMultipleSelection = false
            panel.message = "Choose a WAV, MP3, M4A, MP4, or MOV file."
            guard panel.runModal() == .OK, let url = panel.url else { return }
            do {
                try MediaDecoder.validate(url)
                selectedFile = url
                phase = .idle
                announce("Selected \(url.lastPathComponent) (\(url.pathExtension.uppercased())). Choose Transcribe to begin.")
            } catch {
                selectedFile = nil
                fail(error.localizedDescription)
            }
        }
    }

    func transcribeSelected() {
        guard let file = selectedFile else { return }
        guarded { [self] in startJob(file) }
    }

    func toggleRecording() {
        if phase == .recording { stopRecording() } else { guarded { [self] in startRecording() } }
    }

    private func startRecording() {
        Task {
            do {
                microphoneName = Recorder.defaultMicrophoneName
                try await recorder.start { [weak self] level in
                    Task { @MainActor in self?.recordingLevel = level }
                }
                phase = .recording
                recordingSeconds = 0
                announce("Recording\(microphoneName.map { " from \($0)" } ?? ""). Choose Stop to finish.")
                ticker = Timer.scheduledTimer(withTimeInterval: 0.25, repeats: true) { [weak self] _ in
                    Task { @MainActor in
                        guard let self else { return }
                        self.recordingSeconds = self.recorder.elapsedSeconds
                    }
                }
            } catch {
                fail(error.localizedDescription)
            }
        }
    }

    private func stopRecording() {
        ticker?.invalidate()
        recordingLevel = 0
        let name = "Recording \(Date().formatted(.iso8601.year().month().day().time(includingFractionalSeconds: false)).replacingOccurrences(of: ":", with: "-")).wav"
        let url = AppPaths.appSupport.appendingPathComponent("recordings/\(name)")
        do {
            try recorder.stop(saveTo: url)
            selectedFile = url
            startJob(url)
        } catch {
            fail("The recording could not be saved. \(error.localizedDescription)")
        }
    }

    private func startJob(_ file: URL) {
        stopPlayback()
        let model = speechModel
        let speakers = identifySpeakers
        phase = .processing(.preparingMedia)
        announce("Preparing media")
        job = Task {
            do {
                let output = try await service.run(
                    file, model: model, identifySpeakers: speakers,
                    progress: { stage in Task { @MainActor in self.phase = .processing(stage); self.announce(stage.rawValue) } },
                    onTranscript: { early in Task { @MainActor in self.showPreview(early, speakersPending: speakers) } })
                let saved = try store.save(
                    sourceName: file.lastPathComponent, segments: output.segments, turns: output.turns,
                    samples: output.samples, identifySpeakers: speakers, model: model)
                await refreshInstalledModels()
                refreshHistory()
                load(saved)
                phase = .idle
                announce(output.segments.isEmpty
                    ? "No speech was detected. Try another file or recording."
                    : "Transcription finished and saved. \(output.segments.count) segments.")
            } catch is CancellationError {
                phase = .idle
                announce("Processing cancelled. Choose a file or record again.")
            } catch {
                fail(error.localizedDescription)
            }
        }
    }

    func cancelJob() {
        job?.cancel()
        announce("Cancelling…")
    }

    private func showPreview(_ output: TranscriptionOutput, speakersPending: Bool) {
        record = nil
        segments = output.segments.map { EditableSegment(start: $0.start, end: $0.end, text: $0.text, speaker: nil) }
        speakerNames = [:]
        speakerColors = [:]
        if speakersPending { announce("Transcript ready. Identifying speakers…") }
    }

    // MARK: Results and history

    func refreshHistory() { history = store.loadAll() }

    func open(_ record: ResultRecord) {
        guarded { [self] in load(record) }
    }

    private func load(_ record: ResultRecord) {
        stopPlayback()
        self.record = record
        speakerNames = record.speakerNames
        speakerColors = record.speakerColors
        let lines = record.currentSegments()
        segments = zip(record.segments, lines).map { saved, current in
            EditableSegment(start: saved.start, end: saved.end, text: current.text, speaker: saved.speaker)
        }
        hasUnsavedChanges = false
        preparePlayer()
    }

    func delete(_ target: ResultRecord) {
        store.delete(target)
        if record?.id == target.id {
            stopPlayback()
            record = nil
            segments = []
            hasUnsavedChanges = false
        }
        refreshHistory()
        announce("Removed \(target.sourceName) and its saved files.")
    }

    var speakers: [String] {
        var seen: [String] = []
        for case let speaker? in segments.map(\.speaker) where !seen.contains(speaker) { seen.append(speaker) }
        return seen
    }

    func displayName(_ speaker: String) -> String { speakerNames[speaker] ?? speaker }

    func color(_ speaker: String?) -> Color {
        guard let speaker else { return .secondary }
        return Color(hex: speakerColors[speaker] ?? ResultStore.speakerColors[0])
    }

    func markEdited() { hasUnsavedChanges = record != nil }

    func saveEdits() {
        guard var current = record else { return }
        current.speakerNames = speakerNames
        current.speakerColors = speakerColors
        current.currentTranscript = segments.map { segment in
            segment.speaker.map { "\(displayName($0)): \(segment.text)" } ?? segment.text
        }.joined(separator: "\n")
        do {
            try store.persist(current)
            record = current
            hasUnsavedChanges = false
            refreshHistory()
            announce("Saved transcript and speakers. The SRT file was updated.")
        } catch {
            fail(error.localizedDescription)
        }
    }

    func restoreOriginal() {
        guard let record else { return }
        let original = record.originalTranscript.components(separatedBy: "\n")
        for index in segments.indices where index < original.count { segments[index].text = original[index] }
        hasUnsavedChanges = true
        announce("Restored the original transcript text. Choose Save to keep it.")
    }

    func export() {
        guard let record else { return }
        if hasUnsavedChanges { saveEdits() }
        let panel = NSSavePanel()
        panel.allowedContentTypes = [.plainText]
        panel.nameFieldStringValue = ((record.sourceName as NSString).deletingPathExtension) + " transcript.txt"
        guard panel.runModal() == .OK, let url = panel.url, let latest = self.record else { return }
        do {
            try store.exportText(latest, to: url)
            announce("Exported to \(url.lastPathComponent).")
        } catch {
            fail("Export failed: \(error.localizedDescription) Try again with a different destination.")
        }
    }

    func chooseSRTFolder() {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.canCreateDirectories = true
        panel.message = "Choose where SRT subtitle files are saved."
        guard panel.runModal() == .OK, let folder = panel.url else { return }
        srtFolder = folder
        guard var current = record else {
            announce("New SRT files will be saved in \(folder.path).")
            return
        }
        let old = current.srtPath
        current.srtPath = folder.appendingPathComponent("\(current.recordID).srt").path
        do {
            try store.persist(current)
            if old != current.srtPath { try? FileManager.default.removeItem(atPath: old) }
            record = current
            refreshHistory()
            announce("Moved the SRT file to \(folder.path).")
        } catch {
            fail(error.localizedDescription)
        }
    }

    // MARK: Playback

    private func preparePlayer() {
        player = nil
        playhead = 0
        playbackMessage = nil
        guard let path = record?.audioPath, !path.isEmpty else {
            playbackMessage = "Playback is unavailable: this result has no saved audio."
            return
        }
        do {
            player = try AVAudioPlayer(contentsOf: URL(fileURLWithPath: path))
            player?.prepareToPlay()
        } catch {
            playbackMessage = "Playback is unavailable: the saved audio copy is missing or unreadable. The transcript is still available."
        }
    }

    var duration: Double { player?.duration ?? segments.last?.end ?? 0 }

    func togglePlayback() {
        guard let player else { return }
        if player.isPlaying {
            player.pause()
            isPlaying = false
            ticker?.invalidate()
        } else {
            player.play()
            isPlaying = true
            ticker = Timer.scheduledTimer(withTimeInterval: 0.05, repeats: true) { [weak self] _ in
                Task { @MainActor in
                    guard let self, let player = self.player else { return }
                    self.playhead = player.currentTime
                    if !player.isPlaying { self.isPlaying = false; self.ticker?.invalidate() }
                }
            }
        }
    }

    func seek(to seconds: Double) {
        let clamped = max(0, min(duration, seconds))
        player?.currentTime = clamped
        playhead = clamped
    }

    func stopPlayback() {
        player?.stop()
        isPlaying = false
        if phase != .recording { ticker?.invalidate() }
    }

    var activeSegmentID: EditableSegment.ID? {
        segments.last { $0.start <= playhead + 0.01 }?.id
    }

    // MARK: Helpers

    /// Runs `action` now, or after the user confirms discarding unsaved edits.
    private func guarded(_ action: @escaping () -> Void) {
        if hasUnsavedChanges {
            pendingAfterConfirm = action
            showingConfirmDiscard = true
        } else {
            action()
        }
    }

    func confirmDiscard() {
        hasUnsavedChanges = false
        pendingAfterConfirm?()
        pendingAfterConfirm = nil
    }

    private func fail(_ message: String) {
        phase = .failed(message)
        announce(message)
    }

    func announce(_ message: String) {
        status = message
        AccessibilityNotification.Announcement(message).post()
    }
}
