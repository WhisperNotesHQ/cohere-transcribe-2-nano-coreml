# What repeated on a new schedule?

We repeated the measurements on the same M5 MacBook Air and iPhone 12 mini with the same programs and a new, balanced order. These runs check sensitivity to timing, scheduling and the chosen settings. The speech inputs and devices are the same. See the [protocol](PROTOCOL.md) and [separate repeat of all six implementations](PANEL.md).

Each percentage is the median time saved across eight paired blocks. A negative change is a slowdown. The count reports how often the candidate took less time. We call a reduction clear in both sessions only if each passed the original descriptive rule, including the check in both orders. This rule is a consistency screen for timing alone. The [full results](sessions.csv) also report changes in output, absolute times and peak memory.

[Load times and excluded attempts](LOADS.md) include startup ranges, phone launches that did not qualify, and a sensitivity check that leaves out one paired block at a time.

In the 224-clip transfer test, V1 and V2 agreed on all 5,322 word intervals on the same device. [Twelve intervals differed between devices](CROSS-DEVICE.md), in both versions and both sessions.

Two kinds of interruption were kept separate. In addition to thermal exclusions, the first host copy of some completed phone logs was empty. We retrieved the completed logs from the same launches and checked the run identifiers. We excluded every process in each affected attempt, including the recovered process, then repeated that block in its original order. The controller had exited before recording a duration and exit code for those copies. Both fields remain blank. Block and attempt numbers start at zero.

* [Lookups](results/A14/Lookups/attempts.csv), block 4, attempt 0. Excluded 3 launches.
* [Resident](results/A14/Resident/attempts.csv), block 5, attempt 0. Excluded 4 launches.

## M5 MacBook Air

| Question | Pair | First | Wins | Second | Wins | Timing |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Repeat speech | A → b | +17.76% | 8/8 | +1.41% | 4/8 | positive medians only |
| New recordings | A → b | +13.10% | 7/8 | +16.11% | 7/8 | clear in both |
| Short prefixes | A → p | +29.87% | 8/8 | +30.34% | 8/8 | clear in both |
| Longer prefixes | A → p | +20.96% | 8/8 | +25.79% | 8/8 | clear in both |
| Long file, six lanes | A → 2 | +61.60% | 8/8 | +64.26% | 8/8 | clear in both |
| Long file, two lanes | A → 1 | +47.97% | 8/8 | +50.41% | 8/8 | clear in both |
| Extra encoder handles and revised Swift loop | a → k | +5.49% | 7/8 | +30.86% | 7/8 | clear in both |
| Token lookup alone in Swift | k → w | -42.83% | 1/8 | -36.13% | 0/8 | slower in both medians |
| Position lookup alone in Swift | k → v | +3.52% | 6/8 | +3.49% | 6/8 | positive medians only |
| Both lookups in Swift | k → f | +7.51% | 6/8 | +10.30% | 6/8 | positive medians only |
| Shorter audio context | f → m | +3.72% | 5/8 | +11.58% | 6/8 | positive medians only |
| Also shorten token context | m → p | +2.24% | 5/8 | +13.84% | 6/8 | positive medians only |
| Load short function first | p → y | +6.93% | 6/8 | -16.31% | 3/8 | direction changed |
| Shorter contexts and short function first | f → y | +10.86% | 7/8 | +23.00% | 7/8 | clear in both |
| Bulk cache copy | s → p | +1.22% | 5/8 | +14.14% | 5/8 | positive medians only |
| Feature reuse | t → p | -0.95% | 4/8 | +7.49% | 6/8 | direction changed |
| Accelerated maximum search | u → p | +2.42% | 5/8 | -9.86% | 3/8 | direction changed |
| Three loop changes together | g → p | -0.00% | 4/8 | +25.20% | 7/8 | direction changed |
| One to two encoder handles | j → n | +5.48% | 8/8 | +2.93% | 4/8 | positive medians only |
| One to three encoder handles | j → p | +6.63% | 7/8 | +27.32% | 5/8 | positive medians only |
| Resident projections including padding change | p → r | +5.10% | 7/8 | +2.00% | 4/8 | positive medians only |
| Resident projections and starting function | p → b | +3.97% | 5/8 | -0.25% | 4/8 | direction changed |
| Prepare the next window ahead | 3 → 4 | +16.45% | 6/8 | +11.44% | 7/8 | positive medians only |
| Complete alignment separately | 3 → 5 | +12.83% | 6/8 | +8.16% | 6/8 | positive medians only |
| Both scheduling changes together | 3 → 2 | +15.74% | 8/8 | +18.14% | 8/8 | clear in both |

