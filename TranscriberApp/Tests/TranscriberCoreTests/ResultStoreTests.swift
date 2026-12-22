import XCTest
@testable import TranscriberCore

final class ResultStoreTests: XCTestCase {
    var root: URL!

    override func setUpWithError() throws {
        root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    }

    override func tearDownWithError() throws {
        try? FileManager.default.removeItem(at: root)
    }

    private func sample(_ store: ResultStore) throws -> ResultRecord {
        try store.save(
            sourceName: "talk.wav",
            segments: [
                TranscriptSegment(start: 0, end: 1, text: "Hi.", speaker: "S1"),
                TranscriptSegment(start: 1.5, end: 2, text: "Hello.", speaker: "S2"),
            ],
            turns: [SpeakerTurn(start: 0, end: 1.2, speaker: "S1")],
            samples: [0, 0.5, -0.5], identifySpeakers: true, model: .nano)
    }

    func testSaveWritesRecordSRTAndAudioThenDeleteRemovesAll() throws {
        let store = ResultStore(root: root)
        let record = try sample(store)
        XCTAssertEqual(record.currentTranscript, "Speaker A: Hi.\nSpeaker B: Hello.")
        XCTAssertEqual(record.sourceType, "WAV")
        let srt = try String(contentsOfFile: record.srtPath, encoding: .utf8)
        XCTAssertTrue(srt.hasPrefix("1\n00:00:00,000 --> 00:00:01,000\nSpeaker A: Hi.\n"))
        XCTAssertEqual(try Data(contentsOf: URL(fileURLWithPath: record.audioPath)).count, 44 + 6)
        XCTAssertEqual(store.loadAll(), [record])

        store.delete(record)
        XCTAssertTrue(store.loadAll().isEmpty)
        XCTAssertFalse(FileManager.default.fileExists(atPath: record.srtPath))
        XCTAssertFalse(FileManager.default.fileExists(atPath: record.audioPath))
    }

    func testRenamedSpeakersAndEditsFlowIntoSRTAndKeepOriginal() throws {
        let store = ResultStore(root: root)
        var record = try sample(store)
        record.speakerNames["S1"] = "Ben"
        record.currentTranscript = "Speaker A: Hi there.\nSpeaker B: Hello."
        try store.persist(record)
        let srt = try String(contentsOfFile: record.srtPath, encoding: .utf8)
        XCTAssertTrue(srt.contains("Ben: Hi there."))
        XCTAssertEqual(store.loadAll().first?.originalTranscript, "Hi.\nHello.")
    }

    func testReadsPythonAppRecord() throws {
        let json = """
        {"record_id": "abc", "created_at": "2026-12-07T10:00:00+00:00", "source_name": "a.mp3",
         "source_type": "MP3", "options": {"identify_speakers": false, "retouch": "Off", "language": "en"},
         "original_transcript": "Hi.", "current_transcript": "Hi.",
         "segments": [{"start": 0.5, "end": 1.0, "text": "Hi.", "speaker": null}]}
        """
        let record = try JSONDecoder().decode(ResultRecord.self, from: Data(json.utf8))
        XCTAssertEqual(record.options["retouch"], .string("Off"))
        XCTAssertEqual(record.currentSegments(), [TranscriptSegment(start: 0.5, end: 1.0, text: "Hi.")])
    }

    func testExportHasLabeledSections() throws {
        let store = ResultStore(root: root)
        var record = try sample(store)
        record.summary = "Greeting."
        let out = try store.exportText(record, to: root.appendingPathComponent("out/export.txt"))
        XCTAssertEqual(
            try String(contentsOf: out, encoding: .utf8),
            "TRANSCRIPT\n\nSpeaker A: Hi.\nSpeaker B: Hello.\n\nSUMMARY\n\nGreeting.\n")
    }
}
