# Nano on Apple silicon, comparison kit

Compare two independently released Core ML conversions of Cohere Transcribe 2 Nano. Then keep the INT8 model fixed and vary how the Swift code reads its outputs, handles model functions and finds word boundaries. Each letter denotes a complete inference path. The two parent paths expose different confidence outputs, so a difference between them cannot be attributed to a single model operation.

Start with [the findings](RESULTS.md), [timings by change](TABLES.md) and [the Mac thermal policy](design.md). This is the parent comparison. The later decoder experiments use a different host, workload and timing boundary.

## What to read

* [Protocol](PROTOCOL.md) describes the questions, ordering and decision rules. [Plan 1](PLAN-01.md) maps A to Whisper Notes, B to typealias INT8 and G and T to combinations. [Plan 2](PLAN-02.md) records the follow-ups. The [long comparison](long/PLAN-03.md) has a separate denominator.
* [Data and credits](DATA.md) and [sample manifest](samples.csv) specify audio preparation and label provenance. The release omits audio, transcripts, model weights, device IDs and signing material.
* [Changes to the parent code](CHANGES.md), [notices](NOTICE) and [asset hashes](pins.json) document what was reused. The peer snapshot is [typealias at 1ed7600](https://huggingface.co/typealias/cohere-transcribe-2.0-nano-CoreML/tree/1ed760071ce095bb9b489db193529571e70d1c67). The [Whisper Notes ZIP](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml/resolve/212777cb7025541cf20a715c95cfd022e6ad11d1/cohere-transcribe-2-nano-coreml.zip) is fixed at 212777c.

* [Recognition and human timing](quality/README.md) covers the checks that were completed, the paired intervals and the missing phone runs.
* [Long recordings on the phone](long/MOBILE.md) explains why there are two eligible mobile arms. Eight blocks on each device used 33 fixed windows. The boundary diagnostic uses a machine-generated alignment for these windows. Both edges must fall within the threshold, including exact equality. We use the interval deltas stored in the table, rounded to nine decimal places in milliseconds, to avoid a binary rounding error at exactly 50 or 100 ms.

## Recalculate the reported statistics

Use Python 3 with assertions enabled. Recomputing the paired bootstrap also needs NumPy. These checks run from exported counts and timing records. They do not download anything or verify predictions against audio.

~~~sh
python3 recheck.py --no-bootstrap
python3 recheck.py
python3 long/stats_mobile.py
~~~

## Run the Swift benchmark on a Mac

Use Apple silicon, macOS 15 or newer and Xcode with its command-line tools selected. Start in this folder. Use new paths for each directory the tools create. Provide the audio locally as specified in DATA.md. The minimal run needs the eight warm inputs only. Use the actual files for the peer snapshot, including the large assets.

~~~sh
python3 prepare.py "$AUDIO" "$RUN"
python3 build.py "$RUN" "$WN_ZIP" "$TYPEALIAS_SNAPSHOT"
python3 score_local.py "$RUN" "$LOGS/smoke" smoke ABGT
python3 replay.py "$RUN" ABGT "$LOGS/speed"
~~~

For individual changes, repeat the last command with ABRS, SELF or FPYT and a fresh destination. For the extended tests, prepare a new root with --full and optionally --mf as described in DATA.md. Supply reference text to score recognition errors. Then build as above and replace smoke with quality, extra, timing, stress or drift in both the directory and suite arguments. The first two are separate recognition sets. Word timing uses a different corpus.

For the long test, supply either a single concatenated PCM16 WAV in the indicated order or a directory containing each LibriSpeech utterance as a mono 16 kHz WAV named by its utterance ID. The program checks every segment, then every window, against [the segment hashes](long/long_parts.csv) and [window hashes](long/long_windows.csv). The extra data slot is redirected to an isolated directory under the new destination.

~~~sh
python3 replay.py "$RUN" ABGT "$LOGS/long" --long "$LONG_AUDIO"
~~~

The long replay reports latency, process footprint and output checks. The original machine alignment is an approximate diagnostic only. Do not equate it with human word-time accuracy. Keep all local raw logs private because they contain decoded text.

## Conditions and scope

The scripts default to nominal thermal state (0). Our M5 session used a separate fixed fair stratum (1) after nominal conditions were unavailable. If the machine is already steady at fair, select --thermal 1 before a run. Do not heat the machine or pool conditions. Five samples precede each process. Each must have normal memory pressure, no swap-outs, low power off and at least 25% idle. Median idle must be at least 42% and median one-minute load at most 10. Within a block the median preconditions must match within 8 points of idle, 3 load units and 512 MiB compressed memory. During a process, pressure, swap-out, low power, sample interval and thermal limits still apply. Failed blocks stay in the attempt log. Slow valid runs remain in the comparison.

Each arm starts a fresh process. It reports model initialization and the first call separately, then measures the same eight clips after warming the models. Model compilation, disk I/O and logging are outside the warm clock. Initialization can use the operating system's existing caches. The first-token probe runs inside the model call, after input audio is available. It does not measure live microphone delay. Peak memory is the process high-water footprint, distinct from the size on disk.

The phone study used the same Swift sources in a signed foreground iOS 18+ lab on an iPhone 12 mini. It required nominal thermal state and low power off. The private signing and device controller are excluded. Phone.swift shows the bench entry point and completion log. Recomputing summaries needs no phone. A new on-device run needs a development target and signing. The Mac runner does not emulate a phone.
