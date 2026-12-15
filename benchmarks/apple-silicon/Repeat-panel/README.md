# Six Core ML implementations, second session

We repeated the [first session](../Six-way/) with a different balanced order. We ran the same eight recordings in the same order with word timestamps enabled. Each process loaded one implementation, transcribed the 80.22 seconds of audio once, then transcribed them again. The same six paths ran on each device. We kept the early FluidInference v4 conversion in its own adapter, separate from FluidAudio SDK measurements.

Each timing column gives the median of 12 fresh processes after preparing system caches. The first pass includes model setup. The second pass is the sum of eight repeat calls. A positive paired result means V2 took less time. Peak is the process high-water mark across setup and both passes. Each device represents one physical unit.

## M5 MacBook Air

| Implementation | Load + first clip | Load + first pass | Second pass | Peak | V2 time saved on repeat | V2 wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Whisper Notes V1 | 0.317 s | 1.157 s | 0.902 s | 100.9 MiB | +17.73% | 12/12 |
| Whisper Notes V2 | 0.427 s | 1.359 s | 0.732 s | 109.9 MiB | — | — |
| typealias INT8 | 1.726 s | 2.663 s | 1.129 s | 175.4 MiB | +35.71% | 12/12 |
| FluidVoice-Labs 8-bit | 0.395 s | 1.722 s | 1.494 s | 106.5 MiB | +49.94% | 12/12 |
| FluidInference v4 (adapter) | 0.383 s | 2.252 s | 2.462 s | 193.5 MiB | +70.08% | 12/12 |
| SYMPHONICS | 0.379 s | 1.964 s | 1.814 s | 184.4 MiB | +59.10% | 12/12 |

V2 and V1 differed on 0/96 repeat texts and 0/96 sets of word intervals. The denominator counts eight clips repeated in twelve blocks. Across all six implementations the checks flagged 0 first-pass and 0 repeat-pass observations. See [per-clip checks](clips.csv) for the flag types.

## iPhone 12 mini

| Implementation | Load + first clip | Load + first pass | Second pass | Peak | V2 time saved on repeat | V2 wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Whisper Notes V1 | 1.241 s | 2.717 s | 1.587 s | 67.3 MiB | +22.42% | 12/12 |
| Whisper Notes V2 | 1.875 s | 3.630 s | 1.231 s | 66.7 MiB | — | — |
| typealias INT8 | 4.683 s | 6.525 s | 1.916 s | 123.9 MiB | +35.64% | 12/12 |
| FluidVoice-Labs 8-bit | 1.095 s | 3.190 s | 2.363 s | 79.3 MiB | +47.87% | 12/12 |
| FluidInference v4 (adapter) | 1.192 s | 4.485 s | 3.496 s | 261.7 MiB | +64.79% | 12/12 |
| SYMPHONICS | 1.265 s | 3.700 s | 2.660 s | 134.8 MiB | +53.68% | 12/12 |

V2 and V1 differed on 0/96 repeat texts and 0/96 sets of word intervals. The denominator counts eight clips repeated in twelve blocks. Across all six implementations the checks flagged 0 first-pass and 0 repeat-pass observations. See [per-clip checks](clips.csv) for the flag types.

## What can be compared

This comparison includes the Swift or adapter code around each model. The repeat time includes feature extraction, recognition, text assembly and word timing. Audio reading, result hashing and gaps between items are excluded. System caches were already present. Do not interpret the load columns as first installation or clean compilation.

Compute the time saved in each matched block before taking the median. A ratio of separate column medians can differ. The [paired data](paired.csv) include each block and both run orders. We make no statistical claim about all hardware, other model revisions, energy use or transcription accuracy. This set has four languages. See the separate [14-language test](../Runtime.md) for changes in text and word timing and the separate long recording for multi-window scheduling.

## Audit and scope

Run `python3 -ISB recheck.py` from this directory to regenerate the table and verify each CSV against the events, schedules and environmental samples. This uses the Python standard library. The [protocol](PLAN.md), [version and replay notes](METHOD.md), [pins](fixed.json), [adapter inventory](adapters.json), [attempts](attempts.jsonl), [events](events.jsonl) and [Mac samples](environment.jsonl) document the measurements. [Preparation](preparation.csv) includes just the completed warm-up block for each device and is excluded from the scored tables. The [summary](summary.csv) contains absolute ranges, the [process table](runs.csv) contains all accepted records and the [clip table](clips.csv) contains output hashes, timing and flags.
