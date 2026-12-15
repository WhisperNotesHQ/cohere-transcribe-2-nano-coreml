# Changes to the parent implementations

The two parent implementations are independent conversions of Cohere Transcribe 2 Nano. We used the published weights as supplied.

* A uses Whisper Notes example sources from 44f8bd306f2b10470fe2d51ee70580cdd73c0e7e. Model.swift includes a first-token clock. Harness.swift replaces file I/O and the original CLI around the inference call.
* B and related controls use the Swift transcriber from typealias at 1ed760071ce095bb9b489db193529571e70d1c67. CohereTranscriber.swift includes a first-token clock. The CLI entry point is replaced. CohereAligner, CohereAssets, CohereMelExtractor and CohereTokenizers are unchanged. The aligner also matches the SYMPHONICS Swift file from fd7d4e83c042eedcff38d39cff1d15f940a05e7a byte for byte.
* RowTranscriber.swift is a copy of the instrumented upstream transcriber with a new class name and a path for contiguous elements inside padded FP16 rows.
* CombinedTranscriber.swift and ActiveColumns.swift derive from the transcriber and aligner. They add optional sparse BF16 CTC projection, on-demand loading, row-wise embedding lookup, a fast K/V copy and confidence vectorization. The companion comparison kit documents the parent arms. These are experimental hosts.
* Phone.swift and Harness.swift implement an offline test harness for one serial workload at a time. Python scripts prepare data, verify file hashes and recheck results. All modifications for this study are by Whisper Notes.

## New candidate and timing harness

The new decoder families use the original Whisper Notes weights. They move token and position lookups into Swift, reduce unused cache space and optionally keep audio attention state inside Core ML. Additional graphs handle groups of independent windows. The selection rules, shapes, generation scripts and final asset digests are included. No upstream weights are in this kit.

We added shape-specific encoder handles, mutable input reuse, checked layout copies, overlap and a separate partial-text path. The controls reuse the corresponding parent host with timing instrumentation. Measured builds share a Swift harness. This is a separate research runner maintained by Whisper Notes. [Component tests](evaluation/ABLATION.md) explain the changed code paths. [NOTICE](NOTICE) lists attribution and source revisions.

The kit/ directory contains only helper modules and manifests required from the parent comparison. Use [the root commands](REPLAY.md) for this experiment. The older command-line entry points inside those helpers assume the full companion comparison kit.
