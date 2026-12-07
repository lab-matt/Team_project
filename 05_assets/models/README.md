# Local model setup

Model checkpoints are intentionally excluded from Git because they are large binary files. Download them locally before running the backend or packaging the app.

## Cohere Transcribe 2 Nano

Download the open-weight local model into this directory:

```bash
hf download CohereLabs/cohere-transcribe-2.0-nano --local-dir 05_assets/models/cohere-transcribe-2.0-nano
```

The app also checks the per-user application data folder first: `~/Library/Application Support/Local Transcriber/models/cohere-transcribe-2.0-nano` on macOS or `%LOCALAPPDATA%\Local Transcriber\models\cohere-transcribe-2.0-nano` on Windows. Cohere's model weights are Apache 2.0 licensed. The app supports Python 3.11 and 3.12. Transformers support for this model currently requires a pinned revision of the Transformers main branch; the dependency is declared in `pyproject.toml`.

## Senko speaker diarization

Senko is installed as a project dependency. Its model assets are managed by the library and may need to initialize on first use; run speaker identification once while online before using the app offline. The app passes decoded audio to Senko locally and does not upload media. See Senko's [installation and platform notes](https://github.com/narcotic-sh/senko) before packaging, especially for Windows compiler requirements and macOS CoreML support.
