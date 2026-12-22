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

/// Groups words into readable transcript blocks: one per speaker turn. A block ends
/// when the speaker changes, after a pause longer than `maxPause`, or at the first
/// sentence end past `maxWords` (so very long monologues still get paragraphs).
/// Without speaker turns, blocks are paragraphs split the same way.
public func transcriptBlocks(
    fromWords words: [TimedWord], turns: [SpeakerTurn] = [], maxPause: Double = 2.0, maxWords: Int = 80
) -> [TranscriptSegment] {
    let cleaned = words.compactMap { word -> TimedWord? in
        let text = word.text.trimmingCharacters(in: .whitespaces)
        return text.isEmpty ? nil : TimedWord(text: text, start: word.start, end: word.end)
    }
    var labels = cleaned.map { speaker(forStart: $0.start, end: $0.end, turns: turns) }
    // Words outside every turn inherit the previous speaker (then the next one).
    for i in labels.indices where labels[i] == nil && i > 0 { labels[i] = labels[i - 1] }
    for i in labels.indices.reversed() where labels[i] == nil && i + 1 < labels.count { labels[i] = labels[i + 1] }
    // Speaker changes snap to sentence boundaries: each sentence (up to 30 words) takes
    // the speaker who covers most of its spoken time. Diarizer boundaries often land a
    // word early or late, which would otherwise split "Tell | me about your group."
    var sentenceStart = 0
    for i in cleaned.indices {
        let isEnd = [".", "!", "?"].contains { cleaned[i].text.hasSuffix($0) } || i == cleaned.count - 1
        guard isEnd else { continue }
        let range = sentenceStart...i
        sentenceStart = i + 1
        guard range.count <= 30 else { continue }
        var time: [String: Double] = [:]
        for j in range { if let label = labels[j] { time[label, default: 0] += cleaned[j].end - cleaned[j].start } }
        if let majority = time.max(by: { $0.value < $1.value })?.key {
            for j in range { labels[j] = majority }
        }
    }
    // A lone word flipped to another speaker between two same-speaker words is noise.
    for i in labels.indices.dropFirst().dropLast() where labels[i - 1] == labels[i + 1] && labels[i] != labels[i - 1] {
        labels[i] = labels[i - 1]
    }

    var blocks: [TranscriptSegment] = []
    var group: [TimedWord] = []
    var groupSpeaker: String?
    func flush() {
        guard let first = group.first, let last = group.last else { return }
        blocks.append(TranscriptSegment(
            start: first.start, end: last.end, text: group.map(\.text).joined(separator: " "),
            speaker: groupSpeaker, words: group))
        group.removeAll()
    }
    for (word, label) in zip(cleaned, labels) {
        if let previous = group.last {
            let sentenceEnded = [".", "!", "?"].contains { previous.text.hasSuffix($0) }
            if label != groupSpeaker || word.start - previous.end > maxPause
                || (group.count >= maxWords && sentenceEnded) {
                flush()
            }
        }
        if group.isEmpty { groupSpeaker = label }
        group.append(word)
    }
    flush()
    return blocks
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
