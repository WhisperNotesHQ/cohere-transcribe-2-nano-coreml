# Cohere Transcribe 2 Nano, Core ML conversion by Whisper Notes

Run [Cohere Transcribe 2 Nano](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano) offline on an Apple silicon Mac or iPhone, with text and word timestamps in 14 languages. With the model loaded and word timestamps on, it transcribed 8 clips (80 s of speech) in less time than four other public Core ML conversions on both an M5 MacBook Air and an iPhone 12 mini; on a finished 15-minute English recording, batch mode took 5.36 s on the Mac and 11.00 s on the phone.

![Two bar charts on one scale. Cohere Transcribe 2 Nano, seconds to transcribe 8 clips totaling 80 s of speech, model loaded, word timestamps on, lower is better. M5 MacBook Air: ours 0.970, typealias 1.358, FluidVoice-Labs 1.988, SYMPHONICS 2.129, FluidInference 2.735. iPhone 12 mini: ours 1.229, typealias 1.921, FluidVoice-Labs 2.372, SYMPHONICS 2.661, FluidInference 3.497.](assets/five-conversions.png)

Each bar is the median of 12 fresh processes per device, timing a second pass over the same 8 clips after loading. typealias is its [INT8 conversion](https://huggingface.co/typealias/cohere-transcribe-2.0-nano-CoreML/tree/1ed760071ce095bb9b489db193529571e70d1c67) and FluidVoice-Labs its [8-bit conversion](https://huggingface.co/FluidVoice-Labs/cohere-transcribe-2.0-nano-coreml-8bit/tree/50e66994fb31ee6d32d3945ccde0690ecbdcb14f). FluidInference is an earlier build in our adapter, not the FluidAudio SDK. [Method, pins and per-process data](benchmarks/apple-silicon/Six-way/)

- **8 clips, model loaded:** 0.970 s on the M5 MacBook Air and 1.229 s on the iPhone 12 mini, the runs in the chart, against 1.149 s and 1.585 s for the earlier decoder: 18.17% and 22.29% less time by paired median (faster in 9 of 12 and 12 of 12 runs). A second session gave 17.73% and 22.42% (12 of 12 each). Loading plus the first pass takes longer than with the earlier decoder, and one separate Mac test on the same clips found a saving of only 1.4% (4 of 8 pairs).
- **15-minute recording:** 5.36 s on the Mac and 11.00 s on the phone in batch mode, against 13.34 s and 20.77 s. Batch mode costs memory: the peak rose from 127 to 213 MiB on the Mac and from 72 to 92 MiB on the phone.
- **Accuracy:** on 224 FLEURS clips in 14 languages, the single mode matched the first release's text and all 5,322 word intervals on each device. On the Mac, both had a 5.06% word error rate over 3,991 reference words in 11 languages and a 6.05% character error rate over 2,082 characters in Chinese, Japanese and Korean.
- **Download:** 820,929 bytes for the runtime if you already have the weights, 519,628,876 bytes for both ZIP files on a fresh setup. The weights are unchanged.

[Write-up](https://whispernotes.app/research/cohere-transcribe-2-nano-core-ml) · [Model files on Hugging Face](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml) · [Results and trade-offs](benchmarks/apple-silicon/Runtime.md)

## Quick start

You need a Mac with macOS 15 or later, Xcode with Swift 6, Python 3.9+ and a mono 16 kHz PCM WAV file. Use a fresh directory containing `one.wav`. If you already have [the weights](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml/resolve/212777cb7025541cf20a715c95cfd022e6ad11d1/cohere-transcribe-2-nano-coreml.zip), leave the ZIP in that directory. You only need the new [runtime](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml/resolve/main/nano-runtime.zip) (820,929 bytes, [SHA-256](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml/resolve/main/nano-runtime.zip.sha256)).

```sh
(
  set -eu
  repo=https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml
  weights=cohere-transcribe-2-nano-coreml.zip
  if [ ! -f "$weights" ]; then
    curl -fLO "$repo/resolve/212777cb7025541cf20a715c95cfd022e6ad11d1/$weights"
  fi
  curl -fLO "$repo/resolve/main/nano-runtime.zip"
  shasum -a 256 -c - <<'CHECK'
978146f4df1c52f6ea76775f37abbeb07a6067a3c899604d73b495ec64ad60cd  cohere-transcribe-2-nano-coreml.zip
368343ce1f8736c3eddab758b0f24215e77ce575bc402d2d17b022376a24b6b4  nano-runtime.zip
CHECK
  unzip -q nano-runtime.zip
  python3 -ISB nano-runtime/prepare.py build run-m5 --profile M5 --weights "$weights"
  ./run-m5/nano single en one.wav
)
```

Build once. Reuse the session in Swift for repeated requests. The command above transcribes English. Choose the language explicitly with `ar`, `de`, `el`, `en`, `es`, `fr`, `it`, `ja`, `ko`, `nl`, `pl`, `pt`, `vi` or `zh`. For a recording with several independent windows, try `./run-m5/nano batch en lecture.wav`.

For iOS 18+, see the [Swift integration guide](benchmarks/apple-silicon/runtime). When building the A14 profile on a Mac, copy `profile.txt`, `data/` and `compare/` into your resources with their directory structure intact. The two profiles were evaluated on an M5 MacBook Air and an iPhone 12 mini. Test on your hardware before choosing a profile.

## What changed

Swift now looks up both token and position embeddings and selects a decoder context for each clip. With several windows available, the runtime can decode independent windows together, then return them in order. The encoder and decoder keep their existing mix of INT8 and higher-precision weights. The word aligner still scores only the labels it needs.

| Device | 80 s of speech, original → single | 15 min of speech, original → batch | Peak memory on the long test |
| --- | ---: | ---: | ---: |
| M5 MacBook Air | 0.889 → 0.738 s | 13.34 → 5.36 s | 127 → 213 MiB |
| iPhone 12 mini | 1.581 → 1.229 s | 20.77 → 11.00 s | 72 → 92 MiB |

Medians from eight paired runs per device after warm-up, with word timestamps. The first test uses eight clips totaling 80.22 seconds. The second uses 33 fixed windows from 902.945 seconds of English speech. The command above includes startup and chooses its own cuts. Results can change with different cuts.

**Results vary with the run.** In a [second eight-pair Mac test](benchmarks/apple-silicon/Replication) on the same eight clips, single beat the original in four pairs. The median paired saving was 1.4% and changed sign by launch order. On 224 additional clips, it saved 13.1% and 16.1% across the two Mac sessions.

**First use costs more.** In fresh processes after setup, loading and completing the first eight clips took 1.15 → 1.32 seconds on the Mac and 2.71 → 3.62 seconds on the phone. These medians exclude blocks that failed a temperature check. In two such blocks we recorded iPhone [loads over 50 seconds](benchmarks/apple-silicon/Replication/LOADS.md). First-install latency remains unmeasured. Batch mode also uses more memory. See [first use](benchmarks/apple-silicon/START.md) and [paired measurements](benchmarks/apple-silicon/Runtime.md).

**Text and timing.** On 224 additional clips across 14 languages, single matched the original text and all 5,322 word intervals on each device. Comparing devices, [12 intervals differed](benchmarks/apple-silicon/Replication/CROSS-DEVICE.md) under both implementations. These comparisons check consistency. We have no human timing reference for this set. The example transcribes finished audio. Live prefixes can diverge.

## Code and evidence

[Runtime and experiments](benchmarks/apple-silicon) · [Six implementations](benchmarks/apple-silicon/Six-way) · [Recognition errors](benchmarks/apple-silicon/Recognition) · [Replay instructions](benchmarks/apple-silicon/Decoder-study/REPLAY.md) · [Research article](https://whispernotes.app/research/cohere-transcribe-2-nano-core-ml)

Thanks to [typealias](https://huggingface.co/typealias/cohere-transcribe-2.0-nano-CoreML/tree/1ed760071ce095bb9b489db193529571e70d1c67) for the stateful decoder example and the idea of moving lookups out of the graph, and to [SYMPHONICS](https://huggingface.co/symphonics/cohere-transcribe-2.0-nano-CoreML/tree/fd7d4e83c042eedcff38d39cff1d15f940a05e7a) for the Swift alignment code used in our comparison programs. Our runtime keeps our own weights and word alignment. The comparison code has separate notices.

## Data and licences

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

## License and credits

Licences per item are listed in the table above. The model is a conversion of Cohere Transcribe 2 Nano by [Cohere and Cohere Labs](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano); no endorsement implied.

[FluidInference](https://www.fluidinference.com/) and the [FluidAudio](https://github.com/FluidInference/FluidAudio) SDK were our reference and our baseline. Thanks also to [FluidVoice-Labs](https://huggingface.co/FluidVoice-Labs/cohere-transcribe-2.0-nano-coreml-8bit) and [SYMPHONICS](https://huggingface.co/symphonics/cohere-transcribe-2.0-nano-CoreML) for their public conversions.

Published by [Whisper Notes](https://whispernotes.app/).

<details>
<summary>Earlier decoder</summary>

[December 14 release](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml/tree/212777cb7025541cf20a715c95cfd022e6ad11d1) · [Original Swift example, methods and results](https://github.com/WhisperNotesHQ/cohere-transcribe-2-nano-coreml/blob/44f8bd306f2b10470fe2d51ee70580cdd73c0e7e/README.md)

On an M5 MacBook Air, the earlier decoder took 0.860 s for eight clips with the model loaded and word timestamps on. It ran 6.3× as fast as PyTorch on the GPU (BF16). The current results above come from separate tests.

</details>
