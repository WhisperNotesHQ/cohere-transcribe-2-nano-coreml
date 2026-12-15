# When the text matches but the times move

This is a descriptive follow-up to the 224-recording transfer check. We looked at language groups after seeing the aggregate results. We made no changes to the selected models or thresholds.

For each word we take the larger of the absolute changes in its start and end times. A word whose start and end both changed is counted once. The thresholds are strict and cumulative. A shift of exactly 50 ms does not enter the >50 ms column. Durations are rounded to six decimal places in milliseconds before comparison.

We only match words when the two complete lists of labels agree. The same sentence can have different word splits. The counts for those clips stay in the first three columns and their words are excluded from the rest. Segments and words in one recording are correlated. These are differences between outputs. This set has no independent word-boundary annotations to establish which output is closer to the speech.

A is the public Whisper Notes implementation. B is the typealias INT8 implementation. T keeps the typealias recognizer and changes the host and timing implementation, including the sparse projection. The new single-window paths b on Mac and x on iPhone use the original Whisper Notes weights.

## M5 MacBook Air

[Paired records](Decoder-study/quality/M5/differences.csv)

Pair | Clips | Same text | Same labels | Comparable words | >1 µs | >10 ms | >50 ms | >100 ms | Clips with a shift >50 ms | Max shift (ms)
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → B | 224 | 217 | 186 | 4,011 | 69 | 8 | 7 | 3 | 5 | 4750
A → T | 224 | 217 | 186 | 4,011 | 58 | 5 | 4 | 1 | 4 | 130
A → b | 224 | 224 | 224 | 5,322 | 0 | 0 | 0 | 0 | 0 | 0
B → T | 224 | 224 | 224 | 5,417 | 66 | 52 | 52 | 32 | 14 | 4750
B → b | 224 | 217 | 186 | 4,011 | 69 | 8 | 7 | 3 | 5 | 4750
T → b | 224 | 217 | 186 | 4,011 | 58 | 5 | 4 | 1 | 4 | 130

### B and T by language

Language | Clips | Same text | Same labels | Comparable words | >1 µs | >10 ms | >50 ms | >100 ms | Clips with a shift >50 ms | Max shift (ms)
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
ar | 16 | 16 | 16 | 287 | 2 | 0 | 0 | 0 | 0 | 10
de | 16 | 16 | 16 | 340 | 2 | 0 | 0 | 0 | 0 | 10
el | 16 | 16 | 16 | 362 | 0 | 0 | 0 | 0 | 0 | 0
en | 16 | 16 | 16 | 346 | 0 | 0 | 0 | 0 | 0 | 0
es | 16 | 16 | 16 | 430 | 3 | 0 | 0 | 0 | 0 | 10
fr | 16 | 16 | 16 | 380 | 1 | 0 | 0 | 0 | 0 | 10
it | 16 | 16 | 16 | 414 | 2 | 0 | 0 | 0 | 0 | 10
ja | 16 | 16 | 16 | 658 | 44 | 44 | 44 | 27 | 9 | 1600
ko | 16 | 16 | 16 | 196 | 1 | 1 | 1 | 0 | 1 | 80
nl | 16 | 16 | 16 | 371 | 0 | 0 | 0 | 0 | 0 | 0
pl | 16 | 16 | 16 | 291 | 0 | 0 | 0 | 0 | 0 | 0
pt | 16 | 16 | 16 | 325 | 5 | 2 | 2 | 2 | 1 | 4750
vi | 16 | 16 | 16 | 417 | 1 | 0 | 0 | 0 | 0 | 10
zh | 16 | 16 | 16 | 600 | 5 | 5 | 5 | 3 | 3 | 880

The three largest shifts between B and T, by recording, are listed below. Where shifts tie we sort by input identifier.

Recording | Language | Maximum (ms) | Words over 50 ms
--- | --- | ---: | ---:
confirm09pt | pt | 4750 | 2
confirm02ja | ja | 1600 | 14
confirm00zh | zh | 880 | 2

## iPhone 12 mini

[Paired records](Decoder-study/quality/A14/differences.csv)

Pair | Clips | Same text | Same labels | Comparable words | >1 µs | >10 ms | >50 ms | >100 ms | Clips with a shift >50 ms | Max shift (ms)
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → x | 224 | 224 | 224 | 5,322 | 0 | 0 | 0 | 0 | 0 | 0

## What changes across devices?

We also compared the original A with itself across the same 224 recordings. For Mac versus iPhone, 224 text hashes, 224 word label hashes and 212 complete word interval hashes agreed. An interval hash covers an entire recording. A change in one boundary changes the hash. Comparisons in the tables above are always made within a device.

Run `python3 -IB wordcheck.py Decoder-study --check WORDS.md` after verifying the study. This rebuilds the tables from the exported per-recording counts. It does not need source audio.
