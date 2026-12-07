# Team_project
This app is a local transcription app that transcribes MP3, M4A, and MOV files into a transcript and an SRT file with optional speaker identification using diarization. The app is designed for anyone who has a use for transcription of audio files with some technical ability. Potential users include journalists, writers, distrubuters of audiovisual communications and more.
## Local transcription backend

The backend uses the local Cohere Transcribe 2 Nano 450 million-parameter model for English transcription and word-level timestamps, grouped into readable transcript segments, with optional pyannote Community-1 speaker diarization. Both process media locally. Model checkpoints are excluded from Git because of their size; download instructions are in [05_assets/models/README.md](05_assets/models/README.md).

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

Download the model files using the instructions in [`05_assets/models/README.md`](05_assets/models/README.md). The Cohere model is public open-weight. The pyannote pipeline requires accepting its Hugging Face access conditions and authenticating for download; the app loads the downloaded local files and does not need the token at runtime.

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

pyannote model access must be accepted and the pipeline downloaded before packaging. The app loads the local pipeline directory and does not need a Hugging Face token at runtime. Keep model license and attribution notices with any distributed build.

### Current backend validation

The background-audio sample completes with speaker identification in the local macOS setup. The two-speaker case still fails because pyannote assigns a single speaker label to the clip. See the [validation notes](02_validation/README.md) for timings and the transcript reference discrepancy.

Backend use:

```python
from app.services.transcription import transcribe_file, write_srt

result = transcribe_file("recording.wav", identify_speakers=True)
write_srt(result, "recording.srt")
```

# Team contributions:
Matthew researched the integration of the local AI model extensively, and also the use of pyannote for diarization of the transcript.
Ben worked on data validation. He updated the UI. He improved the themes and updated the spec.
Jackson worked on the initial design of the User Interface. He worked on the SRT's role in the spec and the look and feel section.
#Outside Sources:
https://www.pyannote.ai
https://cohere.com/blog/transcribe-2


# How to Use:
Click import file to select a file to transcribe. Or, click record to transcribe from your computer's microphone. Options for identifying speakers and creating a summary and retouching can be toggled on and off. Choosing an SRT folder allows diarization to be saved in said format.
See ScreenShot1 and Screenshot2 in the Github Team_Project folder.