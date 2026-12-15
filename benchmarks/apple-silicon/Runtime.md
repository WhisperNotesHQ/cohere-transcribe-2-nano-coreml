# Nano runtime results on Apple silicon

The weights stay the same. We changed the Core ML decoder graphs and Swift code. For a short clip we specialize the attention shapes. For a queue we assign independent windows to separate decoding states. Swift prepares the next window and can align a finished one while decoding continues.

If you already have the weight archive, the update downloads 0.82 MB. The two ZIP files total 519.63 MB for a fresh download. The Mac example builds both decoder paths locally. Each has a 76.2 MB decoder weight file with the same SHA-256. These file sizes do not measure peak memory.

## A short workload and a long recording

The first workload transcribes eight clips totaling 80.22 seconds, one after another. The second uses 33 predefined windows of a 902.945-second English recording assembled from LibriSpeech. Its clock includes input reads and scheduling. Both include word timestamps. The table shows medians of eight warmed runs in seconds. Savings use the median of the eight paired percentages. Peak physical memory is the median of process peaks.

| Device | Workload | First release | typealias INT8 | Hybrid | Current | Time saved vs first | Peak MiB, first → current |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M5 MacBook Air | Single | 0.889 | 0.962 | 0.783 | 0.738 | 17.76% | 101.7 → 113.5 |
| M5 MacBook Air | Long | 13.338 | 14.113 | 12.072 | 5.365 | 61.60% | 127.5 → 212.7 |
| iPhone 12 mini | Single | 1.581 | 1.933 | 1.606 | 1.229 | 22.43% | 64.9 → 63.2 |
| iPhone 12 mini | Long | 20.766 | — | 23.221 | 10.996 | 46.83% | 71.8 → 92.0 |

A is the original Whisper Notes conversion. B is the [typealias INT8 implementation](https://huggingface.co/typealias/cohere-transcribe-2.0-nano-CoreML/tree/1ed760071ce095bb9b489db193529571e70d1c67). T keeps its recognizer and changes the host and alignment. The current runtime uses Whisper Notes weights for both profiles. The single and grouped arms are b and 2 on M5, x and 1 on A14. The dash means no scored typealias Long run on this phone. A [separate diagnostic](Parent-comparison/RESULTS.md) observed an iOS memory warning. We make no claim about the missing result.

### What changes on first use?

Startup can outweigh the speedup. Starting in a new process with system caches available, the median seconds to load and finish the first eight clips were as follows. This excludes app launch, model download and first installation.

| Device | First release | Current, single |
| --- | ---: | ---: |
| M5 MacBook Air | 1.146 | 1.317 |
| iPhone 12 mini | 2.708 | 3.623 |

### What changed in the output?

On each device the single-window path matched the original text and all 5,322 word intervals on 224 held-out FLEURS clips in 14 languages. These comparisons use the original decoder as a reference. They do not establish that the words or their boundaries are correct. See [edits and intervals](WORDS.md) for the other comparisons. Grouping up to six windows on M5 and two on iPhone also preserved text and timing on the 33-window file in all eight repeats. These repeats contain only 33 distinct windows.

We also checked two clean builds on the M5. With either profile, the current single and batch modes reproduced all 2,673 word intervals in 33 windows. The optional original decoder with the M5 profile moved one start from 7.00 to 6.99 seconds in both builds. In a separate queue that placed the clip later, the start returned to 7.00 seconds. All words matched. We have not isolated the cause.

The separate live prefix experiment omitted word timestamps. The iPhone produced two transient text differences, one per schedule. [Workloads and limits](WORKLOADS.md) describes the differing prefixes, the warm-up policy and thermal exclusions. The [runtime](runtime/) exposes final transcription only.

## Component comparisons

Each row uses the arms identified in the [component plan](Decoder-study/evaluation/ABLATION.md). Positive percentages mean less elapsed time. A check mark means the timing and output rules both passed, including the win count and both execution orders. A dash records an inconclusive or negative comparison. Each component has its own baseline. The percentages cannot be added. Overlap uses the 33-window long file on Mac and the eight-clip set on iPhone. Lanes uses the long file on Mac. Other component checks use the eight clips.

| Change | Contrast | M5 | iPhone 12 mini |
| --- | --- | ---: | ---: |
| Extra encoder handles and revised Swift loop | Host a → k | +5.49% (7/8) ✓ | +9.74% (8/8) ✓ |
| Token lookup alone in Swift | Lookups k → w | -42.83% (1/8) – | -0.12% (4/8) – |
| Position lookup alone in Swift | Lookups k → v | +3.52% (6/8) – | +0.27% (5/8) – |
| Both lookups in Swift | Lookups k → f | +7.51% (6/8) – | +10.68% (8/8) ✓ |
| Shorter audio context | Lengths f → m | +3.72% (5/8) – | +0.74% (7/8) – |
| Also shorten token context | Lengths m → p | +2.24% (5/8) – | +2.04% (8/8) – |
| Load short function first | Lengths p → y | +6.93% (6/8) – | +0.40% (6/8) – |
| Shorter contexts and short function first | Lengths f → y | +10.86% (7/8) ✓ | +3.26% (8/8) ✓ |
| Bulk cache copy | Buffers s → p | +1.22% (5/8) – | +0.27% (5/8) – |
| Feature reuse | Buffers t → p | -0.95% (4/8) – | +0.36% (5/8) – |
| Accelerated maximum search | Buffers u → p | +2.42% (5/8) – | +1.16% (7/8) – |
| Three loop changes together | Changes g → p | -0.00% (4/8) – | +1.68% (7/8) – |
| One to two encoder handles | Changes j → n | +5.48% (8/8) ✓ | +9.79% (8/8) ✓ |
| One to three encoder handles | Changes j → p | +6.63% (7/8) ✓ | +9.16% (8/8) ✓ |
| Resident projections including padding change | Start p → r | +5.10% (7/8) ✓ | n/a |
| Resident projections and starting function | Start p → b | +3.97% (5/8) – | n/a |
| Two lanes with resident projections and aligned storage | Lanes 7 → 1 | +13.11% (8/8) ✓ | n/a |
| Prepare the next window ahead | Overlap 3 → 4 | +16.45% (6/8) – | +1.15% (5/8) – |
| Complete alignment separately | Overlap 3 → 5 | +12.83% (6/8) – | +2.37% (6/8) – |
| Both scheduling changes together | Overlap 3 → 2 | +15.74% (8/8) ✓ | -3.72% (2/8) – |
| Resident projections on large inputs | Resident p → x | n/a | +0.06% (5/8) – |
| Resident projections on all inputs | Resident p → r | n/a | +0.66% (8/8) – |

## Check the results

Run `python3 -ISB runtime_tables.py --check` from this directory. [Head-to-head rows](runtime-results.csv) and [component comparisons](runtime-components.csv) report median process times, the middle half of the paired savings, both orders and output differences. For Transfer, Scale and the prefix workloads the median is over the eight groups, which contain different audio. Prefix1s and Prefix2s compare partial text only. See [all contrasts](Decoder-study/TABLES.md), [startup](START.md), [the protocol](Decoder-study/evaluation/PROTOCOL.md) and [raw measurements](Decoder-study/results/).
