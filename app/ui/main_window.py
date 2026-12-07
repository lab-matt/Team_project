"""CustomTkinter desktop UI for local recording, transcription, and results."""

from __future__ import annotations

import queue
import sys
import tempfile
import threading
import time
import tkinter as tk
import wave
from pathlib import Path
from tkinter import colorchooser, filedialog, font as tkfont, messagebox

import customtkinter as ctk
from PIL import Image

from app.services.results import (
    SPEAKER_COLORS,
    ResultRecord,
    delete_result,
    export_text,
    load_results,
    persist_result,
    read_audio_copy,
    save_result,
)
from app.services.transcription import (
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
        "background": "#dfe3e8",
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
        self.geometry("1180x820")
        self.minsize(760, 800)
        self._events: queue.Queue[tuple[str, object]] = queue.Queue()
        self._source: Path | None = None
        self._current_result: TranscriptionResult | None = None
        self._current_record: ResultRecord | None = None
        self._playback_samples = None
        self._playback_rate = 16_000
        self._playing = False
        self._playback_poll: str | None = None
        self._play_started_at = 0.0
        self._play_offset = 0.0
        self._transcript_rows: list[tuple[ctk.CTkTextbox, dict[str, object], ctk.CTkFrame]] = []
        self._speaker_name_entries: dict[str, ctk.CTkEntry] = {}
        self._speaker_color_values: dict[str, str] = {}
        self._speaker_color_buttons: dict[str, ctk.CTkButton] = {}
        self._speaker_label_widgets: dict[str, list[ctk.CTkLabel]] = {}
        self._is_processing = False
        self._is_recording = False
        self._record_stop = threading.Event()
        self._cancel_event = threading.Event()
        self._record_started_at = 0.0
        self._transcription_model_available = transcription_model_available()
        self._speaker_var = tk.BooleanVar(master=self, value=False)
        ctk.set_appearance_mode("system")
        ctk.set_default_color_theme("blue")
        available_fonts = set(tkfont.families(self))
        self._byu_font_family = "Ringside Narrow Bold" if "Ringside Narrow Bold" in available_fonts else "Georgia"
        cougar_logo_path = Path(__file__).resolve().parents[1] / "assets" / "byu_cougar_logo.png"
        cougar_logo = Image.open(cougar_logo_path).convert("RGBA")
        self._byu_cougar_logo_image = ctk.CTkImage(light_image=cougar_logo, dark_image=cougar_logo, size=(66, 66))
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
            height=96,
            fg_color="transparent",
        )
        self._byu_branding_bar.grid(row=0, column=0, columnspan=3, padx=24, pady=(8, 2), sticky="ew")
        self._byu_branding_bar.grid_propagate(False)
        byu_header_text = "BRIGHAM YOUNG UNIVERSITY"
        byu_header_font = ctk.CTkFont(family=self._byu_font_family, size=26, weight="bold")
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
            width=80,
            height=80,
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
        ctk.CTkLabel(
            header,
            text="LOCAL TRANSCRIBER",
            anchor="w",
            font=ctk.CTkFont(size=19, weight="bold"),
        ).grid(row=1, column=0, padx=24, pady=(0, 2), sticky="w")
        ctk.CTkLabel(
            header,
            text="Audio and video stay on this device.",
            anchor="w",
        ).grid(row=2, column=0, padx=24, pady=(0, 14), sticky="w")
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

        result = ctk.CTkFrame(body)
        result.grid(row=5, column=0, sticky="nsew")
        result.grid_columnconfigure(0, weight=1)
        result.grid_rowconfigure(3, weight=1)
        ctk.CTkLabel(result, text="Transcript (editable)", font=ctk.CTkFont(size=17, weight="bold")).grid(row=0, column=0, padx=12, pady=(10, 4), sticky="w")
        playback = ctk.CTkFrame(result, fg_color="transparent")
        playback.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 4))
        self._play_button = ctk.CTkButton(playback, text="Play", command=self._toggle_playback, width=72)
        self._play_button.pack(side="left", padx=(0, 8))
        self._play_time = ctk.CTkLabel(playback, text="00:00 / 00:00", anchor="w")
        self._play_time.pack(side="left")
        self._timeline = tk.Canvas(
            result, height=62, highlightthickness=2, highlightbackground="#9ca3af",
            highlightcolor="#2563eb", takefocus=True, background="#f4f4f4",
        )
        self._timeline.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 8))
        self._timeline.bind("<Button-1>", self._seek_from_timeline)
        self._timeline.bind("<Left>", lambda _event: self._step_timeline(-1))
        self._timeline.bind("<Right>", lambda _event: self._step_timeline(1))
        self._timeline.bind("<Configure>", lambda _event: self._draw_timeline())
        self._transcript = ctk.CTkScrollableFrame(result, height=210)
        self._transcript.grid(row=3, column=0, sticky="nsew", padx=12, pady=(0, 8))
        self._transcript_canvas = self._transcript._parent_canvas
        self._transcript_canvas.configure(yscrollincrement=12)
        self._bind_transcript_scrolling(self._transcript_canvas)
        self._bind_transcript_scrolling(self._transcript._scrollbar)
        self._summary_label = ctk.CTkLabel(result, text="", anchor="w", wraplength=780)
        self._summary_label.grid(row=4, column=0, padx=12, pady=(0, 4), sticky="ew")
        self._summary_label.grid_remove()
        self._speaker_controls = ctk.CTkScrollableFrame(result, height=45, orientation="horizontal")
        self._speaker_controls.grid(row=6, column=0, sticky="ew", padx=12, pady=(0, 8))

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
        self._save_button = ctk.CTkButton(footer, text="Save transcript and speakers", command=self._save_edits, width=200, font=action_font, state="disabled")
        self._save_button.grid(row=0, column=3, padx=4)
        self._export_button = ctk.CTkButton(footer, text="Export", command=self._export, width=95, font=action_font, state="disabled")
        self._export_button.grid(row=0, column=4, padx=(4, 0))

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
            text_color = palette["accent"] if getattr(widget, "_is_byu_header_branding", False) else palette["text"]
            widget.configure(text_color=text_color)
        for child in widget.winfo_children():
            TranscriptionWindow._apply_palette(child, palette)

    def _confirm_new_job(self) -> bool:
        if not self._current_record:
            return True
        names_changed = any(
            entry.get().strip() != self._current_record.speaker_names.get(raw, "")
            for raw, entry in self._speaker_name_entries.items()
        )
        if (
            self._compose_transcript() == self._current_record.current_transcript
            and self._speaker_color_values == self._current_record.speaker_colors
            and not names_changed
        ):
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
        self._stop_playback()
        self._current_record = None
        self._current_result = None
        self._playback_samples = None
        self._play_offset = 0.0
        self._populate_speaker_name_fields({}, {})
        self._update_result_controls()
        self._refresh_playback_controls()
        self._draw_timeline()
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
        self._playback_samples = result.audio_samples
        self._playback_rate = result.sample_rate
        rows = [
            {"start": s.start, "end": s.end, "text": s.text, "speaker": s.speaker}
            for s in result.segments
        ]
        names: dict[str, str] = {}
        colors: dict[str, str] = {}
        for item in rows:
            raw = item.get("speaker")
            if raw:
                names.setdefault(str(raw), f"Speaker {chr(ord('A') + len(names))}")
                colors.setdefault(str(raw), SPEAKER_COLORS[(len(colors)) % len(SPEAKER_COLORS)])
        self._render_transcript(rows, names, colors)
        self._draw_timeline()
        self._refresh_playback_controls()
        self._status.configure(text="Transcript ready." if result.segments else "No speech was detected. Try another file or recording.")

    def _render_transcript(
        self,
        segments: list[dict[str, object]],
        names: dict[str, str],
        colors: dict[str, str],
        current_lines: list[str] | None = None,
    ) -> None:
        for child in self._transcript.winfo_children():
            child.destroy()
        self._transcript_rows.clear()
        self._speaker_name_entries.clear()
        self._speaker_color_buttons.clear()
        self._speaker_label_widgets.clear()
        if not segments:
            ctk.CTkLabel(self._transcript, text="Your transcript will appear here.", anchor="w").pack(fill="x", padx=8, pady=8)
            self._populate_speaker_name_fields(names, colors)
            return
        for index, segment in enumerate(segments):
            row = ctk.CTkFrame(self._transcript)
            row.pack(fill="x", padx=4, pady=3)
            speaker = str(segment.get("speaker") or "")
            start = float(segment.get("start", 0.0))
            end = float(segment.get("end", start))
            if speaker:
                label = names.get(speaker, speaker)
                color = colors.get(speaker, SPEAKER_COLORS[index % len(SPEAKER_COLORS)])
                badge = ctk.CTkLabel(row, text=label, text_color=color, width=105, anchor="w")
                badge.pack(side="left", padx=(8, 4), pady=5)
                self._speaker_label_widgets.setdefault(speaker, []).append(badge)
            clock = ctk.CTkButton(
                row, text=self._format_time(start), width=58,
                command=lambda at=start: self._seek_to(at),
            )
            clock.pack(side="left", padx=4, pady=5)
            editor = ctk.CTkTextbox(row, height=48, wrap="word")
            editor.pack(side="left", fill="x", expand=True, padx=(4, 8), pady=4)
            text = current_lines[index] if current_lines and index < len(current_lines) else str(segment.get("text", ""))
            if speaker:
                prefix = f"{names.get(speaker, speaker)}:"
                if text.startswith(prefix):
                    text = text[len(prefix):].lstrip()
            editor.insert("1.0", text)
            editor.bind("<Button-1>", lambda _event, at=start: self._seek_to(at), add="+")
            self._bind_transcript_scrolling(row)
            self._transcript_rows.append((editor, segment, row))
        self._populate_speaker_name_fields(names, colors)

    def _bind_transcript_scrolling(self, widget: tk.Misc) -> None:
        # Bind each surface so scrolling continues as rows move under the pointer.
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            tk.Misc.bind(widget, sequence, self._scroll_transcript, add="+")
        for child in widget.winfo_children():
            self._bind_transcript_scrolling(child)

    def _scroll_transcript(self, event: tk.Event) -> str:
        if event.num in (4, 5):
            steps = -1 if event.num == 4 else 1
        elif sys.platform == "win32":
            steps = -(1 if event.delta > 0 else -1) * max(1, abs(event.delta) // 30) if event.delta else 0
        else:
            steps = -event.delta
        if steps:
            # Scroll the segment list before Tk's Text binding consumes the event.
            self._transcript_canvas.yview_scroll(steps, "units")
        return "break"

    @staticmethod
    def _format_time(seconds: float) -> str:
        seconds = max(0, int(seconds))
        minutes, remainder = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        return f"{hours:02}:{minutes:02}:{remainder:02}" if hours else f"{minutes:02}:{remainder:02}"

    def _save_new_result(self, result: object) -> None:
        if not isinstance(result, TranscriptionResult):
            return
        try:
            self._current_record = save_result(result, identify_speakers=self._speaker_var.get(), summarize=False, retouch="Off", context="")
            self._render_record(self._current_record)
            self._refresh_history()
            self._update_result_controls()
        except OSError as error:
            self._status.configure(text=f"Transcript ready, but local save failed: {error}")

    def _save_edits(self) -> None:
        if not self._current_record:
            return
        raw_speakers = self._result_speakers(self._current_record)
        display_names: dict[str, str] = {}
        for index, raw in enumerate(raw_speakers):
            default_label = f"Speaker {chr(ord('A') + index)}"
            field = self._speaker_name_entries.get(raw)
            display_names[raw] = (field.get().strip() if field else "") or default_label
        colors = {raw: self._speaker_color_values.get(raw, SPEAKER_COLORS[index % len(SPEAKER_COLORS)]) for index, raw in enumerate(raw_speakers)}
        self._current_record.current_transcript = self._compose_transcript(display_names)
        self._current_record.speaker_names = display_names
        self._current_record.speaker_colors = colors
        persist_result(self._current_record)
        self._render_record(self._current_record)
        self._draw_timeline()
        self._refresh_history()
        self._status.configure(text="Edits, speaker names, colors, and SRT saved locally.")

    def _compose_transcript(self, names: dict[str, str] | None = None) -> str:
        lines: list[str] = []
        for editor, segment, _row in self._transcript_rows:
            text = editor.get("1.0", "end").strip()
            raw = str(segment.get("speaker") or "")
            name = (names or {}).get(raw)
            if not name and raw in self._speaker_name_entries:
                name = self._speaker_name_entries[raw].get().strip()
            if not name and self._current_record:
                name = self._current_record.speaker_names.get(raw, raw)
            lines.append(f"{name}: {text}" if raw else text)
        return "\n".join(lines)

    def _populate_speaker_name_fields(self, names: dict[str, str], colors: dict[str, str]) -> None:
        for child in self._speaker_controls.winfo_children():
            child.destroy()
        self._speaker_name_entries.clear()
        self._speaker_color_buttons.clear()
        self._speaker_color_values = dict(colors)
        for index, (raw, name) in enumerate(names.items()):
            card = ctk.CTkFrame(self._speaker_controls)
            card.pack(side="left", padx=4, pady=4, fill="y")
            ctk.CTkLabel(card, text=f"Speaker {chr(ord('A') + index)}", anchor="w").pack(side="left", padx=(6, 0))
            name_var = tk.StringVar(master=self, value=name)
            entry = ctk.CTkEntry(card, width=150, textvariable=name_var)
            name_var.trace_add("write", lambda *_args, key=raw: self._preview_speaker_name(key))
            entry.pack(side="left", padx=(6, 4), pady=5)
            self._speaker_name_entries[raw] = entry
            color = colors.get(raw, SPEAKER_COLORS[index % len(SPEAKER_COLORS)])
            self._speaker_color_values[raw] = color
            button = ctk.CTkButton(
                card, text="Color", width=58, fg_color=color,
                command=lambda key=raw: self._choose_speaker_color(key),
            )
            button.pack(side="left", padx=(0, 6), pady=5)
            self._speaker_color_buttons[raw] = button

    def _preview_speaker_name(self, raw: str) -> None:
        name = self._speaker_name_entries[raw].get().strip()
        for label in self._speaker_label_widgets.get(raw, []):
            label.configure(text=name or self._default_speaker_name(raw))
        self._draw_timeline()

    def _default_speaker_name(self, raw: str) -> str:
        speakers = list(self._speaker_name_entries)
        return f"Speaker {chr(ord('A') + speakers.index(raw))}" if raw in speakers else raw

    def _choose_speaker_color(self, raw: str) -> None:
        chosen = colorchooser.askcolor(color=self._speaker_color_values.get(raw), parent=self)
        if chosen and chosen[1]:
            self._speaker_color_values[raw] = chosen[1]
            self._speaker_color_buttons[raw].configure(fg_color=chosen[1])
            for label in self._speaker_label_widgets.get(raw, []):
                label.configure(text_color=chosen[1])
            self._draw_timeline()

    @staticmethod
    def _result_speakers(record: ResultRecord) -> list[str]:
        return list(dict.fromkeys(
            str(item["speaker"])
            for items in (record.segments, record.speaker_turns)
            for item in items
            if item.get("speaker")
        ))

    def _render_record(self, record: ResultRecord) -> None:
        if record.summary:
            self._summary_label.configure(text=f"Summary: {record.summary}")
            self._summary_label.grid()
        else:
            self._summary_label.grid_remove()
        raw_speakers = self._result_speakers(record)
        names = {raw: record.speaker_names.get(raw, f"Speaker {chr(ord('A') + index)}") for index, raw in enumerate(raw_speakers)}
        record.speaker_colors = {
            raw: record.speaker_colors.get(raw, SPEAKER_COLORS[index % len(SPEAKER_COLORS)])
            for index, raw in enumerate(raw_speakers)
        }
        lines = record.current_transcript.splitlines()
        self._render_transcript(record.segments, names, record.speaker_colors, lines)
        self._draw_timeline()
        self._refresh_playback_controls()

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
        self._stop_playback()
        self._play_offset = 0.0
        self._current_record = record
        self._source = Path(record.source_name)
        self._source_label.configure(text=f"Saved result: {record.source_name} · {record.source_type}")
        self._playback_samples = None
        if record.audio_path and Path(record.audio_path).is_file():
            try:
                self._playback_samples, self._playback_rate = read_audio_copy(record.audio_path)
            except (OSError, ValueError, wave.Error) as error:
                self._status.configure(text=f"Transcript reopened, but its saved audio could not be loaded: {error}")
        self._render_record(record)
        if self._playback_samples is not None:
            self._status.configure(text="Saved result reopened with its local playback audio.")
        elif record.audio_path:
            self._status.configure(text="Saved transcript reopened, but its playback audio is missing or unreadable.")
        else:
            self._status.configure(text="Saved transcript reopened. Playback audio is unavailable for this older result.")
        self._update_result_controls()

    def _delete_history(self, record: ResultRecord) -> None:
        if messagebox.askyesno("Remove result", "Remove this local result, its SRT file, and its playback audio?"):
            delete_result(record)
            if self._current_record and self._current_record.record_id == record.record_id:
                self._stop_playback()
                self._current_record = None
                self._current_result = None
                self._playback_samples = None
                self._play_offset = 0.0
                self._set_transcript("")
                self._populate_speaker_name_fields({}, {})
                self._update_result_controls()
                self._draw_timeline()
                self._refresh_playback_controls()
            self._refresh_history()

    def _update_result_controls(self) -> None:
        state = "normal" if self._current_record else "disabled"
        self._save_button.configure(state=state)
        self._export_button.configure(state=state)

    def _set_transcript(self, text: str) -> None:
        self._summary_label.grid_remove()
        for child in self._transcript.winfo_children():
            child.destroy()
        self._transcript_rows.clear()
        self._speaker_label_widgets.clear()
        ctk.CTkLabel(self._transcript, text=text or "Your transcript will appear here.", anchor="w", justify="left", wraplength=760).pack(fill="x", padx=8, pady=8)

    def _current_duration(self) -> float:
        if self._playback_samples is not None and self._playback_rate:
            return len(self._playback_samples) / self._playback_rate
        segments = self._current_record.segments if self._current_record else []
        if not segments and self._current_result:
            segments = [
                {"end": segment.end}
                for segment in self._current_result.segments
            ]
        return max((float(item.get("end", 0)) for item in segments), default=0.0)

    def _draw_timeline(self) -> None:
        if not hasattr(self, "_timeline"):
            return
        canvas = self._timeline
        canvas.delete("all")
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        duration = self._current_duration()
        canvas.create_line(10, height - 17, width - 10, height - 17, fill="#777777")
        if duration <= 0:
            canvas.create_text(12, 14, text="Transcribe audio to display its timeline", anchor="w", fill="#555555")
            return
        segments = (
            self._current_record.speaker_turns
            if self._current_record and self._current_record.speaker_turns
            else (self._current_record.segments if self._current_record else [])
        )
        if not segments and self._current_result:
            segments = [
                {"start": start, "end": end, "speaker": speaker}
                for start, end, speaker in (self._current_result.speaker_turns or [])
            ] or [
                {"start": segment.start, "end": segment.end, "speaker": segment.speaker}
                for segment in self._current_result.segments
            ]
        colors = self._speaker_color_values
        span = max(1, width - 20)
        current = self._play_offset
        if self._playing:
            current += time.monotonic() - self._play_started_at
        names = {
            raw: entry.get().strip() or self._default_speaker_name(raw)
            for raw, entry in self._speaker_name_entries.items()
        }
        speakers = list(dict.fromkeys(str(item.get("speaker") or "") for item in segments if item.get("speaker")))
        fallback_colors = {raw: SPEAKER_COLORS[i % len(SPEAKER_COLORS)] for i, raw in enumerate(speakers)}
        active_names = []
        font = tkfont.nametofont("TkDefaultFont")
        for segment in segments:
            start = max(0.0, min(duration, float(segment.get("start", 0))))
            end = max(start, min(duration, float(segment.get("end", start))))
            x0 = 10 + span * start / duration
            x1 = min(width - 10, max(x0 + 2, 10 + span * end / duration))
            speaker = str(segment.get("speaker") or "")
            color = colors.get(speaker, fallback_colors.get(speaker, "#9ca3af"))
            name = names.get(speaker, speaker)
            canvas.create_rectangle(x0, 20, x1, 39, fill=color, outline="", tags="speaker_turn")
            if name and x1 - x0 >= font.measure(name) + 8:
                canvas.create_text((x0 + x1) / 2, 29, text=name, fill="#111827",
                                   font=font, tags="speaker_name")
            if name and start <= current < end and name not in active_names:
                active_names.append(name)
        if active_names:
            canvas.create_text(10, 10, text=", ".join(active_names), anchor="w",
                               fill="#111827", tags="active_speaker")
        self._update_active_segment(current)
        play_x = 10 + span * min(duration, current) / duration
        canvas.create_line(play_x, 6, play_x, height - 12, fill="#111827", width=2, tags="playhead")
        canvas.create_text(10, height - 6, text=self._format_time(0), anchor="sw", fill="#555555")
        canvas.create_text(width - 10, height - 6, text=self._format_time(duration), anchor="se", fill="#555555")

    def _seek_from_timeline(self, event: tk.Event) -> None:
        duration = self._current_duration()
        if duration > 0:
            span = max(1, self._timeline.winfo_width() - 20)
            self._seek_to(max(0.0, min(duration, (event.x - 10) / span * duration)))

    def _step_timeline(self, direction: int) -> str:
        segments = self._current_record.segments if self._current_record else []
        if not segments and self._current_result:
            segments = [
                {"start": segment.start, "end": segment.end}
                for segment in self._current_result.segments
            ]
        starts = [float(segment.get("start", 0)) for segment in segments]
        current = self._play_offset + (time.monotonic() - self._play_started_at if self._playing else 0.0)
        if direction < 0:
            candidates = [start for start in starts if start < current - 0.05]
            target = max(candidates, default=0.0)
        else:
            candidates = [start for start in starts if start > current + 0.05]
            target = min(candidates, default=self._current_duration())
        self._seek_to(target)
        return "break"

    def _seek_to(self, seconds: float) -> None:
        if self._playback_samples is None:
            self._status.configure(text="Playback is unavailable for this result.")
            return
        was_playing = self._playing
        self._stop_playback()
        self._play_offset = max(0.0, min(seconds, self._current_duration()))
        self._draw_timeline()
        self._refresh_playback_controls()
        if was_playing and self._play_offset < self._current_duration():
            self._toggle_playback()

    def _toggle_playback(self) -> None:
        if self._playback_samples is None:
            self._status.configure(text="Playback is unavailable for this result.")
            return
        if self._playing:
            elapsed = time.monotonic() - self._play_started_at
            self._play_offset = min(self._current_duration(), self._play_offset + elapsed)
            self._stop_playback()
            self._refresh_playback_controls()
            self._draw_timeline()
            return
        try:
            import sounddevice as sd

            if self._play_offset >= self._current_duration():
                self._play_offset = 0.0
            start = int(self._play_offset * self._playback_rate)
            sd.play(self._playback_samples[start:], samplerate=self._playback_rate, blocking=False)
            self._play_started_at = time.monotonic()
            self._playing = True
            self._refresh_playback_controls()
            self._poll_playback()
        except Exception as error:
            self._stop_playback()
            self._refresh_playback_controls()
            self._status.configure(text=f"Audio playback could not start: {error}")

    def _stop_playback(self) -> None:
        if self._playback_poll is not None:
            self.after_cancel(self._playback_poll)
            self._playback_poll = None
        if self._playing:
            try:
                import sounddevice as sd
                sd.stop()
            except Exception:
                pass
        self._playing = False

    def _poll_playback(self) -> None:
        self._playback_poll = None
        if not self._playing:
            return
        current = self._play_offset + time.monotonic() - self._play_started_at
        if current >= self._current_duration():
            self._play_offset = self._current_duration()
            self._stop_playback()
        self._refresh_playback_controls()
        self._draw_timeline()
        if self._playing:
            self._playback_poll = self.after(100, self._poll_playback)

    def _refresh_playback_controls(self) -> None:
        if not hasattr(self, "_play_button"):
            return
        duration = self._current_duration()
        current = self._play_offset + (time.monotonic() - self._play_started_at if self._playing else 0.0)
        self._play_button.configure(text="Pause" if self._playing else "Play")
        self._play_button.configure(state="normal" if self._playback_samples is not None else "disabled")
        self._play_time.configure(text=f"{self._format_time(current)} / {self._format_time(duration)}")

    def _update_active_segment(self, current: float) -> None:
        for _editor, segment, row in self._transcript_rows:
            active = float(segment.get("start", 0)) <= current <= float(segment.get("end", 0))
            row.configure(border_width=2 if active else 0, border_color="#2563eb")

    def _set_busy(self, busy: bool) -> None:
        self._is_processing = busy
        self._choose_button.configure(state="disabled" if busy else "normal")
        self._record_button.configure(state="disabled" if busy else "normal")
        self._transcribe_button.configure(state="disabled" if busy or self._source is None or not self._transcription_model_available else "normal")
        self._cancel_button.configure(state="normal" if busy else "disabled")


def run() -> None:
    TranscriptionWindow().mainloop()
