# Team_project

This app locally transcribes WAV, MP3, M4A, MP4, and MOV files into a transcript and SRT file, with optional speaker identification. It is designed for people who need to transcribe audio or video, including journalists, writers, and distributors of audiovisual communications.

## Set up the app from source

These steps run the app from this source checkout. The Cohere model files are downloaded separately and are not included in Git or the app dependencies.

### 1. Install a supported version of Python

Use Python 3.11 or 3.12. The project requires Python `>=3.11,<3.13`; Python 3.13 and newer versions are not supported.

Open Terminal or PowerShell in the project root, the `Team_project` folder containing `pyproject.toml`. If you do not have a supported Python version, install Python 3.11 or 3.12 first.

### 2. Create a virtual environment and install the app

On macOS, run:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
PIP_USER=false python -m pip install -e .
```

On Windows, run these commands in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
$env:PIP_USER = "false"
python -m pip install -e .
```

If you installed Python 3.12 instead, replace `3.11` with `3.12` in the environment-creation command. Make sure the environment is activated before installing or running the app. `PIP_USER=false` overrides pip configurations that force user-level installs, which are incompatible with virtual environments.

On macOS, a checkout in iCloud Drive can leave Python libraries and model files stored remotely. In that case, create the virtual environment in local Application Support storage instead:

```bash
python3.11 -m venv "$HOME/Library/Application Support/Local Transcriber/venv"
source "$HOME/Library/Application Support/Local Transcriber/venv/bin/activate"
PIP_USER=false python -m pip install -e .
```

Homebrew is not required for these setup steps. Only if you installed Python with Homebrew and Tk support is missing, install the matching Tk package. For Python 3.11, run:

```bash
brew install python-tk@3.11
```

Use the corresponding Tk package for Python 3.12 if that is the version you installed.

### 3. Download the Cohere transcription model

The backend uses the local Cohere Transcribe 2 Nano 450 million-parameter model for English transcription and word-level timestamps, grouped into readable transcript segments. Model checkpoints are excluded from Git because of their size. The model's weights are Apache 2.0 licensed. For the full model setup instructions, see [05_assets/models/README.md](05_assets/models/README.md).

With the virtual environment activated, download the model into the repository:

```bash
hf download CohereLabs/cohere-transcribe-2.0-nano --local-dir 05_assets/models/cohere-transcribe-2.0-nano
```

For a checkout in a synced folder, store the model in local per-user application data instead. On macOS, use:

```bash
hf download CohereLabs/cohere-transcribe-2.0-nano --local-dir "$HOME/Library/Application Support/Local Transcriber/models/cohere-transcribe-2.0-nano"
```

On Windows PowerShell, use:

```powershell
hf download CohereLabs/cohere-transcribe-2.0-nano --local-dir "$env:LOCALAPPDATA\Local Transcriber\models\cohere-transcribe-2.0-nano"
```

Keep the model folder name `cohere-transcribe-2.0-nano` as shown. The app checks the per-user model folder first, then `05_assets/models`. If your terminal cannot find the `hf` command, check that the virtual environment is activated and that the project installation in the previous step completed. If it is still missing, run `python -m pip install huggingface_hub` in the activated environment, then retry the download command.

### 4. Initialize speaker diarization if you plan to use it

Speaker identification is optional and uses the local Senko diarization library. Senko is installed as a project dependency, but its model assets may need to initialize on first use. While online, run speaker identification once before using the app offline. The app processes media locally and does not send it to an external service.

### 5. Launch the app

From the project root, with the virtual environment activated, run:

```bash
python -m app
```

Choose a supported media file, optionally enable speaker identification, and start transcription. Processing runs in a background worker. The transcript appears as soon as speech recognition finishes while optional speaker identification continues; speaker identification is off by default because its model initialization takes longer.

## Using the interface

Choose a theme from the dropdown in the upper-right corner. Available themes are System, Dark, Light, Forest green / Light creme, Black / Dark purple, and BYU blue / Silver gray.

The left panel lists recent results. Select a result to reopen it, or use its Remove button to delete it. After creating a result, use Choose SRT folder to move its SRT file to a different folder.

In the right panel, choose Import File to select WAV, MP3, M4A, MP4, or MOV media. For video, the app transcribes its audio track. Or choose Record to capture microphone audio as a WAV file; transcription starts automatically after recording stops when the model is available. For an imported file, choose Transcribe to begin.

When speaker identification is enabled, the app uses local Senko diarization. The transcript appears as editable, timestamped segments alongside playback controls and a seekable timeline. Select a segment or timeline position to seek playback. Use the speaker controls to assign names and colors, then choose Save transcript and speakers to save edits and update the SRT. Choose Export to save a plain-text transcript.

The result view provides editable timestamped transcript segments, a seekable audio timeline, and individual speaker name and color controls. Saved results keep an app-managed audio-only copy for playback in history; removing the result deletes that copy.

## Backend validation

Senko accurate mode detected two speakers on the background-audio fixture and on the separate two-speaker sample. The background fixture transcript still includes the seventh `Cool.` segment noted in the [validation notes](02_validation/README.md).

## Run the sample backend pipeline

After setup, run the sample pipeline from the project root:

```bash
python -c 'from app.services.transcription import transcribe_file; print(transcribe_file("02_validation/two_person_conversation_with_background.wav").text)'
```

## Use the backend from Python

```python
from app.services.transcription import transcribe_file, write_srt

result = transcribe_file("recording.wav", identify_speakers=True)
write_srt(result, "recording.srt")
```

## Team contributions

Matthew researched the integration of the local AI model and speaker diarization.
Ben worked on data validation. He updated the UI. He improved the themes and updated the spec.
Jackson worked on the initial design of the User Interface. He worked on the SRT's role in the spec and the look and feel section.

## Outside sources

https://github.com/narcotic-sh/senko
https://cohere.com/blog/transcribe-2

## Screenshots

Additional screenshots: [ScreenShot1.png](./ScreenShot1.png) and [ScreenShot2.png](./ScreenShot2.png).

The first screenshot shows an audio file being transcribed, with its timeline above the transcript. After speaker identification, the transcript segments are color-coded according to the diarization results. The user can replace labels such as Speaker A and Speaker B by clicking the label and entering a name, and change a label's color with the color button below it. Choose Save transcript and speakers to save those labels to the selected SRT folder.

![Audio timeline and transcript](image.png)

![Speaker labels and controls](image-1.png)
