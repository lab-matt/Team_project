# Team_project

## Local transcription backend

The backend uses Faster-Whisper `small.en` for English transcription and timestamps, with optional pyannote Community-1 speaker diarization. Install Python dependencies with `python -m pip install -e .` from the repository root. The downloaded checkpoints are local assets and are excluded from Git; see `05_assets/models/README.md` for setup instructions.

pyannote model access must be accepted and the pipeline downloaded before packaging. The app loads the local pipeline directory and does not need a Hugging Face token at runtime. Keep model license and attribution notices with any distributed build.

### Current backend validation

The supplied two-speaker background-audio sample runs through both models, but currently fails its diarization expectation: all transcript segments were labeled as one speaker, and an extra short “Cool.” segment was produced. pyannote also emits a torchcodec/FFmpeg warning in this macOS environment, although passing audio in memory lets processing complete. Do not treat this result as passing validation; speaker assignment and the false-positive segment need follow-up.

Backend use:

```python
from app.services.transcription import transcribe_file, write_srt

result = transcribe_file("recording.wav", identify_speakers=True)
write_srt(result, "recording.srt")
```
