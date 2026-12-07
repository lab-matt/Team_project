"""Local Cohere Transcribe 2 Nano transcription and optional pyannote diarization."""

from __future__ import annotations

import os
import queue
import stat
import sys
import sysconfig
import threading
import time
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SUPPORTED_EXTENSIONS = {".wav", ".mp3", ".m4a", ".mp4", ".mov"}
# Older Python versions do not expose Darwin's SF_DATALESS flag.
MACOS_DATALESS = getattr(stat, "SF_DATALESS", 0x40000000)


def _model_directory(name: str) -> Path:
    if sys.platform == "darwin":
        app_data = Path.home() / "Library" / "Application Support"
    elif sys.platform == "win32":
        app_data = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        app_data = None
    if app_data is not None:
        installed = app_data / "Local Transcriber" / "models" / name
        if installed.is_dir():
            return installed
    return PROJECT_ROOT / "05_assets" / "models" / name


DEFAULT_TRANSCRIPTION_MODEL = _model_directory("cohere-transcribe-2.0-nano")
DEFAULT_DIARIZATION_MODEL = _model_directory("pyannote-speaker-diarization-community-1")
_TRANSCRIPTION_MODEL_CACHE: dict[str, tuple[object, object]] = {}
_TRANSCRIPTION_MODEL_LOCK = threading.Lock()


def _check_model_files(model: Path, filenames: tuple[str, ...]) -> None:
    for name in filenames:
        path = model / name
        try:
            info = path.stat()
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"Missing model file: {path}. Restore the local model files.") from exc
        if sys.platform == "darwin" and info.st_flags & MACOS_DATALESS:
            raise OSError(f"Model file is stored in iCloud: {path}. Download the model to local storage.")
        if not stat.S_ISREG(info.st_mode) or not info.st_size:
            raise OSError(f"Invalid model file: {path}. Restore the local model files.")


def _check_speaker_dependencies() -> None:
    if sys.platform != "darwin":
        return
    site_packages = Path(sysconfig.get_path("purelib"))
    for package in ("torch", "lightning", "pyannote"):
        for folder, dirs, files in os.walk(site_packages / package):
            dirs[:] = [name for name in dirs if name not in {"include", "test", "tests"}]
            for name in files:
                if not name.endswith((".py", ".pyc", ".so", ".dylib")):
                    continue
                path = Path(folder) / name
                try:
                    flags = path.stat().st_flags
                except FileNotFoundError:
                    continue
                if flags & MACOS_DATALESS:
                    raise OSError(
                        f"The Python environment contains files stored in iCloud ({path.name}). "
                        "Run the app from a local Python environment outside iCloud Drive. "
                        "See the macOS setup in the project README."
                    )


def transcription_model_available(model_path: str | Path = DEFAULT_TRANSCRIPTION_MODEL) -> bool:
    """Return whether the local Cohere model files are present."""
    path = Path(model_path).expanduser()
    if not path.is_dir():
        return False
    weights = tuple(path.glob("*.safetensors"))
    required = (path / "config.json", path / "processor_config.json", *weights)
    if not weights:
        return False
    try:
        for file_path in required:
            info = file_path.stat()
            if not stat.S_ISREG(info.st_mode) or not info.st_size:
                return False
            if sys.platform == "darwin" and info.st_flags & MACOS_DATALESS:
                return False
    except OSError:
        return False
    return True


def _load_transcription_model(model_path: Path) -> tuple[object, object]:
    key = str(model_path)
    with _TRANSCRIPTION_MODEL_LOCK:
        if key not in _TRANSCRIPTION_MODEL_CACHE:
            from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

            processor = AutoProcessor.from_pretrained(key, local_files_only=True)
            model = AutoModelForSpeechSeq2Seq.from_pretrained(
                key, device_map="auto", local_files_only=True
            )
            model.eval()
            _TRANSCRIPTION_MODEL_CACHE[key] = (processor, model)
        return _TRANSCRIPTION_MODEL_CACHE[key]


def warm_transcription_model(model_path: str | Path = DEFAULT_TRANSCRIPTION_MODEL) -> None:
    """Load the local transcription model into the process cache if available."""
    path = Path(model_path).expanduser().resolve()
    if not path.is_dir():
        return
    if not transcription_model_available(path):
        raise FileNotFoundError(
            f"Cohere Transcribe 2 Nano files are missing from {path}. Restore the local model files."
        )
    _load_transcription_model(path)


@dataclass(frozen=True)
class TranscriptSegment:
    start: float
    end: float
    text: str
    speaker: str | None = None


@dataclass(frozen=True)
class TranscriptionResult:
    source: Path
    segments: list[TranscriptSegment]
    language: str

    @property
    def text(self) -> str:
        return "\n".join(
            f"{segment.speaker}: {segment.text}" if segment.speaker else segment.text
            for segment in self.segments
        )


