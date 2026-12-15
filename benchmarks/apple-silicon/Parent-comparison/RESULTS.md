# What the two implementations have in common

Both projects use the same underlying Cohere Nano architecture. Both specialize the encoder by input duration, prefill a prompt, cache attention keys and values during greedy decoding, and turn token-level evidence into word boundaries. A port can keep the model family fixed and still change the time, memory and precise output. The graph, Swift host and alignment algorithm all matter.

For short speech, the typealias version has finer duration buckets. It also performs the embedding lookup outside the per-token graph and manages decoder state through Core ML. The Whisper Notes example keeps a small footprint and projects only the CTC labels required by the transcript and the blank label. The first hybrid T keeps the INT8 peer core, uses a sparse projection and a different loading and memory strategy. This comparison does not retrain the model. Full Swift and license credits are in [the notices](NOTICE).

## Which one was faster on the phone?

With word timestamps enabled, performance depended on the task. The iPhone 12 mini took 1.604 s with Whisper Notes, 1.932 s with typealias INT8 and 1.610 s with T on eight clips totaling 80.22 s. The numbers are medians of eight warm passes in separate processes in the first four-way test. Whisper Notes beat the original INT8 host in all eight pairs. T split the pairs evenly against Whisper Notes. Median peak physical footprint was 65.4, 126.7 and 110.2 MiB. Median load plus the first transcription was 1.247, 4.489 and 1.292 s. These were fresh launches with system caches allowed, without download or first compilation. [Timing records](measurements/process.csv) and [paired contrasts](measurements/contrasts.csv).

[Short utterances](quality/short-pooled.csv) changed the ordering. Across 66 clips up to six seconds, end-to-end medians were 85.8, 66.5 and 52.7 ms. This diagnostic took the median over repeats for each clip, then over clips. It excludes the first traversal. T was faster on 64 of 66 against Whisper Notes and on 66 against the peer. One clip produced empty text on every path. Do not treat clips as independent device replications. These measurements describe completed utterances. They do not measure the time to the first visible word while speaking.

## What does fidelity tell us?

On an M5 Air, Whisper Notes and the original INT8 host returned identical text on 537 of 544 clips in the published set. On an additional 560 clips in 14 languages, 546 transcripts matched exactly. For that second set, the peer had 561 vs 557 word edits over 10,256 reference words, and 279 vs 278 character edits over 5,267 reference characters. The paired 95% intervals for the differences included zero in both groups. These data do not establish a general accuracy winner or statistical equivalence. Agreement with a BF16 system measures fidelity to its output. The error counts here use dataset references. The clocks, processor placement estimates and error measures answer different questions.

The peer path completed the short and eight-clip cases on the phone. Longer mobile checks on this path were interrupted. A separate diagnostic build received an iOS memory warning under nominal thermal conditions and stopped as designed. The device environment may contribute. We do not report a full mobile accuracy ranking or infer how another app would behave. See [the mobile protocol amendment](long/MOBILE.md).

See [results for each change and the long-file comparison](TABLES.md) and the [scope of the word timing evaluation](quality/README.md).

## What about a longer file?

We then joined 184 English LibriSpeech utterances and kept the same [33 window boundaries](long/long_windows.csv) for each run. Together they span 902.945 seconds. We timed the sum of 33 warm inference calls with word timestamps. On the M5, T took 14.208 s compared with 16.542 s for Whisper Notes and 16.236 s for typealias INT8. T finished sooner in all eight blocks against both.

On the iPhone 12 mini, Whisper Notes finished sooner in all eight blocks against T. Median time was 21.006 s for Whisper Notes and 23.243 s for T. Median peak memory was 71.6 and 130.7 MiB respectively. That reverses the short-clip finding. Only these two paths were eligible for this phone test. The [phone ledger](long/phone-attempts.csv) includes attempts outside the eight retained pairs.

Every [completed run](long/process.csv) produced the same normalized text, with 41 edits over 2,678 reference words. One of the 33 phone windows had different raw text between the two paths. Their per-window timing hashes differed throughout. All six device and implementation pairs gave a mean absolute boundary error between 12.93 and 12.95 ms for 2,621 matched words out of 2,683 against a [machine alignment](long/machine-aligned.csv). This measures agreement with another aligner. The [separate human boundary test](quality/README.md) uses different speech.
