# Validation

Put hand calculations and test cases in this folder.

## Desktop UI vertical-slice run

- Python compilation and the CustomTkinter UI module import passed after installing the project's declared UI dependency and Homebrew Tk support for Python 3.11.
- The new service callback and progress ordering passed a mocked smoke check: a text-only result is published before optional speaker identification, and model loading has its own progress stage.
- On the supplied audio, the real callback delivered all recognized text within the first run interval (about thirty seconds), before the process moved to `loading speaker model`. The run was then stopped during PyTorch/Lightning imports, so final diarization is still unverified.
- The original Faster-Whisper implementation returned the six main conversational turns in order plus a short `Cool.` segment. The spec describes six spoken turns, while the local reference transcript includes `Cool.` as a seventh line; the fixture/spec mismatch remains unresolved.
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
- The transcription model name/status, speaker-identification toggle, transcript area, progress stages, early transcript callback, no-speech message, and processing errors are surfaced in the UI.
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
- The transcription model is cached for reuse and begins warming in a background thread when recording starts, reducing model wait time after Stop when local model files are installed.
- The updated UI launched without a traceback. The configured machine exposed a microphone named `Microphone (Realtek(R) Audio)` with two input channels, and a one-second smoke capture produced a valid mono WAV of about one second.
- The earlier checkout did not contain `05_assets/models/faster-whisper-small.en`, so a complete automatic transcript could not be run at that time; the UI reported the missing model state.
- Timer behavior was corrected to use one UI clock tied to the actual microphone stream start. Worker progress no longer overwrites it; Stop freezes the display while the recording file finishes closing. A timed microphone smoke test passed and the updated app launched without a traceback.
- When the selected local transcription model is missing, recording completion explicitly tells the user that the WAV was saved but transcription cannot start, and explains how to restore the model.

## Cohere Transcribe 2 Nano backend validation

- Replaced the Faster-Whisper backend with local Cohere Transcribe 2 Nano inference through a pinned Transformers source revision. The model was downloaded to the per-user app model folder and loaded with `local_files_only=True`.
- Python compilation, UI module import, Transformers model-class import, pyannote import, and `git diff --check` passed.
- The background-audio fixture transcribed locally into seven timestamped turns in the same order as the reference, including `Cool.`. With speaker identification enabled, all turns still receive one speaker label, so the spec's two-speaker expectation fails. The reference/spec discrepancy on the seventh turn also remains.
- The separate `man_woman.wav` sample completed with two consistent speaker labels, confirming that the new word-timestamp-to-segment mapping remains compatible with pyannote on that fixture.
- WAV, MP3, M4A, MP4, and MOV audio inputs each decoded and produced a transcript. The MP4 and MOV validation files contained an audio track only.
- A generated SRT contained seven ordered cues with start and end timestamps. Unsupported, empty, and corrupt files produced specific readable errors.
- A three-second silent WAV returned an empty transcript without an alignment crash.
- Full interactive desktop, recording-permission, history, export, accessibility, Windows, and packaging cases were not rerun in this model-backend change.

## Long-audio transcript reassembly

- A report that transcripts stopped near 31–32 seconds led to a decode-path fix: pass Transformers' `audio_chunk_index` to Cohere's processor decoder so it joins every overlapping audio chunk instead of selecting only the first chunk's text.
- A 55-second locally generated speech clip now produced transcript segments through 54.96 seconds, with all five repeated dialogue passages present. Word alignment and resulting timestamps span the full clip.

## Speaker-name entry

- The result screen now explains that names can be entered in order (for example, `Alice, Bob`) or explicitly (`Speaker A=Alice, Speaker B=Bob`), and the save button states that it applies names.
- A synthetic two-speaker result verified that saving names updates the visible transcript, local speaker-name mapping, SRT cue text, and plain-text export. History loading repopulates the entry with the saved names.

## Theme palette update

- Python compilation and palette smoke validation passed after replacing the one-way custom-theme styling with complete palettes for System, Light, Dark, Forest green / Light creme, Black / Dark purple, and BYU blue / Silver gray.
- Switching to Light now reapplies light backgrounds, panels, inputs, borders, labels, switches, and button colors, so a previous dark/custom palette cannot remain stuck on the light theme.
- The new BYU blue / Silver gray choice uses BYU blue accents with neutral gray surfaces. Interactive desktop, narrow-window, and screen-reader validation remain pending.

## BYU logo and action-button update

- Python compilation, diff validation, and asset validation passed for the bundled BYU oval-Y logo image.
- The BYU theme now uses four small, low-opacity copies of the actual logo as decorative background elements; other themes hide them.
- Bottom action buttons use bold, bright text, stronger disabled-state text, and slightly wider controls for readability. Full interactive accessibility and visual validation remain pending.

## BYU logo visibility correction

- The first decorative logo placement was correctly hidden behind opaque content panels. Added a normal-opacity BYU logo and `Brigham Young University` header branding so the university name is visible whenever the BYU theme is selected.
- Python compilation, asset validation, diff validation, and a refreshed desktop launch passed.

## BYU header typography update

- The university name now appears to the left of the Y logo in the header, matching the requested lockup direction.
- The header uses `Ringside Narrow Bold` when installed and falls back to Georgia, with BYU navy accent text. Compilation and refreshed desktop launch passed.

## BYU header sizing and alignment update

- The BYU lockup now occupies a centered top row, with a larger Y logo and larger university-name text for visibility. Compilation and refreshed desktop launch passed.

## BYU header right-alignment update

