# Local model setup

Model checkpoints are intentionally excluded from Git because they are large binary files. Download them locally before running the backend or packaging the app.

## Faster-Whisper

Download the English small model into this directory:

```bash
hf download Systran/faster-whisper-small.en --local-dir 05_assets/models/faster-whisper-small.en
```

## pyannote Community-1

Accept the access conditions for `pyannote/speaker-diarization-community-1` on Hugging Face, authenticate with the Hugging Face CLI, and download the pipeline:

```bash
hf auth login
hf download pyannote/speaker-diarization-community-1 --local-dir 05_assets/models/pyannote-speaker-diarization-community-1
```

The app loads the local pipeline directory and does not need the access token at inference time. Before redistributing model files in a build, review the current model license and include required attribution.
