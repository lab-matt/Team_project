# Local model setup

Model checkpoints are intentionally excluded from Git because they are large binary files. Download them locally before running the backend or packaging the app.

## Cohere Transcribe 2 Nano

Download the open-weight local model into this directory:

```bash
hf download CohereLabs/cohere-transcribe-2.0-nano --local-dir 05_assets/models/cohere-transcribe-2.0-nano
```

The app also checks the per-user application data folder first: `~/Library/Application Support/Local Transcriber/models/cohere-transcribe-2.0-nano` on macOS or `%LOCALAPPDATA%\Local Transcriber\models\cohere-transcribe-2.0-nano` on Windows. Cohere's model weights are Apache 2.0 licensed. The app supports Python 3.11 and 3.12. Transformers support for this model currently requires a pinned revision of the Transformers main branch; the dependency is declared in `pyproject.toml`.

## pyannote Community-1

Accept the access conditions for `pyannote/speaker-diarization-community-1` on Hugging Face, authenticate with the Hugging Face CLI, and download the pipeline:

```bash
hf auth login
hf download pyannote/speaker-diarization-community-1 --local-dir 05_assets/models/pyannote-speaker-diarization-community-1
```

The app loads the local pipeline directory and does not need the access token at inference time. Before redistributing model files in a build, review the current model license and include required attribution.
