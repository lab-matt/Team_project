# Swift engine spike (FluidAudio): validation results

Run on 2026-12-22 on an Apple M1 Pro (32 GB memory) with macOS 27.2, using FluidAudio 0.18.8 and the `transcriber-bench` CLI in `TranscriberApp/`. Rerun with:

```bash
swift build -c release --package-path TranscriberApp --product transcriber-bench
./TranscriberApp/.build/release/transcriber-bench 02_validation/<clip>.wav --model nano|full --speakers [--diarizer pyannote|sortformer|lseend]
```

## Transcription: Cohere Transcribe 2 Nano (Core ML, INT8 encoder on the Neural Engine)

| Clip | Audio length | Transcribe time | Speed | Result |
|---|---:|---:|---:|---|
| two_person_conversation_with_background | 12.3 s | 3.04 s (first run) | 4.1× real time | All 7 reference turns, in order, with no invented speech |
| man_woman | 35.1 s | 2.17 s | 16.2× real time | Correct |
| john_venn | 23.5 s | 0.69 s | 34.1× real time | Correct |

- First-time Nano download: 51.6 s. Model load: 25.7 s the first time (Core ML compile); cached loads are faster.
- Peak memory, including diarization: 477 MB.
- Verbatim mode keeps disfluencies, for example "have you been, have you been playing" and "I think about 10 years". The reference file has the cleaned-up wording.

## Speaker identification

| Diarizer | Background fixture (2 speakers) | john_venn (2 speakers) | man_woman (2 speakers) |
|---|---|---|---|
| pyannote community-1 (offline, default) | Fail: 1 speaker | Fail: 1 speaker | Pass: every turn attributed correctly |
| Sortformer | Fail: every segment labeled S1 | Mostly plausible | First turns correct, but reports 4 speakers |
| LS-EEND | Fail | Fail | Fail |
| **NVIDIA Nemotron 3 (fast32), now the default** | **Pass: S1/S2 alternate exactly as in the reference** | Plausible; the last segment gets a stray third label | Pass |

Nemotron 3 took 0.4–0.6 s per clip once cached; the first run includes the model download.

- With pyannote, changing the clustering settings (threshold, minimum segment length, forcing 2 speakers) did not help. The segmentation stage merges sub-second turns between similar voices before clustering ever runs.
- The previous Python pyannote path also failed the background fixture: every turn got the same label. Senko reportedly passed it.
- The app now defaults to Nemotron 3. The pyannote settings (0.3 s minimum segment, 0.05 active ratio, exclusive segments) apply only when pyannote is selected.
- Fallback if Nemotron 3 stumbles on long or many-speaker audio: embed each ASR segment with CAM++ and cluster the embeddings (the Senko approach).

## Cohere Transcribe 2 (2 billion parameters)

Core ML, FP16 encoder on the Neural Engine, transcription only:

| Clip | Transcribe time | Speed | Peak memory | Result |
|---|---:|---:|---:|---|
| two_person_conversation_with_background | 2.84 s | 4.3× real time | 7,715 MB (first run) | Same 7 turns as the Nano |
| man_woman | 6.33 s | 5.5× real time (Nano: 16.2×) | 4,202 MB | Same as the Nano; adds fillers ("Uh,", "Um,") and capitalizes proper nouns |

- First-time download: 128.4 s for about 3.7 GB. Model load: 16.5 s the first time, 0.4 s when cached.
- Takeaway: keep the Nano as the default and offer the 2B as a "most accurate" option. On this Mac it is about 3× slower and needs roughly 4–8 GB of memory versus under 0.5 GB for the Nano. On these short English clips its accuracy gain doesn't show.
