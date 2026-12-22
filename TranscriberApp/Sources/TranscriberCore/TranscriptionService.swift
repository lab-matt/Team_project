import Foundation

/// Processing stages shown to the user, in order.
public enum ProcessingStage: String, Sendable {
    case preparingMedia = "Preparing media"
    case downloadingModel = "Downloading speech model"
    case loadingModel = "Loading speech model"
    case transcribing = "Transcribing"
    case identifyingSpeakers = "Identifying speakers"
}

/// The output of one job. `samples` is kept for the playback copy.
public struct TranscriptionOutput: Sendable {
    public var source: URL
    public var segments: [TranscriptSegment]
    public var turns: [SpeakerTurn]
    public var samples: [Float]
    public var text: String
}

/// Anything that can turn audio into timed words and speaker turns. Lets the UI be
/// tested without models and lets a different runtime (e.g. mlx-audio-swift) slot in.
public protocol SpeechEngine: Sendable {
    func isInstalled(_ model: SpeechModel) async -> Bool
    func ensureDownloaded(_ model: SpeechModel) async throws
    func load(_ model: SpeechModel) async throws
    func transcribeWords(_ samples: [Float]) async throws -> (text: String, words: [TimedWord])
    func speakerTurns(_ samples: [Float]) async throws -> [SpeakerTurn]
}

extension FluidEngine: SpeechEngine {
    public func isInstalled(_ model: SpeechModel) async -> Bool {
        let dir = Self.modelDirectory(for: model)
        let files = (try? FileManager.default.contentsOfDirectory(atPath: dir.path)) ?? []
        return files.contains { $0.hasPrefix("cohere_encoder") } && files.contains { $0.hasPrefix("cohere_decoder") }
    }

    public func ensureDownloaded(_ model: SpeechModel) async throws {
        try await ensureDownloaded(model, progress: nil)
    }

    public func load(_ model: SpeechModel) async throws {
        try await load(model, target: .neuralEngine)
    }

    public func transcribeWords(_ samples: [Float]) async throws -> (text: String, words: [TimedWord]) {
        let transcript = try await transcribe(samples)
        return (transcript.text, transcript.words)
    }

    public func speakerTurns(_ samples: [Float]) async throws -> [SpeakerTurn] {
        try await diarize(samples)
    }
}

/// Runs a full job: decode → (download/load) → transcribe → optional speakers.
/// Cancel by cancelling the enclosing `Task`; checks happen between stages.
public struct TranscriptionService: Sendable {
    public let engine: any SpeechEngine

    public init(engine: any SpeechEngine = FluidEngine()) {
        self.engine = engine
    }

    public func run(
        _ source: URL,
        model: SpeechModel = .nano,
        identifySpeakers: Bool,
        progress: @Sendable (ProcessingStage) -> Void = { _ in },
        onTranscript: @Sendable (TranscriptionOutput) -> Void = { _ in }
    ) async throws -> TranscriptionOutput {
        progress(.preparingMedia)
        let samples = try await MediaDecoder.decode(source)
        try Task.checkCancellation()

        if await !engine.isInstalled(model) {
            progress(.downloadingModel)
            try await engine.ensureDownloaded(model)
            try Task.checkCancellation()
        }
        progress(.loadingModel)
        try await engine.load(model)
        try Task.checkCancellation()

        progress(.transcribing)
        let (text, words) = try await engine.transcribeWords(samples)
        try Task.checkCancellation()
        var output = TranscriptionOutput(
            source: source, segments: segments(fromWords: words), turns: [], samples: samples, text: text)
        onTranscript(output)

        if identifySpeakers, !output.segments.isEmpty {
            progress(.identifyingSpeakers)
            output.turns = try await engine.speakerTurns(samples)
            try Task.checkCancellation()
            output.segments = assignSpeakers(output.segments, turns: output.turns)
        }
        return output
    }
}
