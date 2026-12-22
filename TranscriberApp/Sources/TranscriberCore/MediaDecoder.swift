import AVFoundation
import Foundation

/// Errors with the human-readable recovery messages required by spec.md.
public enum MediaDecodingError: LocalizedError, Equatable {
    case unsupportedType(String)
    case notFound(String)
    case empty
    case noAudioTrack
    case unreadable
    case noDecodableAudio

    public var errorDescription: String? {
        switch self {
        case .unsupportedType(let ext): "Unsupported media type: \(ext.isEmpty ? "(no extension)" : ext)"
        case .notFound(let path): "Media file not found: \(path)"
        case .empty: "The selected media file is empty."
        case .noAudioTrack: "The selected video has no usable audio track."
        case .unreadable:
            "The selected media file could not be decoded. It may be corrupt or unreadable; choose another file."
        case .noDecodableAudio: "The selected file contains no decodable audio."
        }
    }
}

public enum MediaDecoder {
    public static let supportedExtensions: Set<String> = ["wav", "mp3", "m4a", "mp4", "mov"]
    public static let sampleRate: Double = 16_000

    /// Checks extension, existence and size, matching `_validate_source` in the Python backend.
    public static func validate(_ url: URL) throws {
        let ext = url.pathExtension.lowercased()
        guard supportedExtensions.contains(ext) else { throw MediaDecodingError.unsupportedType(ext.isEmpty ? "" : ".\(ext)") }
        var isDirectory: ObjCBool = false
        guard FileManager.default.fileExists(atPath: url.path, isDirectory: &isDirectory), !isDirectory.boolValue else {
            throw MediaDecodingError.notFound(url.path)
        }
        let size = (try? url.resourceValues(forKeys: [.fileSizeKey]).fileSize) ?? 0
        guard size > 0 else { throw MediaDecodingError.empty }
    }

    /// Decodes any supported audio or video file to mono 16 kHz Float32 samples.
    public static func decode(_ url: URL) async throws -> [Float] {
        try validate(url)
        let asset = AVURLAsset(url: url)
        let tracks: [AVAssetTrack]
        do {
            guard try await asset.load(.isReadable) else { throw MediaDecodingError.unreadable }
            tracks = try await asset.loadTracks(withMediaType: .audio)
        } catch let error as MediaDecodingError {
            throw error
        } catch {
            throw MediaDecodingError.unreadable
        }
        guard !tracks.isEmpty else { throw MediaDecodingError.noAudioTrack }

        let reader: AVAssetReader
        do { reader = try AVAssetReader(asset: asset) } catch { throw MediaDecodingError.unreadable }
        let output = AVAssetReaderAudioMixOutput(audioTracks: tracks, audioSettings: [
            AVFormatIDKey: kAudioFormatLinearPCM,
            AVLinearPCMIsFloatKey: true,
            AVLinearPCMBitDepthKey: 32,
            AVLinearPCMIsNonInterleaved: false,
            AVLinearPCMIsBigEndianKey: false,
            AVSampleRateKey: sampleRate,
            AVNumberOfChannelsKey: 1,
        ])
        guard reader.canAdd(output) else { throw MediaDecodingError.unreadable }
        reader.add(output)
        guard reader.startReading() else { throw MediaDecodingError.unreadable }

        var samples: [Float] = []
        while let buffer = output.copyNextSampleBuffer() {
            guard let block = CMSampleBufferGetDataBuffer(buffer) else { continue }
            let length = CMBlockBufferGetDataLength(block)
            var chunk = [Float](repeating: 0, count: length / MemoryLayout<Float>.size)
            let status = chunk.withUnsafeMutableBytes {
                CMBlockBufferCopyDataBytes(block, atOffset: 0, dataLength: length, destination: $0.baseAddress!)
            }
            guard status == kCMBlockBufferNoErr else { throw MediaDecodingError.unreadable }
            samples.append(contentsOf: chunk)
        }
        if reader.status == .failed { throw MediaDecodingError.unreadable }
        guard !samples.isEmpty else { throw MediaDecodingError.noDecodableAudio }
        return samples
    }
}
