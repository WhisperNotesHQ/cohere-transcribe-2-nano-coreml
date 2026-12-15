# Do Mac and iPhone return the same word times?

We compared the same 224 FLEURS recordings on one M5 MacBook Air and one iPhone 12 mini. This post-hoc check uses the single-window path, known languages and two schedules on the same inputs. Each of 14 languages contributes 16 recordings.

| Comparison | Identical transcripts | Identical final word intervals |
| --- | ---: | ---: |
| M5, V1 vs V2 in each session | 224/224 | 5,322/5,322 |
| iPhone, V1 vs V2 in each session | 224/224 | 5,322/5,322 |
| Same device, session 1 vs 2 for either version | 224/224 | 5,322/5,322 |
| Mac vs iPhone, either version in either session | 224/224 | 5,310/5,322 |

The same 12 intervals differed across devices in both versions and both sessions. Each was in a different clip. We compared the start and end of each word and used the larger absolute difference, counting a word only once. Ten differed by 10 ms, one by 30 ms and one by 130 ms. For the largest difference (Italian, `confirm04it`, word index 33), both starts were 25.34 s. The end was 26.08 s on Mac and 25.95 s on iPhone.

The intermediate CTC arrays differed in three intervals from two other clips, by 80 ms each. These are separate from the final word times. No human word-boundary annotations were used. This check measures agreement. It cannot establish which boundary was closer to speech or identify the hardware or software component responsible.

## Audit

Run `python3 -ISB cross_device.py --check` from this folder with the sibling Decoder-study folder in place. The command uses only the standard library. It compares input digests, frame counts, language codes, full transcript digests, token sequences, word labels, counts and both interval digests in the first and second sets of per-clip files. Only V1 (A) and V2 single (b on Mac, x on iPhone) are included.

* [Every difference](boundary-deltas.csv) gives zero-based word indices and times in milliseconds. The `times` rows are final word intervals. The `ctc` rows refer to the intermediate alignment.
* [Timing arrays for clips with differences](intervals.json) contain complete numeric arrays in seconds for those clips, without text or audio. Each array is checked against its digest in both sessions for both versions.
* The first session used the [Mac](../Decoder-study/results/M5/Transfer/per-clip.csv) and [phone](../Decoder-study/results/A14/Transfer/per-clip.csv) transfer sets. The second used the [Mac](results/M5/Transfer/per-clip.csv) and [phone](results/A14/Transfer/per-clip.csv) sets here.