class ProcessingCancelled(RuntimeError):
    """Raised when the user cancels a transcription job."""


def _validate_source(source: Path) -> Path:
    source = source.expanduser().resolve()
    if source.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported media type: {source.suffix or '(no extension)'}")
    if not source.is_file():
        raise FileNotFoundError(f"Media file not found: {source}")
    if source.stat().st_size == 0:
        raise ValueError("The selected media file is empty.")
    return source


def transcribe_file(
    source: str | Path,
    *,
    identify_speakers: bool = True,
    progress: Callable[[str], None] | None = None,
    on_transcript: Callable[[TranscriptionResult], None] | None = None,
    cancel_event: threading.Event | None = None,
    transcription_model_path: str | Path = DEFAULT_TRANSCRIPTION_MODEL,
    diarization_model_path: str | Path = DEFAULT_DIARIZATION_MODEL,
) -> TranscriptionResult:
    """Transcribe a local audio/video file and optionally align speaker turns.

    The model directories are loaded directly, without requiring a Hugging Face
    token at runtime. pyannote diarization is run on the same source media and
    the most-overlapping speaker turn is attached to each transcript segment.
    When supplied, ``on_transcript`` receives the timestamped transcript before
    optional speaker identification starts.
    """
    source_path = _validate_source(Path(source))
    model_path = Path(transcription_model_path).expanduser().resolve()
    if not transcription_model_available(model_path):
        raise FileNotFoundError(
            f"Cohere Transcribe 2 Nano model files are missing or incomplete at {model_path}. "
            "Restore the local model files, then try again."
        )

    def report(stage: str) -> None:
        if cancel_event and cancel_event.is_set():
            raise ProcessingCancelled("Processing cancelled by the user.")
        if progress:
            progress(stage)

    report("loading transcription model")
    processor, model = _load_transcription_model(model_path)
    report("transcribing")
    waveform = _decode_audio(source_path)
    inputs = processor.apply_transcription_request(
        waveform, language="en", transcript_mode="verbatim"
    ).to(model.device, dtype=model.dtype)
    import torch

    with torch.inference_mode():
        output = model.generate(**inputs, return_alignment_logits=True)
    transcript_text = processor.decode(
        output.sequences,
        skip_special_tokens=True,
        audio_chunk_index=inputs["audio_chunk_index"],
    )[0]
    if transcript_text.strip():
        aligned = processor.align_word_timestamps(
            [transcript_text],
            output.alignment_logits,
            inputs["attention_mask"],
            language="en",
            audio_chunk_index=inputs["audio_chunk_index"],
        )[0]["chunks"]
        segments = _segments_from_words(aligned, cancel_event)
    else:
        segments = []
    if cancel_event and cancel_event.is_set():
        raise ProcessingCancelled("Processing cancelled by the user.")
    transcript = TranscriptionResult(
        source_path,
        segments,
        "en",
    )
    if on_transcript:
        on_transcript(transcript)

    if identify_speakers and segments:
        diarization_path = Path(diarization_model_path).expanduser().resolve()
        if not diarization_path.is_dir():
            raise FileNotFoundError(
                f"pyannote model directory not found: {diarization_path}"
            )
        report("loading speaker model")
        _check_model_files(
            diarization_path,
            (
                "config.yaml",
                "segmentation/pytorch_model.bin",
                "embedding/pytorch_model.bin",
                "plda/plda.npz",
                "plda/xvec_transform.npz",
            ),
        )
        _check_speaker_dependencies()
        import torch
        from pyannote.audio import Pipeline

        pipeline = Pipeline.from_pretrained(str(diarization_path))
        report("identifying speakers")
        diarization_audio = _decode_audio(source_path)
        output = pipeline(
            {"waveform": torch.from_numpy(diarization_audio[None, :]), "sample_rate": 16000}
        )
        turns = [
            (float(turn.start), float(turn.end), str(speaker))
            for turn, _, speaker in output.speaker_diarization.itertracks(yield_label=True)
        ]
        segments = [
            TranscriptSegment(
                segment.start,
                segment.end,
                segment.text,
                _speaker_for_interval(segment.start, segment.end, turns),
            )
            for segment in segments
        ]

    return TranscriptionResult(source_path, segments, "en")


