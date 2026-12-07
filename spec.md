# Speech-to-Text App Specification

## Purpose

Build a standalone desktop app for English-speaking users on Windows and macOS. A user can record speech or import an audio/video file, produce a transcript, optionally identify speakers and create a summary, review the result, and export it as a plain-text file.

The app should be useful without requiring the user to understand speech-recognition models. It must keep the original transcript available when editing, summarizing, or exporting results.

## Goals

- Make recording and file import equally visible on the main screen.
- Produce a readable transcript with speaker labels when diarization is enabled.
- Let the user choose whether to summarize and how aggressively to retouch the displayed transcript.
- Make failures recoverable with a clear explanation and another action to try.
- Keep audio, transcripts, summaries, and history local to the app unless a future specification explicitly adds synchronization.

## Team Workflow

The team will use the following ownership areas. Owners are responsible for keeping their area aligned with this specification, documenting blockers, and requesting review from the other team members before merging substantial changes.

- **Benjamin Parker:** Own the product specification, acceptance criteria, validation fixtures, error-handling requirements, privacy requirements, and final review that the implemented behavior matches the specification.
- **Matthew McCombie:** Own project planning, application architecture, speech-model integration, local data flow, packaging, and build/run documentation. Coordinate technical decisions that affect both Windows and macOS.
- **Jackson Cook:** Own the user interface and experience, page layout, themes, spider-web recording visual, responsive behavior, accessibility presentation, and design mockups.
- **All team members:** Review changes, run the validation cases relevant to their work, keep prompt logs current, avoid committing generated builds or private user data, and communicate changes that affect another owner's area.

When a change crosses ownership areas, the owner of the affected area leads the review and the contributing owner verifies the implementation. The team should update this section if responsibilities change.

## Users and platform

- English-speaking users with no specialist knowledge of AI models.
- Windows and macOS desktop users.
- A working microphone is required for recording; file import remains available when recording is unavailable.
- The app must work as a standalone installation and must not require an account.

## Inputs

### Recording

- A clear Record control starts and stops microphone capture.
- Before recording begins, show the selected microphone when one is available.
- Show an elapsed recording duration while recording and provide a visible Stop control.
- Ask for microphone permission only when recording is requested.
- If permission is denied, explain how to enable it and keep file import available.
- Do not upload microphone data or imported media without an explicit future requirement to do so.

### File import

- Accept audio or video files in WAV, MP3, M4A, MP4, and MOV formats.
- For video, transcribe the available audio track; the video image is not part of the transcript.
- Show the selected filename, file type, and processing state before and during transcription.
- Permit the user to cancel processing and choose another file.
- Reject unsupported, empty, unreadable, or corrupt files with a specific, human-readable error.

### Processing options

- **Speaker identification:** On or Off. When On, group transcript text by detected speaker and use neutral default labels such as “Speaker A” and “Speaker B.” Explain that speaker assignments are inferred and may be wrong. After transcription, let users optionally assign or edit display names for detected speakers; names are user-provided and must not be inferred or verified by the app.
- **Transcription model:** Use the local open-weight Cohere Transcribe 2 Nano 450 million-parameter model for English transcription and word-level timestamps, grouped into readable transcript segments. Run it with Transformers and do not send media to a hosted API. Offer it only when installed and usable, and show its name and a short quality/speed description. If it is unavailable, explain how to install it rather than failing silently.
- **Speaker diarization:** When speaker identification is enabled, use the local Senko diarization library to estimate speaker turns. Combine Senko's timed turns with Cohere's word-level timestamps; do not infer or verify real-world identities. Speaker assignments are estimates and may be wrong.
- **Summarize:** On or Off. When On, produce a concise summary after transcription and show it separately from the transcript.
- **Retouch/revise:** Off, Light, or Standard. Retouching may fix punctuation, capitalization, and obvious disfluencies, but must not add facts, remove meaningful content, or replace the original transcript. The original transcript remains recoverable.
- **Manual text input:** Provide an optional context or correction field. Clearly distinguish user-entered text from machine-generated transcript text.

## Processing behavior

