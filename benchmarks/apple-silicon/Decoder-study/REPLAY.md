# Reproducing the experiments

## Verify the published tables

Run `python3 -IB verify.py` in the unpacked kit with NumPy installed and assertions enabled. The script checks the inventory and the pinned graph and source identities, recalculates effects from process records, verifies crossovers, recomputes output agreement, and reconstructs error rates and paired intervals from per-sample edit counts. This audit does not require an Apple device. It cannot check a transcription against a reference without the original inputs and a rerun.

## Build an independent runner

The sources target an Apple silicon Mac with macOS 15 or later and a compatible Xcode toolchain. The phone target is arm64 iOS 18 or later. Use a local folder with room for both parents and a Core ML compiler cache. The commands below operate on local copies. See [GRAPH.md](GRAPH.md) for independent graph construction.

1. Obtain the [Whisper Notes archive](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml/tree/212777cb7025541cf20a715c95cfd022e6ad11d1) and the [typealias snapshot](https://huggingface.co/typealias/cohere-transcribe-2.0-nano-CoreML/tree/1ed760071ce095bb9b489db193529571e70d1c67). Set WN_ZIP to the original zip and TYPEALIAS to the directory containing int8_pure_ane. File identities are in kit/pins.json. Neither parent needs to be newly quantized.
2. For AUDIO, supply the eight warm inputs listed in kit/samples.csv as described in [DATA.md](DATA.md). For Short include all uncut base or extra recordings with more than 32,000 and at most 96,000 samples. Use the listed digest for each filename with a .pcm extension. A WAV with the same base name or the original relative layout is also accepted.
3. For HELD, use the rows labeled confirm in sets/sources.csv, from the pinned FLEURS revision. There are 224 items. The same naming rules apply. For error scoring add transcripts.json mapping local IDs to raw references. The program checks the normalized reference hashes. Optional development data uses the dev subset and a separate folder via --dev.
4. For LONG, place the 184 LibriSpeech WAV files listed in kit/long/long_parts.csv under one directory, named by utterance ID. The program verifies each component and every assembled window. A single WAV concatenated in manifest order is also accepted.

Set RUN and SESSION to separate new paths outside this directory. The held-out, short and long switches can be omitted for Single.

```sh
python3 -ISB materialize.py "$RUN" "$AUDIO" "$WN_ZIP" "$TYPEALIAS" \
  --confirm "$HELD" --short "$AUDIO" --long "$LONG"
python3 -ISB evaluation/replay.py "$RUN" "$SESSION" final Single --thermal 1
python3 -ISB evaluation/audit_trials.py publish "$SESSION/Single" "$SESSION/Single-export"
python3 -ISB evaluation/audit_trials.py check "$SESSION/Single-export"
```

For a different trial substitute its case-sensitive name from plans/M5-final.json. Use ablation and the corresponding names in plans/M5-ablation.json for component studies after the primary studies close. Thermal 1 selects fair, as measured here. Set 0 for nominal on a different Mac and report that change. The calibration requires a stable system. Results include incomplete attempts. Never combine results under different conditions. A PAUSE file in the study folder stops the next checked step. Each session directory also contains private local outputs. Keep these outside version control.

For local reference scoring after Transfer, use a Python environment with NumPy and run

```sh
LABEL_DIR="$RUN/private"
python3 -IB evaluation/fidelity.py publish "$SESSION/scores" "$SESSION/Transfer" sets/confirm.json "$LABEL_DIR/confirm.json"
python3 -IB evaluation/fidelity.py check "$SESSION/scores" "$SESSION/Transfer/masked" sets/confirm.json
```

## Physical iPhone

Use --device A14 to produce the unsigned iOS runner bin/WNSpeed. Use a dedicated development app ID and your own signing team. The app needs the prepared data and compare directories at the bundle root. It has no microphone or network requirement. Use one fresh foreground process per trial. Pass --wn-bench, a fresh UUID, and the suite and arm concatenated, for example benchA. The receipt is written to Documents/wn610-UUID.jsonl using the canonical upper-case UUID. Copy it out before terminating the test process. The simulator is unsuitable for this comparison.

Use the trial order in results/A14 for an exact order replay. The temperature target, rest periods and stopping policy are in the protocol and plans. A phone cancellation on memory pressure or a scene transition ends the trial. Do not silently retry it. The kit includes source and table verification for both devices. Provisioning, signing and device-control scripts are specific to the test rig and are excluded.

## Engineering scope

The application may use another context size, memory budget or safety fallback. The measured program is the Swift research runner. The iPhone tasks called Prefix1s and Prefix2s are prefix workloads. They do not represent a shipping keyboard, conference capture or user-interface latency. Model compilation, database activity, microphone capture and transcript delivery are outside these timings.
