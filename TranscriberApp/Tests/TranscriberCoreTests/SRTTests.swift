import XCTest
@testable import TranscriberCore

final class SRTTests: XCTestCase {
    func testTimestampFormatting() {
        XCTAssertEqual(srtTime(0), "00:00:00,000")
        XCTAssertEqual(srtTime(3661.5), "01:01:01,500")
        XCTAssertEqual(srtTime(-1), "00:00:00,000")
    }

    func testContentsIncludeSpeakerLabels() {
        let segments = [
            TranscriptSegment(start: 0, end: 1.25, text: "Hello.", speaker: "Speaker A"),
            TranscriptSegment(start: 1.5, end: 2, text: "Hi there."),
        ]
        XCTAssertEqual(
            srtContents(for: segments),
            "1\n00:00:00,000 --> 00:00:01,250\nSpeaker A: Hello.\n\n2\n00:00:01,500 --> 00:00:02,000\nHi there.\n\n"
        )
    }
}
