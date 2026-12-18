# Where the time went on an M5 MacBook Air

Across six paired runs of the same 15-minute recording, FluidAudio took **8.59 seconds longer on average**. Of that difference, **8.09 seconds** came from decoding including cross-attention K/V and setup, **0.49 seconds** from word alignment and **0.02 seconds** from encoding. The remaining work was about **0.01 seconds faster** in FluidAudio.

These are the original instrumented M5 Air measurements behind [Chart 1 in the study](https://whispernotes.app/research/cohere-transcribe-2-nano-core-ml). The [eight-pair comparison](../../NOTES.md#fluidaudio-v5-paired-measurements) ran separately. Times here describe one Mac and one workload. The trace measures elapsed time and cannot establish a hardware bottleneck.

## Six rounds in seconds

The first two columns of times are whole-process sums over 33 timed window calls. Differences are **FluidAudio minus Whisper Notes** within each round. Positive values mean FluidAudio took longer. The mean uses unrounded measurements.

| Round | Whisper Notes | FluidAudio | Δ Encoder | Δ Decoder incl. K/V | Δ Alignment | Δ Other | Δ Total |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 11.309 | 19.786 | +0.016 | +7.999 | +0.479 | -0.017 | +8.477 |
| 2 | 11.242 | 19.759 | +0.015 | +8.033 | +0.481 | -0.011 | +8.517 |
| 3 | 11.165 | 19.790 | +0.012 | +8.125 | +0.497 | -0.009 | +8.625 |
| 4 | 11.187 | 19.867 | +0.022 | +8.168 | +0.500 | -0.010 | +8.680 |
| 5 | 11.217 | 19.770 | +0.011 | +8.054 | +0.498 | -0.011 | +8.553 |
| 6 | 11.181 | 19.882 | +0.041 | +8.162 | +0.506 | -0.009 | +8.701 |
| **Mean** | **11.217** | **19.809** | **+0.020** | **+8.090** | **+0.493** | **-0.011** | **+8.592** |

## Recompute

[windows.csv](windows.csv) contains 396 timing rows. Download it alongside [recompute.py](recompute.py) and run the following command in that directory. Python 3.10 or later is sufficient. No model, network connection or audio is required.

```bash
python3 -ISB recompute.py
```

The script verifies the CSV checksum and window coverage, sums each host’s intervals, then computes paired differences and their means. It also reproduces the original Chart 1 decoder medians of **9,204.79 ms** for Whisper Notes and **17,298.14 ms** for FluidAudio. Those medians use the narrower `decoder_ms` interval without `cross_kv_ms` or separate setup. Stage medians can come from different rounds.

## What was measured

- Apple M5 MacBook Air, macOS 27.0, native arm64. Whisper Notes research host and [FluidAudio e2097ea](https://github.com/FluidInference/FluidAudio/tree/e2097ea7cca9e1457c927d16e3aea97053f0e3b0) with [FluidInference q8](https://huggingface.co/FluidInference/cohere-transcribe-2.0-nano-coreml/tree/1f1364dd1aec55b3daca0e01cb2f1795b7ffa133/q8), stock v5 FP16 decoder. Both arms used verbatim English and word timestamps.
- [Same 33 windows](../../Nano-v5-paired-audit.zip) from 902.945 seconds of LibriSpeech test-clean. Both hosts used a 35-second shape throughout. Timings exclude model loading, the primer, file reads and joining across windows.
- Rounds 1–6 each had three processes. We show the two with timestamps enabled. The third ran the SDK without timestamps. `position` preserves launch order across all three. Each enabled host preceded the other in three rounds. Round 0 and memory profiling runs are excluded.
- Times in the CSV are in **milliseconds**. `window` ranges from 0 to 32. Add `cross_kv_ms`, `decoder_setup_ms` and `decoder_ms` for the broad decoder interval. Setup is included in the Whisper Notes decoder clock, so its separate setup cell is blank. Alignment includes timestamp heads and postprocessing. Other is the remaining window time, including the frontend.
- The [current runner](../#see-where-the-time-goes) adds optional stage timers to the public example and reads the SDK’s built-in clocks. Both studies group cross-K/V with decoding. The historical trace includes some hidden-state preparation in cross-K/V and detokenization in the Whisper Notes decoder. The current runner puts that preparation in encoding, detokenization in other, and keeps SDK request planning and joining in the outer clock. Compare within a study.

LibriSpeech by V. Panayotov, G. Chen, D. Povey and S. Khudanpur is distributed by [OpenSLR](https://www.openslr.org/12/) under CC BY 4.0. Only elapsed times and experimental indices are included here.
