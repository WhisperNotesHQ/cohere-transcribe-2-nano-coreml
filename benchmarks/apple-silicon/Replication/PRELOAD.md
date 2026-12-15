# Which decoder function loads first?

This follow-up separates the cost of loading a function from the cost of using it. We added the analysis after seeing a reversal in the warmed Mac timings. It uses existing trials and keeps both schedules.

Every process starts with the same 4.38 s English recording (`en_us/0003`). The benchmark loads one decoder function in advance and loads others when needed. The initial function changes within each pair. The rule that selects a function for each utterance stays the same. See [Forward.swift](../Decoder-study/Sources/Forward.swift) and the [configuration records](controls/).

* **p → y** uses the experimental selector on both devices. The initial function changes from `fresh` to `tiny`. We include every bench group containing this pair. In each session the Lengths group runs it alongside f and m. The Mac Start group runs it alongside r and b. The phone Resident group runs it alongside x and r. These groups share the same first recording. We report them separately.
* **r → b** uses the resident decoder on the Mac. The initial function changes from `crossLarge` to `crossSmall`. The Mac single-file example uses `b`. The phone example uses a separate profile, `x`.

## Paired time saved

Each cell gives the median of eight paired percentage changes and the number of blocks in which the second version finished sooner. Positive values mean less time. A minus sign means more time.

| Device, group and pair | Session | Load alone | First call alone | Load + first clip | Load + eight clips | Warm eight clips |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M5 MacBook Air · Lengths · p → y | 1 | +2.3% (4/8) | +80.2% (8/8) | +35.0% (8/8) | +15.7% (7/8) | +6.9% (6/8) |
| M5 MacBook Air · Lengths · p → y | 2 | +3.4% (5/8) | +78.8% (8/8) | +35.0% (8/8) | +16.1% (6/8) | -16.3% (3/8) |
| M5 MacBook Air · Start · p → y | 1 | +0.0% (4/8) | +79.9% (8/8) | +31.0% (8/8) | +11.0% (8/8) | +3.4% (5/8) |
| M5 MacBook Air · Start · p → y | 2 | +13.9% (8/8) | +83.4% (8/8) | +45.0% (8/8) | +19.5% (8/8) | -20.6% (3/8) |
| iPhone 12 mini · Lengths · p → y | 1 | -0.8% (3/8) | +70.1% (8/8) | +29.8% (8/8) | +12.5% (8/8) | +0.4% (6/8) |
| iPhone 12 mini · Lengths · p → y | 2 | -1.4% (1/8) | +70.1% (8/8) | +29.8% (7/8) | +10.7% (7/8) | +0.1% (4/8) |
| iPhone 12 mini · Resident · p → y | 1 | +3.0% (5/8) | +71.9% (8/8) | +33.2% (8/8) | +15.1% (8/8) | +0.4% (6/8) |
| iPhone 12 mini · Resident · p → y | 2 | +5.3% (6/8) | +69.2% (8/8) | +31.7% (8/8) | +13.3% (8/8) | +0.3% (6/8) |
| M5 MacBook Air · Start · r → b | 1 | +0.3% (5/8) | +74.6% (8/8) | +30.0% (8/8) | +11.4% (8/8) | -0.9% (3/8) |
| M5 MacBook Air · Start · r → b | 2 | -14.4% (3/8) | +73.5% (8/8) | +23.2% (7/8) | +8.4% (5/8) | -7.0% (3/8) |

## Reading the clocks

The first call includes the complete transcript and word times for the first recording. The load plus first clip column adds the measured model load and first transcription for each process before pairing. The first pass includes the first clip. The warm pass repeats the same eight recordings. The columns overlap. Adding their percentages would double-count work.

Preloading the function used by the first short recording can avoid loading a second function immediately. Longer first recordings can take a different path. This test covers one fixed first recording on the same two physical units, with system caches available. It excludes download, installation, process launch, microphone capture and UI time. It cannot predict the time to the first live subtitle.

Read [the paired observations](preload-pairs.csv) and [the estimates](preload-estimates.csv) for milliseconds, execution-order splits and leave-one-block-out checks. Each session pairs the two configurations within its own blocks. Run `python3 -ISB first_call.py --check` to recompute all 50 estimates.
