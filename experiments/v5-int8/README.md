# Cohere Transcribe 2.0 Nano · a decoder-only INT8 experiment

This directory contains an offline conversion script for the v5 decoder from FluidInference's Nano Core ML export. It creates two opt-in variants and an unchanged FP16 reference in a fresh directory. The original model tree and the FluidAudio SDK stay untouched. A caller selects the variant by passing a separate decoder directory. No download code or model weights are included.

**Accuracy qualification.** The larger intervention changed the free-running transcript on 10 of 544 labelled examples and 2 of 28 separate SDK fixtures. The comparison observed no net change in pooled word edits, with changes on individual examples. These variants are intended for controlled evaluation. Keep the shipping default until changes in output have been assessed for the relevant languages and devices.

## 1. Inputs and environment

The source is [FluidInference/cohere-transcribe-2.0-nano-coreml, revision 1f1364dd](https://huggingface.co/FluidInference/cohere-transcribe-2.0-nano-coreml/tree/1f1364dd1aec55b3daca0e01cb2f1795b7ffa133/q8). This is a third-party Core ML conversion derived from [Cohere's Nano checkpoint](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano). The q8 package at this particular revision still has FP16 decoder matrices.

Use a local copy of [q8/cohere_decoder_cache_external_v5.mlpackage](https://huggingface.co/FluidInference/cohere-transcribe-2.0-nano-coreml/tree/1f1364dd1aec55b3daca0e01cb2f1795b7ffa133/q8/cohere_decoder_cache_external_v5.mlpackage). All three files must contain their real bytes, including any large-file objects. The script reconstructs a clean copy using only these three files, rejects size or SHA-256 mismatches before opening the model and never writes to the source.

| File relative to the source package | Bytes | SHA-256 |
|---|---:|---|
| Manifest.json | 617 | `96925fb3d0bc91730ad787da1f38e28284802d82c94483acec52a44328a80a92` |
| Data/com.apple.CoreML/model.mlmodel | 151,379 | `4ea5abb62373cd1f958059f43c940a456965227a88ea076dc603ce425e5ac17c` |
| Data/com.apple.CoreML/weights/weight.bin | 151,202,112 | `58fac465074686f129bc02b5e01412b36fe9f708c92f6d3006df6821a88968f2` |

The original experiment used the model and manifest from the pinned package and a local compiled decoder weight file matching the package hash. Starting with the complete source package gives the same input bytes. A compiled directory by itself lacks the two package files the script needs.

Reference environment for the conversion and compiler checks

- Apple M5, macOS 27.0 (26A5421a), native arm64. The first two lines of the reference MIL identify coremlc 3600.25.1 and its MIL component 3600.16.1.
- CPython 3.12.10, coremltools 9.0, NumPy 2.2.6, protobuf 7.37.0. The measurement environment also contained torch 2.7.0. No PyTorch checkpoint or calibration set is used.
- The script uses internal coremltools pass interfaces and requires version 9.0. A different release may change the emitted graph or weight layout. Compilation additionally requires Xcode's `xcrun coremlcompiler`.

## 2. Reproduce locally

Start in the directory containing [quantize_v5.py](quantize_v5.py) with the Python environment active. Set `Q8` to the local directory from the pinned revision. Choose a new output path whose parent already exists. Commands below assume a POSIX shell.

```sh
Q8=/path/to/nano/q8
OUT="$PWD/nano-v5-run"
python3 -IB quantize_v5.py \
  "$Q8/cohere_decoder_cache_external_v5.mlpackage" "$OUT" \
  --compile --strict-mil --cross-kv "$Q8/cohere_cross_kv.mlmodelc"
```

The script exits on the first failed check. A successful run writes `receipt.json` last. If a run fails, keep its partial output for diagnosis and choose a different new directory for the next attempt. The default conversion with no flags requires only the source package and creates no compiled or SDK directories.

- `--compile` compiles all three packages and checks each compiled weight file against the reference byte count and digest. A MIL mismatch is recorded as a warning unless strict mode is enabled.
- `--strict-mil` also checks the exact compiled `model.mil` digest, including build metadata. Compiler differences can affect this check. A relaxed run with differing MIL bytes is an independent conversion and must be labelled as such.
- `--cross-kv` adds isolated, opt-in SDK directories to a compiled run. It takes the [compiled cross-attention projection](https://huggingface.co/FluidInference/cohere-transcribe-2.0-nano-coreml/tree/1f1364dd1aec55b3daca0e01cb2f1795b7ffa133/q8/cohere_cross_kv.mlmodelc) from the same pinned q8 revision. All five copied files are size-checked and hashed against the embedded manifest.

## 3. What changes in the graph

The input graph has a single main function, specification version 8 and one specialization. The script selects only rank-two constants with more than 250,000 elements and validates all 37 names, output shapes and operator names. The embedding has shape 16,384 × 1,024. Across four decoder layers there are 16 self-attention matrices (Q, K, V, O), eight cross-attention matrices (Q, O) and 12 feed-forward matrices (gate, up, down). The cross-attention K and V projection is a separate, unchanged model.

| Variant | Matrices selected | Weight file, bytes | Constant ops | Affine dequantization ops |
|---|---:|---:|---:|---:|
| original | 0 | 151,202,112 | 484 | 0 |
| ffn | 12 feed-forward | 113,540,928 | 472 | 12 |
| all | 37 including embedding | 75,905,984 | 447 | 37 |

Both variants start from the same FP16 reference. A single symmetric per-channel INT8 weight pass runs with joint compression disabled and an empty main optimization pipeline. An earlier attempt with extra optimizations changed computational operation order and was discarded. The unchanged interface includes 256 self-cache slots, 438 cross-attention frames and 16,384 output logits.

The script reopens each saved package and compares input and output descriptions and specification version. It requires one `constexpr_affine_dequantize` output for every selected tensor and no extras. It verifies the full ordered sequence of operation types after removing only `const` and `constexpr_affine_dequantize`. It records the three sequences in `operation_sequences.json`. Each graph retains 37 linear operations, 16 matrix multiplications, eight tiles and 24 transposes. These checks measure the structure observed at the package level. They cannot guarantee identical numerical output, unchanged compiler fusion or INT8 arithmetic on a given device.

The experiment's canonical `changes.json` digest is `87b6e8a682e7993dc2b1c9faa97de146c7b87148c76319d17d6ad4e028d74d2e`. The file contains operator counts, the selected tensor inventory, dequantization labels and weight sizes. The independent reference hashes for compiled files are embedded in `REFERENCE` in the script. The run receipt records actual hashes. Compiler and packaging metadata can differ across toolchains. The checks make no claim about byte identity of complete package directories.

## 4. Optional FluidAudio integration with the existing file names

The implementation checked here is [FluidAudio e2097ea](https://github.com/FluidInference/FluidAudio/tree/e2097ea7cca9e1457c927d16e3aea97053f0e3b0). No SDK patch is needed for a local comparison. Each of `sdk/original`, `sdk/ffn` and `sdk/all` contains exactly two top-level directories.

```text
cohere_decoder_cache_external_v5.mlmodelc
cohere_cross_kv.mlmodelc
```

Pass one of those directories as `decoderDir`. The encoder and vocabulary directories still point to the pinned q8 directory containing `cohere_encoder_v3.mlmodelc`, `cohere_alignment_head.mlmodelc`, `vocab.json` and `alignment_tokenizer.json`. Preserve the same compute unit choices, audio input, language, mode and timestamp settings in both arms.

For the existing CLI, set `AUDIO` to a local English test recording. This smoke test checks the normal transcription path. It does not reproduce the forced decoder timing experiment.

```sh
AUDIO=/path/to/sample.wav
for variant in original ffn all
do
  fluidaudio cohere-transcribe "$AUDIO" \
    --model 2.0-nano --model-dir "$Q8" --decoder-dir "$OUT/sdk/$variant" \
    --decoder-variant v5 --language en --transcript-mode verbatim --timestamps
done
```

A Swift caller can use the same directory override inside an async throwing function. Set `stockQ8` and `trialDecoder` to local URLs.

```swift
let models = try await CoherePipeline.loadModels(
    encoderDir: stockQ8, decoderDir: trialDecoder, vocabDir: stockQ8,
    model: .transcribe2Nano, decoderVariant: .v5,
    decoderComputeUnits: .cpuAndNeuralEngine, wordTimestamps: true
)
guard models.decoderVariant == .v5, models.crossKV != nil, models.alignment != nil else {
    throw CohereAsrError.invalidInput("Expected Nano v5 with cross K/V and word alignment")
}
```

Use the stock decoder directory and existing caller options when the experiment is disabled. Supplying a different directory is the only opt-in. Record the decoder weight hash as well as the variant because the SDK reports v5 for all three models.

Relevant code at the pinned revision

- [CohereAsrConfig.swift, lines 183–201](https://github.com/FluidInference/FluidAudio/blob/e2097ea7cca9e1457c927d16e3aea97053f0e3b0/Sources/FluidAudio/ASR/Cohere/CohereAsrConfig.swift#L183-L201) selects v5 by default for 2.0 Nano and validates four decoder layers and four KV heads. The March 2026 model defaults to v3. Pass Nano explicitly.
- [ModelNames.swift, lines 1911–1956](https://github.com/FluidInference/FluidAudio/blob/e2097ea7cca9e1457c927d16e3aea97053f0e3b0/Sources/FluidAudio/ModelNames.swift#L1911-L1956) defines the two filenames and the word-alignment asset set.
- [CoherePipeline.swift, lines 533–660](https://github.com/FluidInference/FluidAudio/blob/e2097ea7cca9e1457c927d16e3aea97053f0e3b0/Sources/FluidAudio/ASR/Cohere/CoherePipeline.swift#L533-L660) accepts a separate decoder directory. With no explicit decoder variant, missing v5 or cross-K/V assets trigger a v4 fallback and possibly v3. Explicit v5 makes missing required files an error. Alignment can still be unavailable, so verify the loaded alignment object.
- [CohereTranscribeCommand.swift, lines 181–205](https://github.com/FluidInference/FluidAudio/blob/e2097ea7cca9e1457c927d16e3aea97053f0e3b0/Sources/FluidAudioCLI/Commands/ASR/Cohere/CohereTranscribeCommand.swift#L181-L205) resolves the directory override and [lines 291–306](https://github.com/FluidInference/FluidAudio/blob/e2097ea7cca9e1457c927d16e3aea97053f0e3b0/Sources/FluidAudioCLI/Commands/ASR/Cohere/CohereTranscribeCommand.swift#L291-L306) record the actual decoder variant.

## 5. Reading the evidence

For one M5 MacBook Air and one 902.945-second English composite, eight fresh paired processes per intervention replayed the same 33 windows. They used fixed projected cross-attention K/V and a fixed token history. The endpoint summed 3,942 body steps, excluding model preparation, the primer, six prompt calls per window, loop gaps, encoder, projection and word alignment.

| Comparison within a paired series | Median body time, reference → trial | Median paired time reduction | Forced decision changes per 3,975 positions |
|---|---:|---:|---:|
| FP16 → ffn | 16.57903 → 14.42913 s | 13.101% | 2 |
| FP16 → all | 16.48383 → 9.59310 s | 41.997% | 3 |

Both were faster in 8/8 processes. Both failed the predeclared requirement for identical decisions. The two FP16 medians come from separate batches. These timings do not describe end-to-end SDK latency or memory savings.

A separate free-running check compared each trial with the recompiled FP16 decoder. The 544 labelled items comprised 424 word-scored clips (10,027 reference words) and 120 character-scored clips (5,506 reference characters). The 12-matrix trial changed five transcripts, with word edits going from 459 to 460 and character edits from 305 to 300. The 37-matrix trial changed ten transcripts, with 459 word edits in both arms and 305 versus 299 character edits. Neither result establishes noninferiority on new speech. The 28 upstream examples were a separate agreement check with zero and two changed transcripts respectively. No human accuracy score was inferred for that subset.

This conversion recipe does not include the timing harness, test audio, reference transcripts or redistributable model files. Preserve the upstream license and notice files if packaging model artifacts separately.

## 6. Proposed upstream layout

This is a proposed directory convention. No hosted INT8 variant is assumed. Keep the pinned repository’s existing q8 directory unchanged. A sibling directory such as `experiments/nano-v5-int8-37/` can hold the compiled decoder and the identical compiled cross projection together under their original base names. A bundled manifest should pin the source revision, compiler version, bytes and hash of every file. A separate directory also keeps older clients from downloading extra weight variants by accident.

For local clients this requires zero modifications to the SDK. Reuse the explicit v5 and decoder-directory arguments above or the existing CLI flags parsed by [CohereTranscribeCommand.swift](https://github.com/FluidInference/FluidAudio/blob/e2097ea7cca9e1457c927d16e3aea97053f0e3b0/Sources/FluidAudioCLI/Commands/ASR/Cohere/CohereTranscribeCommand.swift#L291). A transfer or validation failure should surface as an error on the opt-in path. Keep the existing default and automatic fallback logic on the stock path. The v5 enum value identifies the cache interface and does not specify a weight format.

For centrally managed downloads, add a separate optional artifact source at the caller's download layer and supply the validated directory to the existing method. The default Nano repository is defined at [ModelNames.swift line 114](https://github.com/FluidInference/FluidAudio/blob/e2097ea7cca9e1457c927d16e3aea97053f0e3b0/Sources/FluidAudio/ModelNames.swift#L114). Do not append the experiment to the default required file set. An automatic downloader is outside this standalone conversion recipe.