def _decode_audio(source: Path) -> np.ndarray:
    """Decode an audio or video source to mono, 16 kHz float samples locally."""
    import av

    try:
        with av.open(str(source)) as container:
            audio_stream = next((stream for stream in container.streams if stream.type == "audio"), None)
            if audio_stream is None:
                raise ValueError("The selected video has no usable audio track.")
            resampler = av.AudioResampler(format="fltp", layout="mono", rate=16_000)
            chunks: list[np.ndarray] = []
            for frame in container.decode(audio_stream):
                for resampled in resampler.resample(frame):
                    chunks.append(resampled.to_ndarray().reshape(-1))
            for resampled in resampler.resample(None):
                chunks.append(resampled.to_ndarray().reshape(-1))
    except av.error.FFmpegError as exc:
        raise ValueError(
            "The selected media file could not be decoded. It may be corrupt or unreadable; choose another file."
        ) from exc
    if not chunks:
        raise ValueError("The selected file contains no decodable audio.")
    return np.concatenate(chunks).astype(np.float32, copy=False)


def _segments_from_words(
    words: list[dict[str, object]], cancel_event: threading.Event | None
) -> list[TranscriptSegment]:
    """Group word-level timings into readable subtitle-sized transcript segments."""
    segments: list[TranscriptSegment] = []
    group: list[dict[str, object]] = []

    def flush() -> None:
        if not group:
            return
        text = " ".join(str(word["text"]).strip() for word in group).strip()
        if text:
            segments.append(
                TranscriptSegment(
                    float(group[0]["timestamp"][0]),
                    float(group[-1]["timestamp"][1]),
                    text,
                )
            )
        group.clear()

    for word in words:
        if cancel_event and cancel_event.is_set():
            break
        text = str(word.get("text", "")).strip()
        timestamp = word.get("timestamp")
        if not text or not timestamp or timestamp[0] is None or timestamp[1] is None:
            continue
        if group:
            previous_end = float(group[-1]["timestamp"][1])
            if float(timestamp[0]) - previous_end > 0.8 or len(group) >= 12:
                flush()
        group.append({"text": text, "timestamp": timestamp})
        if text.endswith((".", "!", "?")):
            flush()
    flush()
    return segments


def record_microphone(
    destination: str | Path,
    stop_event: threading.Event,
    *,
    progress: Callable[[float], None] | None = None,
    on_started: Callable[[], None] | None = None,
    sample_rate: int = 16_000,
) -> Path:
    """Record mono microphone audio to a local WAV until ``stop_event`` is set.

    Importing sounddevice happens only when recording is requested, so file
    import remains available when the optional recording dependency is absent.
    PortAudio errors are allowed to reach the UI as human-readable recovery
    messages (including microphone permission failures).
    """
    try:
        import sounddevice as sd
    except ImportError as exc:
        raise RuntimeError(
            "Microphone recording is unavailable because the sounddevice package is not installed. "
            "Import a file instead or install the recording dependency."
        ) from exc

    destination = Path(destination).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    chunks: queue.Queue[bytes] = queue.Queue()

    def callback(indata: object, frames: int, time_info: object, status: object) -> None:
        del frames, time_info
        if status:
            # The recording remains usable for recoverable PortAudio warnings.
            pass
        chunks.put(bytes(indata))

    try:
        sd.query_devices(kind="input")
        with sd.RawInputStream(
            samplerate=sample_rate,
            blocksize=1_024,
            channels=1,
            dtype="int16",
            callback=callback,
        ):
            if on_started:
                on_started()
            started = time.monotonic()
            with wave.open(str(destination), "wb") as output:
                output.setnchannels(1)
                output.setsampwidth(2)
                output.setframerate(sample_rate)
                while not stop_event.is_set():
                    try:
                        output.writeframes(chunks.get(timeout=0.1))
                    except queue.Empty:
                        pass
                    if progress:
                        progress(time.monotonic() - started)
                while True:
                    try:
                        output.writeframes(chunks.get_nowait())
                    except queue.Empty:
                        break
    except Exception as exc:
        if destination.exists():
            destination.unlink(missing_ok=True)
        raise RuntimeError(
            "Microphone recording could not start. Check microphone permission and that an input device is connected, then try again."
        ) from exc
    return destination


def _speaker_for_interval(
    start: float, end: float, turns: list[tuple[float, float, str]]
) -> str | None:
    """Return the label with the greatest temporal overlap, if any."""
    overlaps = [
        (max(0.0, min(end, turn_end) - max(start, turn_start)), label)
        for turn_start, turn_end, label in turns
    ]
    best_overlap, label = max(overlaps, default=(0.0, None), key=lambda item: item[0])
    return label if best_overlap > 0 else None


def write_srt(result: TranscriptionResult, destination: str | Path) -> Path:
    """Write transcript segments to an SRT subtitle file."""
    destination = Path(destination).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="\n") as output:
        for index, segment in enumerate(result.segments, start=1):
            output.write(
                f"{index}\n{_srt_time(segment.start)} --> {_srt_time(segment.end)}\n"
            )
            text = f"{segment.speaker}: {segment.text}" if segment.speaker else segment.text
            output.write(f"{text}\n\n")
    return destination


def _srt_time(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{milliseconds:03}"
