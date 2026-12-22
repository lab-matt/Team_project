import Foundation

/// A timed word from the speech model.
public struct TimedWord: Equatable, Sendable {
    public var text: String
    public var start: Double
    public var end: Double

    public init(text: String, start: Double, end: Double) {
        self.text = text
        self.start = start
        self.end = end
    }
}

/// A timed speaker turn from diarization.
public struct SpeakerTurn: Equatable, Sendable {
    public var start: Double
    public var end: Double
    public var speaker: String

    public init(start: Double, end: Double, speaker: String) {
        self.start = start
        self.end = end
        self.speaker = speaker
    }
}

/// Groups word timings into readable segments, matching `_segments_from_words`:
/// a new segment starts after a gap over 0.8 s or 12 words, and sentence-ending
/// punctuation closes the current segment.
public func segments(fromWords words: [TimedWord], maxGap: Double = 0.8, maxWords: Int = 12) -> [TranscriptSegment] {
    var result: [TranscriptSegment] = []
    var group: [TimedWord] = []

    func flush() {
        guard let first = group.first, let last = group.last else { return }
        let text = group.map { $0.text.trimmingCharacters(in: .whitespaces) }.joined(separator: " ")
            .trimmingCharacters(in: .whitespaces)
        if !text.isEmpty { result.append(TranscriptSegment(start: first.start, end: last.end, text: text)) }
        group.removeAll()
    }

    for word in words {
        let text = word.text.trimmingCharacters(in: .whitespaces)
        guard !text.isEmpty else { continue }
        if let previous = group.last, word.start - previous.end > maxGap || group.count >= maxWords {
            flush()
        }
        group.append(TimedWord(text: text, start: word.start, end: word.end))
        if text.hasSuffix(".") || text.hasSuffix("!") || text.hasSuffix("?") { flush() }
    }
    flush()
    return result
}

/// Returns the speaker with the greatest overlap, matching `_speaker_for_interval`.
public func speaker(forStart start: Double, end: Double, turns: [SpeakerTurn]) -> String? {
    var best: (overlap: Double, speaker: String?) = (0, nil)
    for turn in turns {
        let overlap = max(0, min(end, turn.end) - max(start, turn.start))
        if overlap > best.overlap { best = (overlap, turn.speaker) }
    }
    return best.overlap > 0 ? best.speaker : nil
}

/// Attaches the most-overlapping speaker to each segment.
public func assignSpeakers(_ segments: [TranscriptSegment], turns: [SpeakerTurn]) -> [TranscriptSegment] {
    segments.map { segment in
        var labeled = segment
        labeled.speaker = speaker(forStart: segment.start, end: segment.end, turns: turns)
        return labeled
    }
}
