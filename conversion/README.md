# Cohere Transcribe 2 Nano, Core ML conversion by Whisper Notes

## Conversion

This folder converts the official checkpoint `CohereLabs/cohere-transcribe-2.0-nano` at revision `bb5db01cc62986c11ea68c7e141ca95a262cc35b` into the 17 files of our conversion, four Core ML packages and five support files, 518,768,418 bytes.

| Path | Role |
|---|---|
| `reproduce/run.py` | Checks the five source files and the pinned environment, runs the export steps in separate processes, and compares the result with `reproduce/reference.json`. |
| `reproduce/assets.py`, `reproduce/encoder/`, `reproduce/decoder/`, `reproduce/alignment/` | Export steps: language map, configuration and mel filterbank; encoder graph, INT8 quantization and the three-window encoder (`encoder/flex.py`; `flex` is the code name of the base export recipe); cross projection, single-step decoder and prefill; boundary head and CTC projection. |
| `reproduce/fingerprint.py` | Static checker: normalized graph fingerprints and exact weight bytes. No Core ML runtime. |
| `reproduce/test_static.py` | Static tests with synthetic data. |
| `reproduce/requirements-lock.txt` | Pinned dependencies (coremltools 9.0, torch 2.7.0, numpy 2.2.6). CPython 3.12. |
| `extend.py`, `verify.py` | Adds the `verify` and `verify128` functions to the decoder package. `verify.py` is the PyTorch module that `extend.py` imports. |
| `check.py`, `preview-reference.json` | Final check of the 17 files against the reference fingerprints. |

`reproduce/README.md` lists the five source files with sizes and digests, the environment, each conversion step and the acceptance rules.

## Steps

Run from `conversion/` on an Apple Silicon Mac. Put the five source files in `../../source`. Create a clean virtual environment that matches `reproduce/requirements-lock.txt` from a trusted offline wheel folder. Do not run Python with `-O`. Outputs go to new folders outside the repository.

~~~sh
python3.12 -m venv ../../venv
../../venv/bin/python -m pip install --no-index --only-binary=:all: --find-links ../../wheels -r reproduce/requirements-lock.txt
py=../../venv/bin/python
"$py" -IB reproduce/test_static.py
"$py" -IB reproduce/run.py check --source ../../source
"$py" -IB reproduce/run.py export --source ../../source --out ../../base
"$py" -IB reproduce/run.py verify --model ../../base/model
"$py" -IB extend.py --source ../../source --base ../../base/model --out ../../verified
"$py" -IB check.py ../../verified
~~~

- `verified` must be true in `../../base/receipt.json`.
- The base export has two decoder functions (`main`, `prefill`). `extend.py` adds `verify` and `verify128`. The final payload is 428,970 bytes larger than the base export.
- `check.py` compares the 17 final files with `preview-reference.json`: graphs by normalized fingerprint, weights and support files byte for byte. Different valid package UUIDs and conversion dates are accepted.
- Keep any mismatch record. Do not overwrite the reference fingerprints with new files.
- To compile the result and run it, see `../example/README.md`.

The code here matches the copy measured in the benchmarks (`source/` in `Nano-Benchmark-20261213.zip`) except for the licence header at the top of each `.py` file.
