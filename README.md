# Team_project
This app locally transcribes WAV, MP3, M4A, MP4, and MOV files into a transcript and SRT file, with optional speaker identification. It is designed for people who need to transcribe audio or video, including journalists, writers, and distributors of audiovisual communications.
## Local transcription backend

The backend uses the local Cohere Transcribe 2 Nano 450 million-parameter model for English transcription and word-level timestamps, grouped into readable transcript segments, with optional Senko speaker diarization. Media is processed locally. Model checkpoints are excluded from Git because of their size; setup instructions are in [05_assets/models/README.md](05_assets/models/README.md).

### Developer setup

Use Python 3.11 or 3.12. From the repository root, create and activate a virtual environment, then install the project dependencies:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
PIP_USER=false python -m pip install -e .
```

On macOS, a checkout in iCloud Drive can leave Python libraries and model files stored remotely. Create the virtual environment in local Application Support storage in that case. For Homebrew Python, also install its matching Tk support:

```bash
brew install python-tk@3.11
python3.11 -m venv "$HOME/Library/Application Support/Local Transcriber/venv"
source "$HOME/Library/Application Support/Local Transcriber/venv/bin/activate"
PIP_USER=false python -m pip install -e .
```

If `python3.11` is not installed, install a supported Python version first. Run these commands from the project root so pip can find `pyproject.toml`. `PIP_USER=false` overrides pip configurations that force user-level installs, which are incompatible with virtual environments.

Download the Cohere model using the instructions in [`05_assets/models/README.md`](05_assets/models/README.md). Senko runs locally; install and initialize its diarization assets before using the app offline. The app does not send media to an external service.

For a synced checkout, pass each download command a `--local-dir` under `~/Library/Application Support/Local Transcriber/models` on macOS or `%LOCALAPPDATA%\Local Transcriber\models` on Windows. Keep the model directory names from the download instructions. The app looks there first, then in `05_assets/models`.

To run the sample backend pipeline after setup:

```bash
python -c 'from app.services.transcription import transcribe_file; print(transcribe_file("02_validation/two_person_conversation_with_background.wav").text)'
```

To launch the desktop UI:

```bash
python -m app
```

Choose a supported media file, optionally enable speaker identification, and start transcription. Processing runs in a background worker. The transcript appears as soon as speech recognition finishes while optional speaker identification continues; speaker identification is off by default because its model initialization takes longer.

The result view provides editable timestamped transcript segments, a seekable audio timeline, and individual speaker name and color controls. Saved results keep an app-managed audio-only copy for playback in history; removing the result deletes that copy.

### Current backend validation

Senko accurate mode detected two speakers on the background-audio fixture and on the separate two-speaker sample. The background fixture transcript still includes the seventh `Cool.` segment noted in the [validation notes](02_validation/README.md).

Backend use:

```python
from app.services.transcription import transcribe_file, write_srt

result = transcribe_file("recording.wav", identify_speakers=True)
write_srt(result, "recording.srt")
```

# Team contributions:
Matthew researched the integration of the local AI model and speaker diarization.
Ben worked on data validation. He updated the UI. He improved the themes and updated the spec.
Jackson worked on the initial design of the User Interface. He worked on the SRT's role in the spec and the look and feel section.
# Outside Sources:
https://github.com/narcotic-sh/senko
https://cohere.com/blog/transcribe-2


# How to Use the Interface

Choose a theme from the dropdown in the upper-right corner. Available themes are System, Dark, Light, Forest green / Light creme, Black / Dark purple, and BYU blue / Silver gray.

The left panel lists recent results. Select a result to reopen it, or use its Remove button to delete it. After creating a result, use Choose SRT folder to move its SRT file to a different folder.

In the right panel, choose Import File to select WAV, MP3, M4A, MP4, or MOV media. For video, the app transcribes its audio track. Or choose Record to capture microphone audio as a WAV file; transcription starts automatically after recording stops when the model is available. For an imported file, choose Transcribe to begin.

When speaker identification is enabled, the app uses local Senko diarization. The transcript appears as editable, timestamped segments alongside playback controls and a seekable timeline. Select a segment or timeline position to seek playback. Use the speaker controls to assign names and colors, then choose Save transcript and speakers to save edits and update the SRT. Choose Export to save a plain-text transcript.


Screenshots: [ScreenShot1.png](./ScreenShot1.png) and [ScreenShot2.png](./ScreenShot2.png).

![alt text](image.png) In this image, the process of transcribing an audio file is shown. A timeline of the audiofile can be seen above the transcription. After the speakers have been identified by the diarization model, the transcripts at each moment in the timeline will be identified, and will be labeled a color. See: ![alt text](image-1.png). The user can replace the labels Speaker A, Speaker B, etc. by clicking on the text and writing in a new name. Select the color button below to change the color of the label. Click Save transcript and speakers to save these labels to the SRT folder that has been selected.