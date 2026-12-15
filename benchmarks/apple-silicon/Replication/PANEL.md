# Six implementations on a second schedule

We repeated all six paths after preparing the caches again. The device-specific binaries, model files, bridge code, word timing setting and eight recordings are identical. The second session uses two new balanced squares. We retained the [first](../Six-way/) and [second](../Repeat-panel/) sessions separately. Two schedules on one device provide repeated timings, not 24 independent devices or 192 independent recordings.

Each session has 12 matched blocks per device. Times below are the median of 12 sums, one per process, for the eight repeat calls. Peak includes model setup and both passes. A positive change means V2 saved time compared with the named implementation. The percentage is a median of paired changes. The count gives the number of blocks with a shorter V2 repeat.

## M5 MacBook Air

| Implementation | First (s) | Second (s) | V2 saved, first | Wins | V2 saved, second | Wins | Peak MiB, first / second |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Whisper Notes V2 | 0.970 | 0.732 | — | — | — | — | 106.1 / 109.9 |
| Whisper Notes V1 | 1.149 | 0.902 | +18.17% | 9/12 | +17.73% | 12/12 | 100.6 / 100.9 |
| typealias INT8 | 1.358 | 1.129 | +25.82% | 10/12 | +35.71% | 12/12 | 178.8 / 175.4 |
| FluidVoice-Labs 8-bit | 1.988 | 1.494 | +48.96% | 12/12 | +49.94% | 12/12 | 106.4 / 106.5 |
| SYMPHONICS | 2.129 | 1.814 | +54.96% | 12/12 | +59.10% | 12/12 | 181.4 / 184.4 |
| FluidInference v4 (adapter) | 2.735 | 2.462 | +64.27% | 12/12 | +70.08% | 12/12 | 189.6 / 193.5 |

## iPhone 12 mini

| Implementation | First (s) | Second (s) | V2 saved, first | Wins | V2 saved, second | Wins | Peak MiB, first / second |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Whisper Notes V2 | 1.229 | 1.231 | — | — | — | — | 63.7 / 66.7 |
| Whisper Notes V1 | 1.585 | 1.587 | +22.29% | 12/12 | +22.42% | 12/12 | 65.1 / 67.3 |
| typealias INT8 | 1.921 | 1.916 | +36.04% | 12/12 | +35.64% | 12/12 | 123.8 / 123.9 |
| FluidVoice-Labs 8-bit | 2.372 | 2.363 | +48.21% | 12/12 | +47.87% | 12/12 | 79.3 / 79.3 |
| SYMPHONICS | 2.661 | 2.660 | +53.77% | 12/12 | +53.68% | 12/12 | 134.8 / 134.8 |
| FluidInference v4 (adapter) | 3.497 | 3.496 | +64.92% | 12/12 | +64.79% | 12/12 | 261.4 / 261.7 |

## Sensitivity

See the [same-program check](VARIATION.md) for the spread when one implementation runs twice in the same position.

0 of the 20 repeat-time contrasts changed direction or reached zero in at least one order, half-session or leave-one-block check. The [sensitivity table](panel-sensitivity.csv) contains all 80 paired estimates for setup through the first clip, setup through the first pass, repeat time and peak memory. The [input checks](panel-per-recording.csv) and [two-pass totals](panel-two-passes.csv) extend the [original analysis](../RECORDINGS.md) to the second session.

0 of 40 comparisons across the four metrics changed direction between session medians or reached zero.

## First use and output

The [preparation log](panel-preparation.csv) lists setup times from the two unscored preparation stages, including any interrupted blocks. These are incidental observations. We did not reset system caches, control compilation or start from a fresh OS install. Neither the preparation observations nor the scored first pass measures time from opening the app to a visible transcript.

- M5. Across six paths and eight recordings, 0/48 path–recording combinations produced a different set of repeat texts between the two sessions. The corresponding count for exact word intervals was 0/48.
- A14. Across six paths and eight recordings, 0/48 path–recording combinations produced a different set of repeat texts between the two sessions. The corresponding count for exact word intervals was 0/48.

The [output check](panel-output.csv) compares sets of hashes for the same path and recording across sessions. Agreement within one path does not tell us whether the words or timestamps are correct. Hash changes can include spelling, punctuation or small numerical differences. See the [14-language checks](../WORDS.md) for the recognition paths they cover.

Run `python3 -ISB repeat_panel.py --check` here to verify both six-way datasets and regenerate this page.
