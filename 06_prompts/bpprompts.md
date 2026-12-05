# BP Prompt Log

| Prompt | Entered by | What they asked | What changed | Worked |
|---|---|---|---|---|
| 1 | BP | Create `bpprompts.md` and record all of my prompts and the entries there. | Created this prompt log and recorded the request. No `spec.md` or validation cases were present in the checkout. | Yes |
| 2 | BP | Do not use my name; use the initials `BP` instead. | Updated the author entry to use `BP` and recorded this request. | Yes |
| 3 | BP | Use `BP` only for my entries, not for other users' entries in other prompt files. | Confirmed that this checkout contains only `bpprompts.md`; no other prompt files or other-user entries were changed. | Yes |
| 4 | BP | Add speech-to-text scope clarification to the spec's Out of Scope section. | Added a boundary excluding a general-purpose speech-to-text app beyond the project's core transcription workflow. | Yes |
| 5 | BP | Work on the spec Outputs section so the user can choose a text file where their information is stored; edit only the spec. | Added an Outputs requirement for choosing a text file to store the transcription and summary information. | Yes |
| 6 | BP | Include the web and spider ideas in the spec's Look and Feel section. | Added the oscillating spider web and spiders collecting the voice as a recording visual. | Yes |
| 7 | BP | Add any other appropriate items to the spec's Out of Scope section. | Added exclusions for cloud accounts/sync and collaboration, native mobile apps, custom model training, and external service integrations. | Yes |
| 8 | BP | Review the spec and explain what would be helpful to add. | Reviewed the current spec and prepared recommendations without changing the spec content. | Yes |
| 9 | BP | Add clarification for microphone permissions and invalid files, and fix spelling in the spec. | Added error-handling requirements and corrected spelling and wording throughout the affected spec sections. | Yes |
| 10 | BP | Specify the supported files in the spec. | Added supported upload formats for audio and video files to the Inputs section. | Yes |
| 11 | Benjamin Parker | Review and improve the speech-to-text app spec so that it works. | Rewrote the specification with concrete recording, import, processing, output, privacy, accessibility, error-recovery, and validation requirements, including the existing two-speaker fixture. | Yes |
| 12 | Benjamin Parker | When the app opens, it has no option to record. Can we fix that into the spec, or explain what is going on? | Confirmed that recording is already required by the spec, identified the UI implementation gap, and added a visible microphone Record/Stop flow with elapsed time, local WAV capture, and permission/device recovery while preserving file import. | Pending validation. |
| 13 | Benjamin Parker | Check the user interface functionality against the spec, excluding spider-web work. | Audited the current CustomTkinter UI and connected transcription service without changing spider-web requirements; identified implemented, partial, and missing UI behaviors. | Audit complete; full hardware/model validation remains pending. |
| 14 | Benjamin Parker | Can we fix the missing and incomplete UI functionality? | Added local result records, summaries, retouching, editable transcripts, speaker-name persistence, SRT storage, plain-text export, history reopen/delete, cancellation, unsaved-edit confirmation, context input, theme choices, and result controls. Spider-web work was left unchanged. | Static and result-workflow smoke validation passed; full desktop/model/hardware validation remains pending. |
