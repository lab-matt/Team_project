"""Local Faster-Whisper transcription and optional pyannote diarization."""

from __future__ import annotations

import os
import stat
import sys
import sysconfig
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
        if progress:
            progress(stage)

    report("loading transcription model")
    _check_model_files(whisper_path, ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt"))
    from faster_whisper import WhisperModel

    model = WhisperModel(str(whisper_path), device="auto", compute_type="int8")
    report("transcribing")
    raw_segments, info = model.transcribe(
        str(source_path), language="en", word_timestamps=False, vad_filter=True
    )
    segments = [
        TranscriptSegment(float(item.start), float(item.end), item.text.strip())
        for item in raw_segments
        if item.text.strip()
    ]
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
