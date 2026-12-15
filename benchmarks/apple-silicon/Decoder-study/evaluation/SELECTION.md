# Frontier selection and portability

The candidates were developed on previously seen timing and stress cases. All development measurements remain exploratory. We kept the 224 new recordings out of the search. The repeated workload measures speed, the new folds measure transfer to other material, and timings for long windows measure a third workload.

## Fixed parents and practical roles

* A runs the original Whisper Notes encoder and decoder, sparse timing and native greedy host.
* B runs the typealias INT8 Swift example with word timing. It uses a different encoder shape policy and moves the lookup for each token outside the decoder graph. The benchmark includes all output work. The headline speed excludes startup, which is shown separately.
* T retains the peer recognition checkpoint. The host uses selective reads, deferred setup and a sparse BF16 projection for the labels needed by the alignment path. Timing differences between B and T can change the reported word boundaries. These are independent quality questions.
* Lower-case letters and digits in the new runner are experiments on the original A weights. They reuse a verified 72 MiB decoder weight file. The templates contain program definitions. No fine-tuning or new quantization is involved. We used the peer host as an engineering reference and tested external token lookup, state management and separation of compute work. An attribution to this idea does not mean that these rows combine weights from two exports.

## Decision order

Compare the original and modified hosts, preset and smaller decoding shapes, initial function selection, resident state, cache movement, prefill and verification, accelerators and ordered scheduling of independent windows. Prefer a lower peak footprint and shorter first use when the apparent speed lead in a direct paired timing comparison is inconsistent. Keep a separate speed experiment for high parallelism. A result from an expensive research path is not a shipping claim.

The chosen sequential candidate and the choice of device-specific parallelism are recorded in the activation file. A faster warm pass alone cannot displace a parent with stable output. An app path must also preserve cancellation, language handling, repeated-token recovery, fallback on unsupported configurations, intermittent memory pressure and cold initialization behavior. The controlled benchmark runner does not implement a UI.

On a phone, first check the same Swift source on short inputs at nominal thermal. Stop a configuration if iOS reports memory pressure. Do not run a heavy follow-on from a stopped path. Where a mobile arm is ineligible, include the available measurements and describe why coverage differs. Do not substitute a desktop result. The first two studies compare time and accuracy separately. Keep any faster single study, first-run compilation, elapsed batch time and per-word alignment results as distinct endpoints.

The four-run schedule is a balanced square, repeated with a second permutation. The two-run schedule balances both orders. Both have eight blocks per study. Use the new samples in paired folds without making another tuning choice on them. Ablation studies begin after confirmation closes on each device. Their estimates depend on the fixed implementation and the workload. Treat repeated runs on one device as measurements of that device.
