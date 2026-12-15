# How the workload changes the result

We compared the public Whisper Notes implementation (A), typealias INT8 (B), the hybrid (T) and the new Whisper Notes decoders. The hybrid uses the typealias recognizer with changes to Swift and word timing. The new decoders use the original Whisper Notes weights.

Read across each group of rows. Each comparison uses the same device, set of inputs and word timing setting. A missing arm means we did not run that comparison. We limited the phone studies after the earlier memory checks. The [first study](Parent-comparison/RESULTS.md) includes the separate short-clip comparison on the phone.

* **Time** covers the timed work after warm-up. Single, Short and Long repeat fixed inputs and show the median seconds per pass. Transfer, Scale, Prefix1s and Prefix2s vary the inputs and show total seconds over all eight blocks. Compare systems in the same study only.
* **Saving** is the median of eight paired percentages relative to A. Each block gets the same weight. Wins count blocks with a shorter time. Negative savings mean that implementation took longer.
* **Peak MiB** shows the median and maximum process high-water mark across the eight accepted runs. The [startup results](START.md) and the [interruptions](Decoder-study/TAILS.md) are reported separately.
* **Differences** counts observations with different text and observations with different timestamped word output relative to A. The two counts can overlap. Identical text can contain the same error. See the [word-level analysis](WORDS.md) and the [ground-truth comparison](Decoder-study/quality/M5/paired-errors.csv).

### Workloads

Single transcribes eight clips in sequence. Transfer uses 224 additional clips in 14 languages. Short uses 66 clips of 2–6 seconds. Long transcribes 33 fixed windows from one 902.945-second English recording. Scale uses the Transfer audio in batches. Repeated passes count as observations of the same audio.

Prefix1s and Prefix2s replay the partial audio available at each update. They measure compute time for the preview text. They omit word timing, microphone capture, waiting for speech and display time. Their last column counts text changes only.

The new single-window decoders are **b** on Mac, **x** on iPhone and **p** for previews. **1** and **2** process groups of two and six independent windows respectively. The [full tables](Decoder-study/TABLES.md) also include the memory-intensive capacity test and the controls for individual changes.

## M5 MacBook Air

Study | Arm | Observations | Time (s) | Saving | Wins | Peak MiB (median / max) | Differences (text / times)
--- | --- | ---: | ---: | ---: | ---: | ---: | ---:
Single | A | 64 | 0.889 | — | — | 101.7 / 107.0 | —
Single | B | 64 | 0.962 | -6.8% | 1/8 | 171.2 / 172.6 | 8 / 64
Single | T | 64 | 0.783 | +12.6% | 8/8 | 118.2 / 121.9 | 8 / 64
Single | b | 64 | 0.738 | +17.8% | 8/8 | 113.5 / 166.7 | 0 / 0
Transfer | A | 224 | 35.955 | — | — | 119.6 / 123.2 | —
Transfer | B | 224 | 37.958 | -5.8% | 0/8 | 239.0 / 242.2 | 7 / 217
Transfer | T | 224 | 33.587 | +6.9% | 8/8 | 141.8 / 149.3 | 7 / 216
Transfer | b | 224 | 32.965 | +13.1% | 7/8 | 139.3 / 158.5 | 0 / 0
Short | A | 528 | 7.163 | — | — | 103.5 / 108.0 | —
Short | B | 528 | 5.880 | +15.7% | 8/8 | 167.9 / 170.1 | 24 / 472
Short | T | 528 | 4.681 | +30.7% | 8/8 | 113.6 / 114.6 | 24 / 472
Short | b | 528 | 5.023 | +27.1% | 8/8 | 112.4 / 113.2 | 0 / 0
Long | A | 264 | 13.338 | — | — | 127.5 / 132.2 | —
Long | B | 264 | 14.113 | -8.5% | 2/8 | 239.9 / 248.2 | 0 / 264
Long | T | 264 | 12.072 | +6.7% | 8/8 | 149.7 / 158.1 | 0 / 264
Long | 2 | 264 | 5.365 | +61.6% | 8/8 | 212.7 / 215.5 | 0 / 0
Scale | A | 224 | 39.212 | — | — | 117.4 / 121.1 | —
Scale | b | 224 | 32.735 | +17.0% | 7/8 | 131.6 / 139.8 | 0 / 0
Scale | 1 | 224 | 19.175 | +49.1% | 8/8 | 115.3 / 130.5 | 0 / 0
Scale | 2 | 224 | 14.767 | +62.7% | 8/8 | 207.1 / 218.0 | 0 / 0
Prefix1s | A | 1,340 | 93.699 | — | — | 94.8 / 98.1 | —
Prefix1s | p | 1,340 | 65.871 | +29.9% | 8/8 | 113.7 / 137.2 | 0
Prefix2s | A | 1,229 | 144.638 | — | — | 98.0 / 103.2 | —
Prefix2s | p | 1,229 | 113.113 | +21.0% | 8/8 | 116.0 / 118.8 | 0

## iPhone 12 mini

