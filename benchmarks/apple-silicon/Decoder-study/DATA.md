# Speech inputs and credits

The kit contains manifests, digests and derived statistics. It includes neither recordings nor decoded or reference text. Use copies of the original datasets obtained under their respective terms. Do not post raw logs. The file loaders validate audio identity with SHA-256. [Replay instructions](REPLAY.md) describe the expected layout.

| Input | Source | Use |
| --- | --- | --- |
| 8 utterances | [Google FLEURS, test split](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd), CC BY 4.0 | Repeated workload of 80.22 seconds and unscored warm-up |
| 56 development utterances | FLEURS test, 4 per language | Search and preliminary screening |
| 224 additional utterances | FLEURS test, 16 per language | Transfer, Scale and prefixes. Each of eight folds has two examples per language |
| 66 short utterances | 58 FLEURS test and 8 [LibriSpeech test-other](https://www.openslr.org/12/) | All whole inputs above 2 seconds and up to 6 seconds from the prior 544 and 560 sets |
| 184 utterances in 33 windows | [LibriSpeech test-clean](https://www.openslr.org/12/), Vassil Panayotov, Guoguo Chen, Daniel Povey and Sanjeev Khudanpur, CC BY 4.0 | A 902.945 second concatenation of English read speech with fixed cuts |

The two LibriSpeech sets share the same attribution. For FLEURS see [Conneau et al.](https://arxiv.org/abs/2205.12446). See the [CC BY 4.0 terms](https://creativecommons.org/licenses/by/4.0/). The evaluation converts audio to mono PCM16 at 16 kHz and normalizes written references for scoring. Longer excerpts are concatenated and cut into the fixed windows listed above. Prefix tasks take only the beginning of a recording.

[Selection and reservations](evaluation/PROTOCOL.md) describe the exclusions. [sets/sources.csv](sets/sources.csv) gives the exact folds' source paths and digests. The numeric suffix within each language is a local selection index. [kit/samples.csv](kit/samples.csv) is the original manifest used to locate the warm and short recordings. Only the warm rows and eligible short base and extra rows are used here. [Parts](kit/long/long_parts.csv) and [windows](kit/long/long_windows.csv) specify the long input. The comparison kit reports separate aggregate-only Common Voice results on a different set of 66 short utterances.
