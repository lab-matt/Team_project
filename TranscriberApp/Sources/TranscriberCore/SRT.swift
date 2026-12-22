import Foundation

/// One transcript block: a speaker turn (or a paragraph when speakers are off).
/// `words` keeps the model's word timings so SRT cues can be cut precisely.
public struct TranscriptSegment: Equatable, Sendable {
    public var start: Double
    public var end: Double
    public var text: String
    public var speaker: String?
    public var words: [TimedWord]

    public init(start: Double, end: Double, text: String, speaker: String? = nil, words: [TimedWord] = []) {
        self.start = start
        self.end = end
        self.text = text
        self.speaker = speaker
        self.words = words
    }

    /// Whether `words` still matches `text` (false once the user edits the text).
    var wordsMatchText: Bool {
        !words.isEmpty && words.map(\.text).joined(separator: " ") == text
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

/// Splits one transcript block into subtitle-sized cues (sentence end, 0.8 s pause
/// or 12 words). Uses word timings when the text is unedited; otherwise splits the
/// edited text the same way and spreads the block's time by character count.
public func subtitleCues(for segment: TranscriptSegment) -> [TranscriptSegment] {
    if segment.wordsMatchText {
        return segments(fromWords: segment.words).map {
            TranscriptSegment(start: $0.start, end: $0.end, text: $0.text, speaker: segment.speaker)
        }
    }
    var chunks: [[String]] = [[]]
    for word in segment.text.split(whereSeparator: \.isWhitespace).map(String.init) {
        if chunks[chunks.count - 1].count >= 12 { chunks.append([]) }
        chunks[chunks.count - 1].append(word)
        if word.hasSuffix(".") || word.hasSuffix("!") || word.hasSuffix("?") { chunks.append([]) }
    }
    let texts = chunks.filter { !$0.isEmpty }.map { $0.joined(separator: " ") }
    guard texts.count > 1 else {
        return texts.map { TranscriptSegment(start: segment.start, end: segment.end, text: $0, speaker: segment.speaker) }
    }
    let totalChars = Double(texts.reduce(0) { $0 + $1.count })
    let span = segment.end - segment.start
    var cursor = segment.start
    return texts.map { text in
        let end = cursor + span * Double(text.count) / totalChars
        defer { cursor = end }
        return TranscriptSegment(start: cursor, end: end, text: text, speaker: segment.speaker)
    }
}

/// Builds SRT file contents: ordered cues, each prefixed with its speaker label.
public func srtContents(for segments: [TranscriptSegment]) -> String {
    var output = ""
    for (index, cue) in segments.flatMap(subtitleCues(for:)).enumerated() {
        let text = cue.speaker.map { "\($0): \(cue.text)" } ?? cue.text
        output += "\(index + 1)\n\(srtTime(cue.start)) --> \(srtTime(cue.end))\n\(text)\n\n"
    }
    return output
}
