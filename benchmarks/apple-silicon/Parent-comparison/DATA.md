# Where the samples come from

The package contains derived counts, hashes and measurements. You need your own access to each dataset to run inference. No speech, reference texts or decoded sentences are included. A hash of an output can confirm equality but cannot demonstrate that the output is correct.

| Set | Source | What it measures |
| --- | --- | --- |
| 8 clips, 80.22 s | [FLEURS test](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd), Google, CC BY 4.0 | Frozen four-language repeated workload |
| 544 clips | 520 FLEURS test clips in 13 languages and 24 English clips from [LibriSpeech test-other](https://www.openslr.org/12/), Panayotov, Chen, Povey and Khudanpur, CC BY 4.0 | Prior speech test set |
| 28 clips | [Cohere Labs Nano example audio](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano/tree/bb5db01cc62986c11ea68c7e141ca95a262cc35b/tests) | Upstream examples, kept separate |
| 560 clips | FLEURS test, 40 per language across all 14 | Follow-up disjoint by PCM and within-language normalized text from the sets above |
| 399 clips | [FalaBrasil MF](https://huggingface.co/datasets/falabrasil/mf/tree/0e4a0ae1762f3e461fc9f753216d9116d74bdc20), [corpus description](https://github.com/falabrasil/speech-datasets#mf-malefemale-for-forced-phonetic-alignment) and [Batista et al.](https://doi.org/10.1186/s13634-022-00844-9) | Word intervals in Brazilian Portuguese read by two speakers |
| 66 short utterances | Common Voice 22 test, Mozilla and contributors | Diagnostic only. Aggregate results, no individual records or inputs in this release |
| 60 artificial cuts, 24 offset examples, 30 stress cases | Derived from the same eight inputs plus digital silence | Shape switching, equivariance and extreme inputs, never extra accuracy data |

The 560 examples come from a pre-existing local pool. Within each language we excluded every duplicate PCM digest or normalized reference in the original sets and took one utterance per normalized sentence in deterministic digest order. The exact sample IDs and hashes are frozen in samples.csv. This controls overlap with these named test sets. It cannot rule out exposure in earlier development or pretraining.

## Local layout

prepare.py reads 16 kHz mono PCM, signed 16-bit little endian. Each samples.csv row has a pcm_sha256 field. Put the raw payload in a file named by that hex digest plus .pcm or the corresponding WAV plus .wav under your local source folder. Alternatively put each WAV under the source path in the CSV. The LibriSpeech source is an utterance ID, to which the script adds .wav. For the other WAVs, preserve the source path and filename. Convert lossless FLAC to PCM16 without changing gain, sample rate or boundaries. The script checks all bytes after stripping WAV headers.

For scoring, supply transcripts.json in the source folder, mapping each CSV id to the reference string. The script checks the normalized digest. See normalizer.py for the exact case folding, normalization, punctuation and tokenization. Use raw transcriptions for FLEURS when available and check the digest. The script does not accept near matches. The timing-only MF evaluation needs the two compressed archives in a separate directory. The exact archive hashes are in mf-inputs.json. Archive reads are in memory.

The MF tier parser retains positive word spans with nonempty normalized labels. Two TextGrids (F-081 and M-081) declare 11 word-tier intervals and contain 10. Both cover the tier through its end. We used the actual entries. Three word boundaries or boundary pairs differ from a phone tier edge at microsecond resolution. These cases remain in the analysis. The authors describe manual phone alignment. The supplied word tier is our timing reference. We have no basis for claiming independent manual verification of each word boundary or generalization to other languages.

For Common Voice we used complete one-to-four-word examples in German, English, Spanish, French, Italian, Dutch, Polish and Portuguese from the local pool. All available utterances up to 2 s were retained and three examples per language per longer bin were chosen by source-ID digest order. No per-clip information from that set is redistributed. The aggregates alone do not support a fully independent rerun of those 66 clips.
