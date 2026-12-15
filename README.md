# Cohere Transcribe 2 Nano for Core ML

Our Core ML version of [Cohere Transcribe 2 Nano](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano) for iPhone and Mac, with word timestamps. Once loaded, it is faster than the four other public Core ML conversions we tested, on an M5 MacBook Air and an iPhone 12 mini, and uses the least memory on the iPhone. This repository has the conversion source, the Swift runtime and every benchmark; the model files are on [Hugging Face](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml).

![Bar chart, seconds to transcribe 8 clips with 80 s of speech, model loaded, word timestamps on, lower is better. M5 MacBook Air and iPhone 12 mini: FluidInference v4 2.735 and 3.497, SYMPHONICS 2.129 and 2.661, FluidVoice-Labs 1.988 and 2.372, typealias 1.358 and 1.921, ours 0.970 and 1.229.](assets/cover.png)

Medians of 12 fresh processes per device. FluidInference v4 is an earlier build run in our adapter, not the FluidAudio SDK. [Method and data](benchmarks/apple-silicon/Six-way/)

| 8 clips, 80 s of speech | Time, M5 MacBook Air | Time, iPhone 12 mini | Peak memory, M5 MacBook Air | Peak memory, iPhone 12 mini |
| --- | ---: | ---: | ---: | ---: |
| **Ours** | **0.97 s** | **1.23 s** | **106 MiB** | **64 MiB** |
| typealias INT8 | 1.36 s | 1.92 s | 179 MiB | 124 MiB |
| FluidVoice-Labs 8-bit | 1.99 s | 2.37 s | 106 MiB | 79 MiB |
| SYMPHONICS | 2.13 s | 2.66 s | 181 MiB | 135 MiB |
| FluidInference v4 | 2.74 s | 3.50 s | 190 MiB | 261 MiB |

Model loaded, word timestamps on, medians of 12 fresh processes per device. On the Mac our peak memory is level with FluidVoice-Labs'. For a finished 15-minute recording, `batch` decodes several windows at once: 5.4 s on the Mac (typealias took 14.1 s in that [separate test](benchmarks/apple-silicon/Runtime.md)) and 11.0 s on the iPhone, at a higher peak of 213 and 92 MiB. On 224 FLEURS clips in 14 languages, the text and every word time matched our first release on both devices.

## What's here

- [`benchmarks/apple-silicon/runtime/`](benchmarks/apple-silicon/runtime/): the Swift runtime, the two decoder graphs (M5 for Macs, A14 for the iPhone build) and the guide for Mac and iOS apps. Start here to use the model.
- [`conversion/`](conversion/): converts the official checkpoint into the 17 model files and checks them against reference fingerprints.
- [`example/`](example/): the single-window Mac host used in the first-release benchmarks, with input lists for the public test sets.
- [`benchmarks/apple-silicon/`](benchmarks/apple-silicon/): every study behind the numbers on this page, with process records, schedules and the scripts that recompute each table.
- [`experiments/v5-int8/`](experiments/v5-int8/) and [`benchmarks/NOTES.md`](benchmarks/NOTES.md): the INT8 decoder experiment inside FluidAudio and the first-release benchmark kits.

## Run it

You need an Apple silicon Mac with macOS 15 or later, Xcode with Swift 6, Python 3.9 or later, and a 16 kHz mono WAV file. Put it in the `nano` folder as `audio.wav`.

```sh
pip install -U huggingface_hub   # or: brew install hf
hf download whispernotes/cohere-transcribe-2-nano-coreml --local-dir nano && cd nano
unzip -q nano-runtime.zip
python3 nano-runtime/prepare.py build run --profile M5 --weights cohere-transcribe-2-nano-coreml.zip
./run/nano single en audio.wav
```

`prepare.py` checks the SHA-256 of the weights and every runtime file before it builds. The [model card](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml) covers audio conversion, long recordings and language codes. For an iPhone app, see the [Swift guide](benchmarks/apple-silicon/runtime/).

## How it's built

The weights are the ones we converted for the first release. The changes are in the decoder graph and the Swift code around it.

