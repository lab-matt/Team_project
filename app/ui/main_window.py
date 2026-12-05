"""CustomTkinter file-import screen connected to the local transcription service."""

from __future__ import annotations

import queue
import tempfile
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from app.services.transcription import (
    DEFAULT_DIARIZATION_MODEL,
    DEFAULT_WHISPER_MODEL,
    SUPPORTED_EXTENSIONS,
    TranscriptionResult,
    record_microphone,
    transcribe_file,
)


class TranscriptionWindow(ctk.CTk):
    """Small vertical slice: choose a media file and view its transcript."""

    def __init__(self) -> None:
        super().__init__()
        self.title("Local Transcriber")
        self.geometry("980x720")
        self.minsize(680, 520)
        self._events: queue.Queue[tuple[str, object]] = queue.Queue()
        self._source: Path | None = None
        self._is_processing = False
        self._is_recording = False
        self._record_stop = threading.Event()
        self._record_started_at = 0.0
        self._has_transcript = False
        self._whisper_available = DEFAULT_WHISPER_MODEL.is_dir()
        self._speaker_var = tk.BooleanVar(
            master=self,
            value=False,
        )

        ctk.set_appearance_mode("system")
        ctk.set_default_color_theme("blue")
        self._build_layout()
        self.after(100, self._drain_events)

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, corner_radius=0)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            header,
            text="LOCAL TRANSCRIBER",
            font=ctk.CTkFont(size=19, weight="bold"),
        ).grid(row=0, column=0, padx=28, pady=(20, 2), sticky="w")
        ctk.CTkLabel(
            header,
            text="Audio and video stay on this device.",
            anchor="w",
        ).grid(row=1, column=0, padx=28, pady=(0, 18), sticky="w")

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=28, pady=24)
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(3, weight=1)

        record_panel = ctk.CTkFrame(body)
        record_panel.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        record_panel.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            record_panel,
            text="Record from microphone",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).grid(row=0, column=0, padx=20, pady=(18, 4), sticky="w")
        self._record_status = ctk.CTkLabel(
            record_panel,
            text="Recording is saved locally as a WAV before transcription.",
            anchor="w",
        )
        self._record_status.grid(row=1, column=0, padx=20, pady=(0, 12), sticky="w")
        self._record_button = ctk.CTkButton(
            record_panel,
            text="Record",
            command=self._toggle_recording,
            width=150,
        )
        self._record_button.grid(row=0, column=1, rowspan=2, padx=20, pady=16)

        import_panel = ctk.CTkFrame(body)
        import_panel.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        import_panel.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            import_panel,
            text="Choose an audio or video file",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).grid(row=0, column=0, padx=20, pady=(18, 4), sticky="w")
        ctk.CTkLabel(
            import_panel,
            text="WAV, MP3, M4A, MP4, and MOV",
            anchor="w",
        ).grid(row=1, column=0, padx=20, pady=(0, 12), sticky="w")
        self._choose_button = ctk.CTkButton(
            import_panel,
            text="Choose file…",
            command=self._choose_file,
            width=150,
        )
        self._choose_button.grid(row=0, column=1, rowspan=2, padx=20, pady=16)

        self._source_label = ctk.CTkLabel(
            body,
            text="No file selected",
            anchor="w",
            wraplength=850,
        )
        self._source_label.grid(row=2, column=0, sticky="ew", pady=(0, 8))

        result_panel = ctk.CTkFrame(body)
        result_panel.grid(row=3, column=0, sticky="nsew")
        result_panel.grid_columnconfigure(0, weight=1)
        result_panel.grid_rowconfigure(2, weight=1)

        options = ctk.CTkFrame(result_panel, fg_color="transparent")
        options.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 6))
        options.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            options,
            text=(
                "Transcription model: Faster-Whisper small.en "
                "(English; balanced speed and quality)"
                if self._whisper_available
                else "Faster-Whisper small.en is missing. Restore the local model files to transcribe."
            ),
            anchor="w",
            wraplength=700,
        ).grid(row=0, column=0, sticky="w", padx=(0, 16))
        self._speaker_switch = ctk.CTkSwitch(
            options,
            text="Identify speakers",
            variable=self._speaker_var,
            onvalue=True,
            offvalue=False,
        )
        self._speaker_switch.grid(row=0, column=1, sticky="e")
        if DEFAULT_DIARIZATION_MODEL.is_dir():
            speaker_note = "Speaker identification takes longer; the transcript will appear first."
        else:
            self._speaker_switch.configure(state="disabled")
            speaker_note = "Speaker identification is unavailable: install the local pyannote model to enable it."
        ctk.CTkLabel(
            result_panel,
            text=speaker_note,
            anchor="w",
            wraplength=850,
        ).grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 8))

        self._transcript = ctk.CTkTextbox(result_panel, wrap="word")
        self._transcript.grid(
            row=2,
            column=0,
            sticky="nsew",
            padx=18,
            pady=(8, 12),
        )
        self._transcript.insert("1.0", "Your transcript will appear here.")
        self._transcript.configure(state="disabled")

        footer = ctk.CTkFrame(body, fg_color="transparent")
        footer.grid(row=4, column=0, sticky="ew", pady=(14, 0))
        footer.grid_columnconfigure(0, weight=1)
        self._status = ctk.CTkLabel(
            footer,
            text=(
                "Select a file to begin."
                if self._whisper_available
                else "Model files are missing. See the project model setup instructions."
            ),
            anchor="w",
            wraplength=640,
        )
        self._status.grid(row=0, column=0, sticky="ew", padx=(0, 16))
        self._start_button = ctk.CTkButton(
            footer,
            text="Transcribe",
            command=self._start_transcription,
            width=150,
            state="disabled",
        )
        self._start_button.grid(row=0, column=1, sticky="e")

    def _choose_file(self) -> None:
        extensions = " ".join(f"*{extension}" for extension in sorted(SUPPORTED_EXTENSIONS))
        filename = filedialog.askopenfilename(
            parent=self,
            title="Choose media to transcribe",
            filetypes=[("Supported media", extensions), ("All files", "*.*")],
        )
        if not filename:
            return
        self._source = Path(filename)
        self._source_label.configure(
            text=f"Selected: {self._source.name}  ·  {self._source.suffix[1:].upper()}"
        )
        if self._whisper_available:
            self._status.configure(text="Ready to transcribe.")
            self._start_button.configure(state="normal")
        else:
            self._status.configure(
                text="Faster-Whisper small.en is missing. Restore the local model files to transcribe."
            )
            self._start_button.configure(state="disabled")

    def _toggle_recording(self) -> None:
        if self._is_recording:
            self._record_stop.set()
            self._record_button.configure(state="disabled")
            self._record_status.configure(text="Stopping recording…")
            return
        if self._is_processing:
            return
        self._is_recording = True
        self._record_stop.clear()
        self._record_started_at = time.monotonic()
        self._record_button.configure(text="Stop", fg_color="#a33b3b", hover_color="#822f2f")
        self._choose_button.configure(state="disabled")
        self._start_button.configure(state="disabled")
        self._record_status.configure(text="Recording: 0 seconds")
        self._status.configure(text="Recording microphone audio locally…")
        destination = Path(tempfile.gettempdir()) / "local-transcriber-recording.wav"
        threading.Thread(
            target=self._run_recording,
            args=(destination,),
            name="microphone-recording-worker",
            daemon=True,
        ).start()
        self._update_recording_clock()

    def _run_recording(self, destination: Path) -> None:
        try:
            source = record_microphone(
                destination,
                self._record_stop,
                progress=lambda elapsed: self._events.put(("recording-time", elapsed)),
            )
            self._events.put(("recording-finished", source))
        except Exception as error:
            self._events.put(("recording-error", str(error)))

    def _update_recording_clock(self) -> None:
        if self._is_recording:
            elapsed = int(time.monotonic() - self._record_started_at)
            self._record_status.configure(text=f"Recording: {elapsed} seconds")
            self.after(250, self._update_recording_clock)

    def _start_transcription(self) -> None:
        if self._source is None or self._is_processing:
            return
        self._is_processing = True
        self._has_transcript = False
        self._set_busy(True)
        self._set_transcript("Transcription is starting…")
        self._status.configure(text="Preparing media…")
        worker = threading.Thread(
            target=self._run_transcription,
            args=(self._source, self._speaker_var.get()),
            name="transcription-worker",
            daemon=True,
        )
        worker.start()

    def _run_transcription(self, source: Path, identify_speakers: bool) -> None:
        try:
            result = transcribe_file(
                source,
                identify_speakers=identify_speakers,
                progress=lambda stage: self._events.put(("stage", stage)),
                on_transcript=lambda transcript: self._events.put(("transcript", transcript)),
            )
            self._events.put(("result", result))
        except Exception as error:  # Surface backend and media errors without crashing the UI.
            self._events.put(("error", str(error)))

    def _drain_events(self) -> None:
        while True:
            try:
                event, payload = self._events.get_nowait()
            except queue.Empty:
                break
            if event == "stage":
                self._status.configure(text=self._stage_text(str(payload)))
            elif event == "transcript":
                self._show_result(payload, complete=False)
            elif event == "result":
                self._show_result(payload, complete=True)
            elif event == "error":
                if self._has_transcript:
                    self._status.configure(
                        text=f"Transcript is ready, but later processing failed: {payload}"
                    )
                else:
                    self._status.configure(text=f"Transcription failed: {payload}")
                self._set_busy(False)
            elif event == "recording-time":
                self._record_status.configure(text=f"Recording: {int(float(payload))} seconds")
            elif event == "recording-finished":
                self._is_recording = False
                self._source = Path(payload)
                self._source_label.configure(text=f"Selected: {self._source.name}  ·  WAV")
                self._record_button.configure(text="Record", fg_color=None, hover_color=None, state="normal")
                self._record_status.configure(text="Recording saved locally. Ready to transcribe.")
                self._status.configure(text="Ready to transcribe.")
                self._start_button.configure(state="normal" if self._whisper_available else "disabled")
                self._choose_button.configure(state="normal")
            elif event == "recording-error":
                self._is_recording = False
                self._record_button.configure(text="Record", fg_color=None, hover_color=None, state="normal")
                self._choose_button.configure(state="normal")
                self._record_status.configure(text="Recording unavailable. Import File remains available.")
                self._status.configure(text=f"Microphone error: {payload}")
        self.after(100, self._drain_events)

    @staticmethod
    def _stage_text(stage: str) -> str:
        return {
            "loading transcription model": "Loading transcription model…",
            "transcribing": "Transcribing locally…",
            "loading speaker model": "Loading speaker identification model…",
            "identifying speakers": "Identifying speakers…",
        }.get(stage, f"Processing: {stage}…")

    def _show_result(self, result: object, *, complete: bool) -> None:
        if not isinstance(result, TranscriptionResult):
            self._status.configure(text="Transcription finished, but returned an invalid result.")
            self._set_busy(False)
            return
        self._has_transcript = True
        if result.segments:
            self._set_transcript(self._format_transcript(result))
            if complete:
                self._status.configure(text=f"Finished: {result.source.name}")
            elif self._speaker_var.get():
                self._status.configure(text="Transcript ready. Continuing speaker identification…")
            else:
                self._status.configure(text="Transcript ready.")
        else:
            self._set_transcript("")
            if complete:
                self._status.configure(
                    text="No speech was detected. Try another file or record again."
                )
        if complete:
            self._set_busy(False)

    @staticmethod
    def _format_transcript(result: TranscriptionResult) -> str:
        """Show neutral, stable speaker names rather than model-specific labels."""
        speaker_names: dict[str, str] = {}
        lines: list[str] = []
        for segment in result.segments:
            text = segment.text
            if segment.speaker:
                if segment.speaker not in speaker_names:
                    speaker_number = len(speaker_names)
                    suffix = (
                        chr(ord("A") + speaker_number)
                        if speaker_number < 26
                        else str(speaker_number + 1)
                    )
                    speaker_names[segment.speaker] = f"Speaker {suffix}"
                text = f"{speaker_names[segment.speaker]}: {text}"
            lines.append(text)
        return "\n".join(lines)

    def _set_transcript(self, text: str) -> None:
        self._transcript.configure(state="normal")
        self._transcript.delete("1.0", "end")
        self._transcript.insert("1.0", text)
        self._transcript.configure(state="disabled")

    def _set_busy(self, busy: bool) -> None:
        self._is_processing = busy
        self._choose_button.configure(state="disabled" if busy else "normal")
        self._start_button.configure(
            state=(
                "disabled"
                if busy or self._source is None or not self._whisper_available
                else "normal"
            )
        )


def run() -> None:
    """Launch the desktop app."""
    window = TranscriptionWindow()
    window.mainloop()
