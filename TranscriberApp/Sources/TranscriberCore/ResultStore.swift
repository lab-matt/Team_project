import Foundation

/// A JSON scalar for the free-form `options` dictionary in saved records.
public enum JSONValue: Codable, Equatable, Sendable {
    case bool(Bool), number(Double), string(String), null

    public init(from decoder: Decoder) throws {
        let container = try decoder.singleValueContainer()
        if container.decodeNil() { self = .null }
        else if let value = try? container.decode(Bool.self) { self = .bool(value) }
        else if let value = try? container.decode(Double.self) { self = .number(value) }
        else { self = .string(try container.decode(String.self)) }
    }

    public func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        switch self {
        case .bool(let value): try container.encode(value)
        case .number(let value): try container.encode(value)
        case .string(let value): try container.encode(value)
        case .null: try container.encodeNil()
        }
    }
}

/// One saved segment; same keys as the Python `TranscriptSegment.__dict__`.
public struct SavedSegment: Codable, Equatable, Sendable {
    public var start: Double
    public var end: Double
    public var text: String
    public var speaker: String?
    /// Word timings (Swift app only; the Python app ignores this key).
    public var words: [SavedWord]?
}

public struct SavedWord: Codable, Equatable, Sendable {
    public var text: String
    public var start: Double
    public var end: Double
}

public struct SavedTurn: Codable, Equatable, Sendable {
    public var start: Double
    public var end: Double
    public var speaker: String
}

/// A local result record. The JSON layout matches the Python app's `ResultRecord`,
/// so history saved by either app opens in the other.
public struct ResultRecord: Codable, Equatable, Identifiable, Sendable {
    public var recordID: String
    public var createdAt: String
    public var sourceName: String
    public var sourceType: String
    public var options: [String: JSONValue]
    public var originalTranscript: String
    public var currentTranscript: String
    public var summary: String = ""
    public var context: String = ""
    public var speakerNames: [String: String] = [:]
    public var speakerColors: [String: String] = [:]
    public var speakerTurns: [SavedTurn] = []
    public var segments: [SavedSegment] = []
    public var srtPath: String = ""
    public var audioPath: String = ""

    public var id: String { recordID }

    enum CodingKeys: String, CodingKey {
        case recordID = "record_id", createdAt = "created_at", sourceName = "source_name"
        case sourceType = "source_type", options, originalTranscript = "original_transcript"
        case currentTranscript = "current_transcript", summary, context
        case speakerNames = "speaker_names", speakerColors = "speaker_colors"
        case speakerTurns = "speaker_turns", segments, srtPath = "srt_path", audioPath = "audio_path"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        recordID = try c.decode(String.self, forKey: .recordID)
        createdAt = try c.decode(String.self, forKey: .createdAt)
        sourceName = try c.decode(String.self, forKey: .sourceName)
        sourceType = try c.decode(String.self, forKey: .sourceType)
        options = try c.decodeIfPresent([String: JSONValue].self, forKey: .options) ?? [:]
        originalTranscript = try c.decodeIfPresent(String.self, forKey: .originalTranscript) ?? ""
        currentTranscript = try c.decodeIfPresent(String.self, forKey: .currentTranscript) ?? ""
        summary = try c.decodeIfPresent(String.self, forKey: .summary) ?? ""
        context = try c.decodeIfPresent(String.self, forKey: .context) ?? ""
        speakerNames = try c.decodeIfPresent([String: String].self, forKey: .speakerNames) ?? [:]
        speakerColors = try c.decodeIfPresent([String: String].self, forKey: .speakerColors) ?? [:]
        speakerTurns = try c.decodeIfPresent([SavedTurn].self, forKey: .speakerTurns) ?? []
        segments = try c.decodeIfPresent([SavedSegment].self, forKey: .segments) ?? []
        srtPath = try c.decodeIfPresent(String.self, forKey: .srtPath) ?? ""
        audioPath = try c.decodeIfPresent(String.self, forKey: .audioPath) ?? ""
    }

