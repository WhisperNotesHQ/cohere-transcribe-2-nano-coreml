# Revisions, timing and reproduction

Read the [instrumentation amendment](AMENDMENT.md) for the stopped Mac run and the change in per-call memory management. The results tables below use only the replacement build.

## What was pinned

| Code | Conversion | Measured path |
| --- | --- | --- |
| A | [Whisper Notes original](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml/tree/212777cb7025541cf20a715c95cfd022e6ad11d1) | Original Swift example via the decoder study's A path |
| V | [Whisper Notes V2](../Nano-V2/) | Same parameters as A. Decoder study setting `b` on M5 or `x` on A14. Sequential, one input at a time |
| B | [typealias](https://huggingface.co/typealias/cohere-transcribe-2.0-nano-CoreML/tree/1ed760071ce095bb9b489db193529571e70d1c67) | INT8 variant and its Swift word alignment, timestamps enabled |
| U | [FluidVoice-Labs](https://huggingface.co/FluidVoice-Labs/cohere-transcribe-2.0-nano-coreml-8bit/tree/50e66994fb31ee6d32d3945ccde0690ecbdcb14f) | 8-bit, timing heads loaded, `transcribeWindow` with verbatim mode, timestamps and loop recovery |
| F | [FluidInference](https://huggingface.co/FluidInference/cohere-transcribe-2.0-nano-coreml/tree/98f452ae43451bd13c66d9a9ef697f439c5e8a61/q8) | Earlier q8 model with v4 decoder and 256 cache positions. Swift adapter, CPU timing head, no claim about the full FluidAudio SDK or later revisions |
| S | [SYMPHONICS](https://huggingface.co/symphonics/cohere-transcribe-2.0-nano-CoreML/tree/b0dd5314bc5d5070e953030cac12180e73c6a4d5) | Swift transcriber with boundary head on |

All six use the same eight recordings, the supplied language for each and word times. The external adapters U, F and S use the previously pinned phone runtime sources on **both** platforms. The loading hooks simply call Core ML. These code paths, the choice of compute units, cache behavior and handling of output are part of what we measure. The runtime programs do different amounts of work. These results cannot be attributed to the weights alone. The full SDK and its decoder revisions are discussed separately in the earlier study.

## How to read the files

1. `fixed.json` records the two orders, input inventory and hashes of the plans, executable builds, adapters and input inventories. Each row in the order is a block of six fresh processes. `attempts.jsonl` identifies every recorded attempt by `key`. The `keep` field selects a complete block in its phase. The `study` phase contains the scored blocks. The `smoke` phase prepares caches. A complete process in an abandoned block is kept in the log but excluded from the estimate.
2. `events.jsonl` preserves the measurements under `row` and links to attempts by `key`. The export drops private run identifiers. Hashes in the original receipts identify the local originals. Text is SHA-256 over UTF-8 bytes. Word labels and pairs of start and end times are hashed over Swift JSON arrays. Audio input is already in memory. There is no elapsed-time charge for hashing, receipt writing or input validation. Each process measures all eight calls twice. Peaks use `TASK_VM_INFO.ledger_phys_footprint_peak` and are process-level estimates. They do not include all system caches.
3. `environment.jsonl` retains the Mac gate values keyed by sampler index and sequence number. Each new block requires stable thermal state 0 or 1. Pre-launch median idle must be at least 42%, no one sample below 25%, median one-minute load at most 10. Within a block the medians for process starts must stay within eight percentage points of idle, three load units and 512 MiB of compressed memory. Every retained interval has normal pressure, low power off, no observed swap-out and sample duration from 0.45 through 1.6 s. The device path checks nominal thermal state at the call boundaries and stops on low power, cancellation or low available memory.
4. `clips.csv` reports per-input calls. Missing words, empty text, ordering, range, cap and model warnings are visible separately. Hash mismatches between implementations do not establish a recognition error. The [decoder study](../Decoder-study/) has the ground-truth evaluation. We did not rank the additional adapters for accuracy with this small set.

## Reproduction boundary

The summary and every scored row can be recomputed directly from the exported measurements. Run `python3 -ISB recheck.py` with assertions enabled. The [schedule generator](design.py) and [frozen plan](PLAN.md) accompany the logs. To check the three paths repeated from the previous study, run `python3 -ISB continuity.py` with the sibling `Decoder-study` directory in place.

The [bridge sources](bridges/) specify the exact calls and timer boundaries used for each implementation. [Source hashes](source.sha256) cover the linked sources. [Adapter hashes](adapters.json) list the third-party conversion files, sizes and the runtime source hashes. The [source preparation script](prepare_sources.py) checks these local inputs and builds the source tree used for the panel. The sibling [replay guide](../Decoder-study/REPLAY.md) covers the A, V and B inputs. U, F and S additionally require the exact adapter snapshots. We include their identities and calls, not a redistribution of their weights or the complete adapter code. Their pinned source snapshots and a signed device host are prerequisites for rerunning **all six** inference paths. The panel itself is a research comparison, independent of the two-file V2 distribution.

Credits to Cohere, typealias, FluidVoice-Labs, FluidInference and SYMPHONICS. The bridges, table scripts and new text are by Whisper Notes. The referenced models and external software retain their own notices.
