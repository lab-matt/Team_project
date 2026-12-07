"""CustomTkinter desktop UI for local recording, transcription, and results."""

from __future__ import annotations

import queue
import tempfile
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, font as tkfont, messagebox

import customtkinter as ctk
from PIL import Image

from app.services.results import ResultRecord, delete_result, export_text, load_results, persist_result, save_result
from app.services.transcription import (
    DEFAULT_DIARIZATION_MODEL,
    DEFAULT_TRANSCRIPTION_MODEL,
    SUPPORTED_EXTENSIONS,
    ProcessingCancelled,
    TranscriptionResult,
    record_microphone,
    transcription_model_available,
    transcribe_file,
    warm_transcription_model,
)


THEME_PALETTES: dict[str, dict[str, str]] = {
    "System": {
        "appearance": "system",
        "background": "#f2f2f2",
        "panel": "#ffffff",
        "surface": "#e8e8e8",
        "input": "#ffffff",
        "accent": "#2563a6",
        "accent_hover": "#1d4f82",
        "text": "#17202a",
        "muted": "#4b5563",
        "border": "#c7cdd4",
        "watermark": "#dfe3e8",
    },
    "Light": {
        "appearance": "light",
        "background": "#f7f8fa",
        "panel": "#ffffff",
        "surface": "#edf1f5",
        "input": "#ffffff",
        "accent": "#336b9f",
        "accent_hover": "#28557f",
        "text": "#17202a",
        "muted": "#4b5563",
        "border": "#c7d0da",
        "watermark": "#e3e7eb",
    },
    "Dark": {
        "appearance": "dark",
        "background": "#151a21",
        "panel": "#202832",
        "surface": "#2a3542",
        "input": "#1b232d",
        "accent": "#5d9bd3",
        "accent_hover": "#78b0df",
        "text": "#edf3f8",
        "muted": "#b9c5d1",
        "border": "#536271",
        "watermark": "#2c3540",
    },
    "Forest green / Light creme": {
        "appearance": "light",
        "background": "#f5f0df",
        "panel": "#fffaf0",
        "surface": "#e4eddc",
        "input": "#fffdf7",
        "accent": "#2f6b50",
        "accent_hover": "#25553f",
        "text": "#1e3329",
        "muted": "#53665a",
        "border": "#b8cbb5",
        "watermark": "#e7eddc",
    },
    "Black / Dark purple": {
        "appearance": "dark",
        "background": "#121116",
        "panel": "#211b2b",
        "surface": "#30243e",
        "input": "#18141d",
        "accent": "#9b72c4",
        "accent_hover": "#b38ad8",
        "text": "#f3edf8",
        "muted": "#c7b9d2",
        "border": "#68527a",
        "watermark": "#2c2338",
    },
    "BYU blue / Silver gray": {
        "appearance": "light",
        "background": "#eef1f4",
        "panel": "#ffffff",
        "surface": "#dce2e8",
        "input": "#ffffff",
        "accent": "#002e5d",
        "accent_hover": "#174d7e",
        "text": "#17212b",
        "muted": "#536170",
        "border": "#b7c1cc",
        "watermark": "#cbd5df",
    },
}


