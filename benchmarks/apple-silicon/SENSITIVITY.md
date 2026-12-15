# How sensitive were the comparisons to run order?

We rechecked each paired estimate after omitting one complete block at a time. We also split the blocks in two ways, by which implementation ran first and by the earlier and later halves of the schedule. The numbers are percent time saved. A negative number means the candidate took longer.

These checks were added after the timing protocol was set. They are descriptive and do not replace its criteria. None of the ranges is a confidence interval. Each device is still just one physical unit, and the same clips appear repeatedly.

## Eight-clip six-way comparison

The first table uses the 12-block [separate experiment](Six-way/). It compares V2 against each other implementation on the second pass.

| Device | Comparison | Paired | Wins | Reference first | Candidate first | Early / late | Omit one, min to max |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M5 | A → V | +18.2% | 9/12 | +18.4% | +18.2% | +17.2% / +18.2% | +17.8% to +18.5% |
| M5 | B → V | +25.8% | 10/12 | +19.4% | +28.6% | +21.3% / +26.9% | +24.1% to +27.5% |
| M5 | U → V | +49.0% | 12/12 | +54.3% | +48.8% | +47.9% / +49.6% | +48.6% to +49.3% |
| M5 | F → V | +64.3% | 12/12 | +67.7% | +58.8% | +61.0% / +64.6% | +64.1% to +64.5% |
| M5 | S → V | +55.0% | 12/12 | +47.7% | +57.4% | +47.7% / +59.3% | +53.8% to +56.1% |
| A14 | A → V | +22.3% | 12/12 | +22.1% | +22.5% | +22.0% / +23.1% | +22.3% to +22.3% |
| A14 | B → V | +36.0% | 12/12 | +36.3% | +36.0% | +36.4% / +35.7% | +35.9% to +36.2% |
| A14 | U → V | +48.2% | 12/12 | +47.5% | +48.4% | +48.4% / +47.4% | +48.1% to +48.4% |
| A14 | F → V | +64.9% | 12/12 | +64.8% | +65.0% | +64.9% / +65.0% | +64.9% to +65.0% |
| A14 | S → V | +53.8% | 12/12 | +53.9% | +53.7% | +53.8% / +53.8% | +53.8% to +53.8% |

A and V denote Whisper Notes V1 and V2. B is typealias INT8, U is FluidVoice-Labs 8-bit, S is SYMPHONICS and F is the earlier FluidInference q8 model in our v4 adapter.

## Decoder study

These are separate eight-block comparisons against the original. Lowercase b and x denote the single-clip candidates. The long-file paths use six lanes on the Mac (2) or two on the phone (1). The lookup rows compare the unmodified graph for this host (k) to token only (w), position only (v) and both (f).

| Device | Comparison | Paired | Wins | Reference first | Candidate first | Early / late | Omit one, min to max |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M5 | Long A → 2 | +61.6% | 8/8 | +63.4% | +59.8% | +64.0% / +59.8% | +60.0% to +63.2% |
| M5 | Lookups k → f | +7.5% | 6/8 | +7.5% | +10.0% | +7.5% / +14.0% | +7.3% to +7.8% |
| M5 | Lookups k → w | -42.8% | 1/8 | -23.8% | -70.2% | -55.8% / -36.7% | -45.8% to -39.9% |
| M5 | Lookups k → v | +3.5% | 6/8 | +3.5% | +11.6% | +5.2% / +1.4% | +2.0% to +5.1% |
| M5 | Single A → b | +17.8% | 8/8 | +16.5% | +18.5% | +17.0% / +18.0% | +17.6% to +17.9% |
| A14 | Long A → 1 | +46.8% | 8/8 | +46.2% | +47.5% | +47.0% / +46.3% | +46.7% to +47.0% |
| A14 | Lookups k → f | +10.7% | 8/8 | +10.3% | +10.8% | +10.4% / +10.7% | +10.4% to +10.9% |
| A14 | Lookups k → v | +0.3% | 5/8 | +1.0% | -0.8% | -0.7% / +1.5% | +0.0% to +0.5% |
| A14 | Lookups k → w | -0.1% | 4/8 | -1.6% | +0.7% | -0.6% / -0.0% | -0.4% to +0.2% |
| A14 | Single A → x | +22.4% | 8/8 | +22.4% | +22.9% | +21.7% / +22.8% | +22.4% to +22.5% |

## Reading the ranges

Each median in the main tables uses all eligible blocks. In the last column, the eight-block study recomputes the median eight times on seven blocks. The twelve-block study uses eleven blocks at a time. A change in sign in either half, run order or omission check calls for caution. Consistent direction alone does not establish a general speed advantage.

The following rows above changed direction or reached zero in at least one check.

- A14 Lookups k → v
- A14 Lookups k → w

[All checks](sensitivity.csv) include the individual pairs and the result of each omission, plus separate rows for first use, CPU or memory where measured. Run `python3 -ISB robustness.py --check` in this directory to recompute them from the individual process records.
