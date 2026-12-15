# Changes in this study

The two parent implementations are independent conversions of Cohere Transcribe 2 Nano. We used the published weights as supplied.

* A uses Whisper Notes example sources from 44f8bd306f2b10470fe2d51ee70580cdd73c0e7e. Model.swift includes a first-token clock. Harness.swift replaces file I/O and the original CLI around the inference call.
* B, C and D use the Swift transcriber from typealias at 1ed760071ce095bb9b489db193529571e70d1c67. CohereTranscriber.swift includes a first-token clock. The CLI entry point is replaced. CohereAligner, CohereAssets, CohereMelExtractor and CohereTokenizers are unchanged. The aligner also matches the SYMPHONICS Swift file from fd7d4e83c042eedcff38d39cff1d15f940a05e7a byte for byte.
* RowTranscriber.swift is a copy of the instrumented upstream transcriber with a new class name and a path for contiguous elements inside padded FP16 rows.
* CombinedTranscriber.swift and ActiveColumns.swift derive from the transcriber and aligner. They add optional sparse BF16 CTC projection, on-demand loading, row-wise embedding lookup, a fast K/V copy and confidence vectorization. PLAN-01.md names the individual contrasts. These are experimental hosts.
* Phone.swift and Harness.swift implement an offline test harness for one serial workload at a time. Python scripts prepare data, verify file hashes and recheck results. All modifications for this study are by Whisper Notes.
