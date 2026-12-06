"""Local Faster-Whisper transcription and optional pyannote diarization."""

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


DEFAULT_WHISPER_MODEL = _model_directory("faster-whisper-small.en")
DEFAULT_DIARIZATION_MODEL = _model_directory("pyannote-speaker-diarization-community-1")
_WHISPER_MODEL_CACHE: dict[str, object] = {}
_WHISPER_MODEL_LOCK = threading.Lock()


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


def _load_whisper_model(model_path: Path) -> object:
    key = str(model_path)
    with _WHISPER_MODEL_LOCK:
        if key not in _WHISPER_MODEL_CACHE:
            from faster_whisper import WhisperModel

            _WHISPER_MODEL_CACHE[key] = WhisperModel(key, device="auto", compute_type="int8")
        return _WHISPER_MODEL_CACHE[key]


def warm_transcription_model(model_path: str | Path = DEFAULT_WHISPER_MODEL) -> None:
    """Load the local transcription model into the process cache if available."""
    path = Path(model_path).expanduser().resolve()
    if not path.is_dir():
        return
    _check_model_files(path, ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt"))
    _load_whisper_model(path)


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
    whisper_model_path: str | Path = DEFAULT_WHISPER_MODEL,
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
    whisper_path = Path(whisper_model_path).expanduser().resolve()
    if not whisper_path.is_dir():
        raise FileNotFoundError(f"Faster-Whisper model directory not found: {whisper_path}")

    def report(stage: str) -> None:
        if cancel_event and cancel_event.is_set():
            raise ProcessingCancelled("Processing cancelled by the user.")
        if progress:
            progress(stage)

    report("loading transcription model")
    _check_model_files(whisper_path, ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt"))
    model = _load_whisper_model(whisper_path)
    report("transcribing")
    raw_segments, info = model.transcribe(
        str(source_path), language="en", word_timestamps=False, vad_filter=True
    )
    segments = [
        TranscriptSegment(float(item.start), float(item.end), item.text.strip())
        for item in raw_segments
        if item.text.strip()
        and not (cancel_event and cancel_event.is_set())
    ]
    if cancel_event and cancel_event.is_set():
        raise ProcessingCancelled("Processing cancelled by the user.")
    transcript = TranscriptionResult(
        source_path,
        segments,
        getattr(info, "language", "en"),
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
        from faster_whisper.audio import decode_audio
        from pyannote.audio import Pipeline

        pipeline = Pipeline.from_pretrained(str(diarization_path))
        report("identifying speakers")
        waveform = decode_audio(str(source_path), sampling_rate=16000)
        output = pipeline(
            {"waveform": torch.from_numpy(waveform[None, :]), "sample_rate": 16000}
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

    return TranscriptionResult(source_path, segments, getattr(info, "language", "en"))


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
