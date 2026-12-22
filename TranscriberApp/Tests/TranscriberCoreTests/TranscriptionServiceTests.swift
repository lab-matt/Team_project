import XCTest
@testable import TranscriberCore

/// A scripted engine for orchestration tests. It does not model speech: it only
/// returns fixed words/turns so stage order, callbacks and cancellation can be checked.
private actor ScriptedEngine: SpeechEngine {
    var installed: Bool
    var downloads = 0
    init(installed: Bool) { self.installed = installed }
    func isInstalled(_ model: SpeechModel) async -> Bool { installed }
    func ensureDownloaded(_ model: SpeechModel) async throws { downloads += 1; installed = true }
    func load(_ model: SpeechModel) async throws {}
    func transcribeWords(_ samples: [Float]) async throws -> (text: String, words: [TimedWord]) {
        ("Hi. Bye.", [TimedWord(text: "Hi.", start: 0, end: 0.5), TimedWord(text: "Bye.", start: 1, end: 1.5)])
    }
    func speakerTurns(_ samples: [Float]) async throws -> [SpeakerTurn] {
        [SpeakerTurn(start: 0, end: 0.7, speaker: "S1"), SpeakerTurn(start: 0.9, end: 2, speaker: "S2")]
    }
    func warmUp(_ model: SpeechModel, speakers: Bool) async {}
}

private final class Recorder: @unchecked Sendable {
    private let lock = NSLock()
    private var items: [String] = []
    func add(_ item: String) { lock.lock(); items.append(item); lock.unlock() }
    var all: [String] { lock.lock(); defer { lock.unlock() }; return items }
}

final class TranscriptionServiceTests: XCTestCase {
    private var wav: URL!

    override func setUpWithError() throws {
        wav = FileManager.default.temporaryDirectory.appendingPathComponent("\(UUID().uuidString).wav")
        try WAVFile.write(samples: [Float](repeating: 0, count: 16_000), sampleRate: 16_000, to: wav)
    }

    override func tearDownWithError() throws { try? FileManager.default.removeItem(at: wav) }

    func testStagesTranscriptBeforeSpeakersAndLabels() async throws {
        let engine = ScriptedEngine(installed: false)
        let log = Recorder()
        let output = try await TranscriptionService(engine: engine).run(
            wav, identifySpeakers: true,
            progress: { log.add($0.rawValue) },
            onTranscript: { log.add("transcript:\($0.segments.count)") })
        XCTAssertEqual(log.all, [
            "Preparing media", "Downloading speech model", "Loading speech model", "Transcribing",
            "transcript:1", "Identifying speakers",
        ])
        XCTAssertEqual(output.segments.map(\.speaker), ["S1", "S2"])
        let downloads = await engine.downloads
        XCTAssertEqual(downloads, 1)
    }

    func testSkipsDownloadAndSpeakersWhenNotNeeded() async throws {
        let log = Recorder()
        let output = try await TranscriptionService(engine: ScriptedEngine(installed: true)).run(
            wav, identifySpeakers: false, progress: { log.add($0.rawValue) })
        XCTAssertFalse(log.all.contains("Downloading speech model"))
        XCTAssertFalse(log.all.contains("Identifying speakers"))
        XCTAssertEqual(output.segments.map(\.speaker), [nil])
        XCTAssertEqual(output.segments.first?.text, "Hi. Bye.")
    }

    func testCancellationStopsTheJob() async {
        let url: URL = wav
        let task = Task {
            try await TranscriptionService(engine: ScriptedEngine(installed: true)).run(url, identifySpeakers: true)
        }
        task.cancel()
        do {
            _ = try await task.value
            XCTFail("expected cancellation")
        } catch {
            XCTAssertTrue(error is CancellationError)
        }
    }

    func testRejectsUnsupportedAndEmptyFiles() async throws {
        let txt = wav.deletingPathExtension().appendingPathExtension("txt")
        try Data("x".utf8).write(to: txt)
        defer { try? FileManager.default.removeItem(at: txt) }
        do {
            _ = try await MediaDecoder.decode(txt)
            XCTFail("expected error")
        } catch let error as MediaDecodingError {
            XCTAssertEqual(error, .unsupportedType(".txt"))
        }
        let empty = wav.deletingLastPathComponent().appendingPathComponent("\(UUID().uuidString).mp3")
        FileManager.default.createFile(atPath: empty.path, contents: Data())
        defer { try? FileManager.default.removeItem(at: empty) }
        do {
            _ = try await MediaDecoder.decode(empty)
            XCTFail("expected error")
        } catch let error as MediaDecodingError {
            XCTAssertEqual(error, .empty)
        }
    }

    func testCorruptFileIsUnreadable() async throws {
        let bad = wav.deletingLastPathComponent().appendingPathComponent("\(UUID().uuidString).m4a")
        try Data(repeating: 0x42, count: 4096).write(to: bad)
        defer { try? FileManager.default.removeItem(at: bad) }
        do {
            _ = try await MediaDecoder.decode(bad)
            XCTFail("expected error")
        } catch let error as MediaDecodingError {
            XCTAssertTrue([.unreadable, .noAudioTrack].contains(error), "\(error)")
        }
    }
}