- Show a progress state with the current stage, such as preparing media, transcribing, identifying speakers, or creating a summary.
- Keep the interface responsive during processing.
- Preserve the transcript if summary generation fails; show the summary error separately.
- If the user starts a new job, ask before discarding unsaved results.
- A new job replaces the active result only after the user confirms or the current result has been saved.

## Outputs

The result view must provide separate, clearly labeled areas for:

- The transcript, including speaker labels when enabled.
- The optional summary.
- Any user-entered context or corrections.
- The selected source filename and processing options.

After transcription, automatically save the transcript as an SRT subtitle file in a per-user app data folder. Let the user choose a different storage folder. Generate valid, ordered SRT cues from timestamped transcript segments, with start and end times. Include speaker labels or user-assigned names in cue text; do not put summaries, context, or processing options in the SRT file.

Keep a separate app-managed local result record for each job, containing the summary, context, source filename and processing options, original transcript, current edited transcript, speaker names and colors, the associated SRT location, and a local audio-only playback copy. This record must let history reopen the complete result without requiring the original media file. Delete the app-managed audio copy when its result is removed.

The user can edit each timestamped transcript segment and assign or change speaker names and colors from individual speaker controls in the result view or a saved history item. Save these edits and update the associated SRT and future plain-text exports, while keeping the original transcript recoverable.

Show an audio timeline with a playhead for every result that has playable audio. Clicking a transcript segment or its timestamp seeks playback to the segment start. Clicking the timeline seeks to that time. During playback, move the playhead and identify the active transcript segment. Color timeline speaker turns and transcript speaker labels with the user-selected speaker colors; retain visible speaker names so color is not the only identifier. A missing or unreadable playback copy must leave the transcript available and explain that playback is unavailable.

The user can choose a destination and filename for a plain-text export. The export must include the current transcript and, when enabled, the summary; it must identify each section and preserve speaker labels or assigned names. If the export fails, retain the result in the app and explain how to try again.

The app should show recent local results in a history panel. History entries should include a readable name, source type, and created date/time. The user must be able to remove a history entry through an explicit action; removing it deletes its app-managed result record, SRT file, and audio-only playback copy, but not copies the user explicitly exported elsewhere.

## Look and feel

- Use [initial_page_designscheme.png](./05_assets/initial_page_designscheme.png) as a low-fidelity layout wireframe. Recreate its layout in the webpage rather than using the photographed sketch as a background. The sketch is hand drawn on grid paper. The spiderweb doesn't need grids like in the picture.
- Keep past transcriptions and summaries in a panel on the left, recording near the center, file upload directly below recording, and theme selection in the upper-right.
- Place the spider-web visual behind the central actions without obscuring controls or text, and adapt the layout to the available viewport.
- During recording, animate the web in response to microphone volume and let spiders appear to collect the voice. The animation is decorative and must not be required for recording or processing.
- Provide at least a light and dark theme. Theme changes must not alter transcript content. Also provide a forest green and light creme theme. In addition, provide a black and dark purple theme.
- Provide a reduced-motion option or honor the operating system's reduced-motion preference.
- Use text labels and keyboard-focus states for every primary action; color alone must not communicate an error or status.
- Display processing status and errors in text that can be read by assistive technology.

## Error handling and recovery

- Microphone permission denied: explain the platform permission step, offer Retry, and keep Import File available.
- No microphone found: explain the issue and offer Import File.
- Unsupported, empty, or corrupt file: identify the problem and allow another file to be selected.
- Missing audio track: explain that the selected video has no usable audio.
- No speech detected: show the result as empty or low-confidence and offer another file or recording; do not invent transcript text.
- Processing failure: preserve the source selection and show Retry and Choose Another File actions.
- Export failure: preserve the result and offer Retry with a different destination.
- Local result or SRT save failure: preserve the transcript in the current session, explain what could not be saved, and offer Retry or another storage folder.

## Privacy and data handling

- The default workflow is local processing and local storage.
- Do not require cloud accounts, telemetry, or external storage integrations for the core workflow.
- Tell the user where local history and SRT files are stored, allow the storage folder to be changed, and provide a way to delete an individual result.
- Do not display or persist microphone audio after the user deletes the related result unless the user explicitly saved the source file.

## Validation

Run these cases on every implementation change. Record the result and any defect in the project validation notes.

