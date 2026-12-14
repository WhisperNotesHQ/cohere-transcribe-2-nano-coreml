# Decoder INT8 · free decoding by language

Historical regression on one M5. All 37 large matrices were compressed. A separately rebuilt FP16 control reproduced the shipped reference on both panels. An edit count compares a transcript with a reference. A change count compares the two decoders. Neither is a percentage. Equal totals can hide changes in opposite directions.

Source sentences.csv SHA-256 `1f090098acdd045a588a42fd8ea40d6c8291d57b997388c9ae8debdbd68b46ea`. All primers and the separate diagnostic panel are excluded.

## 544 labelled examples

| Language | Clips | Text Δ | Token IDs Δ | Word labels Δ | Time Δ with same words | Metric | Units | FP16 edits | INT8 edits |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| de | 40 | 0 | 0 | 0 | 0 | WER | 811 | 29 | 29 |
| el | 40 | 1 | 1 | 1 | 0 | WER | 911 | 58 | 57 |
| en | 64 | 0 | 0 | 0 | 0 | WER | 1465 | 68 | 68 |
| es | 40 | 0 | 0 | 0 | 0 | WER | 914 | 25 | 25 |
| fr | 40 | 1 | 1 | 1 | 0 | WER | 1090 | 53 | 53 |
| it | 40 | 0 | 0 | 0 | 0 | WER | 885 | 11 | 11 |
| ja | 40 | 1 | 1 | 1 | 0 | CER | 2083 | 125 | 121 |
| ko | 40 | 1 | 1 | 1 | 0 | CER | 1911 | 66 | 64 |
| nl | 40 | 0 | 0 | 0 | 0 | WER | 959 | 44 | 44 |
| pl | 40 | 1 | 1 | 1 | 0 | WER | 791 | 62 | 62 |
| pt | 40 | 0 | 0 | 0 | 0 | WER | 936 | 43 | 43 |
| vi | 40 | 2 | 2 | 2 | 0 | WER | 1265 | 66 | 67 |
| zh | 40 | 3 | 3 | 0 | 0 | CER | 1512 | 114 | 114 |

Total text changes 10/544. Word label changes 7/544. No endpoint changes for identical word lists.

## 28 upstream examples, unscored

| Language | Clips | Text Δ | Token IDs Δ | Word labels Δ | Time Δ with same words | Metric | Units | FP16 edits | INT8 edits |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| ar | 2 | 0 | 0 | 0 | 0 | — | — | — | — |
| de | 2 | 0 | 0 | 0 | 0 | — | — | — | — |
| el | 2 | 1 | 1 | 1 | 0 | — | — | — | — |
| en | 2 | 0 | 0 | 0 | 0 | — | — | — | — |
| es | 2 | 0 | 0 | 0 | 0 | — | — | — | — |
| fr | 2 | 0 | 0 | 0 | 0 | — | — | — | — |
| it | 2 | 0 | 0 | 0 | 0 | — | — | — | — |
| ja | 2 | 0 | 0 | 0 | 0 | — | — | — | — |
| ko | 2 | 0 | 0 | 0 | 0 | — | — | — | — |
| nl | 2 | 0 | 0 | 0 | 0 | — | — | — | — |
| pl | 2 | 0 | 0 | 0 | 0 | — | — | — | — |
| pt | 2 | 0 | 0 | 0 | 0 | — | — | — | — |
| vi | 2 | 0 | 0 | 0 | 0 | — | — | — | — |
| zh | 2 | 1 | 1 | 0 | 0 | — | — | — | — |

Total text changes 2/28. Word label changes 1/28. No endpoint changes for identical word lists.

- WER on 424 clips, 10027 units. 459 → 459 edits.
- CER on 120 clips, 5506 units. 305 → 299 edits.

Reused examples. This is descriptive evidence, with no claim of equivalence or generalization to other devices. Word confidence is outside the endpoint comparison.