Study | Arm | Observations | Time (s) | Saving | Wins | Peak MiB (median / max) | Differences (text / times)
--- | --- | ---: | ---: | ---: | ---: | ---: | ---:
Single | A | 64 | 1.581 | — | — | 64.9 / 127.7 | —
Single | B | 64 | 1.933 | -21.1% | 0/8 | 126.4 / 126.8 | 0 / 64
Single | T | 64 | 1.606 | -1.3% | 2/8 | 111.4 / 112.9 | 0 / 64
Single | x | 64 | 1.229 | +22.4% | 8/8 | 63.2 / 66.7 | 0 / 0
Transfer | A | 224 | 61.157 | — | — | 70.3 / 74.2 | —
Transfer | x | 224 | 49.800 | +18.7% | 8/8 | 93.1 / 96.6 | 0 / 0
Long | A | 264 | 20.766 | — | — | 71.8 / 73.2 | —
Long | T | 264 | 23.221 | -12.0% | 0/8 | 127.4 / 132.1 | 8 / 264
Long | x | 264 | 17.576 | +15.5% | 8/8 | 99.4 / 103.5 | 0 / 0
Long | 1 | 264 | 10.996 | +46.8% | 8/8 | 92.0 / 94.7 | 0 / 0
Scale | A | 224 | 61.396 | — | — | 71.0 / 74.8 | —
Scale | 1 | 224 | 37.551 | +39.5% | 8/8 | 100.5 / 104.2 | 0 / 0
Prefix1s | A | 1,340 | 136.325 | — | — | 58.6 / 62.5 | —
Prefix1s | p | 1,340 | 93.809 | +31.2% | 8/8 | 62.1 / 65.5 | 1
Prefix2s | A | 1,229 | 206.557 | — | — | 62.1 / 65.2 | —
Prefix2s | p | 1,229 | 153.660 | +25.8% | 8/8 | 62.1 / 62.5 | 1

## How often did preview text differ?

Prefix1s replays the start of an utterance every second up to six seconds. Prefix2s does this every two seconds up to 14 seconds. Each interval starts from the same point in the clip. A remaining half second or more adds a final update within the limit. Each row covers 224 recordings. The names describe timing patterns on both devices. These runs use saved speech and measure partial text without word alignment. They exclude capture, keyboard work and screen drawing.

We compare the original and revised text for each update. The next two counts refer only to updates where the text differed. A difference at the last tested length has no following observation. The timing columns give the median, nearest-rank 95th percentile and maximum for individual calls in milliseconds. All measured updates count, including the first use of a longer input.

Device | Pattern | Updates | Text differed | Matched at next update | Differed at last update | Original (ms) | Revised (ms)
--- | --- | ---: | ---: | ---: | ---: | ---: | ---:
Mac | Prefix1s | 1,340 | 0 | 0 | 0 | 56.2 / 163.8 / 314.7 | 43.4 / 104.7 / 205.5
Mac | Prefix2s | 1,229 | 0 | 0 | 0 | 112.5 / 228.1 / 496.4 | 85.4 / 188.3 / 447.8
12 mini | Prefix1s | 1,340 | 1 | 1 | 0 | 86.5 / 218.2 / 298.1 | 63.4 / 142.3 / 200.0
12 mini | Prefix2s | 1,229 | 1 | 1 | 0 | 167.8 / 283.0 / 493.8 | 122.4 / 234.5 / 384.3

On the 12 mini, one Greek preview in Prefix1s differed at three seconds and matched again at four, five and six seconds. One German preview in Prefix2s differed at eight seconds and matched again at ten, twelve and fourteen seconds. Both systems can change their wording as more speech arrives. Agreement here says nothing about which text is closer to the recording.

## What the phone timing excludes

The iPhone had to report a nominal thermal state throughout each measured run. A heat interruption stopped the attempt. After cooling, the phone repeated the entire block in the same order. If one arm had already finished, its time from the interrupted block was also excluded. We call these completed but unpaired runs below. These measurements do not describe sustained use on a warm phone or battery life.

Study | Total launches | Scored | Stopped by thermal check | Completed but unpaired | Stopped arm (count)
--- | ---: | ---: | ---: | ---: | ---
[Single](Decoder-study/results/A14/Single/attempts.csv) | 41 | 32 | 5 | 4 | B (1), T (2), x (2)
[Transfer](Decoder-study/results/A14/Transfer/attempts.csv) | 16 | 16 | 0 | 0 | —
[Long](Decoder-study/results/A14/Long/attempts.csv) | 32 | 32 | 0 | 0 | —
[Scale](Decoder-study/results/A14/Scale/attempts.csv) | 16 | 16 | 0 | 0 | —
[Prefix1s](Decoder-study/results/A14/Prefix1s/attempts.csv) | 16 | 16 | 0 | 0 | —
[Prefix2s](Decoder-study/results/A14/Prefix2s/attempts.csv) | 24 | 16 | 5 | 3 | A (3), p (2)

A thermal check can fail before an arm has done much work. The phone still reflects the preceding launches, so these counts do not identify which decoder generated the heat. The [full study](Decoder-study/TABLES.md) also lists excluded attempts for the component tests.

## Sensitivity to a single block

The Mac ran on a shared system. A file check overlapped part of the first Prefix1s block. A directory inventory overlapped part of the sixth Overlap block. The same load and thermal rules applied throughout. We kept every accepted block in the main results.

As a supplementary check, we recomputed the median paired saving eight times, leaving out each block in turn. The range shows how much one block can move that statistic. It is not a confidence interval. Overlap compares the same six-window decoder with two scheduling changes switched off (3) and both switched on (2).

Mac study | Comparison | All eight blocks | Range across eight sets of seven
--- | --- | ---: | ---:
Prefix1s | A → p | +29.9% | +29.7% to +30.0%
Overlap | 3 → 2 | +15.7% | +14.2% to +17.3%
