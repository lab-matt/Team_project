import AVFoundation
import Foundation
import Synchronization

public enum RecordingError: LocalizedError, Equatable {
    case permissionDenied
    case noMicrophone
    case couldNotStart

    public var errorDescription: String? {
        switch self {
        case .permissionDenied:
            "Microphone access is off. Turn it on in System Settings > Privacy & Security > Microphone, "
                + "then choose Retry. You can still import a file."
        case .noMicrophone: "No microphone was found. Connect one, or import a file instead."
        case .couldNotStart:
            "Microphone recording could not start. Check that an input device is connected, then try again."
        }
    }
}

/// Records the default microphone to 16 kHz mono samples.
/// Permission is requested only when `start` is called, as spec.md requires.
@MainActor
public final class Recorder {
    private let engine = AVAudioEngine()
    private var converter: AVAudioConverter?
    private let targetFormat = AVAudioFormat(
        commonFormat: .pcmFormatFloat32, sampleRate: MediaDecoder.sampleRate, channels: 1, interleaved: false)!
    private let buffer = SampleBuffer()
    private var startedAt: Date?

    public init() {}

    /// Name of the input device, shown before recording starts.
    public static var defaultMicrophoneName: String? {
        AVCaptureDevice.default(for: .audio)?.localizedName
    }

    public var isRecording: Bool { engine.isRunning }
    public var elapsedSeconds: TimeInterval { startedAt.map { Date().timeIntervalSince($0) } ?? 0 }

    /// Starts recording. `level` receives the RMS level (0...1) of each buffer, off the main thread.
    public func start(level: @escaping @Sendable (Float) -> Void = { _ in }) async throws {
        switch AVCaptureDevice.authorizationStatus(for: .audio) {
        case .authorized: break
        case .notDetermined:
            guard await AVCaptureDevice.requestAccess(for: .audio) else { throw RecordingError.permissionDenied }
        default: throw RecordingError.permissionDenied
        }
        guard AVCaptureDevice.default(for: .audio) != nil else { throw RecordingError.noMicrophone }

        let input = engine.inputNode
        let inputFormat = input.outputFormat(forBus: 0)
        guard inputFormat.sampleRate > 0, let converter = AVAudioConverter(from: inputFormat, to: targetFormat) else {
            throw RecordingError.noMicrophone
        }
        self.converter = converter
        buffer.reset()
        let target = targetFormat
        let sink = buffer
        input.installTap(onBus: 0, bufferSize: 4096, format: inputFormat) { pcm, _ in
            let ratio = target.sampleRate / inputFormat.sampleRate
            let capacity = AVAudioFrameCount(Double(pcm.frameLength) * ratio) + 32
            guard let out = AVAudioPCMBuffer(pcmFormat: target, frameCapacity: capacity) else { return }
            var supplied = false
            converter.convert(to: out, error: nil) { _, status in
                if supplied {
                    status.pointee = .noDataNow
                    return nil
                }
                supplied = true
                status.pointee = .haveData
                return pcm
            }
            guard let channel = out.floatChannelData?[0] else { return }
            let samples = Array(UnsafeBufferPointer(start: channel, count: Int(out.frameLength)))
            sink.append(samples)
            let rms = samples.isEmpty ? 0 : (samples.reduce(0) { $0 + $1 * $1 } / Float(samples.count)).squareRoot()
            level(min(1, rms * 4))
        }
        engine.prepare()
        do {
            try engine.start()
        } catch {
            input.removeTap(onBus: 0)
            throw RecordingError.couldNotStart
        }
        startedAt = Date()
    }

    /// Stops recording and writes the audio to `destination` as a WAV file.
    @discardableResult
    public func stop(saveTo destination: URL) throws -> [Float] {
        engine.inputNode.removeTap(onBus: 0)
        engine.stop()
        startedAt = nil
        let samples = buffer.drain()
        try FileManager.default.createDirectory(
            at: destination.deletingLastPathComponent(), withIntermediateDirectories: true)
        try WAVFile.write(samples: samples, sampleRate: Int(MediaDecoder.sampleRate), to: destination)
        return samples
    }
}

/// Thread-safe sample accumulator shared with the audio tap.
final class SampleBuffer: Sendable {
    private let storage = Mutex<[Float]>([])

    func append(_ samples: [Float]) { storage.withLock { $0.append(contentsOf: samples) } }
    func reset() { storage.withLock { $0.removeAll() } }
    func drain() -> [Float] { storage.withLock { value in defer { value.removeAll() }; return value } }
}

