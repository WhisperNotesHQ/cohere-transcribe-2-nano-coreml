# Transcription quality across six Core ML implementations

We ran each Swift implementation on the same 224 FLEURS recordings on an M5 MacBook Air. The dataset transcripts provide the references. Each language has 16 recordings. We supplied the language and requested word times. This is a separate quality check from the [timing experiment](../Six-way/).

For 11 languages, we count word edits over 3,991 reference words in 176 recordings. For Chinese, Japanese and Korean, we count character edits over 2,082 characters in 48 recordings. The rates pool reference units within each group. Lower rates mean fewer errors. The last column counts identical unnormalized transcripts against V2, including punctuation.

| Implementation | Word errors | WER | Character errors | CER | Same text as V2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Whisper Notes V1 | 202 | 5.06% | 126 | 6.05% | 224/224 |
| Whisper Notes V2 | 202 | 5.06% | 126 | 6.05% | — |
| typealias INT8 | 201 | 5.04% | 126 | 6.05% | 217/224 |
| FluidVoice-Labs 8-bit | 203 | 5.09% | 128 | 6.15% | 214/224 |
| FluidInference v4 (adapter) | 203 | 5.09% | 128 | 6.15% | 217/224 |
| SYMPHONICS | 203 | 5.09% | 126 | 6.05% | 216/224 |

## How large are the differences?

Each cell gives the change in percentage points relative to Whisper Notes V2, followed by a 95% paired bootstrap interval. Negative values mean fewer errors for that implementation. We resampled normalized reference sentences within each language 10,000 times. These exploratory intervals have no adjustment for multiple comparisons. A zero-width interval can occur when both systems made the same number of errors on every clip. This does not establish equivalence on other recordings.

| Implementation | WER change, pp | CER change, pp |
| --- | ---: | ---: |
| Whisper Notes V1 | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| typealias INT8 | -0.025 [-0.152, +0.073] | +0.000 [+0.000, +0.000] |
| FluidVoice-Labs 8-bit | +0.025 [-0.051, +0.103] | +0.096 [-0.096, +0.339] |
| FluidInference v4 (adapter) | +0.025 [+0.000, +0.077] | +0.096 [+0.000, +0.303] |
| SYMPHONICS | +0.025 [+0.000, +0.077] | +0.000 [-0.139, +0.142] |

## Per-language results

With only 16 clips per language a single error can move the displayed rate. This table is for inspecting the errors by language. Avoid using it to rank systems for an entire language.

| Language | Metric | Units | A | V | B | U | F | S |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ar | WER | 287 | 15.68% | 15.68% | 15.68% | 15.68% | 15.68% | 15.68% |
| de | WER | 341 | 2.05% | 2.05% | 2.05% | 2.05% | 2.05% | 2.05% |
| el | WER | 363 | 8.26% | 8.26% | 8.26% | 7.99% | 8.26% | 8.26% |
| en | WER | 351 | 5.13% | 5.13% | 5.13% | 5.13% | 5.13% | 5.13% |
| es | WER | 431 | 2.55% | 2.55% | 2.55% | 2.55% | 2.55% | 2.55% |
| fr | WER | 384 | 2.60% | 2.60% | 2.86% | 3.12% | 2.86% | 2.86% |
| it | WER | 413 | 1.45% | 1.45% | 1.45% | 1.45% | 1.45% | 1.45% |
| nl | WER | 378 | 4.50% | 4.50% | 4.50% | 4.50% | 4.50% | 4.50% |
| pl | WER | 294 | 3.74% | 3.74% | 3.74% | 3.74% | 3.74% | 3.74% |
| pt | WER | 331 | 6.34% | 6.34% | 6.34% | 6.34% | 6.34% | 6.34% |
| vi | WER | 418 | 6.22% | 6.22% | 5.74% | 6.22% | 6.22% | 6.22% |
| ja | CER | 799 | 3.63% | 3.63% | 3.63% | 3.63% | 3.63% | 3.63% |
| ko | CER | 657 | 8.83% | 8.83% | 8.83% | 9.28% | 9.13% | 8.98% |
| zh | CER | 626 | 6.23% | 6.23% | 6.23% | 6.07% | 6.23% | 6.07% |

A = Whisper Notes V1 · V = Whisper Notes V2 · B = typealias INT8 · U = FluidVoice-Labs 8-bit · F = FluidInference v4 (adapter) · S = SYMPHONICS

## Result checks

The 48 completed processes produced 1,344 transcripts. We retained 0 incomplete process attempts in the [attempt ledger](attempts.csv). All completed results contributed, including any warnings listed here. Each column counts affected recordings. A single recording can appear in multiple columns.

| System | Empty | No word times | Adapter warning | Invalid word or interval | Non-monotone |
| --- | ---: | ---: | ---: | ---: | ---: |
| Whisper Notes V1 | 0 | 0 | 0 | 0 | 0 |
| Whisper Notes V2 | 0 | 0 | 0 | 0 | 0 |
| typealias INT8 | 0 | 0 | 0 | 0 | 0 |
| FluidVoice-Labs 8-bit | 0 | 0 | 0 | 0 | 0 |
| FluidInference v4 (adapter) | 0 | 0 | 0 | 0 | 0 |
| SYMPHONICS | 0 | 0 | 0 | 0 | 0 |

We check for a nonempty label and a positive, finite interval within the audio with 11 ms end tolerance. The ordering check allows 0.01 ms of overlap. Agreement on a timestamp does not measure its accuracy against a human annotation. Adapter warning definitions are in the [Swift sources](../Six-way/bridges/).

For the three systems previously evaluated on the Mac, 672/672 new outputs exactly matched their own prior text. [Cross-checks](previous.csv) list all comparisons. We confirmed the same input audio and reference digests. These are repeat observations of the same recordings. The iPhone 12 mini has [separate V1 and V2 measurements](../Decoder-study/quality/A14/paired-errors.csv) on these 224 recordings. The six-way quality results here apply only to this Mac.

## Reproduction

Read the [protocol](PLAN.md) and the [dataset instructions](../Decoder-study/DATA.md). We used the [same normalizer](../Decoder-study/kit/normalizer.py) for every system. The [reference scorer](reference.py) creates [per-recording counts](scores.csv) and [integer sequences](units.jsonl) without publishing the audio or raw transcripts. Numbers for words and characters restart at each recording. They preserve edit distances. This permits checking the arithmetic independently of model inference. Checking normalization from scratch requires the original reference text and new hypotheses.

Use `python3 -ISB recalculate.py --check` to recompute edit distances, [pooled and per-language rates](rates.csv), [output matches](matches.csv) and the tables above from the recorded counts and bootstrap file. Run `python3 -IB recalculate.py --check --bootstrap` with NumPy to recompute the [intervals](paired-errors.csv) as well.

The [Swift driver](Panel.swift) replaces only the outer driver in the [source assembly](../Six-way/prepare_sources.py). It adds a local transcript field, so keep its output private. The encoder, decoder and alignment adapters are unchanged. Supply `corpus0` through `corpus7` to the Mac harness for each arm. See [driver changes](expand_inputs.py) and [provenance](provenance.json).
