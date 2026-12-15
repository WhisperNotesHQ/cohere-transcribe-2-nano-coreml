# How much does the choice of recording matter?

The [main comparison](Six-way/) times the same eight recordings on each device. We used the saved call times for two additional checks. These checks were added after the experiment started. They have no effect on which runs or candidates we kept.

1. Add model setup, all eight calls and the eight repeat calls in each fresh process. This measures the total time for exactly two passes with existing system caches. It does not predict when another workload will break even.
2. Take out each recording’s repeat call in turn, then compare the sum of the other seven calls within each block. The range below is the smallest and largest of those eight paired medians. We used the calls as recorded. Omitting a call from the sum cannot undo its effect on caches or heat.

A positive percentage means V2 used less time. We summarize the 12 paired changes against the reference on each row. The second and third columns show separate medians in seconds. The last column counts recordings where V2 had a lower median paired time on the repeat pass. Each clip occurs in a fixed position. Differences between clips can reflect position, content and output length.

## M5 MacBook Air

| Reference | Both passes (s) | V2 both (s) | Both saved | Both wins | Repeat saved | Repeat with one clip omitted | Clips faster |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Whisper Notes V1 | 2.503 | 2.498 | +0.03% | 6/12 | +18.17% | +15.84% to +19.05% | 8/8 |
| typealias INT8 | 4.713 | 2.498 | +42.28% | 12/12 | +25.82% | +24.23% to +27.01% | 8/8 |
| FluidVoice-Labs 8-bit | 4.142 | 2.498 | +35.30% | 11/12 | +48.96% | +47.80% to +50.44% | 8/8 |
| SYMPHONICS | 4.151 | 2.498 | +41.56% | 12/12 | +54.96% | +54.06% to +55.48% | 8/8 |
| FluidInference v4 (adapter) | 5.829 | 2.498 | +52.41% | 12/12 | +64.27% | +63.54% to +64.73% | 8/8 |

## iPhone 12 mini

| Reference | Both passes (s) | V2 both (s) | Both saved | Both wins | Repeat saved | Repeat with one clip omitted | Clips faster |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Whisper Notes V1 | 4.272 | 4.868 | -13.18% | 0/12 | +22.29% | +19.54% to +23.35% | 8/8 |
| typealias INT8 | 8.477 | 4.868 | +42.62% | 12/12 | +36.04% | +34.46% to +37.26% | 8/8 |
| FluidVoice-Labs 8-bit | 5.587 | 4.868 | +13.13% | 12/12 | +48.21% | +44.84% to +49.79% | 8/8 |
| SYMPHONICS | 6.352 | 4.868 | +23.31% | 12/12 | +53.77% | +52.91% to +54.25% | 8/8 |
| FluidInference v4 (adapter) | 7.997 | 4.868 | +39.18% | 12/12 | +64.92% | +64.24% to +65.33% | 8/8 |

The [per-recording table](per-recording.csv) includes every time change and the counts of exact hash matches across 12 repeat calls for the text, the ordered word labels and the numerical intervals separately. Neither agreement with V2 nor a different count of output words measures accuracy. See the [reference-based evaluation](WORDS.md) for the paths it covers.

The [two-pass table](two-passes.csv) contains all 120 paired totals. See [run-order and block checks](SENSITIVITY.md) for a different sensitivity test. To reproduce this page and both CSVs, run `python3 -ISB workload_checks.py --check` here.