- The encoder runs at the shortest of three input lengths that fits the audio ([first-release ablations](https://github.com/WhisperNotesHQ/cohere-transcribe-2-nano-coreml/blob/44f8bd306f2b10470fe2d51ee70580cdd73c0e7e/README.md#what-we-changed)).
- Word timestamps score only the tokens in the transcript, not the whole vocabulary, which lowers peak memory (same ablations).
- Token and position lookups run in Swift, outside the decoder graph, an idea from typealias ([component comparisons](benchmarks/apple-silicon/Runtime.md#component-comparisons)).
- Decoder weights are stored as INT8 ([INT8 experiment inside FluidAudio](experiments/v5-int8/)).
- `batch` decodes the windows of a finished recording together: up to six on the M5, two on the iPhone 12 mini. FluidAudio's long-form API also offers this as an opt-in ([long-recording results](benchmarks/apple-silicon/Runtime.md#a-short-workload-and-a-long-recording)).

The [write-up](https://whispernotes.app/research/cohere-transcribe-2-nano-core-ml) walks through both versions with every number in context.

## Reproduce the numbers

Each study recomputes its tables from the recorded measurements. These checks use only the Python standard library and need no Apple device:

```sh
(cd benchmarks/apple-silicon/Six-way && python3 -ISB recheck.py)
(cd benchmarks/apple-silicon/Recognition && python3 -ISB recalculate.py --check)
(cd benchmarks/apple-silicon/Replication && python3 -ISB reproduce.py --check)
(cd benchmarks/apple-silicon && python3 -ISB runtime_tables.py --check)
```

To rerun the devices, follow [the replay guide](benchmarks/apple-silicon/Decoder-study/REPLAY.md). To rebuild the decoder graphs, see [GRAPH.md](benchmarks/apple-silicon/Decoder-study/GRAPH.md). `shasum -a 256 -c SHA256SUMS` checks every file in this repository.

## Limits

- Loading plus the first pass takes longer than with our earlier decoder: 15% to 18% more time on the Mac, 34% on the iPhone. For one request and exit, the earlier decoder (below) is the better choice.
- `batch` raises peak memory. On the 15-minute recording our earlier decoder peaked at 127 MiB on the Mac and 72 MiB on the iPhone.
- You set the language for each call, and transcripts are verbatim. The runtime does not detect the language.
- We tuned and measured on one M5 MacBook Air and one iPhone 12 mini. Test on your own hardware.

## Credits and licence

The original model is by Cohere and Cohere Labs. This conversion is independent, and no endorsement is implied. Thanks to [typealias](https://huggingface.co/typealias/cohere-transcribe-2.0-nano-CoreML/tree/1ed760071ce095bb9b489db193529571e70d1c67) for the stateful decoder and the lookup idea, and to [SYMPHONICS](https://huggingface.co/symphonics/cohere-transcribe-2.0-nano-CoreML/tree/fd7d4e83c042eedcff38d39cff1d15f940a05e7a) for the alignment code used in our comparison programs. [FluidInference](https://www.fluidinference.com/) and its [FluidAudio](https://github.com/FluidInference/FluidAudio) SDK were our reference and baseline. Thanks also to [FluidVoice-Labs](https://huggingface.co/FluidVoice-Labs/cohere-transcribe-2.0-nano-coreml-8bit) for its public conversion.

Our code and documents are under the Apache License 2.0, the licence of the original model. Each item's licence is listed under "Data and licences" below. Published by [Whisper Notes](https://whispernotes.app/).

<details>
<summary>Earlier decoder</summary>

[December 14 release](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml/tree/212777cb7025541cf20a715c95cfd022e6ad11d1) · [Original Swift example, methods and results](https://github.com/WhisperNotesHQ/cohere-transcribe-2-nano-coreml/blob/44f8bd306f2b10470fe2d51ee70580cdd73c0e7e/README.md)

On an M5 MacBook Air, the earlier decoder took 0.860 s for eight clips with the model loaded and word timestamps on. It ran 6.3× as fast as PyTorch on the GPU (BF16). The current results above come from separate tests.

The runtime still includes it: `./run/nano original en audio.wav`. It uses the same weights.

</details>

<details>
<summary>Results in detail</summary>

The six-implementation study timed a second pass over the same 8 clips after loading, in 12 fresh processes per device. typealias is its [INT8 conversion](https://huggingface.co/typealias/cohere-transcribe-2.0-nano-CoreML/tree/1ed760071ce095bb9b489db193529571e70d1c67) and FluidVoice-Labs its [8-bit conversion](https://huggingface.co/FluidVoice-Labs/cohere-transcribe-2.0-nano-coreml-8bit/tree/50e66994fb31ee6d32d3945ccde0690ecbdcb14f).

- **8 clips, model loaded:** 0.970 s on the M5 MacBook Air and 1.229 s on the iPhone 12 mini, the runs in the chart, against 1.149 s and 1.585 s for the earlier decoder: 18.17% and 22.29% less time by paired median (faster in 9 of 12 and 12 of 12 runs). A second session gave 17.73% and 22.42% (12 of 12 each). Loading plus the first pass takes longer than with the earlier decoder, and one separate Mac test on the same clips found a saving of only 1.4% (4 of 8 pairs).
- **15-minute recording:** 5.36 s on the Mac and 11.00 s on the phone in batch mode, against 13.34 s and 20.77 s. Batch mode costs memory: the peak rose from 127 to 213 MiB on the Mac and from 72 to 92 MiB on the phone.
- **Accuracy:** on 224 FLEURS clips in 14 languages, the single mode matched the first release's text and all 5,322 word intervals on each device. On the Mac, both had a 5.06% word error rate over 3,991 reference words in 11 languages and a 6.05% character error rate over 2,082 characters in Chinese, Japanese and Korean.
- **Download:** 820,929 bytes for the runtime if you already have the weights, 519,628,876 bytes for both ZIP files on a fresh setup. The weights are unchanged.

### What changed

Swift now looks up both token and position embeddings and selects a decoder context for each clip. With several windows available, the runtime can decode independent windows together, then return them in order. The encoder and decoder keep their existing mix of INT8 and higher-precision weights. The word aligner still scores only the labels it needs.

| Device | 80 s of speech, original → single | 15 min of speech, original → batch | Peak memory on the long test |
| --- | ---: | ---: | ---: |
| M5 MacBook Air | 0.889 → 0.738 s | 13.34 → 5.36 s | 127 → 213 MiB |
| iPhone 12 mini | 1.581 → 1.229 s | 20.77 → 11.00 s | 72 → 92 MiB |

Medians from eight paired runs per device after warm-up, with word timestamps. The first test uses eight clips totaling 80.22 seconds. The second uses 33 fixed windows from 902.945 seconds of English speech. The quick start includes startup and chooses its own cuts. Results can change with different cuts.

**Results vary with the run.** In a [second eight-pair Mac test](benchmarks/apple-silicon/Replication) on the same eight clips, single beat the original in four pairs. The median paired saving was 1.4% and changed sign by launch order. On 224 additional clips, it saved 13.1% and 16.1% across the two Mac sessions.

**First use costs more.** In fresh processes after setup, loading and completing the first eight clips took 1.15 → 1.32 seconds on the Mac and 2.71 → 3.62 seconds on the phone. These medians exclude blocks that failed a temperature check. In two such blocks we recorded iPhone [loads over 50 seconds](benchmarks/apple-silicon/Replication/LOADS.md). First-install latency remains unmeasured. Batch mode also uses more memory. See [first use](benchmarks/apple-silicon/START.md) and [paired measurements](benchmarks/apple-silicon/Runtime.md).

**Text and timing.** On 224 additional clips across 14 languages, single matched the original text and all 5,322 word intervals on each device. Comparing devices, [12 intervals differed](benchmarks/apple-silicon/Replication/CROSS-DEVICE.md) under both implementations. These comparisons check consistency. We have no human timing reference for this set. The example transcribes finished audio. Live prefixes can diverge.

### Code and evidence

[Runtime and experiments](benchmarks/apple-silicon) · [Six implementations](benchmarks/apple-silicon/Six-way) · [Recognition errors](benchmarks/apple-silicon/Recognition) · [Replay instructions](benchmarks/apple-silicon/Decoder-study/REPLAY.md) · [Research article](https://whispernotes.app/research/cohere-transcribe-2-nano-core-ml)

Thanks to [typealias](https://huggingface.co/typealias/cohere-transcribe-2.0-nano-CoreML/tree/1ed760071ce095bb9b489db193529571e70d1c67) for the stateful decoder example and the idea of moving lookups out of the graph, and to [SYMPHONICS](https://huggingface.co/symphonics/cohere-transcribe-2.0-nano-CoreML/tree/fd7d4e83c042eedcff38d39cff1d15f940a05e7a) for the Swift alignment code used in our comparison programs. Our runtime keeps our own weights and word alignment. The comparison code has separate notices.

</details>

<details>
<summary>Data and licences</summary>

| Item | Source | Licence |
|---|---|---|
| `nano-runtime.zip`, decoder graphs and our Swift sources | Whisper Notes | Apache License 2.0. See `LICENSE` and `NOTICE` in the runtime. |
| Comparison code under `benchmarks/apple-silicon/` | typealias, SYMPHONICS and Whisper Notes | See the bundled licences, notices and modification records for each experiment. |
| `conversion/`, `example/`, `experiments/`, this README and our tables, scripts and documents in `benchmarks/` | Whisper Notes | Apache License 2.0 |
| Converted model weights (on Hugging Face, not in this repository) | Whisper Notes | Apache License 2.0 |
| The upstream model, [CohereLabs/cohere-transcribe-2.0-nano](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano) at revision `bb5db01cc62986c11ea68c7e141ca95a262cc35b` | Cohere and Cohere Labs | Apache License 2.0, with attribution. No endorsement implied. |
| Identifiers, durations and SHA-256 digests of [FLEURS](https://huggingface.co/datasets/google/fleurs) test recordings in `example/data/` and in the benchmark input lists | Google | CC BY 4.0. No FLEURS audio or text is included. |
| Identifiers, durations and SHA-256 digests of [LibriSpeech](https://www.openslr.org/12/) test-clean and test-other utterances in `example/data/` and in the benchmark input lists | V. Panayotov, G. Chen, D. Povey, S. Khudanpur | CC BY 4.0. No LibriSpeech audio or text is included. |
| SYMPHONICS Swift sample code, modified, in `Nano-Benchmark-20261213.zip` (`adapter-source/sym/src/`) | SYMPHONICS | Apache License 2.0, per its own `LICENSE` and `NOTICE` |
| FluidAudio SDK, FluidInference q8, FluidVoice-Labs 8-bit and SYMPHONICS models | Their publishers | Not included. Only repository names, revisions and file digests are listed. Each keeps its own licence. |

</details>