## iPhone 12 mini

| Question | Pair | First | Wins | Second | Wins | Timing |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Repeat speech | A → x | +22.43% | 8/8 | +23.71% | 8/8 | clear in both |
| New recordings | A → x | +18.68% | 8/8 | +18.37% | 8/8 | clear in both |
| Short prefixes | A → p | +31.20% | 8/8 | +31.35% | 8/8 | clear in both |
| Longer prefixes | A → p | +25.77% | 8/8 | +26.64% | 8/8 | clear in both |
| Long file, two lanes | A → 1 | +46.83% | 8/8 | +47.86% | 8/8 | clear in both |
| Extra encoder handles and revised Swift loop | a → k | +9.74% | 8/8 | +10.51% | 8/8 | clear in both |
| Token lookup alone in Swift | k → w | -0.12% | 4/8 | +0.71% | 5/8 | direction changed |
| Position lookup alone in Swift | k → v | +0.27% | 5/8 | -0.94% | 3/8 | direction changed |
| Both lookups in Swift | k → f | +10.68% | 8/8 | +10.82% | 8/8 | clear in both |
| Shorter audio context | f → m | +0.74% | 7/8 | +0.29% | 6/8 | positive medians only |
| Also shorten token context | m → p | +2.04% | 8/8 | +2.47% | 8/8 | positive medians only |
| Load short function first | p → y | +0.40% | 6/8 | +0.07% | 4/8 | positive medians only |
| Shorter contexts and short function first | f → y | +3.26% | 8/8 | +2.62% | 8/8 | positive medians only |
| Bulk cache copy | s → p | +0.27% | 5/8 | +0.18% | 6/8 | positive medians only |
| Feature reuse | t → p | +0.36% | 5/8 | -0.05% | 4/8 | direction changed |
| Accelerated maximum search | u → p | +1.16% | 7/8 | +1.64% | 8/8 | positive medians only |
| Three loop changes together | g → p | +1.68% | 7/8 | +1.91% | 8/8 | positive medians only |
| One to two encoder handles | j → n | +9.79% | 8/8 | +10.59% | 8/8 | clear in both |
| One to three encoder handles | j → p | +9.16% | 8/8 | +10.93% | 8/8 | clear in both |
| Resident projections on large inputs | p → x | +0.06% | 5/8 | +0.13% | 5/8 | positive medians only |
| Resident projections on all inputs | p → r | +0.66% | 8/8 | +0.18% | 4/8 | positive medians only |
| Prepare the next window ahead | 3 → 4 | +1.15% | 5/8 | +2.82% | 7/8 | positive medians only |
| Complete alignment separately | 3 → 5 | +2.37% | 6/8 | +4.01% | 7/8 | positive medians only |
| Both scheduling changes together | 3 → 2 | -3.72% | 2/8 | -1.95% | 1/8 | slower in both medians |

## Same workload and settings

The first scheduling test used six lanes and a 33-window file on the Mac, two lanes and eight clips on the phone. That comparison cannot isolate the device. These additional controls use the same input files and the specified number of lanes. All pairs use the second schedule. The [controls table](controls.csv) includes output differences and order-specific changes.

A is the original. In the single-window rows, b is the Mac choice and x is the phone choice. The change from b to x measures the effect of selecting the phone profile. For queues, 3 runs sequential stages, 4 prepares the next input early and 5 handles alignment separately. Both 2 and 1 enable both changes in the two-lane controls. Tag 1 always uses two lanes. See [the exact profile and roster changes](controls/).

