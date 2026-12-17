# Run the 15-minute Nano comparison on a Mac

This is the runner for the [MacBook Air M5 long-audio row](../NOTES.md#fluidaudio-v5-paired-measurements). It gives Whisper Notes and FluidAudio the same 33 English speech windows, in the same order, with word timestamps enabled. You can run one pair to check your setup or eight pairs to measure the difference on your Mac.

The comparison uses the **stock FluidInference q8 package** with its FP16 v5 decoder. The [INT8 decoder experiment](../../experiments/v5-int8) has separate weights and controls.

## What you need

Use an Apple silicon Mac with macOS 15 or later, Xcode with Swift 6.2 or later, Git, Python 3.12 and the FLAC command-line decoder. Setup needs internet access. The two timed programs run offline. Allow several GB for the downloads, builds and caches.

Download and unpack these three inputs. The path names below refer to directories.

| Variable | Directory |
| --- | --- |
| `LIBRI` | [OpenSLR LibriSpeech test-clean](https://www.openslr.org/12/) → `LibriSpeech/test-clean` containing the speaker folders |
| `WN_MODEL` | [Whisper Notes Nano](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml/resolve/212777cb7025541cf20a715c95cfd022e6ad11d1/cohere-transcribe-2-nano-coreml.zip) → `cohere-transcribe-2-nano-coreml/model` containing `CohereEncoder.mlpackage` |
| `Q8` | [FluidInference q8 at 1f1364dd](https://huggingface.co/FluidInference/cohere-transcribe-2.0-nano-coreml/tree/1f1364dd1aec55b3daca0e01cb2f1795b7ffa133/q8) → the complete `q8` directory, including files inside each `.mlmodelc` |

The Whisper Notes ZIP has SHA-256 `978146f4df1c52f6ea76775f37abbeb07a6067a3c899604d73b495ec64ad60cd`. Setup checks the model files directly against [assets.json](assets.json).

## Build once

Start in a fresh directory. Set the three paths to your local inputs. The work directory must be new.

```bash
git clone --depth 1 https://github.com/WhisperNotesHQ/cohere-transcribe-2-nano-coreml.git nano
cd nano/benchmarks/mac-pair

LIBRI="/path/to/LibriSpeech/test-clean"
WN_MODEL="/path/to/cohere-transcribe-2-nano-coreml/model"
Q8="/path/to/q8"
work="$PWD/../../../nano-run"

bash setup.sh "$LIBRI" "$WN_MODEL" "$Q8" "$work"
```

[setup.sh](setup.sh) checks the runner and the [public example](../../example) against their manifests. It rebuilds the audio from the [published schedule](../Nano-v5-paired-audit.zip), verifies every WAV, fetches [FluidAudio e2097ea](https://github.com/FluidInference/FluidAudio/tree/e2097ea7cca9e1457c927d16e3aea97053f0e3b0) and checks its Git tree before building both hosts. The Swift package uses the stock SDK through its public API.

## Run one pair

Keep the same shell open and wait for the Mac to cool down. Use a new output folder for each run.

```bash
python3.12 -ISB paired.py --audio "$work/audio" --model "$WN_MODEL" \
  --wn "$work/wn-build" --q8 "$Q8" --sdk "$work/SDKProbe/.build/release/SDKProbe" \
  --output "$work/smoke" --pairs 1
```

One pair checks the build, inputs, decoder variant, completion and word timestamps. Use the next command for a measurement.

## Run eight pairs

```bash
python3.12 -ISB paired.py --audio "$work/audio" --model "$WN_MODEL" \
  --wn "$work/wn-build" --q8 "$Q8" --sdk "$work/SDKProbe/.build/release/SDKProbe" \
  --output "$work/eight" --pairs 8
```

Read `$work/eight/summary.json`. The first two times are medians, in seconds, for each implementation. The percentage is the median of `100 × (1 − WN / SDK)` calculated **within each pair**. A positive value means Whisper Notes used less time. Individual sums are in `pairs.json`. Each process also writes local logs with transcripts and paths. Share the summary, hardware, OS and compiler versions if you want to compare results. Keep the raw logs local.

## What the clock measures

- [prepare.py](prepare.py) joins 184 LibriSpeech clips into 902.945 seconds of audio. The 33 fixed windows span 25.0–29.9 seconds each. Both implementations use a 35-second encoder shape on every timed window.
- Each process loads its models once, transcribes a separate 10.91-second warm-up, then processes the 33 windows sequentially. The sum excludes launch, loading, file reads, warm-up, splitting and cross-window stitching.
- The Whisper Notes timer starts after prompt creation. The SDK timer includes prompt handling, planning, copying and joining within each request. The SDK also computes normalized alignment confidence. The paired audit includes a secondary clock that omits the outer planning and joining.
- Each pair starts two fresh processes. Whisper Notes goes first in pairs 1, 4, 6 and 7. Caches may persist. This compact runner omits the original study’s preliminary short suite and environment sampling.
- This measures the original fixed-window hosts. Results do not describe automatic long-file chunking, the newer batched runtime, a decoder-only trace or accuracy on other speech.

## Credits

LibriSpeech is by V. Panayotov, G. Chen, D. Povey and S. Khudanpur, distributed by OpenSLR under CC BY 4.0. The runner contains no recordings, transcripts, model weights or executables. See [LICENSE](../../LICENSE) and [NOTICE](../../NOTICE). The external models and SDK retain their own licences.
