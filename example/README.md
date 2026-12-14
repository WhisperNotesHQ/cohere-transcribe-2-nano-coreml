# Cohere Transcribe 2 Nano, Core ML conversion by Whisper Notes

## Mac example for a single window

This folder holds the fixed single-window Mac host used in the benchmarks (`Sources/`, `build.sh`), the input manifests for the public test sets (`data/`), the job adapter `inputs.py` and the scorer `audit.py`. WN identifies our conversion in the data. Run every command from `example/`. All outputs go to new folders outside the repository (`../../…`).

Requirements: an Apple Silicon Mac, macOS 15 or later, Xcode with the macOS SDK, CPython 3.12.

## 1. Check and build

~~~sh
set -eu
umask 077
shasum -a 256 -c SHA256SUMS
python3.12 -ISB inputs.py check
bash build.sh ../../verified ../../compiled
~~~

`../../verified` is a folder with the 17 model files: the `model/` folder of `cohere-transcribe-2-nano-coreml.zip` from Hugging Face, or the output of `../conversion` (see `../README.md`). `build.sh` compiles the four `.mlpackage` files with `coremlcompiler` into `../../compiled/compiled` and builds `../../compiled/bench` with Swift 5 language mode, an arm64 macOS 15 target, `-O` and whole-module optimization. A newly built binary can differ from the measured one because of the compiler, SDK and environment. Report compile time, the size of the system optimization cache and the time of the first model open separately.

The `Sources/` files match the measured copy in `Nano-Benchmark-20261213.zip` (`source/`) except for the licence header. `inputs.py` differs in its inventory count (17 files of this folder instead of 41 files of the source package).

## 2. Prepare the tests from public data

[data/clips.csv](data/clips.csv) lists 40 timed recordings and 1 separate warm-up. [data/requests.csv](data/requests.csv) lists 6 orders. source_index is the index within the list. step starts at 0. For each mode you can prepare only the material it needs. Tests accept only 16 kHz mono linear PCM16 little-endian WAV. The repository contains no recordings or transcript text.