    public init(
        recordID: String, createdAt: String, sourceName: String, sourceType: String,
        options: [String: JSONValue], originalTranscript: String, currentTranscript: String
    ) {
        self.recordID = recordID
        self.createdAt = createdAt
        self.sourceName = sourceName
        self.sourceType = sourceType
        self.options = options
        self.originalTranscript = originalTranscript
        self.currentTranscript = currentTranscript
    }

    /// Display label for a raw speaker id ("Speaker A" unless the user renamed it).
    public func label(for speaker: String) -> String { speakerNames[speaker] ?? speaker }

    /// Segments with current (possibly edited) text and display speaker names.
    public func currentSegments() -> [TranscriptSegment] {
        let lines = currentTranscript.components(separatedBy: "\n")
        let labels = Set(speakerNames.values).union((0..<26).map { "Speaker \(Character(UnicodeScalar(65 + $0)!))" })
        return segments.enumerated().map { index, segment in
            var text = index < lines.count ? lines[index] : segment.text
            if let colon = text.range(of: ": "), labels.contains(String(text[..<colon.lowerBound])) {
                text = String(text[colon.upperBound...])
            }
            return TranscriptSegment(
                start: segment.start, end: segment.end, text: text,
                speaker: segment.speaker.map { label(for: $0) },
                words: (segment.words ?? []).map { TimedWord(text: $0.text, start: $0.start, end: $0.end) })
        }
    }
}

public enum ResultStoreError: LocalizedError {
    case saveFailed(String)
    public var errorDescription: String? {
        switch self {
        case .saveFailed(let what):
            "Could not save \(what). The transcript is still open; try again or choose another storage folder."
        }
    }
}

/// Saves, loads, exports and deletes local results, matching `results.py`.
public struct ResultStore: Sendable {
    public static let speakerColors = ["#2563eb", "#dc2626", "#059669", "#d97706", "#7c3aed", "#db2777"]

    public let root: URL
    public var srtDirectory: URL

    public init(root: URL = AppPaths.appSupport, srtDirectory: URL? = nil) {
        self.root = root
        self.srtDirectory = srtDirectory ?? root.appendingPathComponent("srt", isDirectory: true)
    }

    public var resultsDirectory: URL { root.appendingPathComponent("results", isDirectory: true) }
    public var audioDirectory: URL { root.appendingPathComponent("audio", isDirectory: true) }

    func recordURL(_ record: ResultRecord) -> URL {
        resultsDirectory.appendingPathComponent("\(record.recordID).json")
    }

    /// Creates and saves a record for a finished transcription, with an audio-only playback copy.
    public func save(
        sourceName: String, segments: [TranscriptSegment], turns: [SpeakerTurn],
        samples: [Float], sampleRate: Int = 16_000, identifySpeakers: Bool, model: SpeechModel
    ) throws -> ResultRecord {
        var labels: [String: String] = [:]
        var colors: [String: String] = [:]
        var lines: [String] = []
        for segment in segments {
            if let raw = segment.speaker {
                if labels[raw] == nil {
                    labels[raw] = "Speaker \(Character(UnicodeScalar(65 + labels.count % 26)!))"
                    colors[raw] = Self.speakerColors[colors.count % Self.speakerColors.count]
                }
                lines.append("\(labels[raw]!): \(segment.text)")
            } else {
                lines.append(segment.text)
            }
        }
        let ext = (sourceName as NSString).pathExtension.uppercased()
        var record = ResultRecord(
            recordID: UUID().uuidString.replacingOccurrences(of: "-", with: "").lowercased(),
            createdAt: ISO8601DateFormatter().string(from: Date()),
            sourceName: sourceName,
            sourceType: ext.isEmpty ? "Recording" : ext,
            options: [
                "identify_speakers": .bool(identifySpeakers),
                "language": .string("en"),
                "model": .string(model.rawValue),
            ],
            originalTranscript: segments.map(\.text).joined(separator: "\n"),
            currentTranscript: lines.joined(separator: "\n"))
        record.speakerNames = labels
        record.speakerColors = colors
        record.speakerTurns = turns.map { SavedTurn(start: $0.start, end: $0.end, speaker: $0.speaker) }
        record.segments = segments.map {
            SavedSegment(
                start: $0.start, end: $0.end, text: $0.text, speaker: $0.speaker,
                words: $0.words.map { SavedWord(text: $0.text, start: $0.start, end: $0.end) })
        }
        record.srtPath = srtDirectory.appendingPathComponent("\(record.recordID).srt").path

        let audioURL = audioDirectory.appendingPathComponent("\(record.recordID).wav")
        do {
            try FileManager.default.createDirectory(at: audioDirectory, withIntermediateDirectories: true)
            try WAVFile.write(samples: samples, sampleRate: sampleRate, to: audioURL)
            record.audioPath = audioURL.path
            try persist(record)
        } catch {
            try? FileManager.default.removeItem(at: audioURL)
            throw error
        }
        return record
    }