| Input | Lanes | Pair | M5 Air | Wins | 12 mini | Wins |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| 8 clips | single | A → p | +4.63% | 4/8 | +23.64% | 8/8 |
| 8 clips | single | A → b | +1.41% | 4/8 | +23.89% | 8/8 |
| 8 clips | single | A → x | -11.13% | 2/8 | +23.71% | 8/8 |
| 8 clips | single | p → x | -21.95% | 2/8 | -0.02% | 4/8 |
| 8 clips | single | p → b | -22.51% | 1/8 | +0.39% | 7/8 |
| 8 clips | single | b → x | -20.27% | 3/8 | -0.31% | 0/8 |
| 8 clips | 2 | 3 → 4 | -11.40% | 3/8 | +2.82% | 7/8 |
| 8 clips | 2 | 3 → 5 | +11.81% | 5/8 | +4.01% | 7/8 |
| 8 clips | 2 | 3 → 2 | -2.59% | 4/8 | -1.95% | 1/8 |
| 33 windows | 2 | A → 1 | +45.87% | 8/8 | +47.86% | 8/8 |
| 33 windows | 2 | 3 → 4 | +4.46% | 5/8 | +3.83% | 8/8 |
| 33 windows | 2 | 3 → 1 | +0.33% | 4/8 | +5.76% | 8/8 |
| 8 clips | 6 | 3 → 4 | +19.06% | 6/8 | — | — |
| 8 clips | 6 | 3 → 5 | +11.52% | 4/8 | — | — |
| 8 clips | 6 | 3 → 2 | +12.13% | 6/8 | — | — |
| 33 windows | 6 | 3 → 4 | +11.44% | 7/8 | — | — |
| 33 windows | 6 | 3 → 5 | +8.16% | 6/8 | — | — |
| 33 windows | 6 | 3 → 2 | +18.14% | 8/8 | — | — |

The six-lane tests ran only on the Mac. We did not change the mobile memory limits. The Mac long-file comparison includes capacity controls. The phone comparison includes two-lane scheduling controls. The long-file group contains different companion arms in the two sessions.

## Repeated output checks

The [complete list](output-differences.csv) records any input where text or word intervals differed within either session for the comparisons above. We match the audio digest, identifier, language and sample count before comparing the two sessions. A preview here is one prefix and does not measure a complete recording or final transcription.

| Device | Task | Pair | First text / intervals | Second text / intervals | Different in both | Unique inputs |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| M5 MacBook Air | Single | A → b | 0 / 0 | 0 / 0 | 0 | 8 |
| M5 MacBook Air | Transfer | A → b | 0 / 0 | 0 / 0 | 0 | 224 |
| M5 MacBook Air | Prefix1s | A → p | 0 / 0 | 0 / 0 | 0 | 1340 |
| M5 MacBook Air | Prefix2s | A → p | 0 / 0 | 0 / 0 | 0 | 1229 |
| M5 MacBook Air | Long | A → 2 | 0 / 0 | 0 / 0 | 0 | 33 |
| iPhone 12 mini | Single | A → x | 0 / 0 | 0 / 0 | 0 | 8 |
| iPhone 12 mini | Transfer | A → x | 0 / 0 | 0 / 0 | 0 | 224 |
| iPhone 12 mini | Prefix1s | A → p | 1 / 0 | 1 / 0 | 1 | 1340 |
| iPhone 12 mini | Prefix2s | A → p | 1 / 0 | 1 / 0 | 1 | 1229 |
| iPhone 12 mini | Long | A → 1 | 0 / 0 | 0 / 0 | 0 | 33 |

Text and interval counts refer to paired observations. The last two columns count unique inputs. The preview has no word alignment. See the [same arm across sessions](within-arm.csv) for changes in exact output on the same audio, including word labels and token identifiers. [Other metrics](metrics.csv) include CPU, peak footprint and setup with the first pass for Single.

Run `python3 -ISB reproduce.py --check` here to regenerate all tables above and check order, temperature, program digests, input identity and every eight-block analysis. The adjacent [decoder study](../Decoder-study/) supplies the unchanged measurement code.
