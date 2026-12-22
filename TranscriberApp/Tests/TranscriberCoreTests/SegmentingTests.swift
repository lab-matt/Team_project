import XCTest
@testable import TranscriberCore

final class SegmentingTests: XCTestCase {
    func testSentenceEndClosesSegment() {
        let words = [
            TimedWord(text: "Hi,", start: 1.0, end: 1.2),
            TimedWord(text: "there.", start: 1.3, end: 1.6),
            TimedWord(text: "Next", start: 1.7, end: 1.9),
        ]
        XCTAssertEqual(segments(fromWords: words), [
            TranscriptSegment(start: 1.0, end: 1.6, text: "Hi, there."),
            TranscriptSegment(start: 1.7, end: 1.9, text: "Next"),
        ])
    }

    func testGapOverLimitStartsNewSegment() {
        let words = [TimedWord(text: "one", start: 0, end: 0.5), TimedWord(text: "two", start: 1.31, end: 1.5)]
        XCTAssertEqual(segments(fromWords: words).count, 2)
        let close = [TimedWord(text: "one", start: 0, end: 0.5), TimedWord(text: "two", start: 1.3, end: 1.5)]
        XCTAssertEqual(segments(fromWords: close).count, 1)
    }

    func testTwelveWordLimitAndBlankWordsSkipped() {
        var words = (0..<13).map { TimedWord(text: "w\($0)", start: Double($0), end: Double($0) + 0.5) }
        words.insert(TimedWord(text: "  ", start: 3.1, end: 3.2), at: 4)
        let result = segments(fromWords: words)
        XCTAssertEqual(result.map { $0.text.split(separator: " ").count }, [12, 1])
    }

    func testSpeakerIsMostOverlappingTurn() {
        let turns = [
            SpeakerTurn(start: 0, end: 2, speaker: "A"),
            SpeakerTurn(start: 2, end: 5, speaker: "B"),
        ]
        XCTAssertEqual(speaker(forStart: 1.5, end: 3, turns: turns), "B")
        XCTAssertEqual(speaker(forStart: 0.5, end: 2.2, turns: turns), "A")
        XCTAssertNil(speaker(forStart: 6, end: 7, turns: turns))
    }

    func testAssignSpeakersLabelsEachSegment() {
        let segs = [TranscriptSegment(start: 0, end: 1, text: "a"), TranscriptSegment(start: 3, end: 4, text: "b")]
        let turns = [SpeakerTurn(start: 0, end: 1.5, speaker: "A"), SpeakerTurn(start: 2.5, end: 5, speaker: "B")]
        XCTAssertEqual(assignSpeakers(segs, turns: turns).map(\.speaker), ["A", "B"])
    }
}
