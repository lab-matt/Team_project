import Foundation

/// One timestamped transcript segment, as produced by the transcription pipeline.
public struct TranscriptSegment: Equatable, Sendable {
    public var start: Double
    public var end: Double
    public var text: String
    public var speaker: String?

    public init(start: Double, end: Double, text: String, speaker: String? = nil) {
        self.start = start
        self.end = end
        self.text = text
        self.speaker = speaker
    }
}

/// Formats seconds as an SRT timestamp, matching `_srt_time` in the Python backend.
public func srtTime(_ seconds: Double) -> String {
    let milliseconds = max(0, Int((seconds * 1000).rounded()))
    let hours = milliseconds / 3_600_000
    let minutes = (milliseconds % 3_600_000) / 60_000
    let wholeSeconds = (milliseconds % 60_000) / 1000
    let remainder = milliseconds % 1000
    return String(format: "%02d:%02d:%02d,%03d", hours, minutes, wholeSeconds, remainder)
}

/// Builds SRT file contents, matching `write_srt` in the Python backend.
public func srtContents(for segments: [TranscriptSegment]) -> String {
    var output = ""
    for (index, segment) in segments.enumerated() {
        let text = segment.speaker.map { "\($0): \(segment.text)" } ?? segment.text
        output += "\(index + 1)\n\(srtTime(segment.start)) --> \(srtTime(segment.end))\n\(text)\n\n"
    }
    return output
}
