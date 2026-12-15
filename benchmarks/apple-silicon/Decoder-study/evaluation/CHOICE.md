# Decisions before checking transfer

The parent-only study had separate hypotheses and results. The purpose here is to find a useful combination after searching. We used the first study to make decisions. We do not pool the original and new measurements.

* For one recording, M5 uses b. The 8-block Preload pilot had a faster median for r, but r beat A on only six blocks. b also loads the smaller resident step first. Its median load plus first inference was 424 ms, compared with 585 ms for r and 319 ms for A. Loading still merits a separate check.
* A14 uses x. On the two original eight-clip passes x, r and y finished within 10 ms of one another. The first use of a previously unused size class cost y a further 4.09 seconds in decoder setup on the last of 29 mixed-duration samples. We kept that observation. The other two took 3.59 and 3.60 seconds across all 29. We chose x for its lower measured peak in this pilot and the lower complexity of its short paths. There is no reliable speed distinction between x and r at this point. The pilot order is unbalanced and runtime caches may carry over within a device.
* For independent windows, use six on M5, two on A14 if eligible. A 16-lane implementation is a memory-intensive capacity check on M5. For previews, evaluate p with no speculative tokens. Phone coverage is subject to the stop conditions in the protocol.
* Keep all load, first inference, steady timing, output changes and any incomplete cells visible. No reuse of held-out text to select a variant. The same pilot arms can be compared in the component studies after confirmation. Those comparisons document the effects of choices on this model.

These are candidates for measurement. App integration is decided separately after testing memory pressure, cold use, fallback, stability and parity.