- Increased the Y logo and university-name text again and right-aligned the lockup within the top header so the logo sits closer to the upper-right corner. Compilation and refreshed desktop launch passed.

## BYU branding separation update

- Separated the university name and Y logo into independent header elements. The name is centered in a larger display style while the logo remains independently aligned at the upper-right. Compilation and refreshed desktop launch passed.

## BYU Cougar background update

- Added the supplied BYU Cougar image as a low-opacity, background-removed watermark in the main content area rather than the header.
- Reduced the header Y logo size and branding-bar height for a lighter layout. Asset validation, compilation, and refreshed desktop launch passed.

## BYU Cougar visibility update

- Increased the Cougar watermark opacity while preserving the supplied navy, gold, and white colors so the background mark is clearly visible. Compilation and refreshed desktop launch passed.

## BYU Cougar background removal

- Removed the Cougar background feature and bundled image after it did not provide the desired result. The BYU header logo remains available. Compilation and refreshed desktop launch passed.

## BYU Cougar header logo update

- Replaced the old oval-Y header asset with the supplied Cougar image in a navy-and-gold framed tile, and increased the university-name text size. Asset validation, compilation, and refreshed desktop launch passed.

## BYU outlined header text update

- Changed the university name to an all-caps display header and added a black outline effect using layered text labels for stronger BYU-style emphasis. Compilation and refreshed desktop launch passed.

## BYU header text cleanup

- Removed the black outline, increased the university-name display size, and raised the text within the branding bar to align better with the Cougar logo. Compilation and refreshed desktop launch passed.

## Senko diarization and transcript timeline

- Replaced the pyannote diarization dependency with Senko and connected its raw timestamped speaker turns to Cohere's existing word-timed transcript segments. The transcript timing source remains Cohere.
- On `two_person_conversation_with_background.wav`, Senko's default accuracy setting and merge thresholds of 0.90, 0.95, and 0.99 returned four raw turns assigned to one speaker. Enabling Senko's documented accurate mode returned eight raw turns and two speakers. The full Cohere-plus-Senko pipeline then returned seven transcript segments with two consistent speaker labels; the extra `Cool.` segment remains the documented fixture/reference mismatch.
- On `man_woman.wav`, Senko returned twelve turns and the result contained two speaker labels across twenty-two transcript segments.
- Added a seekable audio timeline, clickable timestamped segment rows, individual speaker name fields and color pickers, persisted speaker colors and speaker-turn times, and an app-managed audio-only WAV copy that is removed with its result.
- A synthetic result-service check passed for audio-copy write/read/delete, speaker colors and timed turns in saved history, and speaker-name persistence. Python compilation, service imports, UI module import, and `git diff --check` passed in an isolated temporary environment.
- Interactive playback/seek behavior, visual layout, keyboard and screen-reader operation, microphone behavior, and Windows packaging were not verified in a desktop session. Senko accurate mode passed the required fixture's two-speaker criterion on this macOS run.

## Transcript space

- A macOS desktop layout check with a synthetic six-segment transcript verified that three editable boxes fit at the minimum window size in System and BYU themes. The context, summary creation, and retouch controls were absent. Python compilation and diff checks passed. The remaining end-to-end cases were not rerun.

## Playback with live speaker turns

- A macOS desktop check with tuple-shaped speaker turns and silent test audio used the real audio device. Verified that pause stopped the output stream, seeking while paused kept it stopped, resume started from the selected time, and seeking during playback kept audio running. Python compilation and diff checks passed. The remaining end-to-end cases were not rerun.

## Transcript scrolling

- In the macOS desktop app, generated Tk wheel events over an editable box moved the transcript list in both directions. Editing remained available. Compilation and diff checks passed. The remaining end-to-end cases were not rerun.

## Repeated transcript scrolling

- The macOS desktop check sent repeated wheel events at a fixed point inside the transcript. The list moved on each event in both directions as different widgets passed under the point. The check passed again after redrawing the transcript. The remaining end-to-end cases were not rerun.

## Integration with Cougar branding

- The merged macOS desktop app showed three complete transcript boxes at the minimum window size in the System and BYU themes. Repeated wheel events worked in both themes, and the audio device stopped and restarted correctly for pause and resume. Compilation and diff checks passed. The full end-to-end suite was not rerun.

## Header alignment update

- Vertically centered the BYU university name with the Cougar logo and centered the Local Transcriber title/subtitle within the left header area. Compilation and refreshed desktop launch passed.

## Side-by-side header spacing update

- Restored the Local Transcriber title and subtitle in the left header corner, kept the BYU name and Cougar tile beside them, and added horizontal spacing so the blocks are not stacked. Compilation and refreshed desktop launch passed.

## Speaker edits in the timeline

- A macOS desktop check with a temporary result verified that edits appeared immediately in the transcript and timeline, the name saved to SRT, and the name and color reappeared when reopening history. Compilation and diff checks passed. The full end-to-end suite was not rerun.

## Restored right-corner logo layout

- Restored the centered BYU name with the Cougar image in the upper-right corner, kept Local Transcriber information in the left corner, and slightly increased the BYU text and logo sizes. Compilation and refreshed desktop launch passed.

## Larger restored BYU header text

- Increased the centered BYU university-name text again while preserving the right-corner Cougar logo and left-corner Local Transcriber block. Compilation and refreshed desktop launch passed.

## BYU light-gray palette update

- Updated the BYU theme root background to a clearer light gray while keeping white panels, navy accents, and the gold Cougar frame. Compilation and refreshed desktop launch passed.
