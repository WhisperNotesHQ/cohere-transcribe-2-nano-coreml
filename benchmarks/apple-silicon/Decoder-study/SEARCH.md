# What we tried before choosing the candidates

The controlled studies have eight valid paired blocks. The exploratory screens here use different schedules, usually one or two passes. They helped us decide which ideas warranted a controlled test. We do not compare a discovery minimum against a final median. The estimates in [TABLES.md](TABLES.md) come from the subsequent measurements only.

## Reusing what already works

Whisper Notes and [typealias](https://huggingface.co/typealias/cohere-transcribe-2.0-nano-CoreML/tree/1ed760071ce095bb9b489db193529571e70d1c67) both specialize the encoder by audio length and avoid recomputing the entire decoder history. The typealias port uses an external embedding lookup and stateful decoder functions. SYMPHONICS contributed the Swift alignment implementation that the typealias release builds on. We used the typealias INT8 path with its alignment unchanged as B. T keeps its recognition model, changes the Swift host and uses the compact Whisper Notes timing approach. The subsequent lowercase and numbered candidates use the original Whisper Notes weights.

The Swift loop, the sizes of the attention inputs and the split between machines doing the work all affect the result. Memory on disk, the estimated Core ML execution plan and the process footprint answer different questions. We do not turn a placement estimate into an energy measurement.

## Ways to avoid waiting for a token

* **Proposing from the acoustic head.** The [official Nano card](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano) describes the alignment role of the CTC head. We tried full-vocabulary greedy paths, blank removal, deduplication and mapping to the decoder vocabulary on 56 development clips. The 176 mapped proposals shared no tokens with the corresponding 2,847 generated tokens when counted within each recording. A transcript-conditioned alignment head by itself was a poor draft source for this procedure. See [a different speech model using CTC drafts](https://arxiv.org/abs/2603.11243) for the motivation.
* **Checking a four-token block.** We tested blank, space, repeated-token and n-gram fills, breaking at the first disagreement. The [four single-pass screens](discovery/proposals.csv) yielded 1.04 to 1.06 tokens per call. This left little room to repay the cost of the verifier. The decoder was greedy. We did not train an auxiliary model or adopt stochastic sampling. The underlying ideas include [blockwise parallel decoding](https://arxiv.org/abs/1811.03115), [speculative decoding](https://proceedings.mlr.press/v202/leviathan23a.html) and [fixed-point iteration](https://arxiv.org/abs/2305.10427).
* **Using a previous partial transcript.** Consecutive previews often share text. On the [two-pass preview screen](discovery/preview.csv), variants 6 and q verify blocks of four with a margin guard of 0.0625. q also changes the single-step tail. Both can restart the greedy decoder. The ordinary compact path p avoided these restarts and used less peak memory. Its timing was competitive across the two cadences. j uses one encoder handle, p up to three. This motivated comparing p with A on fresh prefixes. Previews carry no state into final transcription.

## Making the necessary work cheaper

| Reference | What it suggested | How we checked it |
| --- | --- | --- |
| [Parakeet in Swift](https://github.com/mweinbach/parakeet-coreml-swift/blob/main/OPTIMIZATIONS.md) and [FluidAudio's Parakeet notes](https://github.com/FluidInference/FluidAudio/blob/main/Documentation/ASR/ParakeetRedux.md) | Reuse the model inputs, reduce allocation inside the token loop, and measure pipeline overlap | Host, Buffers, Changes and Overlap. A transducer's blank handling does not apply to Nano's greedy text decoder. |
| [Cohere Transcribe and FluidAudio](https://github.com/FluidInference/FluidAudio/blob/main/Documentation/ASR/Cohere.md) | Keep audio-dependent work outside the per-token loop. Try fixed-size masks and several context sizes. | Lookups, Lengths, Start and Resident. The original Whisper Notes host already computed the cross-attention projections once per window. |
| [WhisperKit's decoder](https://github.com/argmaxinc/argmax-oss-swift/blob/main/Sources/WhisperKit/Core/TextDecoder.swift) | Check physical strides before using a contiguous cache update | Buffers. No reused speech-dependent state across independent utterances. |
| [Apple's Transformer layout guide](https://machinelearning.apple.com/research/neural-engine-transformers) | Vary projection layout, inner dimensions and padding | Lanes and Capacity. These are joint changes where the layout and the state strategy change together. |

We also screened different compute unit policies, loading orders and specialization hints. A large compilation footprint interrupted a fast-prediction experiment. We kept that as a failed deployment screen. No measured gain from an incomplete pass is included. On a phone, a later first use can incur a separate setup wait even after eight warm-up clips. For example, the last mixed-length development input in y incurred 4.09 s of step setup. The [process records](discovery/mobile-process.csv), [sample records](discovery/mobile-samples.csv) and [attempts](discovery/mobile-attempts.csv) include this pilot.

## A different question for long files

Several unrelated, already available windows can be decoded in parallel. An [initial width screen](discovery/independent-windows.csv) showed fewer decoder calls at the expense of process memory. Times in that sheet are seconds and peak is in MiB. The last three columns count differences from the serial path. The controlled comparison includes preparation of inputs and collection of word times. Its unit of work is the entire group of independent windows. A faster group cannot establish the same reduction for a single short utterance, or for the first line shown in a live session.

The [M5 host comparison](discovery/CandidatesB/revealed/effects.csv), [preload test](discovery/Preload/revealed/effects.csv) and [independent kit replay](discovery/Example/revealed/effects.csv) are discovery measurements. The preserved phone pilot is unbalanced. See [the decision record](evaluation/CHOICE.md) for the choices made before the held-out runs.
