# Rebuilding the two Core ML graphs

The two source templates share the decoder weights that shipped in the first Whisper Notes archive. These templates contain the graph definitions only. The Swift program loads a compiled package with the corresponding weights in place. Passing the spec check establishes graph identity, which is a separate question from runtime or output equivalence.

## Check with the original archive

Use an Apple silicon Mac, the unmodified Whisper Notes model archive identified by `kit/pins.json`, Python 3.12, coremltools 9.0 and protobuf 7.37.0. Run the following commands from the root of this kit with assertions enabled.

```sh
python3 -IB graph/rebuild.py "$WN_ZIP"
```

The program checks the archive entries and the embedding layout, specializes the published single-step graph, installs state inputs where needed, resizes the independent-window functions and checks every external blob against the original decoder. It compares deterministic protobuf serializations, including all interface descriptions and function-level checksums. With `--output NEW_DIRECTORY`, it also writes complete source packages for inspection.

| Template | Functions | External references | Expected SHA-256 of model.mlmodel |
| --- | ---: | ---: | --- |
| A14 | 18 | 1,873 | `6276a36eb7fb04c5a87b38030447f07e58a36e181fa428c6f62f9f8b0e026522` |
| M5 | 21 | 2,185 | `07a71c3ae98f9f1bc981431eff36286fcbfa776c2516861b42d4cbef5e620110` |

A reference can point to the same bytes from several functions. Both templates expect a single decoder file with SHA-256 `3117ac87ef64128f80d73f519bd2e2f0238086989f8740f491d21bfa76a5bbed`. A larger function count can increase compilation time, on-disk caches and resident memory.

## Retrace the seed functions

`graph/lane-seeds.pb` stores eight traced graph definitions with external references already mapped to the public decoder. The short check above uses this file. To regenerate the traces, use the [original conversion source](https://github.com/WhisperNotesHQ/cohere-transcribe-2-nano-coreml/tree/44f8bd306f2b10470fe2d51ee70580cdd73c0e7e/conversion/reproduce) and its pinned checkpoint and dependencies. The recorded environment used PyTorch 2.7.0 and NumPy 2.2.6. Set `DECODER` to the conversion's `conversion/reproduce/decoder` directory, `COHERE_SOURCE` to the official checkpoint directory, and `TRACE` to a new path. The conversion reads the original model locally. Allow several GiB for the intermediate files.

```sh
set -eu
mkdir "$TRACE"
for n in 2 3 4 6 8 12 16
do
  python3 -IB graph/batch.py "$DECODER" "$COHERE_SOURCE" "$TRACE/lane$n" "$n"
done
python3 -IB graph/block.py "$DECODER" "$COHERE_SOURCE" "$TRACE/join4" 4 438 351 join
python3 -IB graph/rebuild.py "$WN_ZIP" --exports "$TRACE"
```

For each supplied export, the tool matches every external weight by element type, byte length and SHA-256 before rewriting file offsets. It then checks input and output types and the serialized program against the seed. A different trace, unmatched blob, wrong vocabulary or changed set of positions stops verification. This check uses the same eight patterns that produced the package. It does not measure performance.

The four-token verification function was part of the search. Its presence in a shared template does not imply that any particular run selected speculative decoding. The selected function, host flags and encoder handle count are recorded in `templates/<device>/design.json`, `roster.json` and `options.json`.

