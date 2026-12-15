# How variable was model loading?

We looked at this after seeing long loads on the phone. The scored results use the original inclusion rules. Single and Profiles are two sessions on the same eight clips after setup. The machines could reuse system caches. Neither session estimates a typical first install.

## What the scored runs include

Values are seconds. Each row covers eight separate processes. Load ends before the first transcription. The last column adds the time for the first pass over all eight clips within each process, then takes the median. The repeat pass runs in the same process.

| Device | Session | Arm | Load min | Load median | Load max | Load + first pass |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| M5 MacBook Air | Single | A | 0.216 | 0.237 | 0.369 | 1.146 |
| M5 MacBook Air | Single | B | 1.558 | 1.587 | 1.649 | 2.580 |
| M5 MacBook Air | Single | T | 0.058 | 0.060 | 0.064 | 1.741 |
| M5 MacBook Air | Single | b | 0.313 | 0.343 | 2.291 | 1.317 |
| iPhone 12 mini | Single | A | 0.456 | 1.027 | 4.616 | 2.708 |
| iPhone 12 mini | Single | B | 3.959 | 4.362 | 4.493 | 6.440 |
| iPhone 12 mini | Single | T | 0.108 | 0.111 | 0.113 | 4.177 |
| iPhone 12 mini | Single | x | 0.661 | 1.235 | 1.264 | 3.623 |
| M5 MacBook Air | Profiles | A | 0.228 | 0.246 | 0.305 | 1.181 |
| M5 MacBook Air | Profiles | b | 0.346 | 0.380 | 2.163 | 1.740 |
| M5 MacBook Air | Profiles | p | 0.411 | 0.432 | 0.471 | 1.795 |
| M5 MacBook Air | Profiles | x | 0.349 | 0.388 | 2.211 | 1.780 |
| iPhone 12 mini | Profiles | A | 0.445 | 0.488 | 4.044 | 2.177 |
| iPhone 12 mini | Profiles | b | 0.658 | 0.700 | 0.720 | 2.519 |
| iPhone 12 mini | Profiles | p | 0.739 | 0.761 | 4.373 | 3.019 |
| iPhone 12 mini | Profiles | x | 0.653 | 0.687 | 0.725 | 2.987 |

A is the original release. The chosen single-clip profiles are b on Mac and x on iPhone. B is typealias INT8. T is the hybrid trial and p is an intermediate configuration. See [the study](README.md) for the full protocol.

## What happened outside those runs

A failed precondition or temperature check invalidates a whole block, including earlier completed launches in the same attempt. Skipped entries failed a precondition before launch. Some processes stopped before emitting a load event. We retain those rows with a blank load. The last column reports the longest observed load among excluded launches only. It includes neither a download nor subsequent transcription. The traces do not tell us how much time went into OS compilation or cache preparation.

| Device | Session | Skipped | Launched | Excluded | Excluded with load | Largest excluded load |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| M5 MacBook Air | Single | 0 | 32 | 0 | 0 | — |
| iPhone 12 mini | Single | 0 | 41 | 9 | 8 | 54.54 s (x) |
| M5 MacBook Air | Profiles | 1 | 35 | 3 | 3 | 0.46 s (p) |
| iPhone 12 mini | Profiles | 0 | 35 | 3 | 2 | 53.85 s (b) |

See [each iPhone launch](phone-loads.csv) and [all recorded loads](load-events.csv). The SHA-256 keys match the two studies’ attempt ledgers. Do not count exclusions as zero or use these maxima as a representative startup cost.

## Does one scored block drive the result?

We omitted each of the eight pairs in turn, keeping the other seven. The last two columns span the eight recalculated medians. Positive values mean less time with the chosen profile. This sensitivity check does not estimate a population confidence interval.

| Device | Session | Pair | Scope | All eight | Low | High |
| --- | --- | --- | --- | ---: | ---: | ---: |
| M5 MacBook Air | Single | A → b | Load + first pass | -15.48% | -16.01% | -14.95% |
| M5 MacBook Air | Single | A → b | Repeat pass | +17.76% | +17.63% | +17.89% |
| iPhone 12 mini | Single | A → x | Load + first pass | -23.61% | -31.50% | -15.71% |
| iPhone 12 mini | Single | A → x | Repeat pass | +22.43% | +22.40% | +22.45% |
| M5 MacBook Air | Profiles | A → b | Load + first pass | -30.77% | -35.39% | -26.16% |
| M5 MacBook Air | Profiles | A → b | Repeat pass | +1.41% | -2.28% | +5.09% |
| iPhone 12 mini | Profiles | A → x | Load + first pass | -36.64% | -37.19% | -36.10% |
| iPhone 12 mini | Profiles | A → x | Repeat pass | +23.71% | +23.52% | +23.91% |

Run `python3 -ISB loads.py --check` from this directory to recompute the tables and the phone ledger from the recorded events and scored process files.