    /// Writes the record JSON and regenerates its SRT from the current text and names.
    public func persist(_ record: ResultRecord) throws {
        do {
            try FileManager.default.createDirectory(at: resultsDirectory, withIntermediateDirectories: true)
            let srtURL = URL(fileURLWithPath: record.srtPath)
            try FileManager.default.createDirectory(
                at: srtURL.deletingLastPathComponent(), withIntermediateDirectories: true)
            try srtContents(for: record.currentSegments()).write(to: srtURL, atomically: true, encoding: .utf8)
        } catch {
            throw ResultStoreError.saveFailed("the SRT file")
        }
        do {
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
            try encoder.encode(record).write(to: recordURL(record), options: .atomic)
        } catch {
            throw ResultStoreError.saveFailed("the result record")
        }
    }

    /// Loads saved records, newest first; unreadable files are skipped.
    public func loadAll() -> [ResultRecord] {
        let files = (try? FileManager.default.contentsOfDirectory(
            at: resultsDirectory, includingPropertiesForKeys: nil)) ?? []
        return files.filter { $0.pathExtension == "json" }
            .compactMap { try? JSONDecoder().decode(ResultRecord.self, from: Data(contentsOf: $0)) }
            .sorted { $0.createdAt > $1.createdAt }
    }

    /// Removes the record, its SRT and its playback audio (not user exports).
    public func delete(_ record: ResultRecord) {
        let fm = FileManager.default
        try? fm.removeItem(at: recordURL(record))
        if !record.srtPath.isEmpty { try? fm.removeItem(atPath: record.srtPath) }
        if !record.audioPath.isEmpty { try? fm.removeItem(atPath: record.audioPath) }
    }

    /// Writes a labeled plain-text export, matching `export_text`.
    @discardableResult
    public func exportText(_ record: ResultRecord, to destination: URL) throws -> URL {
        var sections = ["TRANSCRIPT", record.currentTranscript]
        if !record.summary.isEmpty { sections += ["SUMMARY", record.summary] }
        if !record.context.isEmpty { sections += ["USER CONTEXT / CORRECTIONS", record.context] }
        try FileManager.default.createDirectory(
            at: destination.deletingLastPathComponent(), withIntermediateDirectories: true)
        try (sections.joined(separator: "\n\n") + "\n").write(to: destination, atomically: true, encoding: .utf8)
        return destination
    }
}

/// Minimal 16-bit mono PCM WAV reader/writer for app-managed playback copies.
public enum WAVFile {
    public static func write(samples: [Float], sampleRate: Int, to url: URL) throws {
        var data = Data()
        func append<T: FixedWidthInteger>(_ value: T) { withUnsafeBytes(of: value.littleEndian) { data.append(contentsOf: $0) } }
        let byteCount = samples.count * 2
        data.append(contentsOf: Array("RIFF".utf8)); append(UInt32(36 + byteCount))
        data.append(contentsOf: Array("WAVEfmt ".utf8)); append(UInt32(16)); append(UInt16(1)); append(UInt16(1))
        append(UInt32(sampleRate)); append(UInt32(sampleRate * 2)); append(UInt16(2)); append(UInt16(16))
        data.append(contentsOf: Array("data".utf8)); append(UInt32(byteCount))
        data.reserveCapacity(data.count + byteCount)
        for sample in samples { append(Int16((max(-1, min(1, sample)) * 32767).rounded())) }
        try data.write(to: url, options: .atomic)
    }
}