class TranscriptionWindow(ctk.CTk):
    """Local transcription workflow with editable, saved results."""

    def __init__(self) -> None:
        super().__init__()
        self.title("Local Transcriber")
        self.geometry("1180x780")
        self.minsize(760, 600)
        self._events: queue.Queue[tuple[str, object]] = queue.Queue()
        self._source: Path | None = None
        self._current_result: TranscriptionResult | None = None
        self._current_record: ResultRecord | None = None
        self._is_processing = False
        self._is_recording = False
        self._record_stop = threading.Event()
        self._cancel_event = threading.Event()
        self._record_started_at = 0.0
        self._transcription_model_available = transcription_model_available()
        self._speaker_var = tk.BooleanVar(master=self, value=False)
        self._summary_var = tk.BooleanVar(master=self, value=False)
        ctk.set_appearance_mode("system")
        ctk.set_default_color_theme("blue")
        available_fonts = set(tkfont.families(self))
        self._byu_font_family = "Ringside Narrow Bold" if "Ringside Narrow Bold" in available_fonts else "Georgia"
        cougar_logo_path = Path(__file__).resolve().parents[1] / "assets" / "byu_cougar_logo.png"
        cougar_logo = Image.open(cougar_logo_path).convert("RGBA")
        self._byu_cougar_logo_image = ctk.CTkImage(light_image=cougar_logo, dark_image=cougar_logo, size=(104, 104))
        self._build_layout()
        self._set_theme("System")
        self._refresh_history()
        self.after(100, self._drain_events)

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)
        header = ctk.CTkFrame(self, corner_radius=0)
        header.grid(row=0, column=0, columnspan=2, sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        header.grid_columnconfigure(1, weight=0)
        header.grid_columnconfigure(2, weight=1)
        self._byu_branding_bar = ctk.CTkFrame(
            header,
            height=132,
            fg_color="transparent",
        )
        self._byu_branding_bar.grid(row=0, column=0, columnspan=3, padx=24, pady=(8, 2), sticky="ew")
        self._byu_branding_bar.grid_propagate(False)
        byu_header_text = "BRIGHAM YOUNG UNIVERSITY"
        byu_header_font = ctk.CTkFont(family=self._byu_font_family, size=35, weight="bold")
        self._byu_header_outlines = []
        for offset_x, offset_y in ((-2, -2), (0, -2), (2, -2), (-2, 0), (2, 0), (-2, 2), (0, 2), (2, 2)):
            outline = ctk.CTkLabel(
                self._byu_branding_bar,
                text=byu_header_text,
                font=byu_header_font,
                text_color="#000000",
                fg_color="transparent",
            )
            outline._is_byu_text_outline = True
            outline.place(relx=0.5, rely=0.5, x=offset_x, y=offset_y, anchor="center")
            self._byu_header_outlines.append(outline)
        self._byu_header_name = ctk.CTkLabel(
            self._byu_branding_bar,
            text=byu_header_text,
            anchor="center",
            justify="center",
            font=byu_header_font,
            fg_color="transparent",
        )
        self._byu_header_name._is_byu_header_branding = True
        self._byu_header_name.place(relx=0.5, rely=0.5, anchor="center")
        self._byu_logo_frame = ctk.CTkFrame(
            self._byu_branding_bar,
            width=128,
            height=128,
            corner_radius=16,
            border_width=3,
            border_color="#c7a35a",
            fg_color="#002e5d",
        )
        self._byu_logo_frame._is_byu_logo_frame = True
        self._byu_logo_frame.grid_propagate(False)
        self._byu_header_logo = ctk.CTkLabel(
            self._byu_logo_frame,
            text="",
            image=self._byu_cougar_logo_image,
            fg_color="transparent",
        )
        self._byu_header_logo._is_decorative_branding = True
        self._byu_header_logo.place(relx=0.5, rely=0.5, anchor="center")
        self._byu_logo_frame.place(relx=0.97, rely=0.5, anchor="e")
        ctk.CTkLabel(header, text="LOCAL TRANSCRIBER", font=ctk.CTkFont(size=19, weight="bold")).grid(row=1, column=0, padx=24, pady=(0, 2), sticky="w")
        ctk.CTkLabel(header, text="Audio and video stay on this device.", anchor="w").grid(row=2, column=0, padx=24, pady=(0, 14), sticky="w")
        self._theme_selector = ctk.CTkComboBox(
            header,
            values=list(THEME_PALETTES),
            command=self._set_theme,
            width=215,
        )
        self._theme_selector.set("System")
        self._theme_selector.grid(row=1, column=2, rowspan=2, padx=24, pady=(0, 14), sticky="e")

        history = ctk.CTkFrame(self)
        history.grid(row=1, column=0, sticky="nsew", padx=(18, 8), pady=18)
        history.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(history, text="Recent results", font=ctk.CTkFont(size=17, weight="bold")).grid(row=0, column=0, padx=14, pady=(14, 8), sticky="w")
        self._history_list = ctk.CTkScrollableFrame(history, width=220)
        self._history_list.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        ctk.CTkButton(history, text="Choose SRT folder", command=self._choose_srt_folder).grid(row=2, column=0, padx=12, pady=(4, 12), sticky="ew")

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=1, column=1, sticky="nsew", padx=(8, 18), pady=18)
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(5, weight=1)
        actions = ctk.CTkFrame(body)
        actions.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        actions.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(actions, text="Start a job", font=ctk.CTkFont(size=19, weight="bold")).grid(row=0, column=0, padx=16, pady=(14, 2), sticky="w")
        self._record_status = ctk.CTkLabel(actions, text="Recording is saved locally as a WAV.", anchor="w")
        self._record_status.grid(row=1, column=0, padx=16, pady=(0, 10), sticky="w")
        model_note = (
            "Cohere Transcribe 2 Nano · compact, fast local model with word-level timestamps"
            if self._transcription_model_available
            else "Cohere Transcribe 2 Nano is missing. See 05_assets/models/README.md to install it."
        )
        ctk.CTkLabel(actions, text=model_note, anchor="w").grid(
            row=2, column=0, padx=16, pady=(0, 10), sticky="w"
        )
        self._record_button = ctk.CTkButton(actions, text="Record", command=self._toggle_recording, width=130)
        self._record_button.grid(row=0, column=1, rowspan=3, padx=14, pady=14)
        self._choose_button = ctk.CTkButton(actions, text="Import File", command=self._choose_file, width=130)
        self._choose_button.grid(row=0, column=2, rowspan=3, padx=(0, 14), pady=14)
        self._source_label = ctk.CTkLabel(body, text="No source selected", anchor="w", wraplength=780)
        self._source_label.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        options = ctk.CTkFrame(body)
        options.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        self._speaker_switch = ctk.CTkSwitch(options, text="Identify speakers", variable=self._speaker_var)
        self._speaker_switch.grid(row=0, column=0, padx=12, pady=10, sticky="w")
        ctk.CTkSwitch(options, text="Create summary", variable=self._summary_var).grid(row=0, column=1, padx=12, pady=10, sticky="w")
        ctk.CTkLabel(options, text="Retouch:").grid(row=0, column=2, padx=(12, 4), pady=10)
        self._retouch = ctk.CTkComboBox(options, values=["Off", "Light", "Standard"], width=110)
        self._retouch.set("Off")
        self._retouch.grid(row=0, column=3, padx=(0, 12), pady=10)
        ctk.CTkLabel(body, text="Context or corrections (user-entered):", anchor="w").grid(row=3, column=0, sticky="w", pady=(0, 4))
        self._context = ctk.CTkTextbox(body, height=54, wrap="word")
        self._context.grid(row=4, column=0, sticky="ew", pady=(0, 10))

        result = ctk.CTkFrame(body)
        result.grid(row=5, column=0, sticky="nsew")
        result.grid_columnconfigure(0, weight=1)
        result.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(result, text="Transcript (editable)", font=ctk.CTkFont(size=17, weight="bold")).grid(row=0, column=0, padx=12, pady=(10, 4), sticky="w")
        self._transcript = ctk.CTkTextbox(result, wrap="word")
        self._transcript.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 10))
        self._transcript.insert("1.0", "Your transcript will appear here.")
        self._summary_label = ctk.CTkLabel(result, text="Summary will appear here when enabled.", anchor="w", wraplength=780)
        self._summary_label.grid(row=2, column=0, padx=12, pady=(0, 8), sticky="ew")
        ctk.CTkLabel(
            result,
            text="Rename speakers in order (for example Alice, Bob), or use Speaker A=Alice:",
            anchor="w",
        ).grid(row=3, column=0, padx=12, pady=(0, 4), sticky="w")
        self._speaker_names = ctk.CTkEntry(
            result, placeholder_text="Alice, Bob"
        )
        self._speaker_names.grid(row=4, column=0, padx=12, pady=(0, 8), sticky="ew")

        footer = ctk.CTkFrame(body, fg_color="transparent")
        footer.grid(row=6, column=0, sticky="ew", pady=(10, 0))
        footer.grid_columnconfigure(0, weight=1)
        self._status = ctk.CTkLabel(footer, text="Select a file or record to begin.", anchor="w", wraplength=520)
        self._status.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        action_font = ctk.CTkFont(size=13, weight="bold")
        self._transcribe_button = ctk.CTkButton(footer, text="Transcribe", command=self._start_transcription, width=120, font=action_font, state="disabled")
        self._transcribe_button.grid(row=0, column=1, padx=4)
        self._cancel_button = ctk.CTkButton(footer, text="Cancel", command=self._cancel_processing, width=100, font=action_font, state="disabled")
        self._cancel_button.grid(row=0, column=2, padx=4)
        self._save_button = ctk.CTkButton(footer, text="Save edits and names", command=self._save_edits, width=160, font=action_font, state="disabled")
        self._save_button.grid(row=0, column=3, padx=4)
        self._export_button = ctk.CTkButton(footer, text="Export", command=self._export, width=95, font=action_font, state="disabled")
        self._export_button.grid(row=0, column=4, padx=(4, 0))
        if not DEFAULT_DIARIZATION_MODEL.is_dir():
            self._speaker_switch.configure(state="disabled")

    def _set_theme(self, value: str) -> None:
        palette = THEME_PALETTES.get(value, THEME_PALETTES["System"])
        ctk.set_appearance_mode(palette["appearance"])
        self._apply_palette(self, palette)
        if value == "BYU blue / Silver gray":
            self._byu_branding_bar.grid()
        else:
            self._byu_branding_bar.grid_remove()

    @staticmethod
    def _apply_palette(widget: tk.Misc, palette: dict[str, str]) -> None:
        if isinstance(widget, ctk.CTk):
            widget.configure(fg_color=palette["background"])
        elif isinstance(widget, ctk.CTkFrame):
            if getattr(widget, "_is_byu_logo_frame", False):
                widget.configure(fg_color=palette["accent"], border_color="#c7a35a")
            else:
                widget.configure(fg_color=palette["panel"])
        elif isinstance(widget, ctk.CTkButton):
            widget.configure(
                fg_color=palette["accent"],
                hover_color=palette["accent_hover"],
                text_color="#ffffff",
                text_color_disabled="#dceeff",
                border_color=palette["accent"],
            )
        elif isinstance(widget, (ctk.CTkEntry, ctk.CTkTextbox, ctk.CTkComboBox)):
            widget.configure(
                fg_color=palette["input"],
                border_color=palette["border"],
                text_color=palette["text"],
            )
        elif isinstance(widget, ctk.CTkSwitch):
            widget.configure(
                text_color=palette["text"],
                fg_color=palette["surface"],
                progress_color=palette["accent"],
                button_color=palette["panel"],
                button_hover_color=palette["accent_hover"],
            )
        elif isinstance(widget, ctk.CTkLabel):
            if getattr(widget, "_is_byu_text_outline", False):
                text_color = "#000000"
            elif getattr(widget, "_is_byu_header_branding", False):
                text_color = palette["accent"]
            else:
                text_color = palette["text"]
            widget.configure(text_color=text_color)
        for child in widget.winfo_children():
            TranscriptionWindow._apply_palette(child, palette)

    def _confirm_new_job(self) -> bool:
        if not self._current_record:
            return True
        current = self._transcript.get("1.0", "end").strip()
        if current == self._current_record.current_transcript:
            return True
        return messagebox.askyesno("Discard unsaved edits?", "This result has unsaved edits. Continue and discard them?")

    def _choose_file(self) -> None:
        if not self._confirm_new_job():
            return
        extensions = " ".join(f"*{extension}" for extension in sorted(SUPPORTED_EXTENSIONS))
        filename = filedialog.askopenfilename(parent=self, title="Choose media to transcribe", filetypes=[("Supported media", extensions), ("All files", "*.*")])
        if not filename:
            return
        self._source = Path(filename)
        self._source_label.configure(text=f"Selected: {self._source.name} · {self._source.suffix[1:].upper()}")
        self._status.configure(text="Ready to transcribe with Cohere Transcribe 2 Nano." if self._transcription_model_available else "Cohere Transcribe 2 Nano model files are missing. See 05_assets/models/README.md to restore them.")
        self._transcribe_button.configure(state="normal" if self._transcription_model_available else "disabled")

    def _toggle_recording(self) -> None:
        if self._is_recording:
            self._record_stop.set()
            self._is_recording = False
            self._record_started_at = 0.0
            self._record_button.configure(state="disabled")
            self._record_status.configure(text="Stopping recording…")
            return
        if self._is_processing:
            return
        if not self._confirm_new_job():
            return
        self._is_recording = True
        self._record_stop.clear()
        self._record_started_at = 0.0
        self._record_button.configure(text="Stop")
        self._choose_button.configure(state="disabled")
        self._transcribe_button.configure(state="disabled")
        self._record_status.configure(text="Starting microphone…")
        self._status.configure(text="Recording microphone audio locally…")
        if self._transcription_model_available:
            threading.Thread(target=self._warm_model, name="transcription-model-warmup", daemon=True).start()
        destination = Path(tempfile.gettempdir()) / "local-transcriber-recording.wav"
        threading.Thread(target=self._run_recording, args=(destination,), daemon=True).start()
        self._update_recording_clock()

    def _warm_model(self) -> None:
        try:
            warm_transcription_model()
        except Exception as error:
            self._events.put(("model-warmup-error", str(error)))

    def _run_recording(self, destination: Path) -> None:
        try:
            source = record_microphone(destination, self._record_stop, on_started=lambda: self._events.put(("recording-started", None)))
            self._events.put(("recording-finished", source))
        except Exception as error:
            self._events.put(("recording-error", str(error)))

    def _update_recording_clock(self) -> None:
        if self._is_recording and self._record_started_at:
            elapsed = max(0, int(time.monotonic() - self._record_started_at))
            minutes, seconds = divmod(elapsed, 60)
            self._record_status.configure(text=f"Recording: {minutes:02}:{seconds:02}")
            self.after(100, self._update_recording_clock)

    def _start_transcription(self) -> None:
        if self._source is None or self._is_processing:
            return
        self._is_processing = True
        self._cancel_event.clear()
        self._set_busy(True)
        self._set_transcript("Transcription is starting…")
        self._status.configure(text="Preparing media…")
        threading.Thread(target=self._run_transcription, args=(self._source, self._speaker_var.get()), daemon=True).start()

    def _run_transcription(self, source: Path, identify_speakers: bool) -> None:
        try:
            result = transcribe_file(source, identify_speakers=identify_speakers, cancel_event=self._cancel_event, progress=lambda stage: self._events.put(("stage", stage)), on_transcript=lambda transcript: self._events.put(("transcript", transcript)))
            self._events.put(("result", result))
        except ProcessingCancelled as error:
            self._events.put(("cancelled", str(error)))
        except Exception as error:
            self._events.put(("error", str(error)))

    def _cancel_processing(self) -> None:
        if self._is_processing:
            self._cancel_event.set()
            self._status.configure(text="Cancelling processing…")
            self._cancel_button.configure(state="disabled")

    def _drain_events(self) -> None:
        while True:
            try:
                event, payload = self._events.get_nowait()
            except queue.Empty:
                break
            if event == "stage":
                self._status.configure(text=self._stage_text(str(payload)))
            elif event == "recording-started":
                if self._is_recording and not self._record_stop.is_set():
                    self._record_started_at = time.monotonic()
                    self._record_status.configure(text="Recording: 00:00")
                    self._update_recording_clock()
            elif event == "recording-finished":
                self._is_recording = False
                self._record_started_at = 0.0
                self._source = Path(payload)
                self._source_label.configure(text=f"Selected: {self._source.name} · WAV")
                self._record_button.configure(text="Record", state="normal")
                self._choose_button.configure(state="normal")
                self._transcribe_button.configure(state="normal" if self._transcription_model_available else "disabled")
                self._record_status.configure(text="Recording saved locally.")
                if self._transcription_model_available:
                    self._record_status.configure(text="Recording saved locally. Starting transcription…")
                    self._start_transcription()
                else:
                    self._status.configure(
                        text=(
                            "Recording saved, but transcription is unavailable because the local "
                            "Cohere Transcribe 2 Nano model is missing. Restore the local model files, then "
                            "choose this recording again or record another one."
                        )
                    )
            elif event == "model-warmup-error":
                self._status.configure(text=f"Model warm-up did not complete: {payload}. Transcription will retry after recording.")
            elif event == "recording-error":
                self._is_recording = False
                self._record_started_at = 0.0
                self._record_button.configure(text="Record", state="normal")
                self._choose_button.configure(state="normal")
                self._record_status.configure(text="Recording unavailable. Import File remains available.")
                self._status.configure(text=f"Microphone error: {payload}")
            elif event == "transcript":
                self._show_transcript(payload)
            elif event == "result":
                self._show_transcript(payload)
                self._save_new_result(payload)
                self._set_busy(False)
            elif event == "cancelled":
                self._set_busy(False)
                self._status.configure(text=f"Processing cancelled: {payload} Choose another file or try again.")
            elif event == "error":
                self._set_busy(False)
                self._status.configure(text=f"Processing failed: {payload} Retry or choose another file.")
        self.after(100, self._drain_events)

    @staticmethod
    def _stage_text(stage: str) -> str:
        return {"loading transcription model": "Loading Cohere Transcribe 2 Nano locally…", "transcribing": "Transcribing locally with Cohere Transcribe 2 Nano…", "loading speaker model": "Loading speaker identification model…", "identifying speakers": "Identifying speakers…"}.get(stage, f"Processing: {stage}…")

    def _show_transcript(self, result: object) -> None:
        if not isinstance(result, TranscriptionResult):
            return
        self._current_result = result
        self._set_transcript(self._format_transcript(result))
        self._status.configure(text="Transcript ready." if result.segments else "No speech was detected. Try another file or recording.")

    @staticmethod
    def _format_transcript(result: TranscriptionResult) -> str:
        labels: dict[str, str] = {}
        lines: list[str] = []
        for segment in result.segments:
            text = segment.text
            if segment.speaker:
                labels.setdefault(segment.speaker, f"Speaker {chr(ord('A') + len(labels))}")
                text = f"{labels[segment.speaker]}: {text}"
            lines.append(text)
        return "\n".join(lines)

    def _save_new_result(self, result: object) -> None:
        if not isinstance(result, TranscriptionResult):
            return
        try:
            self._current_record = save_result(result, identify_speakers=self._speaker_var.get(), summarize=self._summary_var.get(), retouch=self._retouch.get(), context=self._context.get("1.0", "end").strip())
            self._populate_speaker_name_fields(self._current_record)
            self._refresh_history()
            self._update_result_controls()
            self._summary_label.configure(text=f"Summary: {self._current_record.summary}" if self._current_record.summary else "Summary is off.")
        except OSError as error:
            self._status.configure(text=f"Transcript ready, but local save failed: {error}")

    def _save_edits(self) -> None:
        if not self._current_record:
            return
        transcript = self._transcript.get("1.0", "end").strip()
        self._current_record.context = self._context.get("1.0", "end").strip()
        entered_names = self._parse_speaker_names()
        raw_speakers = list(dict.fromkeys(str(item.get("speaker")) for item in self._current_record.segments if item.get("speaker")))
        display_names: dict[str, str] = {}
        replacements: dict[str, str] = {}
        for index, raw in enumerate(raw_speakers):
            default_label = f"Speaker {chr(ord('A') + index)}"
            old_label = self._current_record.speaker_names.get(raw, default_label)
            new_name = entered_names.get(default_label, entered_names.get(raw, default_label)).strip()
            display_names[raw] = new_name or default_label
            replacements[old_label] = display_names[raw]
            replacements[default_label] = display_names[raw]
            replacements[raw] = display_names[raw]
        updated_lines: list[str] = []
        for line in transcript.splitlines():
            for old_label in sorted(replacements, key=len, reverse=True):
                prefix = f"{old_label}:"
                if line.startswith(prefix):
                    line = f"{replacements[old_label]}:{line[len(prefix):]}"
                    break
            updated_lines.append(line)
        self._current_record.current_transcript = "\n".join(updated_lines)
        self._current_record.speaker_names = display_names
        self._set_transcript(self._current_record.current_transcript)
        persist_result(self._current_record)
        self._refresh_history()
        self._status.configure(text="Edits, speaker names, and SRT saved locally.")

    def _parse_speaker_names(self) -> dict[str, str]:
        names: dict[str, str] = {}
        items = self._speaker_names.get().replace("\n", ",").split(",")
        for index, item in enumerate(items):
            item = item.strip()
            if not item:
                continue
            if "=" in item:
                key, value = item.split("=", 1)
                if key.strip() and value.strip():
                    names[key.strip()] = value.strip()
            else:
                names[f"Speaker {chr(ord('A') + index)}"] = item
        return names

    def _populate_speaker_name_fields(self, record: ResultRecord) -> None:
        raw_speakers = list(dict.fromkeys(str(item.get("speaker")) for item in record.segments if item.get("speaker")))
        entries: list[str] = []
        has_assigned_name = False
        for index, raw in enumerate(raw_speakers):
            label = f"Speaker {chr(ord('A') + index)}"
            saved_name = record.speaker_names.get(raw, label)
            has_assigned_name = has_assigned_name or saved_name != label
            entries.append(f"{label}={saved_name}")
        self._speaker_names.delete(0, "end")
        if has_assigned_name:
            self._speaker_names.insert(0, ", ".join(entries))

    def _export(self) -> None:
        if not self._current_record:
            return
        self._save_edits()
        destination = filedialog.asksaveasfilename(parent=self, title="Export transcript", defaultextension=".txt", filetypes=[("Text file", "*.txt")])
        if destination:
            try:
                export_text(self._current_record, Path(destination))
                self._status.configure(text=f"Exported: {Path(destination).name}")
            except OSError as error:
                self._status.configure(text=f"Export failed: {error}. Choose another destination and retry.")

    def _choose_srt_folder(self) -> None:
        if not self._current_record:
            self._status.configure(text="Transcribe a result before choosing its SRT folder.")
            return
        folder = filedialog.askdirectory(parent=self, title="Choose SRT storage folder")
        if folder:
            source = Path(self._current_record.srt_path)
            destination = Path(folder) / source.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            source.replace(destination)
            self._current_record.srt_path = str(destination)
            persist_result(self._current_record)
            self._status.configure(text="SRT storage folder updated.")

    def _refresh_history(self) -> None:
        for child in self._history_list.winfo_children():
            child.destroy()
        for record in load_results():
            button = ctk.CTkButton(self._history_list, text=f"{record.source_name}\n{record.created_at[:10]}", anchor="w", command=lambda item=record: self._load_history(item))
            button.pack(fill="x", padx=4, pady=4)
            ctk.CTkButton(self._history_list, text="Remove", width=70, command=lambda item=record: self._delete_history(item)).pack(fill="x", padx=4, pady=(0, 4))

    def _load_history(self, record: ResultRecord) -> None:
        self._current_record = record
        self._source = Path(record.source_name)
        self._source_label.configure(text=f"Saved result: {record.source_name} · {record.source_type}")
        self._set_transcript(record.current_transcript)
        self._context.delete("1.0", "end")
        self._context.insert("1.0", record.context)
        self._populate_speaker_name_fields(record)
        self._summary_label.configure(text=f"Summary: {record.summary}" if record.summary else "Summary is off.")
        self._status.configure(text="Saved result reopened without source media.")
        self._update_result_controls()

    def _delete_history(self, record: ResultRecord) -> None:
        if messagebox.askyesno("Remove result", "Remove this local result and its app-managed SRT file?"):
            delete_result(record)
            if self._current_record and self._current_record.record_id == record.record_id:
                self._current_record = None
                self._update_result_controls()
            self._refresh_history()

    def _update_result_controls(self) -> None:
        state = "normal" if self._current_record else "disabled"
        self._save_button.configure(state=state)
        self._export_button.configure(state=state)

    def _set_transcript(self, text: str) -> None:
        self._transcript.delete("1.0", "end")
        self._transcript.insert("1.0", text)

    def _set_busy(self, busy: bool) -> None:
        self._is_processing = busy
        self._choose_button.configure(state="disabled" if busy else "normal")
        self._record_button.configure(state="disabled" if busy else "normal")
        self._transcribe_button.configure(state="disabled" if busy or self._source is None or not self._transcription_model_available else "normal")
        self._cancel_button.configure(state="normal" if busy else "disabled")


def run() -> None:
    TranscriptionWindow().mainloop()
