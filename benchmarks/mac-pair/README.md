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

## See where the time goes

[See the six original M5 Air rounds and recompute the breakdown](air-m5/). This was a separate profiling study with 33 windows per host and round.

If you already built the runner, update your checkout and go back to `benchmarks/mac-pair`. Keep your existing `work`, `WN_MODEL` and `Q8` paths. You can reuse the audio, models and SDKProbe. Build the additional Whisper Notes executable once, then run the same command with **`--stages`** and a fresh output directory.

```bash
bash build-stages.sh "$work/wn-build"

python3.12 -ISB paired.py --audio "$work/audio" --model "$WN_MODEL" \
  --wn "$work/wn-build" --q8 "$Q8" --sdk "$work/SDKProbe/.build/release/SDKProbe" \
  --output "$work/eight-stages" --pairs 8 --stages
```

Start with **`stages.mean_s.sdk_minus_wn`** in `summary.json`. Positive seconds mean FluidAudio took longer. Each row of `pairs.json` sums 33 warm requests per host. We subtract within each pair, then average the differences. The four components add up to the mean gap, up to rounding.

| Field | Wall time included |
| --- | --- |
| `encoder` | Encoder input preparation after mel extraction, encoder prediction and preparing the hidden states for projection |
| `decoder` | Cross-attention K/V projection, cache setup, prompt processing in the decoder and generation through the last step |
| `alignment` | Word timestamp processing, including the timing head and postprocessing |
| `other` | Outer request time minus those three stages. Includes mel extraction, detokenization and host overhead |
| `total` | Original request timer, with model load, audio reads and the primer excluded |

`stages.median_s` reports per-host medians and the median of each paired difference. These medians can come from different pairs and need not add up. The top-level medians and paired percentage use the original calculation. Token counts help check how much each decoder generated.

[build-stages.sh](build-stages.sh) applies [four extra clock reads](stages.patch) to a temporary copy of the verified example and creates `bench-stages` alongside `bench`. Without `--stages` the original executable still runs. The stock SDK already reports these stages in [CoherePipeline](https://github.com/FluidInference/FluidAudio/blob/e2097ea7cca9e1457c927d16e3aea97053f0e3b0/Sources/FluidAudio/ASR/Cohere/CoherePipeline.swift#L1037-L1117). Both sides count cross-K/V in decoder time. The clocks cover host work and device waits, so they cannot isolate hardware execution. For single windows, see `encoder_s`, `decoder_s` and `timing_s` in Whisper Notes `item` and SDK `window` events. Share only `summary.json` for the breakdown.

### Inspect an existing SDK run

For a quick look at one existing set of SDK logs, use the original audio directory and point the glob at one run. No build or inference is needed.

```bash
python3.12 -ISB paired.py --audio "$work/audio" --sdk-events "$work"/eight/??-sdk/events.jsonl
```

This reads only SDK events and checks the schedule. It cannot verify the original model bytes. Keep different decoder variants in separate runs. Previous Whisper Notes logs contain only totals, so a paired breakdown requires a fresh run with `--stages`.

## What the clock measures

- [prepare.py](prepare.py) joins 184 LibriSpeech clips into 902.945 seconds of audio. The 33 fixed windows span 25.0–29.9 seconds each. Both implementations use a 35-second encoder shape on every timed window.
- Each process loads its models once, transcribes a separate 10.91-second warm-up, then processes the 33 windows sequentially. The sum excludes launch, loading, file reads, warm-up, splitting and cross-window stitching.
- The Whisper Notes timer starts after prompt creation. The SDK timer includes prompt handling, planning, copying and joining within each request. The SDK also computes normalized alignment confidence. The paired audit includes a secondary clock that omits the outer planning and joining.
- Each pair starts two fresh processes. Whisper Notes goes first in pairs 1, 4, 6 and 7. Caches may persist. This compact runner omits the original study’s preliminary short suite and environment sampling.
- This measures the original fixed-window hosts. Results do not describe automatic long-file chunking, the newer batched runtime, a decoder-only trace or accuracy on other speech.

## Credits

LibriSpeech is by V. Panayotov, G. Chen, D. Povey and S. Khudanpur, distributed by OpenSLR under CC BY 4.0. The runner contains no recordings, transcripts, model weights or executables. See [LICENSE](../../LICENSE) and [NOTICE](../../NOTICE). The external models and SDK retain their own licences.
