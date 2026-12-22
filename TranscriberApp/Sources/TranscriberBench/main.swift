import Darwin
import Foundation
import TranscriberCore

// Usage: transcriber-bench <media> [--model nano|full] [--target ane|gpu] [--speakers] [--srt out.srt]
let args = Array(CommandLine.arguments.dropFirst())
guard let path = args.first else {
    FileHandle.standardError.write(Data("usage: transcriber-bench <media> [--model nano|full] [--target ane|gpu] [--speakers] [--srt file]\n".utf8))
    exit(2)
}
func option(_ name: String) -> String? {
    args.firstIndex(of: name).flatMap { args.indices.contains($0 + 1) ? args[$0 + 1] : nil }
}
let model: SpeechModel = option("--model") == "full" ? .full : .nano
let target: FluidEngine.ComputeTarget = option("--target") == "gpu" ? .gpu : .neuralEngine

func peakMemoryMB() -> Double {
    var usage = rusage()
    getrusage(RUSAGE_SELF, &usage)
    return Double(usage.ru_maxrss) / 1_048_576  // bytes on macOS
}
func now() -> Double { CFAbsoluteTimeGetCurrent() }

let engine = FluidEngine()
let t0 = now()
let samples: [Float]
do {
    samples = try await MediaDecoder.decode(URL(fileURLWithPath: path))
} catch {
    FileHandle.standardError.write(Data("error: \(error.localizedDescription)\n".utf8))
    exit(1)
}
let audioSeconds = Double(samples.count) / MediaDecoder.sampleRate
print(String(format: "audio: %.1f s, decode %.2f s", audioSeconds, now() - t0))

let t1 = now()
try await engine.ensureDownloaded(model)
print(String(format: "model ready: %@ (%.1f s)", model.displayName, now() - t1))

let t2 = now()
try await engine.load(model, target: target)
print(String(format: "load (%@): %.1f s", target.rawValue, now() - t2))

let t3 = now()
let transcript = try await engine.transcribe(samples)
let asrSeconds = now() - t3
print(String(format: "transcribe: %.2f s (%.1fx real time; encoder %.2f s, decoder %.2f s, capped windows %d)",
             asrSeconds, audioSeconds / asrSeconds, transcript.encoderSeconds, transcript.decoderSeconds,
             transcript.cappedWindows))

var segs = transcriptBlocks(fromWords: transcript.words)
if args.contains("--speakers") {
    let t4 = now()
    var tuning = FluidEngine.DiarizationTuning()
    if let v = option("--min-seg").flatMap(Double.init) { tuning.minSegmentSeconds = v }
    if let v = option("--min-active").flatMap(Float.init) { tuning.minActiveRatio = v }
    if let v = option("--threshold").flatMap(Double.init) { tuning.threshold = v }
    tuning.numSpeakers = option("--num-speakers").flatMap(Int.init)
    if let v = option("--diarizer").flatMap(FluidEngine.DiarizerBackend.init(rawValue:)) { tuning.backend = v }
    let turns = try await engine.diarize(samples, tuning: tuning)
    for t in turns { print(String(format: "  turn %6.2f-%6.2f s %@", t.start, t.end, t.speaker)) }
    let speakerCount = Set(turns.map(\.speaker)).count
    print(String(format: "diarize: %.2f s, %d turns, %d speakers", now() - t4, turns.count, speakerCount))
    segs = transcriptBlocks(fromWords: transcript.words, turns: turns)
}
print(String(format: "peak memory: %.0f MB", peakMemoryMB()))
print("--- text ---\n\(transcript.text)\n--- segments (\(segs.count), \(transcript.words.count) words) ---")
for s in segs {
    print(String(format: "[%7.2f s - %7.2f s] ", s.start, s.end) + (s.speaker.map { "\($0): " } ?? "") + s.text)
}
if let srt = option("--srt") {
    try srtContents(for: segs).write(toFile: srt, atomically: true, encoding: .utf8)
    print("wrote \(srt)")
}
