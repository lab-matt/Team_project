# Team_project

## Local transcription backend

The backend uses Faster-Whisper `small.en` for English transcription and timestamps, with optional pyannote Community-1 speaker diarization. Both process media locally. Model checkpoints are excluded from Git because of their size; download instructions are in [05_assets/models/README.md](05_assets/models/README.md).

### Developer setup

Use Python 3.11. From the repository root, create and activate a virtual environment, then install the project dependencies:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
PIP_USER=false python -m pip install -e .
```

If `python3.11` is not installed, install a supported Python version first. Run these commands from the project root so pip can find `pyproject.toml`. `PIP_USER=false` overrides pip configurations that force user-level installs, which are incompatible with virtual environments.

Download the model files using the instructions in [`05_assets/models/README.md`](05_assets/models/README.md). The pyannote pipeline requires accepting its Hugging Face access conditions and authenticating for download; the app loads the downloaded local files and does not need the token at runtime.

To run the sample backend pipeline after setup:

```bash
python -c 'from app.services.transcription import transcribe_file; print(transcribe_file("02_validation/two_person_conversation_with_background.wav").text)'
```

pyannote model access must be accepted and the pipeline downloaded before packaging. The app loads the local pipeline directory and does not need a Hugging Face token at runtime. Keep model license and attribution notices with any distributed build.

### Current backend validation

The supplied two-speaker background-audio sample runs through both models, but currently fails its diarization expectation: all transcript segments were labeled as one speaker, and an extra short “Cool.” segment was produced. pyannote also emits a torchcodec/FFmpeg warning in this macOS environment, although passing audio in memory lets processing complete. Do not treat this result as passing validation; speaker assignment and the false-positive segment need follow-up.

Backend use:

```python
from app.services.transcription import transcribe_file, write_srt

result = transcribe_file("recording.wav", identify_speakers=True)
write_srt(result, "recording.srt")
```
