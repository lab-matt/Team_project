# Validation

Put hand calculations and test cases in this folder.

## Desktop UI vertical-slice run

- Python compilation and the CustomTkinter UI module import passed after installing the project's declared UI dependency and Homebrew Tk support for Python 3.11.
- The new service callback and progress ordering passed a mocked smoke check: a text-only result is published before optional speaker identification, and model loading has its own progress stage.
- On the supplied audio, the real callback delivered all recognized text within the first run interval (about thirty seconds), before the process moved to `loading speaker model`. The run was then stopped during PyTorch/Lightning imports, so final diarization is still unverified.
- With speaker identification off, Faster-Whisper returned the six main conversational turns in order plus a short `Cool.` segment. The spec describes six spoken turns, while the locally edited reference transcript includes `Cool.` as a seventh line; resolve this fixture/spec mismatch before treating the case as pass or fail.
- With speaker identification on, the run reached `identifying speakers`, then was interrupted after several minutes while PyTorch was still importing `torch.distributions`. No diarized result was produced, so speaker-label consistency remains unverified.
- The desktop process was launched and remained open without a terminal error until manually closed. The visible layout and controls were not inspected. File selection, screen-reader behavior, recording, cancellation, persistence, export, packaging, and the remaining specification cases are still pending implementation or manual validation.

## Diarization startup on macOS

- The original virtual environment and two pyannote files contained iCloud placeholders. The speaker embedding reported about 27 MB but returned zero readable bytes. Copied the cached model files into local Application Support storage and rebuilt the Python environment there. The old environment now reports the placeholders before importing pyannote.
- The desktop worker finished the background fixture with speaker identification enabled in about 14 seconds. A separate first run after installation took about 66 seconds under the sandbox, with about 2 seconds spent running speaker inference once the pipeline loaded. The fixture still fails the speaker accuracy criterion because every turn receives the same label. It also returns “Cool.”, which is present in the locally edited reference and absent from the six-turn spec.
- `man_woman.wav` from the Git revision completed with two labels in about 49 seconds under the sandbox and produced ordered, timestamped SRT cues with both labels. The working tree copy of that audio was an iCloud placeholder.
- WAV, MP3, M4A, MP4, and MOV each returned a transcript and the correct filename at the service level. Unsupported, empty, and corrupt inputs were rejected. The corrupt input still surfaced PyAV's raw error.
- Recording permission recovery, summarization and export, cancellation and history, and SRT storage with speaker renaming and editing require app features still pending. The desktop run exercised the speaker toggle and transcript display. Keyboard, screen reader, narrow window, theme, and reduced motion checks remain pending.

## Recording control implementation

- The specification already required recording and equal visibility for recording and file import; the initial UI had only the file-import control.
- Added a visible Record/Stop control, elapsed seconds, local mono WAV capture, and recovery text for missing microphones, denied permissions, or a missing recording dependency. File import remains available after recording errors.
- Python compilation and source import checks passed with the configured interpreter. Full desktop and microphone validation remains pending because the configured system Python lacks CustomTkinter and this environment has no verified microphone device.

## UI specification audit excluding spider-web requirements

### Implemented

- File selection supports the five specified extensions and shows the selected filename and type.
- Recording is visible at startup with Record/Stop controls, elapsed seconds, local WAV capture, and recovery messaging while preserving file import.
- The Faster-Whisper model name/status, speaker-identification toggle, transcript area, progress stages, early transcript callback, no-speech message, and processing errors are surfaced in the UI.
- Processing runs in a worker thread, so the main window is not blocked by transcription.

### Partial or missing

- Speaker labels are displayed, but speaker-name assignment/editing is not available.
- There is no summary toggle or summary result area, no retouch selector, and no user context/correction field.
- The transcript is read-only; there is no editable current transcript or recoverable original transcript in the UI.
- There is no cancel-processing control, unsaved-result confirmation, SRT auto-save/storage-folder control, plain-text export, local result record, history panel, reopen flow, or history deletion.
- Theme selection is not exposed; the app only sets the system appearance and a blue CustomTkinter theme. Reduced-motion handling is not implemented.
- The layout has no left history panel or upper-right theme selector. Accessibility labels/status announcements and narrow-window behavior have not been verified.
- Full UI execution remains unverified in this environment because the configured Python installation lacks CustomTkinter and no microphone device was available for hardware testing.

## Result workflow implementation

- Added local JSON result records with original transcript, current edited transcript, summary, context, options, speaker names, and SRT location.
- Added summary, Light/Standard retouching, editable transcript, speaker-name entry, context field, automatic SRT save, selectable SRT folder, plain-text export, history reopen/delete, and cancellation controls.
- Focused result-service smoke validation passed: save, load, edit, SRT update, export, and delete all completed successfully with a synthetic timestamped result.
- Python compilation, diff checks, and editor diagnostics passed. Full desktop validation remains pending because the configured Python installation lacks CustomTkinter and the local model/microphone environment is not available here.
- Named forest-green/light-creme and black/dark-purple choices now apply distinct UI palettes. The current UI has no decorative animation; recording elapsed time remains functional status information.

## Recording-to-transcript responsiveness fix

- The recording completion event previously only selected the WAV and waited for a second Transcribe click. It now starts transcription automatically after the recording file is closed.
- Faster-Whisper is cached for reuse and begins warming in a background thread when recording starts, reducing model wait time after Stop when local model files are installed.
- The updated UI launched without a traceback. The configured machine exposed a microphone named `Microphone (Realtek(R) Audio)` with two input channels, and a one-second smoke capture produced a valid mono WAV of about one second.
- The current checkout does not contain `05_assets/models/faster-whisper-small.en`, so a complete automatic transcript could not be run here; the UI reports the missing model state.
- Timer behavior was corrected to use one UI clock tied to the actual microphone stream start. Worker progress no longer overwrites it; Stop freezes the display while the recording file finishes closing. A timed microphone smoke test passed and the updated app launched without a traceback.
- When the Faster-Whisper model is missing, recording completion now explicitly tells the user that the WAV was saved but transcription cannot start, and explains that the model must be restored.