### Case: two speakers with background audio

- Input: `02_validation/two_person_conversation_with_background.wav`.
- Expected: processing completes without crashing; the transcript contains the six spoken turns in `02_validation/two_person_conversation_with_background.md` in the same order; with speaker identification enabled, two consistent speaker labels are shown; background audio does not become invented speech.

### Case: supported file import

- Input: one valid file for each supported extension: WAV, MP3, M4A, MP4, and MOV.
- Expected: each file can be selected, its filename is shown, processing can start, and the result view identifies the source file.

### Case: recording permission recovery

- Action: deny microphone permission, then attempt to record.
- Expected: the app explains the permission problem, offers Retry, and still allows file import.

### Case: invalid file recovery

- Action: select an unsupported extension, an empty file, and a corrupt file.
- Expected: each selection produces a specific error, does not crash, and leaves the user able to select another file.

### Case: options and output integrity

- Action: process a valid input with speaker identification and summarization enabled, then choose Light retouching and export.
- Expected: the result contains separately labeled transcript and summary sections, speaker labels remain consistent, the original transcript remains available, and the exported plain-text file can be reopened with the same content.

### Case: cancellation and history

- Action: cancel a processing job, start another job, save its result, close and reopen the app, then remove the saved history entry.
- Expected: cancellation is acknowledged, the new job can complete, the saved result reopens without the source media, and the removed entry no longer appears.

### Case: SRT storage, speaker names, and history editing

- Action: transcribe a multi-speaker recording, assign names to the detected speakers, change the storage folder, save the result, reopen it from history, edit the transcript, export it, and remove the history entry.
- Expected: the SRT contains valid ordered cues with timestamps and the assigned names; the summary and processing details remain in the separate local result record; edits and speaker names persist to the SRT and plain-text export; the original transcript remains recoverable; and removing the history item deletes its app-managed result record, SRT file, and playback audio copy.

### Case: timeline seeking and speaker colors

- Action: process a multi-speaker recording, click a timestamped transcript segment, seek by clicking elsewhere on the timeline, rename speakers in their individual controls, choose different colors, save, reopen the result, then remove it.
- Expected: transcript clicks seek to the selected segment start; the timeline playhead follows audio playback and timeline clicks seek to the selected time; speaker names and colors persist in the transcript and timeline after reopening; and removing the history item deletes its app-managed audio copy.

### Case: accessibility and layout

- Action: use keyboard navigation, a screen reader, a narrow window, dark theme, and reduced-motion settings.
- Expected: primary controls are reachable and labeled, status/errors are announced as text, content remains usable without horizontal clipping, contrast remains readable, and decorative motion is reduced or stopped.

## Out of scope

- Languages other than English.
- Text-to-speech; the app will not read text aloud.
- A general-purpose speech-to-text platform beyond this project's core audio/video transcription workflow.
- Cloud accounts, cloud synchronization, telemetry, and multi-user collaboration.
- Training or fine-tuning custom transcription models.
- Integrations with external storage, meeting, or productivity services.
- Native mobile applications.
- Automatically inferring speakers' real names or verifying speaker identity.

## Platform and structure

The deliverable is a standalone desktop app for Windows and macOS. Core transcription and diarization run locally; media is not sent to an external service. The app supports Python 3.11 and 3.12; Cohere Transcribe 2 Nano requires the pinned Transformers implementation that supports the model. Model files must be available locally and load from the installed application's bundled-resource or configured application-data path without requiring a Hugging Face token at runtime. If a required model is missing or unusable, explain the problem and how to restore the model files. Keep model checkpoints and authentication tokens out of source control. Before redistributing checkpoints in an installer, review their current licenses and include required attribution. Senko setup and first-use behavior must preserve offline local media processing.

Keep the numbered project folders for documentation and supporting material. When implementation begins, place application source, packaging configuration, tests, and generated builds in the structure described in [00_planning/README.md](./00_planning/README.md). Runtime assets must resolve from the installed application's bundled-resource path rather than the current working directory.

### Screens

- Show a logo and recording controls near the center of the page.
- Place file upload with the central recording controls.
- Put color theme selection in the upper-right corner.
- Place the spider web behind the inputs, with the spider count increasing with voice volume.
