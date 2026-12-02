# MM Prompt Log

| Prompt | Entered by | What they asked | What changed | Worked |
|---|---|---|---|---|
| 1 | Matthew McCombie | Commit and push this repo. | Committed the pending repository documentation and folder structure, rebased onto the latest `origin/main`, and pushed to `origin/main`. | Yes. |
| 2 | Matthew McCombie | Commit and push. | Committed the updated `spec.md` and pushed it to `origin/main`. | Yes. |
| 3 | Matthew McCombie | Save the recommended standalone app file structure in a good spot for the team. | Added the app structure recommendation and app-specific folder guidance to `00_planning/README.md`. | Yes. |
| 4 | Matthew McCombie | Help me git push. | Prepared the pending planning README edit and pushed the local validation commit to `origin/main`. | Yes. |
| 5 | Matthew McCombie | Generate a checklist of things we need to do for this project, with different sections to assign to teammates. | Added `00_planning/checklist.md` with BP, MM, JC, and shared tasks based on `spec.md` and the project folders. Pull was blocked by `.git/FETCH_HEAD` permissions; no validation cases are defined in `spec.md`, and pushing was not attempted. | Checklist created; validation and push pending. |
| 7 | Matthew McCombie | Start the Python environment and local transcription pipeline. | Added dependency manifest, local model-loading backend with diarization alignment and SRT writing, and setup guidance. | Static validation pending; full inference depends on installing pinned dependencies. |
| 8 | Matthew McCombie | Install dependencies. | Installed project dependencies in `.venv` using Python 3.11 after correcting pip's user-install setting and working directory. | Install succeeded; first model inference exposed pyannote audio-decoding incompatibility. |
| 9 | Matthew McCombie | [Shared sample run output and requested diagnosis.] | Updated pyannote input to use Faster-Whisper's PyAV-decoded in-memory waveform. | Pipeline ran, but two-speaker validation failed: all turns mapped to one speaker and an extra short turn appeared. |
| 10 | Matthew McCombie | Explain how to document the model and backend work and put it into GitHub. | Added model setup documentation, documented the current failed diarization validation, and ignored local model files and virtual environments so large checkpoints and machine-specific files are not committed. | Documentation and code checks pending; push pending. |
