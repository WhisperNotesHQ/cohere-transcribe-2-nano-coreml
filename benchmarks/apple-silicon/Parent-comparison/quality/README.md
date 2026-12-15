# Quality and stress checks

The published Whisper Notes Swift example is A. The typealias INT8 host is B. T uses the same INT8 recognition core with a changed Swift host and sparse alignment. G is a separate technical control. See the [arm definitions](../PLAN-01.md) and [changes](../CHANGES.md). Both parents use the same underlying Cohere architecture. Conversion, host, position handling, quantization and alignment can all affect outputs.

## What the iPhone actually completed

The iPhone 12 mini completed the eight-clip speed trial and 66 short cases with A, B, G and T. The 544 base clips, 28 probes, 560 additional clips, 399 externally aligned clips, pause and silence cases and padding tests have complete phone records for A, G and T. The 60 shape probes and the separate no-timing test have complete mobile data for A and T. The desktop tables also retain B. Coverage differs by test.

* [Attempt history](phone-attempts.csv) contains every attempt in the three auxiliary mobile suites. Its “scored” flag identifies a closed block with a valid receipt. Six closed B blocks in the incomplete recognition run and the functional smoke checks do not contribute to the matched quality rates.
* [Auxiliary cancellations](p17-auxiliary.md) and [pressure review](p17-amendment.md) give the stop decisions. The [separate instrumented run](diagnostic-memory.csv) recorded an iOS memory warning. A warning can depend on other activity. The earlier cancellations do not establish the cause, and GPU or Neural Engine allocation cannot be inferred from the process peak alone.

## Reading the counts

On the phone, A and T returned identical text on 536 of the 544 base clips and 541 of the 560 additional clips. On the additional set, A and T made 557 and 560 word edits over 10,256 reference words. Character-based scoring yielded 280 and 279 edits over 5,267 reference characters. The paired intervals for both differences include zero. See [paired estimates](paired-errors.csv) for all comparisons, sample counts and interval widths. See [dataset notes](../DATA.md) for the input set. A comparison against the unmodified B mobile host on every item remains open.

On 2,554 jointly matched words out of 2,619 in the Portuguese alignment evaluation, mean absolute boundary error was 19.48 ms with A and 19.47 ms with T. The [paired boundary interval](timing-uncertainty.csv) spans zero. A and T placed both boundaries within 50 ms for 2,095 and 2,097 reference words respectively. Using every reference word as the denominator includes missed or invalid words. This small, two-speaker dataset cannot establish quality in the other languages. [Per-system and common denominators](time-summary.csv) are separate.

## Digital silence

The raw host test supplied 14 digital-silence inputs per arm. A emitted text once. T emitted text three times and hit its token limit on both 35-second silent inputs on each device. B showed the same pattern on Mac. See [per-case data](stress.csv) for timing validity, output size and truncation. These calls exercise model hosts directly. Applications can detect exact all-zero PCM before inference. Such a shortcut should leave low-level speech untouched. The attenuated speech cases are separate.

## Short complete utterances

[All 66 clips](short-pooled.csv) and [three duration groups](short-summary.csv) summarize a separate Common Voice diagnostic. Each implementation sees the same samples four times in alternating order. We exclude the first traversal, take the median per clip over the remaining three and report medians or percentiles across clips. Each faster-than column counts clips where that implementation took strictly less time than the named reference. There are no separate launch replications per item. We include an empty result in the timing summary. The clocks start with a complete input, so time to the first token does not measure live delay. Only aggregates are released, which means the raw clip medians cannot be recomputed from these tables.
