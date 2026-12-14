# Rebuild the Nano base export offline from the original Cohere weights

This folder provides the conversion source code, dependency versions and check digests only. It contains no models, audio, application code or compile caches. The rebuild does not depend on any other conversion or on a local project folder. In the code, the base export recipe is named `flex`.

## Inputs and environment

Prepare the following 5 regular files from the [official CohereLabs snapshot](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano/tree/bb5db01cc62986c11ea68c7e141ca95a262cc35b) and keep their relative folders. The revision is `bb5db01cc62986c11ea68c7e141ca95a262cc35b`. `run.py` checks byte length and SHA-256 and ignores all other files. Use real files. Do not pass Git LFS pointers, symbolic links or JSON that you have reformatted.

|Relative path|Bytes|SHA-256|
|---|---:|---|
|`model.safetensors`|912147414|`4b59b6cec716eb988ac7e2e519293d42c5ddd6c615f58914849508f6d2bedc14`|
|`config.json`|1936|`257e3681520efc671c34dc065cb04efdb93cb0688ace7654ea2662e5ee506d95`|
|`processor_config.json`|1187|`c6b8badb39b4621af0348edf9c2fca088ff178d8b6e664933c5023ced493b773`|
|`tokenizer.json`|1816684|`e1d0e811976d86979b8d4320d26b52c626b45588b1d9bb39846613bdb054fee5`|
|`alignment_tokenizer/tokenizer.json`|1639617|`f8cc0473d6eddf38289a2084c3a12bbf211911ff95819fe5f3ee43c113bb1587`|

The public metadata of the original model declares Apache-2.0. Keep the upstream licence, source, change record and any required attribution. This conversion does not generate a release page or licence files. The encoder's `hf_reference` field is a digest of the public equation source checked at design time. It is not an executable input. The converter information comes from this conversion code.

