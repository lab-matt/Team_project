import CoreML
import FluidAudio
import Foundation

/// The speech models the app offers.
public enum SpeechModel: String, CaseIterable, Sendable {
    case nano = "2.0-nano"
    case full = "2.0"

    public var displayName: String {
        switch self {
        case .nano: "Cohere Transcribe 2 Nano (450 million parameters)"
        case .full: "Cohere Transcribe 2 (2 billion parameters)"
        }
    }

    public var summary: String {
        switch self {
        case .nano: "Fast; about 0.4 GB download."
        case .full: "Most accurate, slower; about 4 GB download."
        }
    }

    var fluidModel: CohereAsrConfig.Model {
        switch self {
        case .nano: .transcribe2Nano
        case .full: .transcribe2
        }
    }
}

/// Where the app keeps its model files.
public enum AppPaths {
    public static var appSupport: URL {
        FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("Local Transcriber", isDirectory: true)
    }

    /// Root for FluidAudio Core ML downloads; each repo lands in its own folder.
    public static var coreMLModels: URL {
        appSupport.appendingPathComponent("models/coreml", isDirectory: true)
    }
}

/// Transcription and diarization through FluidAudio (Core ML).
public actor FluidEngine {
    public enum ComputeTarget: String, Sendable {
        case neuralEngine = "ane"
        case gpu = "gpu"

        var units: MLComputeUnits { self == .gpu ? .cpuAndGPU : .cpuAndNeuralEngine }
    }

    public struct Transcript: Sendable {
        public var text: String
        public var words: [TimedWord]
        public var encoderSeconds: Double
        public var decoderSeconds: Double
        public var totalSeconds: Double
        public var cappedWindows: Int
    }

    private var loaded: (SpeechModel, ComputeTarget, CoherePipeline.LoadedModels)?
    private let pipeline = CoherePipeline()
    /// Kept loaded between jobs; reloading costs Core ML setup time on every job.
    private var nemotron: Nemotron3Diarizer?

    public init() {}

    public static func modelDirectory(for model: SpeechModel) -> URL {
        AppPaths.coreMLModels.appendingPathComponent(model.fluidModel.repo.folderName, isDirectory: true)
    }

    /// Downloads the model from Hugging Face if it is not already present.
    public func ensureDownloaded(_ model: SpeechModel, progress: ProgressHandler? = nil) async throws {
        try FileManager.default.createDirectory(at: AppPaths.coreMLModels, withIntermediateDirectories: true)
        try await ModelHub.download(model.fluidModel.repo, to: AppPaths.coreMLModels, progressHandler: progress)
    }

    public func load(_ model: SpeechModel, target: ComputeTarget = .neuralEngine) async throws {
        if let loaded, loaded.0 == model, loaded.1 == target { return }
        let dir = Self.modelDirectory(for: model)
        let models = try await CoherePipeline.loadModels(
            encoderDir: dir, decoderDir: dir, vocabDir: dir,
            model: model.fluidModel,
            encoderComputeUnits: target.units)
        loaded = (model, target, models)
    }

    public func transcribe(_ samples: [Float]) async throws -> Transcript {
        guard let models = loaded?.2 else { throw CocoaError(.featureUnsupported) }
        let result = try await pipeline.transcribeLong(
            audio: samples, models: models, language: .english, transcriptMode: .verbatim,
            chunking: .pauseAligned(maxSeconds: 30, searchSeconds: 10),
            skipSilentWindows: true,
            maxConcurrency: 2)
        let words = (result.wordTimings ?? []).map {
            TimedWord(text: $0.word, start: $0.startTime, end: $0.endTime)
        }
        return Transcript(
            text: result.text, words: words,
            encoderSeconds: result.encoderSeconds, decoderSeconds: result.decoderSeconds,
            totalSeconds: result.totalSeconds, cappedWindows: result.cappedWindows)
    }

    /// Diarization settings. Defaults favor short conversational turns: FluidAudio's
    /// community defaults (1.0 s minimum segment, 20% active ratio) merge sub-second
    /// turns into one speaker.
    public enum DiarizerBackend: String, Sendable, CaseIterable {
        case pyannote, sortformer, lseend, nemotron
    }

    public struct DiarizationTuning: Sendable {
        public var backend: DiarizerBackend = .nemotron
        public var minSegmentSeconds: Double = 0.3
        public var minActiveRatio: Float = 0.05
        public var threshold: Double = 0.6
        public var numSpeakers: Int?
        public init() {}
    }

    public func diarize(_ samples: [Float], tuning: DiarizationTuning = .init()) async throws -> [SpeakerTurn] {
        switch tuning.backend {
        case .pyannote:
            return try await diarizePyannote(samples, tuning: tuning)
        case .sortformer:
            let diarizer = SortformerDiarizer()
            diarizer.initialize(models: try await SortformerModels.loadFromHuggingFace(config: .default))
            return Self.turns(from: try diarizer.processComplete(samples))
        case .lseend:
            let diarizer = LSEENDDiarizer()
            try await diarizer.initialize(variant: .dihard3)
            return Self.turns(from: try diarizer.processComplete(samples))
        case .nemotron:
            let diarizer = try await loadNemotron()
            let (probs, frames) = try diarizer.processComplete(samples)
            return Nemotron3Diarizer.segments(probabilities: probs, frameCount: frames)
                .map { SpeakerTurn(start: Double($0.startSeconds), end: Double($0.endSeconds), speaker: "S\($0.speakerIndex + 1)") }
                .sorted { $0.start < $1.start }
        }
    }

    /// Loads the default diarizer once.
    @discardableResult
    func loadNemotron() async throws -> Nemotron3Diarizer {
        if let nemotron { return nemotron }
        let config = Nemotron3Config.fast32
        let diarizer = Nemotron3Diarizer(
            config: config, models: try await Nemotron3Models.loadFromHuggingFace(config: config))
        nemotron = diarizer
        return diarizer
    }

    /// Loads both models ahead of the first job so it doesn't pay Core ML setup.
    /// Skips anything not yet downloaded (that happens on the first job instead).
    public func warmUp(_ model: SpeechModel, speakers: Bool) async {
        if await isInstalled(model) { try? await load(model) }
        if speakers { try? await loadNemotron() }
    }

    private static func turns(from timeline: DiarizerTimeline) -> [SpeakerTurn] {
        timeline.speakers.values
            .flatMap(\.finalizedSegments)
            .map { SpeakerTurn(start: Double($0.startTime), end: Double($0.endTime), speaker: "S\($0.speakerIndex + 1)") }
            .sorted { $0.start < $1.start }
    }

    private func diarizePyannote(_ samples: [Float], tuning: DiarizationTuning) async throws -> [SpeakerTurn] {
        var config = OfflineDiarizerConfig()
        config.embedding.minSegmentDurationSeconds = tuning.minSegmentSeconds
        config.embedding.minActiveRatio = tuning.minActiveRatio
        config.clustering.threshold = tuning.threshold
        config.clustering.numSpeakers = tuning.numSpeakers
        config.postProcessing.exclusiveSegments = true  // one speaker per instant, for word attribution
        // OfflineDiarizerManager isn't Sendable; keep it local. Models are cached on disk.
        let manager = OfflineDiarizerManager(config: config)
        try await manager.prepareModels(
            directory: AppPaths.coreMLModels.appendingPathComponent("diarization", isDirectory: true))
        let result = try await manager.process(audio: samples)
        return result.segments.map {
            SpeakerTurn(start: Double($0.startTimeSeconds), end: Double($0.endTimeSeconds), speaker: $0.speakerId)
        }
    }
}
