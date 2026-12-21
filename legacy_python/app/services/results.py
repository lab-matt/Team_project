"""Local result records, summaries, edits, SRT files, and plain-text exports."""

from __future__ import annotations

import json
import os
import re
import uuid
import wave
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from app.services.transcription import TranscriptSegment, TranscriptionResult, write_srt


SPEAKER_COLORS = ("#2563eb", "#dc2626", "#059669", "#d97706", "#7c3aed", "#db2777")


def app_data_directory() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif os.sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return root / "Local Transcriber"


def default_srt_directory() -> Path:
    return app_data_directory() / "srt"


def results_directory() -> Path:
    return app_data_directory() / "results"


@dataclass
class ResultRecord:
    record_id: str
    created_at: str
    source_name: str
    source_type: str
    options: dict[str, object]
    original_transcript: str
    current_transcript: str
    summary: str = ""
    context: str = ""
    speaker_names: dict[str, str] = field(default_factory=dict)
    speaker_colors: dict[str, str] = field(default_factory=dict)
    speaker_turns: list[dict[str, object]] = field(default_factory=list)
    segments: list[dict[str, object]] = field(default_factory=list)
    srt_path: str = ""
    audio_path: str = ""

    @property
    def path(self) -> Path:
        return results_directory() / f"{self.record_id}.json"

    def to_dict(self) -> dict[str, object]:
        return self.__dict__.copy()

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "ResultRecord":
        return cls(
            record_id=str(data["record_id"]),
            created_at=str(data["created_at"]),
            source_name=str(data["source_name"]),
            source_type=str(data["source_type"]),
            options=dict(data.get("options", {})),
            original_transcript=str(data.get("original_transcript", "")),
            current_transcript=str(data.get("current_transcript", "")),
            summary=str(data.get("summary", "")),
            context=str(data.get("context", "")),
            speaker_names=dict(data.get("speaker_names", {})),
            speaker_colors=dict(data.get("speaker_colors", {})),
            speaker_turns=list(data.get("speaker_turns", [])),
            segments=list(data.get("segments", [])),
            srt_path=str(data.get("srt_path", "")),
            audio_path=str(data.get("audio_path", "")),
        )


def summarize_text(text: str) -> str:
    """Create a local extractive summary without inventing new facts."""
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]
    if not sentences:
        words = text.split()
        return " ".join(words[:40]) + ("…" if len(words) > 40 else "")
    return " ".join(sentences[:2])


def retouch_text(text: str, level: str) -> str:
    if level == "Off":
        return text
    updated = re.sub(r"\b(um|uh|erm)\b[,.]?\s*", "", text, flags=re.IGNORECASE)
    updated = re.sub(r"\s+", " ", updated).strip()
    if level == "Standard":
        updated = re.sub(r"\bi\b", "I", updated)
    if updated and updated[0].islower():
        updated = updated[0].upper() + updated[1:]
    if updated and updated[-1] not in ".!?":
        updated += "."
    return updated


def _record_from_transcription(
    result: TranscriptionResult,
    *,
    identify_speakers: bool,
    summarize: bool,
    retouch: str,
    context: str,
    srt_directory: Path | None = None,
) -> ResultRecord:
    original = "\n".join(segment.text for segment in result.segments)
    labels: dict[str, str] = {}
    colors: dict[str, str] = {}
    current_lines: list[str] = []
    for segment in result.segments:
        text = retouch_text(segment.text, retouch)
        if segment.speaker:
            labels.setdefault(segment.speaker, f"Speaker {chr(ord('A') + len(labels))}")
            colors.setdefault(segment.speaker, SPEAKER_COLORS[(len(colors)) % len(SPEAKER_COLORS)])
            text = f"{labels[segment.speaker]}: {text}"
        current_lines.append(text)
    current = "\n".join(current_lines)
    record = ResultRecord(
        record_id=uuid.uuid4().hex,
        created_at=datetime.now(timezone.utc).isoformat(),
        source_name=result.source.name,
        source_type=result.source.suffix.upper().lstrip(".") or "Recording",
        options={
            "identify_speakers": identify_speakers,
            "summarize": summarize,
            "retouch": retouch,
            "language": result.language,
        },
        original_transcript=original,
        current_transcript=current,
        summary=summarize_text(current) if summarize else "",
        context=context,
        segments=[segment.__dict__.copy() for segment in result.segments],
        speaker_names=labels,
        speaker_colors=colors,
        speaker_turns=[
            {"start": start, "end": end, "speaker": speaker}
            for start, end, speaker in (result.speaker_turns or [])
        ],
    )
    destination = (srt_directory or default_srt_directory()) / f"{record.record_id}.srt"
    destination.parent.mkdir(parents=True, exist_ok=True)
    record.srt_path = str(destination)
    return record