The reference environment is Apple Silicon, macOS 27.0, CPython 3.12.10, Unicode 15, PyTorch 2.7.0, coremltools 9.0 and NumPy 2.2.6. Dependencies are in [requirements-lock.txt](requirements-lock.txt). This is the export environment. The comparison against the original Transformers model used a separate environment. Before converting, prepare a trusted offline wheel folder and a clean virtual environment. If you already have an environment with the same versions, go to the next section.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install --no-index --only-binary=:all: --find-links ./wheels -r reproduce/requirements-lock.txt
```

The lock file pins versions. No wheels or wheel signatures are included. Record the actual hash of each wheel. The pre-check requires a 3.12 little-endian interpreter, no `-O` optimization and matching versions of all locked dependencies. Patch versions, operating system and architecture are written to the check record. Differences in maths libraries, Unicode version, TorchScript, graph optimization or binary interfaces between platforms can change the results. Byte-identical output across platforms is not guaranteed.

## Run

The example runs from a common parent folder that contains `reproduce/`, `source/` and `.venv/`. `source/` needs only the 5 files above. `result-base/` may be absent or present and empty. Keep it separate from the code and source folders. The converter does not empty existing folders. Leave at least 5 GiB of free disk space for input copies, floating-point intermediate packages, compressed products and temporary files. If you use a resource scheduler, put the whole export command under one resource lock.

```sh
.venv/bin/python -IB reproduce/run.py check --source source
.venv/bin/python -IB reproduce/test_static.py
.venv/bin/python -IB reproduce/run.py export --source source --out result-base
.venv/bin/python -IB reproduce/run.py verify --model result-base/model
```

- `check` statically checks the sources and versions. It exports no graph. `test_static.py` uses only temporary synthetic data and simulated export steps. It needs write access to the test folder.
- `export` copies the reviewed conversion files and the 5 inputs one by one into a temporary area in the output folder, and checks the sources against the bytes actually copied. Subprocesses run one at a time. Each uses a HOME, TMPDIR and cache folder separate from the user environment, and the main CPU maths libraries are limited to 2 threads. The entry point requests no credentials, does not use the network and does not run code from the model repository. Dependencies must still come from a trusted environment. The script does not implement a system-level network sandbox.
- Only the decoder and boundary-head conversions use TorchScript to trace the forward graph with synthetic tensors. Core ML conversion and reading use `skip_model_load=True`. The process does not call Xcode, Core ML compilation, speech recognition or a device. The offline execution policy and resource scheduling around it remain under the control of whoever runs it.
- `verify` only parses the generated descriptions and weight storage. Pass the `model/` folder that holds the pure model payload. Do not pass a parent folder or a mixed folder that also holds release documents. The checker does not need the original checkpoint and does not load a Core ML inference runtime.

## Conversion details

1. `assets.py` builds the language map and runtime configuration from the official prompt template and configuration, copies the original tokenizer, and generates the 128 × 257 little-endian FP32 mel filterbank analytically. The three windows are specified explicitly, with no folder-name convention.
2. `encoder/export.py` reads 805 encoder tensors from the BF16 checkpoint and builds a 24-layer static 35-second graph. `encoder/quantize.py` applies symmetric per-output-channel INT8 to 172 of 222 convolutions, and keeps the front end, the first and last blocks, the depthwise convolutions and the later QKV at higher precision. `encoder/flex.py` builds one set of weights for the three windows from the quantized values and scales produced in the same run. Each downsampling step slices with a stride-2 prefix mask, which avoids half-precision length sums on long sequences. RMS normalization uses scaling and multiplication.
3. `decoder/export.py` exports the cross projection and the single-step graph separately. `decoder/quantize.py` quantizes the matrices that meet the threshold. `decoder/prefill.py` converts the six-token prompt prefill graph and merges it with the single-step graph into a two-function package. The main function and prefill share weights. The cross projection has 3 quantized operators. Each of the two decoding functions has 25.
4. `alignment/export.py` extracts the FP32 boundary head and the BF16 CTC projection from the same checkpoint. The full set of 14,964 non-blank CTC labels is obtained by normalizing the text vocabulary and is checked entry by entry against the upstream sparse alignment vocabulary. The blank ID is 14964. Each row of `NanoCTC.bf16` holds 768 weights and 1 bias, 14,965 rows in total. The encoder timing layers are layers 8 and 18, counting from 0.
5. The encoder enumerates mel frames in the order 501, 1501, 3501. The boundary head uses the order 3501, 501, 1501. The encoder frame counts are 63, 188 and 438. A host must match by actual dimensions and must not reuse shape indices across the two packages. The `.mlmodelc` names in the runtime configuration refer to the host's later compile output. The rebuild outputs only `.mlpackage` source packages.

## Acceptance and differences

On success, `result-base/model/` holds the four source packages `CohereEncoder`, `NanoCrossKV`, `NanoDecoderStep` and `NanoBoundary`, plus `tokenizer.json`, `ctc_vocab.json`, `NanoCTC.bf16`, `mel_filters.bin` and `cohere_v2.json`. The 17 files of the reference payload total 518,339,448 bytes. `result-base/receipt.json` records the inputs, conversion scripts, environment, per-step times, original file digests, normalized fingerprints and the `verified` state. Acceptance requires a successful process exit, `verified` true and a passing separate `verify`.

[reference.json](reference.json) comes from the reviewed original base payload. Its file SHA-256 is `d230584cf3efcc1ceb562cfd3e4222acdbcd9d53a64908e1b2a9d7df8079203d`. It holds only summaries, sizes and digests, and is not used as a parameter of any conversion layer. Keep this digest and the source version from a trusted source. The checker also checks the following conditions.

- Each of the four packages is limited to the standard model, weight and manifest files. All manifest fields and the root item relation are checked. Different valid UUIDs are accepted. Extra items, links and missing items are rejected.
- The protobuf graph is re-serialized deterministically, and a correctly formatted conversion date is removed. All other graph fields, functions, operators, tensor names, quantization parameters, data offsets, inputs and outputs are checked. The four `weight.bin` files and the five support files must match byte for byte.
- For 969 weight references in operator attributes and input constants, the path, record header, 64-byte alignment, tensor type and length, and file bounds are checked. `tensor_set_sha256` sorts the content digests of the tensors in the different stores and hashes them again, to help diagnose reordering. A match on this field alone does not show that the graph connections are the same.
- If the file layout is valid but the fingerprints differ, the run keeps a `different/` record with `verified=false` and exits non-zero. If the upstream check, the conversion or the structure check itself fails, the temporary area is cleaned up on normal exit and no record may be written. Do not overwrite earlier output, and do not update the reference values from a failed result.
- If only `spec_sha256` changes, check the tool versions, intermediate names in the graph, function order and operators first. If `weights` changes but `tensor_set_sha256` matches, check padding and reordering first. If the tensor set also changes, check the architecture, maths libraries and quantization first. For differences in `ctc_vocab.json`, check the Unicode data version. Every difference needs a separate review.

The static checks cover the content of this conversion. End-to-end accuracy, timestamp error, peak memory and compile time still need an independent host and measurements on fixed public samples.
