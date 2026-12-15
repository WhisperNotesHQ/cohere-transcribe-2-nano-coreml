# Run the original and revised Nano decoder on your Mac

Use the same [Whisper Notes Nano archive](https://huggingface.co/whispernotes/cohere-transcribe-2-nano-coreml/resolve/212777cb7025541cf20a715c95cfd022e6ad11d1/cohere-transcribe-2-nano-coreml.zip) for both variants. The revised decoder reuses the original weights. This example needs no speech dataset, Python packages, account or second model. It runs entirely locally after you obtain the archive and the example.

## Prepare

Use an Apple silicon Mac running macOS 15 or newer, Xcode with Swift 6 and the Core ML compiler, and Python 3.9 or newer. Run the commands from the folder containing both `Swift-example` and `Decoder-study`. Point the first argument at the ZIP, still compressed. The second argument names a **new** directory. Leave space for both the compiled models and temporary files.

```sh
python3 -ISB Swift-example/prepare.py cohere-transcribe-2-nano-coreml.zip nano-local
```

The program checks the archive digest and the selected sources. It extracts the required model files, compiles them locally, attaches the original decoder weights to the additional graph and builds a Swift command-line program. It leaves the ZIP intact. First use of a new shape can take time, even after compilation. Keep the executable and generated directories together.

## Transcribe

Use a mono 16 kHz PCM WAV, at least 20 ms and at most 35 seconds long. Use the same language for all files passed to one command. Replace these filenames with your own short recordings.

```sh
./nano-local/nano original en one.wav two.wav
./nano-local/nano candidate en one.wav two.wav
```

The program writes one JSON object per recording to standard output, in input order. Each object has a zero-based index, text, alignment status and an array of words with start and end times in seconds. It returns an empty transcript for digital silence. It exits with an error on invalid input, a decode limit or an alignment failure. Earlier successful lines can already be on standard output. Redirect the output only if you want to save transcripts.

The original path corresponds to A. The candidate uses b, the single-window decoder tested on the M5 MacBook Air. Both use greedy decoding, verbatim mode and word timestamps. Within a command, each recording starts a fresh decode and shares the loaded model. A new command starts another process. These commands are for trying the model. They include file I/O, model preparation and output formatting. The paired benchmark measures those stages separately or leaves them outside the timer.

## Scope and attribution

The example does not batch windows from long files or capture live speech. The [full comparison](https://github.com/WhisperNotesHQ/cohere-transcribe-2-nano-coreml/tree/main/benchmarks/apple-silicon) includes the independent studies of queued windows, mobile hardware and live prefixes.

The original model is by [Cohere Labs](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano). The conversion and Swift host are by Whisper Notes. The [typealias implementation](https://huggingface.co/typealias/cohere-transcribe-2.0-nano-CoreML/tree/1ed760071ce095bb9b489db193529571e70d1c67) inspired the external lookup and state experiments. The comparison runner includes the typealias and SYMPHONICS samples. This smaller example uses the Whisper Notes recognizer and word timer. See the [license](../Decoder-study/LICENSE) and [notices](../Decoder-study/NOTICE).
