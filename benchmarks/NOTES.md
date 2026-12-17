# Nano benchmark studies

[Runtime results and trade-offs](apple-silicon/Runtime.md) include both device profiles. The [Apple silicon follow-up](apple-silicon/) compares two native Swift implementations of Nano, a combined host and new decoder graphs. It includes fresh transfer checks and component tests. The earlier SDK measurements below have a separate protocol and data.

# FluidAudio v5 paired measurements

[Nano-v5-paired-audit.zip](Nano-v5-paired-audit.zip) · [SHA-256](Nano-v5-paired-audit.zip.sha256) · [Plan digests for the older SDK study](plan-digests.csv)

This supplement compares our conversion with [FluidAudio e2097ea](https://github.com/FluidInference/FluidAudio/tree/e2097ea7cca9e1457c927d16e3aea97053f0e3b0) and [q8 1f1364dd](https://huggingface.co/FluidInference/cohere-transcribe-2.0-nano-coreml/tree/1f1364dd1aec55b3daca0e01cb2f1795b7ffa133/q8). The SDK used the v5 decoder, cross-attention K/V and word timestamps. Both implementations used a specified language and verbatim mode. The SDK additionally computes normalized alignment confidence.

[Run the 15-minute comparison on your Mac](mac-pair/). The runner rebuilds the 33 windows from LibriSpeech and times both implementations with the stock v5 decoder on the SDK side.

## Recompute

Check the ZIP with `shasum -a 256 -c Nano-v5-paired-audit.zip.sha256`. Extract it, change to the directory containing `audit.py` and run `python3.12 -ISB audit.py`. Only the Python standard library is needed. The program recalculates the aggregate statistics, including uncertainty intervals, run-order subsets and the iPhone 15 leave-one-pair-out checks. The inputs are process-level measurement records. These checks cannot independently authenticate the clocks or replay device inference.

| Workload | Ours seconds | SDK seconds | Median paired time reduction | Peak MiB, Ours / SDK |
|---|---:|---:|---:|---:|
| iPhone 12 mini, short | 1.4582 | 6.5209 | 77.65% | 66.17 / 371.35 |
| iPhone 15, short | 1.2722 | 3.0699 | 59.11% | 83.53 / 442.50 |
| MacBook Air M5, short | 0.8340 | 1.8813 | 55.59% | 100.87 / 533.49 |
| MacBook Air M5, long | 11.2171 | 19.8501 | 43.42% | 125.77 / 653.22 |

Each row has eight pairs on one physical unit. Time and peak columns are separate medians. Compute the reduction within each pair before taking its median. Direct times exclude model load, the warm-up and file I/O. Short is the sum of eight FLEURS requests covering 80.22 seconds. Long is the sum of 33 fixed windows from 902.945 seconds of concatenated LibriSpeech test-clean speech, excluding window creation and stitching. The SDK automatic long-file route has its own unpaired table. See the archive README for the different host clock boundaries and controls.

The physical footprint peak covers the entire process, including load and the other requests in that process. Short runs also included previews and final passes. It describes this configuration **with word timestamps enabled**. It cannot isolate any single component or measure device-wide memory.

These timings do not establish identical output, improved accuracy, or faster first use. On iPhone 15 the model-load-plus-first-inference estimate changed from +4.72% to −2.00% when omitting the pair that spanned a USB interruption. Both constituent processes completed, and all eight pairs remain in the primary table. Short direct savings on the same device remained between 59.01% and 59.22% across all single-pair omissions.

## iPhone 12 mini and FluidAudio #1265

The two estimates in [FluidAudio #1265](https://github.com/FluidInference/FluidAudio/issues/1265) come from separate eight-pair studies on the same iPhone 12 mini. Each pair compares elapsed time summed over eight loaded, direct FLEURS requests (80.22 s of audio) with word timestamps enabled. Each study used four v4-first and four v5-first pairs. Both saw longer v5 times in all eight pairs.

| Comparison | Archive | Field | v4 median | v5 median | Paired increase |
|---|---|---|---:|---:|---:|
| Separate installs | [fluid-sdk-a14.zip](fluid-sdk-a14.zip) | `direct_s` | 4.0015 s | 6.5216 s | 61.91% |
| Two routes in one binary | [route-evidence.zip](route-evidence.zip) | `clean wall_s` | 4.0213 s | 6.4262 s | 60.04% |

Here positive means **longer with v5**. Calculate `100 × (v5 seconds / v4 seconds − 1)` for each pair and take the median. The time columns are independent medians. Dividing them gives a different statistic. The main table above reports savings against the SDK and uses a different sign convention.

1. Separate installs pair SDK `21da845` with q8 `98f452ae` and SDK `e2097ea` with q8 `1f1364dd`. Both the SDK and assets changed. The verifier also checks token counts, text digests and word-time digests for 416 matched requests including primers, previews and live finals. Only direct calls contribute to the primary time. `replicate.py` prints three decimal places (+61.915%). Round `metrics.json` → `direct_s.v5_percent` (61.914999279…) directly to two decimals to obtain 61.91%.
2. The second study uses SDK `e2097ea` and common q8 `1f1364dd` assets. The fallback route uses the v4 decoder from `98f452ae` without the cross projection. Use the clean pass for elapsed time. The instrumented probe pass is a separate diagnostic. `recheck.py` prints the paired increase in the `clean wall_s` row (60.037%).

From `benchmarks/`, check the two digests and extract into fresh directories. The scripts use Python 3.12 and its standard library.

```sh
(
  set -eu
  shasum -a 256 -c fluid-sdk-a14.zip.sha256 route-evidence.zip.sha256
  dest=$(mktemp -d "${TMPDIR:-/tmp}/nano-audit.XXXXXXXX")
  printf 'Extracted files in %s\n' "$dest"
  unzip -q fluid-sdk-a14.zip -d "$dest"
  unzip -q route-evidence.zip -d "$dest"
  cd "$dest/fluid-sdk-a14"
  shasum -a 256 -c SHA256SUMS
  python3.12 -ISB replicate.py
  python3.12 -ISB -c 'import json; print(round(json.load(open("metrics.json"))["direct_s"]["v5_percent"], 2))'
  cd "$dest/route-evidence"
  shasum -a 256 -c SHA256SUMS
  python3.12 -ISB recheck.py
)
```

Python 3.11 reproduced `recomputed.txt` byte for byte. In our Python 3.12 check, the v4 `probe prediction_cpu_s` median displayed as 0.161569 s instead of 0.161568 s because the floating-point sum rounds differently. All other printed values, including the clean wall-time result, matched.

The later [three-way follow-up](Nano-v5-A14-audit.zip) includes v5 INT8 and uses its own measurements. Keep its results separate from both estimates above. These studies cannot isolate the effect of the chip from the OS, the individual handset or other differences between devices. See the [repository instructions](../README.md#how-to-verify) for the other device audits, fixed-input replay and decoder quality checks.

## Distinguish the earlier studies

* `Nano-Benchmark-20261213.zip` covers eight implementations including an earlier FluidInference adapter. This packaging revision omits the third-party repository index. The four recorded PyTorch control entries share the same two original source files. The preparer can reconstruct their required check record offline from the ten local model files at the pinned revision. Their hashes must match the historical aggregate digest. Report labels and their checksums have been updated. The numerical tables, samples, scores and verification programs retain their original data. Historical identifiers remain in frozen records and program output.
* `Nano-SDK-Confirmation-20261213.zip` covers the older SDK v4 revision. Its [plan digests](plan-digests.csv) distinguish the five original Chinese plans from their English translations. Paths are relative to the SDK confirmation directory. These digests identify content, with no independent attestation of when each plan was first written. They do not apply to v5.
* The 544-clip accuracy check is a **regression set**. It contains 520 FLEURS clips across 13 languages and 24 LibriSpeech test-other clips. In the nested broad archive, filter `data/selection.csv` to `corpus=fleurs`. The `historical` field marks 519 of these 520 as overlapping an earlier 2,190-clip evaluation. The count is reproducible from the frozen flags. Rebuilding the flags independently would require the earlier set. No accuracy comparison between v5 and our conversion on 544 clips follows from this supplement.

[FLEURS](https://huggingface.co/datasets/google/fleurs) is credited to Google and [LibriSpeech](https://www.openslr.org/12/) to V. Panayotov, G. Chen, D. Povey and S. Khudanpur under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Retain the separate code, model and third-party notices with the corresponding artifacts.