- M1 and M2 need 8 [Google FLEURS test](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd) WAV files, placed by source_key in a sibling folder audio/fleurs. D and S need only the first of them, audio/fleurs/en_us/4937589470390171572.wav. sample_id is the index in this batch. Use source_key to find the upstream file. If the container header differs, the tool also tries the standard 44-byte header for the same PCM, and still requires the SHA-256 of the whole WAV to match the frozen copy. The earlier materialization steps and the original upstream archives are not included. If encoding, quantization or resampling differs, check that first. Never change a digest to get past a check.
- C1 and C2 also use 24 FLEURS WAV files, 8 joined [LibriSpeech test-clean](https://www.openslr.org/12/) English recordings and their own warm-up. Find A/B/A-B-C.flac under test-clean by the utterance column in [data/parts.csv](data/parts.csv). After checking the digest of the source FLAC, decode it losslessly at the original sample rate to PCM16 WAV and place it flat in a sibling folder audio/test-clean, named A-B-C.wav. The tool checks the PCM of each file, joins them directly in part order with no silence between them, and then checks the resulting WAV. No independently verifiable digest of the original download archive is available. Per-file digests are kept.
- The optional reference file is a UTF-8 JSON object. Keys are sample_id values from clips.csv. Values are human reference strings. It must cover all timed recordings of the selected mode. The joined LibriSpeech reference concatenates the texts in order, separated by a single space. A reference is accepted only if its normalized form matches the digest in the list. Without references, the tool omits edit counts, denominators and error rates. The reference digests are used for matching. They cannot be used to recover the references.
- Prefixes are made directly from the first n frames of each file. Each trigger point is strictly more than 150 ms before the end. The 35 prefixes of M also have separate frozen digests. An empty archived_wav_sha256 in requests.csv means no earlier prefix digest is used. In that case the source and the cut bytes are checked strictly. Each queue.json written has the full SHA-256 of that run.

## 3. Start one independent process

The example below shows M1 only. You can use D, S, M2, C1 or C2 instead, with an unused working folder for each round. To score, add --references ../../refs.json at the end of the prepare command. The raw log contains transcript text and per-word times. queue.json contains temporary file paths. Keep them local. If a run fails, keep its whole working folder. Do not count a failure as a blank output, a zero time or a successful sample.

~~~sh
set -eu
umask 077
py=../../venv/bin/python
job=../../trial-M1
"$py" -ISB inputs.py prepare --mode M1 --audio ../../audio --job "$job"
mkdir "$job/tmp"
if [ ! -d ../../trial-cache ]; then mkdir ../../trial-cache; fi
cache="$(cd ../../trial-cache && pwd)"
tempdir="$(cd "$job/tmp" && pwd)"
(
  set -C
  env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$cache" CFFIXED_USER_HOME="$cache" TMPDIR="$tempdir/" \
    LAB_ENCODER=ane LAB_PREFILL=1 LAB_BACKINGS=1 \
    ../../compiled/bench ../../verified ../../compiled/compiled "$job/queue.json" > "$job/out/run/result.jsonl"
)
"$py" -ISB inputs.py audit --job "$job"
~~~

The host arguments are, in order: the support-file folder, the folder with the 4 compiled models, and a JSON array file. Each request needs at least id, file, frames, lang and sha256. file is the full local path of the WAV. On success, standard output has start, load, one item per request and done, one JSON object per line. The audit checks order, audio, language prompt, the end event and the time fields. Results are in the report folder of the working folder: process.json per process, clips.csv per recording and steps.csv per request. audit.py is the original computation logic. inputs.py is an adapter added for independent reproduction. It also reports whether the full-sentence and separate final-pass word arrays are identical, and splits error rates by language. A standalone run is recorded at position 0. D and S are numbered 1. Repeats record their timed round separately.

| Mode | Content of one process |
|---|---|
| D | 4.38-second English sentence in full, prefixes of 1, 2, 3 and 4 seconds, then the final pass over the whole recording. No warm-up |
| S | 4 prefixes and the final pass of the same English recording, then the full sentence. No warm-up |
| M1 | Warm-up with the first full sentence, then 8 recordings in English, Chinese, Japanese and Vietnamese, 52 requests in total. 35 prefixes at 2-second steps |
| M2 | Same warm-up as M1. Reverses the recording order and, within each recording, the order of the full sentence and the prefix group. Prefixes still increase |
| C1, C2 | Separate 10.91-second warm-up, 32 recordings in English, Chinese, Korean and Japanese: 282 per-second prefixes, 32 full sentences and 32 final passes. 347 requests per round. The second round is in reverse order |

On the original Mac, the preparation process used D on its own. The timed first-sentence order was DSSDSDDS, with a fresh launch each time. The 8 original recordings of M1 and M2 total 80.22 seconds. The timed requests total 374.44 seconds of input, or 378.82 seconds with the same first warm-up. The 52 requests per round contain repeats and only 43 distinct WAV digests. Both phone rounds used the M1 order. Do not count warm-up, full sentences, prefixes, final passes or repeated launches on the same recording as independent samples.

## 4. Timing definitions and limits

- All runs specify the language and use verbatim mode, a single window and batch 1. Each call regenerates the acoustic representation and the decoding cache. Previews also output word timing. Of the four functions, only prefill and main are used. There is no draft verification, incremental FFT or cache across prefixes. The main graphs request CPU and Neural Engine. The boundary head requests CPU. A request does not determine the actual hardware assignment.
- load_s runs from creating the vocabulary, preprocessor and models to the end of model opening. Each item's seconds runs from window preparation to the end of word alignment. It includes mel features, encoding, cross projection, prefill, decoding, and text and timing processing. It excludes WAV reading, hashing, prompt preparation and serialization. peak_MiB is the peak physical footprint of the process up to its end. It cannot be split into memory used by each model. Temperature is sampled only at events.
- Each recording starts from zero. The sequential visible time of a preview is max(previous completion time, this prefix length) plus the compute seconds of this call. The first normalized non-empty and the first raw non-empty outputs are listed separately. The wait after recording stops is max(0, last completion time minus audio length) plus the final-pass compute seconds. The full simulated time of the first sentence is load plus recording length plus full-sentence compute for D, and load plus recording length plus the wait after stop for S. These are offline net times and a queueing simulation. They do not reflect screen drawing, real audio callbacks or microphone latency.
- References and hypotheses both use NFKC, case folding and punctuation splitting, and keep apostrophes inside words. Chinese, Japanese and Korean are scored by character, English and Vietnamese by word. Edits are summed per language and divided by the total reference units. The end of a recording that a prefix has not heard also adds to the error of the last preview against the full sentence. Empty outputs are counted. Truncation, missing word timing, bounds anomalies and timing fallback are kept. There is no human per-word timing gold standard.
- The earlier Mac comparison also involved interleaving with seven other implementations, cache reuse, temperature, CPU, paging and load gates. This example contains only the common protocol of WN. It does not include the multi-engine scheduling of the whole machine. Fix versions and power state, and report the environment, cache state and every failure record. List first preparation and later repeats separately. Before each request the host requires a thermal state of nominal or fair. There is no step that forces the system cache to be cleared.
- The iPhone host adds model and encoder timing to the same core source. No phone test app, deployment or signing files are included. The example also does not include other implementations' code, audio, weights, third-party dependency source or model run results. This example cannot reproduce the performance of each phone, verify publication-grade accuracy claims or real first-install times, or rank devices.
- The earlier samples were used in earlier tests. Recomputation verifies the algorithm's behaviour on the same inputs. It does not support claims of a new blind test or a general lead. The original model, data and dependencies each keep their own licence, change-record and attribution requirements.
