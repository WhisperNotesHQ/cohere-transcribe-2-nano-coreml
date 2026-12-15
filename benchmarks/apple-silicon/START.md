# How long does the first transcription take?

The timing of a repeated pass assumes a loaded model. A new process can still spend time preparing each function on its first call. Here we include that work. Each process runs the same eight recordings twice with word timestamps. The first clip is 4.38 seconds long. All eight together total 80.22 seconds.

These are the eight scored blocks of Single. OS caches were allowed. Interrupted launches are listed separately in the trial ledgers. The numbers exclude program launch, downloads, reading the audio, logging and gaps between calls. They are sums of timed stages inside each process. They do not predict first installation time or the time to a live partial transcript.

A is Whisper Notes, B is the typealias INT8 runner and T combines the typealias recognizer with a modified host and sparse word alignment. The new candidates b and x use Whisper Notes weights. Values are medians in milliseconds. We add time within each run before taking a median. A first call may include lazy loading.

## M5 MacBook Air

Arm | Load | First clip alone | Load + first clip | Load + first pass | Second pass alone | Load + both passes
--- | ---: | ---: | ---: | ---: | ---: | ---:
A | 237.0 | 67.3 | 304.2 | 1,146.3 | 889.4 | 2,047.7
B | 1,586.5 | 66.4 | 1,651.7 | 2,579.9 | 962.2 | 3,533.9
T | 60.4 | 514.9 | 576.7 | 1,740.7 | 783.0 | 2,534.1
b | 342.5 | 56.6 | 399.1 | 1,317.5 | 738.2 | 2,054.6

Paired saving and number of wins for b. A negative number means more time was used.

Comparison | Load + first clip | Load + first pass | Second pass alone | Load + both passes
--- | ---: | ---: | ---: | ---:
A → b | -31.8% (0/8) | -15.5% (0/8) | +17.8% (8/8) | -0.9% (2/8)
B → b | +75.7% (7/8) | +48.9% (7/8) | +22.5% (8/8) | +41.7% (7/8)
T → b | +31.1% (7/8) | +23.8% (7/8) | +5.9% (8/8) | +19.0% (7/8)

[Process records](Decoder-study/results/M5/Single/process.csv) · [Trial ledger](Decoder-study/results/M5/Single/attempts.csv)

## iPhone 12 mini

Arm | Load | First clip alone | Load + first clip | Load + first pass | Second pass alone | Load + both passes
--- | ---: | ---: | ---: | ---: | ---: | ---:
A | 1,027.5 | 217.0 | 1,253.7 | 2,708.1 | 1,581.4 | 4,279.6
B | 4,361.8 | 208.8 | 4,563.7 | 6,439.9 | 1,932.9 | 8,367.7
T | 110.7 | 1,288.1 | 1,399.4 | 4,176.9 | 1,606.4 | 5,778.9
x | 1,235.3 | 630.2 | 1,867.1 | 3,622.7 | 1,229.3 | 4,850.7

Paired saving and number of wins for x. A negative number means more time was used.

Comparison | Load + first clip | Load + first pass | Second pass alone | Load + both passes
--- | ---: | ---: | ---: | ---:
A → x | -28.1% (2/8) | -23.6% (1/8) | +22.4% (8/8) | -6.6% (2/8)
B → x | +59.4% (8/8) | +44.2% (8/8) | +36.5% (8/8) | +42.4% (8/8)
T → x | -22.0% (2/8) | +15.8% (8/8) | +23.5% (8/8) | +17.9% (8/8)

[Process records](Decoder-study/results/A14/Single/process.csv) · [Trial ledger](Decoder-study/results/A14/Single/attempts.csv)

The first call, the first pass and the repeat were timed in the original study. Load plus both passes is a descriptive follow-up. We did not measure a third pass in this study. Repeating the arithmetic cannot tell us when sustained use would break even.

Run `python3 -IB firstpass.py Decoder-study --check START.md` after verifying the decoder study.
