import XCTest
@testable import TranscriberCore

final class BlocksTests: XCTestCase {
    private func words(_ spec: [(String, Double)]) -> [TimedWord] {
        spec.map { TimedWord(text: $0.0, start: $0.1, end: $0.1 + 0.3) }
    }

    func testOneBlockPerSpeakerTurnAcrossSentences() {
        let w = words([("Hi.", 0), ("How", 0.4), ("are", 0.8), ("you?", 1.2), ("Fine.", 2.0), ("Thanks.", 2.4)])
        let turns = [SpeakerTurn(start: 0, end: 1.6, speaker: "S1"), SpeakerTurn(start: 1.9, end: 3, speaker: "S2")]
        let blocks = transcriptBlocks(fromWords: w, turns: turns)
        XCTAssertEqual(blocks.map(\.text), ["Hi. How are you?", "Fine. Thanks."])
        XCTAssertEqual(blocks.map(\.speaker), ["S1", "S2"])
        XCTAssertEqual(blocks[0].words.count, 4)
    }

    func testLongPauseSplitsAndLoneFlippedWordIsSmoothed() {
        let w = words([("a", 0), ("b", 0.4), ("c", 0.8), ("d", 4.0)])
        let turns = [
            SpeakerTurn(start: 0, end: 0.35, speaker: "S1"), SpeakerTurn(start: 0.39, end: 0.71, speaker: "S2"),
            SpeakerTurn(start: 0.75, end: 5, speaker: "S1"),
        ]
        let blocks = transcriptBlocks(fromWords: w, turns: turns)
        XCTAssertEqual(blocks.map(\.text), ["a b c", "d"])
        XCTAssertEqual(blocks.map(\.speaker), ["S1", "S1"])
    }

    func testSubtitleCuesUseWordTimingsUntilEdited() {
        let w = words([("Hi.", 0), ("How", 0.4), ("are", 0.8), ("you?", 1.2)])
        var block = transcriptBlocks(fromWords: w, turns: [SpeakerTurn(start: 0, end: 2, speaker: "Ben")])[0]
        XCTAssertEqual(subtitleCues(for: block).map(\.text), ["Hi.", "How are you?"])
        XCTAssertEqual(subtitleCues(for: block)[1].start, 0.4)

        block.text = "Hello. How are you doing?"
        let cues = subtitleCues(for: block)
        XCTAssertEqual(cues.map(\.text), ["Hello.", "How are you doing?"])
        XCTAssertEqual(cues.first?.start, block.start)
        XCTAssertEqual(cues.last?.end ?? 0, block.end, accuracy: 1e-9)
        XCTAssertTrue(srtContents(for: [block]).contains("2\n"))
    }
}
