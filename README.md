# Cohere Transcribe 2 Nano, Core ML conversion by Whisper Notes

An open Core ML conversion of [Cohere Transcribe 2 Nano](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano) for iPhone and Mac: the published weights, no retraining, word timestamps included.

On the same audio it took less time and less peak memory than every public Core ML conversion we tested, and on an M5 MacBook Air it is 6.3× faster than the official PyTorch checkpoint on the GPU.

![Column chart. Cohere Transcribe 2 Nano on an M5 MacBook Air: seconds for 8 clips, 80 s of speech, model loaded, word timestamps on. Official PyTorch on the CPU 8.608; official PyTorch on the GPU 5.393; FluidInference, an earlier build in our adapter and not the FluidAudio SDK, 2.217; SYMPHONICS 1.883; FluidVoice-Labs 1.475; ours 0.860.](assets/m5-macbook-air.png)

Medians of 16 rounds. Official PyTorch ran on the CPU in FP32 and on the Apple GPU in BF16 (5.393 ÷ 0.860 = 6.3×). FluidVoice-Labs is its [8-bit conversion](https://huggingface.co/FluidVoice-Labs/cohere-transcribe-2.0-nano-coreml-8bit/tree/50e66994fb31ee6d32d3945ccde0690ecbdcb14f), FluidInference its earlier [q8 build](https://huggingface.co/FluidInference/cohere-transcribe-2.0-nano-coreml/tree/98f452ae43451bd13c66d9a9ef697f439c5e8a61/q8) with decoder v4.

- **Time:** the 8 test clips (80 s of speech) take 0.86 s on an M5 MacBook Air, 1.27 s on an iPhone 15 and 1.49 s on an iPhone 12 mini, with the model loaded.
- **Memory:** 66 to 100 MiB at peak in those runs, with word timestamps on. Official PyTorch peaked at 2,637.1 MiB on the CPU and 3,106.8 MiB on the GPU.
- **Accuracy:** equal edits to the FluidAudio SDK (decoder v4) on 535 of 544 regression clips, fewer on 6 and more on 3.
- **Package:** 17 model files, 519 MB. Apache 2.0.

This repository has the conversion source, a runnable Mac example and the benchmark data.

- Write-up, with method and all charts: [whispernotes.app/research/cohere-transcribe-2-nano-core-ml](https://whispernotes.app/research/cohere-transcribe-2-nano-core-ml)
- Model files and model card: [huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml)
- Licence: our code and converted weights are Apache 2.0, and so is Cohere's model. The test datasets are CC BY 4.0 and are not included.

![Bar chart. Cohere Transcribe 2 Nano on an iPhone 12 mini: 8 clips, 80 s of speech, model loaded, word timestamps on. Seconds and peak memory: ours 1.494 s and 66.2 MiB; FluidVoice-Labs 2.043 s and 86.9 MiB; SYMPHONICS 2.672 s and 143.6 MiB; FluidInference, an earlier build in our adapter and not the FluidAudio SDK, 3.545 s and 260.6 MiB.](assets/iphone-12-mini.png)

The same 8 clips and the same conversions on an iPhone 12 mini, medians of four rounds in the same eight-way study. Peak memory covers the whole process.

Against the closest, FluidVoice-Labs' conversion, ours took 27.25% less time on the iPhone 12 mini, 19.52% on the iPhone 15 and 39.81% on the M5 MacBook Air.

## Against the FluidAudio SDK

Complete pipelines through the public API of [FluidAudio](https://github.com/FluidInference/FluidAudio), FluidInference's open Swift SDK, from audio to text and word timestamps.

| Workload | Seconds, ours | Seconds, SDK | Less time, % | Peak MiB, ours | Peak MiB, SDK |
|---|---:|---:|---:|---:|---:|
| iPhone 12 mini, 8 clips | **1.4582** | 6.5209 | 77.65 | **66.17** | 371.35 |
| iPhone 15, 8 clips | **1.2722** | 3.0699 | 59.11 | **83.53** | 442.50 |
| M5 MacBook Air, 8 clips | **0.8340** | 1.8813 | 55.59 | **100.87** | 533.49 |
| M5 MacBook Air, 15-minute recording | **11.2171** | 19.8501 | 43.42 | **125.77** | 653.22 |

Model loaded, word timestamps on. SDK is FluidAudio with its [Nano q8 conversion](https://huggingface.co/FluidInference/cohere-transcribe-2.0-nano-coreml/tree/1f1364dd1aec55b3daca0e01cb2f1795b7ffa133/q8), decoder v5. Ours took less time in 8 of 8 pairs on every row. "Less time" is the median of the per-pair savings, and seconds are separate medians. Peak memory covers the whole process. The 15-minute recording is 33 pre-cut windows summed. This is a separate study from the charts above, so don't compare across them.

On the iPhone 12 mini, FluidAudio's decoder v5 is slower than its v4 (6.5216 s against 4.0015 s in a separate retest), so part of the 77.65% is that change. Reported as [FluidAudio #1265](https://github.com/FluidInference/FluidAudio/issues/1265).

## Quick start

| Path | Contents |
|---|---|
| `conversion/` | Python that exports the four Core ML packages from the official checkpoint at revision [`bb5db01`](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano/tree/bb5db01cc62986c11ea68c7e141ca95a262cc35b). |
| `example/` | Swift host for Apple Silicon Macs: audio front end, windowing, decoding and word timestamps. |
| `benchmarks/` | 11 benchmark archives with timing tables and recheck scripts. No audio. |
| `experiments/v5-int8/` | Recipe for two optional INT8 variants of the FluidInference v5 decoder. |

Model weights are not in this repository. Download `cohere-transcribe-2-nano-coreml.zip` from [Hugging Face](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml), unzip it and put its `model/` folder in the parent directory of this checkout as `verified/`. Then build the Mac example on an Apple Silicon Mac with macOS 15 or later, Xcode and CPython 3.12:

```sh
cd example
python3.12 -ISB inputs.py check
bash build.sh ../../verified ../../compiled
```

`build.sh` takes a folder with the 17 model files (the `model/` folder of `cohere-transcribe-2-nano-coreml.zip`, or the output of the conversion) and a new build folder. It compiles the four `.mlpackage` files with `coremlcompiler` and builds `bench` with `swiftc` (Swift 5 language mode, arm64 macOS 15 target, `-O`, whole-module optimization). `example/README.md` describes how to prepare the public test audio, run one process per job and audit the results.

The full file list is under [What's in this repository](#whats-in-this-repository). To check every file first, see [How to verify](#how-to-verify).

## Where the time goes

On the M5 MacBook Air the 8 clips took the FluidAudio SDK 1,863.78 ms and ours 836.99 ms in a separate stage study. The decoder is most of the difference: 1,316.88 ms against 643.54 ms.

![Stacked bar chart. Where the time goes for Cohere Transcribe 2 Nano on an M5 MacBook Air: 8 clips, 80 s of speech, model loaded, word timestamps on. FluidAudio SDK 1,863.78 ms in total, ours 836.99 ms. By stage, SDK to ours: encoder 360.40 to 137.68 ms; decoder 1,316.88 to 643.54 ms; word-timing heads 155.30 to 33.74 ms; other 27.27 to 13.50 ms.](assets/where-the-time-goes.png)

Stage medians. Each segment is a separate median, so the segments add up to 0.2% and 1.0% less than the measured totals. Other is cross-attention K/V plus setup and post-processing. Stage times show where the time goes, not why.

### What we changed

Each change was measured against its own control, on the M5 MacBook Air with the 8 clips unless noted. Effects measured one at a time cannot be added up.

- **Shortest input shape.** One set of encoder weights accepts 5, 15 and 35 s inputs, and the host picks the shortest that fits. That took 11.78% less time and lowered peak memory by 15.29% compared with always using the largest, with identical output.
- **Word timing over the transcript's labels only.** Aligning a known transcript needs only the scores of its own labels plus blank. Computing only those rows lowered peak memory by 44.42% with identical output. Time changed little (4.08% less).
- **Prompt in one call.** The six prompt tokens go through the decoder in one call instead of six. That took 15.77% less time, raised peak memory by 14.55% and changed the letter case of one clip in all eight rounds.
- **Decoder weights stored as INT8.** FluidAudio's q8 bundle keeps its decoder matrices in FP16; ours stores them as INT8. Making that one change in FluidAudio's own v5 decoder took 30.32% less time on the M5 MacBook Air and 4.46% less on the iPhone 12 mini (real calls inside the SDK), with a small, variable effect on the iPhone 15. That variant, not this conversion, changed 10 of 544 transcripts on a regression set. So this is the strongest explanation on the Mac only ([numbers below](#experiments-inside-fluidaudio)), and we have yet to isolate what accounts for the gap on either phone.
- **Encoder weights stored as INT8.** A smaller file, no clear speed change.

Prior art: FluidVoice-Labs' conversion already shares weights across 5, 15 and 35 s inputs and returns one-position cache updates; FluidAudio v5, FluidVoice-Labs and SYMPHONICS compute cross-attention K/V once per window; FluidInference stores its encoder as per-output-channel INT8.

## Costs and limits

- **Slower loading.** Loading the model alone took longer for ours on every main workload. First recorded load plus first inference: 21.62 s against the SDK's 15.49 s on the M5 MacBook Air, 52.31 against 32.66 s on the iPhone 12 mini, 35.61 against 30.86 s on the iPhone 15 (one observation each).
- **No consistent startup advantage on the phones.** Load plus first inference took less time for ours in 8 of 8 short pairs on the M5 MacBook Air, in 4 of 8 on the iPhone 15, and on the iPhone 12 mini the sign changed with launch order.
- **Output close to the SDK's, not identical.** On the 15-minute recording the text differed on 9 of 33 windows.
- **Accuracy is a regression check, not a held-out test.** On 544 clips in 13 languages, ours had equal edits to the earlier v4 SDK on 535, fewer on 6 and more on 3. It was not rerun against v5.
- **Two small regressions in Italian.** On two earlier sets ours had 2 and 4 more edits than FluidVoice-Labs' conversion and the official checkpoint. A later set of 120 recordings tied.
- **Memory was compared with word timestamps on.** With them off, the SDK's peak on the M5 MacBook Air fell to 78.81 MiB in a separate stage study. Ours was not measured that way.
- **No alignment confidence.** The SDK also computes a normalized alignment confidence. This conversion does not.
- **Scope.** One device per model. Read speech only (FLEURS, LibriSpeech). No power, battery or long-session thermal tests.

---

## Details

The rest of this page is the full record: [benchmark notes](#benchmark-notes) · [experiments inside FluidAudio](#experiments-inside-fluidaudio) · [what's in this repository](#whats-in-this-repository) · [converting the model](#converting-the-model) · [how to verify](#how-to-verify) · [limits](#limits) · [data and licences](#data-and-licences) · [credits](#license-and-credits)

## Benchmark notes

Short workloads use the same eight FLEURS recordings totaling 80.22 s (English, Chinese, Japanese, Vietnamese). The model was already loaded, with a specified language, verbatim mode and word timestamps enabled. One device of each model; each run in a fresh process. "Less time" is the median of per-pair 100 × (1 − ours ÷ reference); times are separate medians.

**vs FluidAudio SDK, decoder v5**: FluidAudio commit `e2097ea`, FluidInference q8 `1f1364dd`, full Swift package, public API. 8 pairs per workload, order balanced. Data and recompute steps are in [benchmarks/NOTES.md](benchmarks/NOTES.md). The table is [at the top of this page](#against-the-fluidaudio-sdk).

- On the iPhone 12 mini, FluidAudio took 61.91% more time with v5 than with v4 in a [separate-install retest](benchmarks/fluid-sdk-a14.zip) (6.5216 vs 4.0015 s). A [single-binary comparison](benchmarks/route-evidence.zip) measured a 60.04% increase. The choice of SDK baseline affects the 77.65% figure above. The iPhone 15 showed no large, consistent slowdown. The two phones ran different OS versions. Reported as [FluidAudio #1265](https://github.com/FluidInference/FluidAudio/issues/1265).
- Our throughput on prerecorded audio was 55×, 63×, 96× and 80× real time in table order. We divided audio duration by median measured time and rounded down.
- Peak memory covers the whole process and was compared with word timestamps on only. With them off, the SDK's M5 peak fell to 78.81 MiB in a separate stage study; ours was not measured that way.
- The SDK also computes a normalized alignment confidence; this conversion does not.

**Costs**

- The median model load time was longer for our conversion on all four main workloads.
- No consistent startup advantage on the phones. Load plus first inference took less time for ours in 8 of 8 short pairs on the M5 and in 4 of 8 on the iPhone 15. On the iPhone 15 the median paired saving was 4.72%. Omitting the pair that spanned a USB interruption changed this to 2.00% more time. On the iPhone 12 mini the sign changed with launch order.
- First recorded load plus first inference, one observation each: 21.62 s for ours against 15.49 s for the SDK v5 on the M5 MacBook Air, 52.31 against 32.66 s on the iPhone 12 mini, 35.61 against 30.86 s on the iPhone 15. It can include compiling the model; caches were not verified as cleared.
- Across eight repetitions of the 33 pre-cut windows, 72 of 264 transcript comparisons differed from the SDK output.
- Italian: on two earlier sets (40 and 54 recordings), ours had 2 and 4 more edits than FluidVoice-Labs' conversion and the official checkpoint. On 120 new recordings chosen afterwards, all four implementations checked had 2.119% WER; raw transcripts differed.
- Accuracy was compared with the earlier v4 SDK, not v5: ours had fewer edits on 6 of 544 recordings, equal on 535 and more on 3 (Portuguese, Vietnamese); raw transcripts matched on 526.

**Regression set.** Of the 544 clips, 520 came from FLEURS and 24 from LibriSpeech test-other. The selection table flags 519 of the 520 FLEURS clips as also present in an earlier evaluation of 2,190 recordings. Treat this as a regression check. It cannot establish generalization to unseen speech.

**Earlier studies.** Separate runs: don't compare them with the v5 table or divide medians across packages.

- SDK with decoder v4 (FluidAudio `21da845`, q8 `98f452ae`): tables are in `benchmarks/Nano-SDK-Confirmation-20261213.zip`, not repeated here.
- FluidVoice-Labs 8-bit conversion (`50e66994`), eight-way study, same 8 clips and conditions, our own adapters: ours took 39.81% less time on the M5 (15 of 16 rounds), 27.25% on the iPhone 12 mini and 19.52% on the iPhone 15 (4 of 4 rounds each). The FluidInference rows in that package use an earlier adapter, a separate control, not the SDK.
- On a second M5 set of 32 recordings, ours lost one reverse-order run to FluidVoice-Labs' conversion (6.997 vs 6.984 s). A retest in adjacent pairs gave ours 38.15% less time in 16 of 16 pairs. The near-tie remains unexplained. Details in `Nano-SDK-Confirmation-20261213/cross/` and `predecessor/`.

## Experiments inside FluidAudio

**Decoder follow-up.** The [separate INT8 recipe](experiments/v5-int8/README.md) applies to FluidAudio's Nano v5 decoder only. It is not used in the research model download. Inside FluidAudio, model loaded and word timestamps on, the 37-matrix INT8 variant took 30.32% (8 clips) and 32.61% (33 windows) less transcription time on one M5, 4.46% and 5.01% less on the iPhone 12 mini, and had a small, variable effect on one iPhone 15. It changed 10 of 544 transcripts on the M5 regression set. Proposed upstream as an optional decoder asset: [FluidAudio #1267](https://github.com/FluidInference/FluidAudio/issues/1267).

Also upstream: the iPhone 12 mini v5 slowdown ([#1265](https://github.com/FluidInference/FluidAudio/issues/1265)) and a word-alignment patch ([PR #1266](https://github.com/FluidInference/FluidAudio/pull/1266)).

The [fixed-input replay](benchmarks/Nano-decoder-fixed-replay.zip) holds token histories fixed. The INT8 device audits record full SDK calls with free decoding and word alignment. Use the README inside each archive to recompute the tables. Arithmetic checks cannot reproduce a hardware run. The fixed replay documents one excluded launch and a sensitivity check. Device audits report retained blocks. The phone INT8 archives include ledgers of launch outcomes. The iPhone 15 study covers the short workload only and includes a documented restart after a cancellation.

The [anonymous decoder comparisons](experiments/v5-int8/quality-audit/README.md) provide per-example agreement flags and edit counts for 544 labelled clips and agreement flags for 28 fixtures. Recompute the totals with `python3 -ISB experiments/v5-int8/quality-audit/recalculate.py`. These rows cannot verify the original transcriptions or independently score the audio.

The [M5 experiment](benchmarks/Nano-v5-M5-audit.zip) includes the distributed decoder (S), a rebuilt FP16 control (R) and the local INT8 build (Q). The 30.32% and 32.61% figures compare S with Q. Compare R with Q to control for recompilation. The later three-way [iPhone 12 mini](benchmarks/Nano-v5-A14-audit.zip) and [iPhone 15](benchmarks/Nano-v5-A16-audit.zip) audits compare v4, stock v5 and v5 INT8. The two iPhone 12 mini v4/v5 comparisons for #1265 use [separate data](benchmarks/NOTES.md#iphone-12-mini-and-fluidaudio-1265). Comparing results across studies can confound SDK version with device, ordering and session effects. Read elapsed time and memory separately. A within-v5 percentage change does not quantify the fraction of a cross-implementation gap explained by one component.

The [iPhone 15 two-arm study](benchmarks/Nano-v5-A16-warm-audit.zip) adds a separate, unscored warm-up before each comparison of the stock v5 and optional INT8 decoder. It uses the same signed binary as the three-arm study. Both studies are retained and reported separately. The follow-up makes no further v4 comparison.

The [iPhone 12 mini alignment study](benchmarks/Nano-v5-A14-buffer-audit.zip) compares stock v5, buffer reuse and the same patch with CPU-only alignment. Compare the latter two to isolate the compute policy on the patched code.

## What's in this repository

| Path | Contents |
|---|---|
| `conversion/` | Python that exports the four Core ML packages from the official checkpoint (`CohereLabs/cohere-transcribe-2.0-nano` @ `bb5db01cc62986c11ea68c7e141ca95a262cc35b`). `reproduce/run.py` runs the conversion and checks it against `reproduce/reference.json`. `extend.py` adds the `verify` and `verify128` decoder functions (module `verify.py`). `check.py` compares the final 17 files with `preview-reference.json`: normalized graphs and exact weights. Pinned dependencies in `reproduce/requirements-lock.txt` (coremltools 9.0, torch 2.7.0, CPython 3.12). |
| `example/` | Swift host for Apple Silicon Macs (macOS 15 or later): audio front end, windowing, decoding, CTC alignment and boundary refinement. `build.sh` compiles the four models and the `bench` binary. `data/` holds the input manifests for the public test clips (FLEURS, LibriSpeech). `inputs.py` checks the package, prepares jobs from public audio and audits results; `audit.py` holds the scoring and clock logic. |
| `benchmarks/Nano-Benchmark-20261213.zip` | Eight-way study: this conversion vs the FluidVoice-Labs 8-bit conversion, the FluidInference q8 conversion through an earlier adapter, SYMPHONICS, and the official PyTorch checkpoint on CPU (FP32) and Apple GPU (FP32, FP16, BF16). M5 timing, two iPhones, 544 + 264 accuracy recordings, Italian diagnosis, rebuild check. Contains a copy of the conversion and example source as measured (`source/`). |
| `benchmarks/Nano-SDK-Confirmation-20261213.zip` | Follow-up: this conversion vs the FluidAudio SDK (decoder v4, FluidInference q8) on three devices, a 15-minute recording, startup costs, the reversed-order diagnosis, and 664 accuracy recordings. Includes the SwiftPM entry point used to drive the SDK. |
| `experiments/v5-int8/` | Recipe for two optional INT8 variants of the FluidInference v5 decoder (12 or 37 matrices), an FP16 control and a quality audit for 544 recordings and 28 SDK fixtures. |
| `benchmarks/NOTES.md` | Study guide, measurement boundaries and instructions for the two comparisons in FluidAudio #1265. |
| `benchmarks/plan-digests.csv` | SHA-256 digests of five original study plans and their English translations for the v4 confirmation. |
| `benchmarks/Nano-v5-paired-audit.zip` | Main table comparing our conversion with the FluidAudio v5 SDK on three devices, including order and sensitivity checks. |
| `benchmarks/Nano-decoder-fixed-replay.zip` | M5 decoder timing with fixed inputs and token histories across 33 windows. |
| `benchmarks/Nano-v5-M5-audit.zip` | M5 full SDK calls with distributed FP16, rebuilt FP16 and INT8 decoders. |
| `benchmarks/Nano-v5-A14-audit.zip` | iPhone 12 mini three-way follow-up with v4, v5 and v5 INT8 on short and long workloads. |
| `benchmarks/Nano-v5-A16-audit.zip` | iPhone 15 three-way follow-up on the short workload. |
| `benchmarks/Nano-v5-A16-warm-audit.zip` | Separate iPhone 15 v5 versus v5 INT8 pairs with an unscored warm-up. |
| `benchmarks/Nano-v5-A14-buffer-audit.zip` | iPhone 12 mini alignment buffer reuse and CPU-only alignment on the patched SDK. |
| `benchmarks/fluid-sdk-a14.zip` | #1265 separate installs of v4 and v5 on iPhone 12 mini. Paired time increase of 61.91%. |
| `benchmarks/route-evidence.zip` | #1265 v4 and v5 routes in one binary on iPhone 12 mini. Paired time increase of 60.04% in the clean pass. |
| `benchmarks/*.zip.sha256` | SHA-256 of each benchmark archive. |
| `assets/` | The three chart images shown in this README. |
| `LICENSE`, `NOTICE` | Apache License 2.0; attribution and third-party notes. |

Model weights are not in this repository. Download them from Hugging Face.

<details>
<summary>SHA-256 of each benchmark archive and of the model archive</summary>

| File | SHA-256 |
|---|---|
| `Nano-Benchmark-20261213.zip` | `d9ff27f365bb17edb8801a221bcbc70ac2e653e8c3c147a06c72e0ed5bc810d6` |
| `Nano-SDK-Confirmation-20261213.zip` | `f9a3d84128685daf0a67f0e12de0f49aa4d1688c8cb5890939f52ed40fcea3e2` |
| `Nano-v5-paired-audit.zip` | `bda4d787f0947667831d245f53816ab62e9f47ea5ab05fee8820bb9e3932a6a4` |
| `Nano-decoder-fixed-replay.zip` | `55df8675826e14c66af57e6644c15e6bf7a8aa0a2ff17979c23086ba78c3349d` |
| `Nano-v5-M5-audit.zip` | `c28cb3202ff54c7a04e451270e42665ec184b2334cfc55c689e5b807108413e4` |
| `Nano-v5-A14-audit.zip` | `408ccf497eef709a0413f6bd812d319ad31403168ed600eb141c76e999957baa` |
| `Nano-v5-A16-audit.zip` | `1feb86a8f424bf1042681b07de50d1e99c7b85c3914fabb43f3134e9d9c36efe` |
| `Nano-v5-A16-warm-audit.zip` | `8fd7008fd475eef19b42df23b2f21ae7197df9e0e735f51cbda22d1b209f3ea9` |
| `Nano-v5-A14-buffer-audit.zip` | `b1f8f93ccfdcd2953dd122c866bec0d129a415cbebeffb671506b66f55bfc49d` |
| `fluid-sdk-a14.zip` | `5f2ad1d261c267089e892ae575dd0f0cf779f9c12a6840a40873c1fe3dc2fec0` |
| `route-evidence.zip` | `04c1153e8393f95e344ad7982af2b2143f1e6462406371dd770a08582c833dd7` |
| `cohere-transcribe-2-nano-coreml.zip` (model, on Hugging Face) | `978146f4df1c52f6ea76775f37abbeb07a6067a3c899604d73b495ec64ad60cd` |

</details>

The benchmark packages hold per-request timing tables, anonymized per-sentence scores, input manifests and recheck scripts. They contain no audio or dataset reference texts. The route diagnostic includes numeric model input and prediction token IDs for public clips. A compatible tokenizer can decode the predictions. Rebuild the inputs from FLEURS and LibriSpeech with the included manifests.

The model receipt pins the frozen source archive to SHA-256 `000e164262a7064dd27d67a982d3071f9761be6b2ba0427fa3372eb02a74ef87`. Its file name ends with the first 16 hexadecimal digits of this digest followed by `.zip`. It is stored under `source/` inside the eight-way benchmark ZIP. In this repository we added licence headers and clarified the naming in two module docstrings. The inventory check in `example/inputs.py` covers the files shipped here.

The original data, plan and code identifiers remain where hashes or replay depend on them. The labels WN and Ours identify our conversion. Historical path components and internal variant values do not denote additional models.

## Converting the model

Requirements: an Apple Silicon Mac, CPython 3.12, and an offline environment that matches `conversion/reproduce/requirements-lock.txt`. Fetch the five source files listed in `conversion/reproduce/README.md` from the pinned upstream revision into `../source`. Start each command block at the repository root unless directed otherwise. Place `source/` and `venv/` in the parent directory of this checkout. The checkpoint SHA-256 is `4b59b6cec716eb988ac7e2e519293d42c5ddd6c615f58914849508f6d2bedc14`. Do not run Python with `-O`.

```sh
cd conversion
py=../../venv/bin/python
"$py" -IB reproduce/test_static.py
"$py" -IB reproduce/run.py check --source ../../source
"$py" -IB reproduce/run.py export --source ../../source --out ../../base
"$py" -IB reproduce/run.py verify --model ../../base/model
"$py" -IB extend.py --source ../../source --base ../../base/model --out ../../verified
"$py" -IB check.py ../../verified
```

`run.py export` writes the two-function base model (`main`, `prefill`) and a `receipt.json`. The receipt must show `verified: true`. `extend.py` adds `verify` and `verify128`. The final payload is 17 files, 518,768,418 bytes: 4 model packages and 5 resource files. Graphs are compared by normalized fingerprint, weights byte for byte. `conversion/reproduce/README.md` lists the source files, their digests and each step.

To compile the result and run it, see [Quick start](#quick-start).

## How to verify

Check the archives first:

```sh
shasum -a 256 -c SHA256SUMS
(cd benchmarks && shasum -a 256 -c *.zip.sha256)
```

**v5 studies and the two v4/v5 checks for #1265.** Start at the repository root after verifying the archive digests above. Use Python 3.12 with its standard library. The commands extract each archive into a separate temporary directory, verify its internal manifest and recompute the statistics. They require no network, model files or Apple hardware.

```sh
(
  set -eu
  audit_dir=$(mktemp -d "${TMPDIR:-/tmp}/nano-audit.XXXXXXXX")
  printf 'Extracted files in %s\n' "$audit_dir"
  check_nano_archive() {
    unzip -q "benchmarks/$1.zip" -d "$audit_dir/$1"
    (
      cd "$audit_dir/$1/$2"
      shasum -a 256 -c SHA256SUMS
      python3.12 -ISB "$3"
    )
  }
  check_nano_archive Nano-v5-paired-audit Nano-v5-paired-audit audit.py
  check_nano_archive Nano-decoder-fixed-replay . recompute.py
  check_nano_archive Nano-v5-M5-audit SDK-mac recalculate.py
  check_nano_archive Nano-v5-A14-audit SDK-phone recalculate.py
  check_nano_archive Nano-v5-A16-audit SDK-phone15 recalculate.py
  check_nano_archive Nano-v5-A16-warm-audit SDK-warm15 recalculate.py
  check_nano_archive Nano-v5-A14-buffer-audit SDK-reuse14 recalculate.py
  check_nano_archive fluid-sdk-a14 fluid-sdk-a14 replicate.py
  check_nano_archive route-evidence route-evidence recheck.py
  python3.12 -ISB experiments/v5-int8/quality-audit/recalculate.py
)
```

Use `direct_s` for the separate installs and `clean wall_s` for the single binary. [Measurement notes](benchmarks/NOTES.md#iphone-12-mini-and-fluidaudio-1265) explain the sign and rounding of the paired changes.

**SDK confirmation package (decoder v4).** Unzip into a new empty folder. From `Nano-SDK-Confirmation-20261213/`, Python 3.12 standard library only; no device, network or model needed:

```sh
shasum -a 256 -c SHA256SUMS
python3.12 -ISB check_mac.py
python3.12 -ISB predecessor/check.py
python3.12 -ISB check_phone.py
python3.12 -ISB phone/portable.py
python3.12 -ISB accuracy/verify_numbers.py accuracy/broad accuracy/italian
python3.12 -ISB accuracy/manifests/verify_sources.py
python3.12 -ISB metrics.py | cmp - metrics.csv
```

`metrics.csv` lists every paired result: `paired_reduction_pct_median` is positive when our conversion took less time.

**Eight-way package.** Unzip into a new empty folder. From that folder:

```sh
shasum -a 256 -c SHA256SUMS
python3.12 -ISB recheck.py
```

`METHOD.md` lists the per-batch checks and the steps to rebuild the model from the official checkpoint.

These checks confirm that the tables, ordering and statistics are consistent with the published data. They cannot prove how the data was collected. Re-measuring needs the same runtime, pinned weights, test sets and devices.

## Limits

- One device per model: one M5 MacBook Air (10-core, 32 GiB, macOS 27.0), one iPhone 12 mini (iOS 27.2.1), one iPhone 15 (iOS 27.0). These are newer OS versions than the minimum targets (iOS 18, macOS 15). Repeated rounds measure run-to-run variation on that device, not other devices or other speech.
- Read speech only (FLEURS, LibriSpeech). The 15-minute file is 184 LibriSpeech test-clean utterances joined, not a real meeting.
- No power, battery, long-session thermal or microphone-to-screen measurements.
- In the eight-way study, 13 of 16 Mac rounds passed every environment check, so those timings are descriptive.
- The Mac host for our conversion is in `example/`. The eight-way archive includes the measured source in `source/` and the SYMPHONICS and PyTorch adapters in `adapter-source/`. The v4 confirmation archive includes a Mac SwiftPM driver in `mac/` that depends on the external FluidAudio SDK. Source for the FluidVoice-Labs and earlier FluidInference adapters is absent. Their revisions, asset hashes and timing boundaries document the method. The v5 audits support arithmetic checks and do not include complete iPhone test apps.
- Core ML decides where each operation runs; op placement was not traced.
- Word timings were checked against automatic forced alignment, not human labels.
- Rebuilt from the official checkpoint on the same Mac: 852 checks covering 810 new calls matched archived outputs, and all 808 accuracy outputs matched. Neither check shows third-party reproducibility or byte-identical rebuilt model files.
- Draft verification (`verify`, `verify128`, and a separate research build that uses them) is research only and not part of any speed number above. That build is not released.

## Data and licences

| Item | Source | Licence |
|---|---|---|
| `conversion/`, `example/`, `experiments/`, this README and our tables, scripts and documents in `benchmarks/` | Whisper Notes | Apache License 2.0 |
| Converted model weights (on Hugging Face, not in this repository) | Whisper Notes | Apache License 2.0 |
| The upstream model, [CohereLabs/cohere-transcribe-2.0-nano](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano) at revision `bb5db01cc62986c11ea68c7e141ca95a262cc35b` | Cohere and Cohere Labs | Apache License 2.0, with attribution. No endorsement implied. |
| Identifiers, durations and SHA-256 digests of [FLEURS](https://huggingface.co/datasets/google/fleurs) test recordings in `example/data/` and in the benchmark input lists | Google | CC BY 4.0. No FLEURS audio or text is included. |
| Identifiers, durations and SHA-256 digests of [LibriSpeech](https://www.openslr.org/12/) test-clean and test-other utterances in `example/data/` and in the benchmark input lists | V. Panayotov, G. Chen, D. Povey, S. Khudanpur | CC BY 4.0. No LibriSpeech audio or text is included. |
| SYMPHONICS Swift sample code, modified, in `Nano-Benchmark-20261213.zip` (`adapter-source/sym/src/`) | SYMPHONICS | Apache License 2.0, per its own `LICENSE` and `NOTICE` |
| FluidAudio SDK, FluidInference q8, FluidVoice-Labs 8-bit and SYMPHONICS models | Their publishers | Not included. Only repository names, revisions and file digests are listed. Each keeps its own licence. |

## License and credits

Licences per item are listed in the table above. The model is a conversion of Cohere Transcribe 2 Nano by [Cohere and Cohere Labs](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano); no endorsement implied.

[FluidInference](https://www.fluidinference.com/) and the [FluidAudio](https://github.com/FluidInference/FluidAudio) SDK were our reference and our baseline. Thanks also to [FluidVoice-Labs](https://huggingface.co/FluidVoice-Labs/cohere-transcribe-2.0-nano-coreml-8bit) and [SYMPHONICS](https://huggingface.co/symphonics/cohere-transcribe-2.0-nano-CoreML) for their public conversions.

Published by [Whisper Notes](https://whispernotes.app/).
