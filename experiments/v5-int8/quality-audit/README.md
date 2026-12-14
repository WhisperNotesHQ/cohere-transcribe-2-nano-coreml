# Nano v5 decoder · paired quality audit

Run `python3 -ISB recalculate.py` with Python 3.9 or later. The script uses only the standard library. It checks panel sizes, paired edit arithmetic and all 27 rows in `languages.csv`, then prints agreement counts and pooled edit totals.

This free-decoding experiment used one M5 MacBook Air, FluidAudio `e2097ea` and FluidInference Nano q8 `1f1364dd`. The encoder, cross projection, alignment resources and prompt stayed fixed. The historical shipped FP16 decoder and a locally recompiled FP16 decoder agreed on all four recorded comparisons (`control`). Each INT8 variant was compared with the local FP16 decoder. `ffn` compressed 12 feed-forward matrices and `all` compressed 37 large matrices.

Each row in `pairs.csv` represents one example across all three contrasts. The row number indexes the sorted anonymous data. Equal rows can represent separate recordings. A flag of 1 means exact agreement on the transcript, ordered token IDs, ordered word labels or word endpoints, respectively. A changed word list also sets the endpoint flag to 0. Count time shifts only where the labels match. This check excludes confidence scores.

- **B544** contains 520 FLEURS clips and 24 LibriSpeech test-other clips. The 37-matrix variant changed 10 transcripts. Its word edits went from 459 to 459 across 10,027 words. Character edits went from 305 to 299 across 5,506 characters in Japanese, Korean and Chinese. Each edit delta is INT8 minus FP16. The percentage-point change divides the summed delta by total reference units within one metric.
- **U28** contains 28 upstream examples for agreement checks only. The same variant changed two transcripts. Empty score cells mean no reference score was used.

Primers and eight diagnostic examples are excluded. The material was reused for regression testing. These counts cannot establish equivalence on new speech. The package supports arithmetic checks only. It omits audio, source identifiers, text, token sequences and timestamps, so it cannot independently verify the underlying equality flags, edit distances or inference. It does not reproduce bootstrap intervals.

Original `sentences.csv` SHA-256 is `1f090098acdd045a588a42fd8ea40d6c8291d57b997388c9ae8debdbd68b46ea`. Holders of that separate receipt can add `--source sentences.csv` to verify the digest and reconstruct the anonymous projection by source key. No source receipt is required for the aggregate checks.
