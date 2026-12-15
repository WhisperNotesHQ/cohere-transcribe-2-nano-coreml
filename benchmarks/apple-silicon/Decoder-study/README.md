# A faster decoder for Cohere Transcribe 2 Nano

This kit lets you inspect a speed comparison, change one component and re-run it. It uses the original Whisper Notes decoder weights with several new Core ML functions. It also includes the native Swift code needed to measure the public typealias INT8 conversion. There are no weights or audio files in this package.

## Where to start

1. [Tables](TABLES.md) give the timed work, load and first call, CPU, memory, fallback counts, timing quartiles, wins in both orders and output agreement. [First-use diagnostics](TAILS.md) include the slowest call and totals across every transfer fold.
2. [Search notes](SEARCH.md) explain what we tried. The [frozen choices](evaluation/CHOICE.md) and [component definitions](evaluation/ABLATION.md) say which contrast answers each question. Each study has its own denominator.
3. The [protocol](evaluation/PROTOCOL.md) and [set manifest](DATA.md) cover measurement boundaries, masking and exclusions. [Launch records](plans/activation.json) link the programs, graph definitions, source and input digests. The local hash commitment allows consistency checks. It has no independent timestamp.
4. Run `python3 -IB verify.py` with NumPy available to verify every file, the reduced tables, the paired comparisons, factorial summaries and error intervals. The script works without Apple hardware or network access. It does not reconstruct a transcript from a hash.
5. [Reproduction](REPLAY.md) covers data preparation, local compilation and rerunning the measurements. [Graph construction](GRAPH.md) explains how to derive the graphs from the pinned archive. [Changes](CHANGES.md) and [credits](NOTICE) cover the host code and its predecessors.

## Reading the results

A is the original Whisper Notes example. B is the native typealias INT8 runner. T keeps that INT8 recognizer and changes the host, loading policy and alignment. The new decoder uses the Whisper Notes weights, including for the table lookups moved into Swift. The selected single-window arms are b on Mac and x on iPhone. For multiple independent windows they are 2 on Mac and 1 on iPhone. The preview arm p has no word timestamps.

* A paired saving is the median of eight percentage changes. Dividing the two displayed wall-time medians can give a different answer. Wins count paired blocks, not individual samples.
* Transfer covers 224 new utterances once per arm, in eight matched groups of 28. The 66 short examples in this kit come from FLEURS and LibriSpeech. The separate parent study used another set of 66 from Common Voice.
* In packed tests all windows are available when the clock starts. Opening a decoder from scratch and a live microphone have different latency requirements. See the first-result, peak memory and fallback columns before choosing a setting.
* A dispatch to the Neural Engine does not make the entire application run on that accelerator. Input preparation, scheduling, alignment, token selection and other work can run on the CPU. We did not measure energy or battery life in this experiment.
* Timings here are for the supplied Swift runner. No result establishes a general ranking across hardware, model releases, languages, audio lengths or applications.