def save_result(
    result: TranscriptionResult,
    *,
    identify_speakers: bool,
    summarize: bool,
    retouch: str,
    context: str,
    speaker_names: dict[str, str] | None = None,
    srt_directory: Path | None = None,
) -> ResultRecord:
    record = _record_from_transcription(
        result,
        identify_speakers=identify_speakers,
        summarize=summarize,
        retouch=retouch,
        context=context,
        srt_directory=srt_directory,
    )
    if speaker_names:
        record.speaker_names.update(speaker_names)
    audio_path: Path | None = None
    try:
        if result.audio_samples is not None:
            audio_path = app_data_directory() / "audio" / f"{record.record_id}.wav"
            audio_path.parent.mkdir(parents=True, exist_ok=True)
            _write_audio_copy(result.audio_samples, result.sample_rate, audio_path)
            record.audio_path = str(audio_path)
        persist_result(record)
    except OSError:
        if audio_path:
            audio_path.unlink(missing_ok=True)
        raise
    return record


def _write_audio_copy(samples: np.ndarray, sample_rate: int, destination: Path) -> None:
    """Store a mono PCM copy so saved results can play without source media."""
    pcm = np.clip(np.asarray(samples, dtype=np.float32), -1.0, 1.0)
    pcm16 = np.round(pcm * 32767).astype("<i2", copy=False)
    with wave.open(str(destination), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(sample_rate)
        output.writeframes(pcm16.tobytes())


def read_audio_copy(source: str | Path) -> tuple[np.ndarray, int]:
    """Load an app-managed mono PCM audio copy for playback."""
    with wave.open(str(source), "rb") as audio:
        if audio.getnchannels() != 1 or audio.getsampwidth() != 2:
            raise ValueError("The saved playback audio has an unsupported format.")
        sample_rate = audio.getframerate()
        samples = np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2")
    return samples.astype(np.float32) / 32768.0, sample_rate


def persist_result(record: ResultRecord) -> None:
    results_directory().mkdir(parents=True, exist_ok=True)
    segments = [
        TranscriptSegment(float(item["start"]), float(item["end"]), str(item["text"]), item.get("speaker"))
        for item in record.segments
    ]
    current_lines = record.current_transcript.splitlines()
    adjusted: list[TranscriptSegment] = []
    known_labels = [f"Speaker {chr(ord('A') + index)}" for index in range(len(segments))]
    known_labels.extend(record.speaker_names.values())
    prefix_pattern = rf"^(?:{'|'.join(re.escape(label) for label in known_labels)}):\s*" if known_labels else r"$^"
    for index, segment in enumerate(segments):
        text = current_lines[index] if index < len(current_lines) else segment.text
        text = re.sub(prefix_pattern, "", text)
        speaker = record.speaker_names.get(segment.speaker or "", segment.speaker)
        adjusted.append(TranscriptSegment(segment.start, segment.end, text, speaker))
    write_srt(
        TranscriptionResult(Path(record.source_name), adjusted, str(record.options.get("language", "en"))),
        record.srt_path,
    )
    record.path.write_text(json.dumps(record.to_dict(), indent=2), encoding="utf-8")


def load_results() -> list[ResultRecord]:
    if not results_directory().is_dir():
        return []
    records: list[ResultRecord] = []
    for path in results_directory().glob("*.json"):
        try:
            records.append(ResultRecord.from_dict(json.loads(path.read_text(encoding="utf-8"))))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(records, key=lambda item: item.created_at, reverse=True)


def delete_result(record: ResultRecord) -> None:
    record.path.unlink(missing_ok=True)
    if record.srt_path:
        Path(record.srt_path).unlink(missing_ok=True)
    if record.audio_path:
        Path(record.audio_path).unlink(missing_ok=True)


def export_text(record: ResultRecord, destination: Path) -> Path:
    sections = ["TRANSCRIPT", record.current_transcript]
    if record.summary:
        sections.extend(["SUMMARY", record.summary])
    if record.context:
        sections.extend(["USER CONTEXT / CORRECTIONS", record.context])
    destination = destination.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    return destination

