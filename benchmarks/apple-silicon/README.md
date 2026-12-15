# Cohere Transcribe 2 Nano on Apple silicon

Does the same optimization help a short voice note, a live preview and a long recording? We ran the Swift implementations on an M5 MacBook Air and an iPhone 12 mini. These experiments measure transcription on local audio with the model available. They cover different parts of the work, so pick the workload that resembles your own.

## Try it with your own audio

[The current runtime](runtime/) includes the Swift adapter, two new graphs and commands for single windows and queues. See [the runtime results](Runtime.md) for the gains, startup cost, peak memory and individual component tests. The [model card](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml) links to the current runtime and the unchanged weight archive. Existing users can reuse the weight archive.

The [standalone Swift example](Swift-example/) accepts short 16 kHz WAV files on Apple silicon. It uses the existing Whisper Notes model download for both the original and new decoder. It runs without the comparison datasets or the typealias archive.

## Where to start

The [six-way comparison](Six-way/) adds FluidVoice-Labs, SYMPHONICS and the earlier FluidInference model to the two Whisper Notes versions and typealias INT8. It uses a separate schedule of 12 matched blocks per device. We [excluded an early Mac pilot](Six-way/AMENDMENT.md) after finding that temporary objects were retained across clips. Both devices use the corrected harness throughout the comparison.

[Check the effect of run order](SENSITIVITY.md) and [inspect every pair](sensitivity.csv). We split the runs by order and by time, then repeated the analysis leaving each matched block out in turn. A [second check](RECORDINGS.md) counts both passes together and measures how much each recording contributes to the repeat result.

[A second measurement session](Replication/) repeats the decoder comparisons and takes the Mac and phone settings across devices. We matched the input and lane count in extra scheduling tests. See [all six implementations on both schedules](Replication/PANEL.md) for the independent 12-block repeat and its [source measurements](Repeat-panel/).

See [speed, peak memory and output changes together](WORKLOADS.md) for each workload on both devices.

* For **starting from a new process**, see [the first clip, first pass and repeated pass](START.md). We also checked [which decoder function loads first](Replication/PRELOAD.md) and [how much timing varied for each program](Replication/VARIATION.md). Even with operating system caches, the order of two systems can reverse on a repeated pass.
* For **short utterances**, read [the two original implementations and the first hybrid](Parent-comparison/RESULTS.md). On the phone, typealias INT8 finished short utterances faster than the public Whisper Notes example. The order reversed on the eight-clip benchmark. The first hybrid keeps the typealias recognizer and changes the host and word alignment.
* For **a single file or a queue of recordings**, compare Single, Transfer, Long and Scale in the [decoder study](Decoder-study/TABLES.md). Single includes a separate first call. Transfer uses new speech. Scale measures throughput when several independent windows are ready. The graphs in this second experiment use the original Whisper Notes weights.
* For **live text**, read Prefix1s and Prefix2s alongside the [first-use and tail latencies](Decoder-study/TAILS.md). Both replay fixed prefixes without word timestamps. A microphone, a user interface and an audio driver can all add delay.
* For **implementation details**, see [the search](Decoder-study/SEARCH.md), [graph construction](Decoder-study/GRAPH.md) and [component tests](Decoder-study/evaluation/ABLATION.md). Component effects can overlap or cancel. The end-to-end result comes from a separate paired run.

Download [the interactive comparison](index.html) and open it locally. The page includes its data and works offline. It covers the decoder study. The earlier [comparison tables](Parent-comparison/TABLES.md) preserve the first study separately. A median of paired percentage changes need not equal the ratio of the two medians.

## How much of the output changed?

The [six-way reference check](Recognition/) gives WER, CER, transcript agreement, paired intervals and per-language error rates on 224 FLEURS recordings. We ran all six systems on the M5 MacBook Air. The phone study of the same 224 recordings compares the two Whisper Notes versions. You can [recompute edit distances](Recognition/recalculate.py) from the shared per-recording unit sequences without downloading the audio.

The [first study](Parent-comparison/quality/README.md) compares the originals with each other and with dataset references. [Mac](Decoder-study/quality/M5/paired-errors.csv) and [phone](Decoder-study/quality/A14/paired-errors.csv) error counts in the follow-up use 224 new recordings across 14 languages. A matching transcript can hide a word boundary difference. See [word timing differences by language](WORDS.md) for coverage, counts and the largest shifts. The comparisons to a [machine alignment](Parent-comparison/long/machine-aligned.csv) and to human annotations have different references.

## Reproduce the analysis

Each directory has its own README, input manifest, notices and file checksums. In a Python environment with NumPy, run these commands from this directory.

```sh
python3 -IB Parent-comparison/recheck.py
python3 -IB Decoder-study/verify.py
python3 -ISB Six-way/recheck.py
python3 -ISB Six-way/continuity.py
python3 -ISB robustness.py --check
python3 -ISB workload_checks.py --check
python3 -ISB Replication/reproduce.py --check
python3 -ISB Replication/repeat_panel.py --check
python3 -ISB Replication/spread.py --check
python3 -ISB Replication/first_call.py --check
python3 -IB tradeoffs.py Decoder-study --check WORKLOADS.md
python3 -IB firstpass.py Decoder-study --check START.md
python3 -IB wordcheck.py Decoder-study --check WORDS.md
python3 -B viewer/viewer.py Decoder-study viewer/reader.html comparison.html
cmp comparison.html index.html
```

These commands check the published reductions and rebuild the offline comparison. [Replaying the first study](Parent-comparison/README.md) and [running the follow-up](Decoder-study/REPLAY.md) also require the pinned model files, the source audio and Apple hardware. We include no model weights or recordings here.

Thanks to [typealias](https://huggingface.co/typealias/cohere-transcribe-2.0-nano-CoreML/tree/1ed760071ce095bb9b489db193529571e70d1c67) for sharing the quantized implementation and to [SYMPHONICS](https://huggingface.co/symphonics/cohere-transcribe-2.0-nano-CoreML) for the Swift alignment code it builds on. See the [original comparison notices](Parent-comparison/NOTICE) and [decoder notices](Decoder-study/NOTICE) for individual contributions and licenses.

[Publication notes and file digests](PUBLICATION.md) describe the prefix labels and how to replay the original block order.
