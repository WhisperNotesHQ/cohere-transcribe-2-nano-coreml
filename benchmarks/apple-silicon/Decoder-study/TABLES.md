# Measurements by device and workload

Each timing value is a median across eight valid blocks. Time saved is the median of the eight within-block percentages. A positive value means the candidate used less time. Subtracting or dividing two displayed medians can give a different result. The middle half of the paired percentages describes variability. The two order columns split the pairs according to which implementation ran first.

The timing rule requires at least seven wins, a median time saving of at least 3% and a positive median in both orders. The strict rule also checks agreement on token IDs, text, labels, intervals, alignment and status, with no flagged candidate or missing intervals. A timing pass by itself says nothing about accuracy. We report repeated observations in the difference columns. An input repeated eight times contributes eight observations. The detailed tables include distinct input counts.

Single repeats 80.22 seconds of speech. Transfer, Scale and the two preview workloads vary the audio by block. Short repeats 66 recordings. Long, Capacity and Lanes use 33 fixed windows. Overlap uses those windows on Mac and the original eight clips on iPhone. Other ablations use the eight clips. First refers to the first warm-up call when separately timed. Fallbacks are totals. See the [protocol](evaluation/PROTOCOL.md) and [component definitions](evaluation/ABLATION.md).

## M5 MacBook Air · Confirmation

### Single

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A | 889.4 | 236.0 | 101.7 | 237.0 | 304.2 | 897.8 | 0
B | 962.2 | 320.7 | 171.2 | 1,586.5 | 1,651.7 | 986.5 | 0
T | 783.0 | 145.0 | 118.2 | 60.4 | 576.7 | 1,681.0 | 0
b | 738.2 | 136.9 | 113.5 | 342.5 | 399.1 | 987.1 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → b | +17.8% | +16.6% to +18.6% | 8/8 | +16.5% | +18.5% | 0/64 | 0/64 | Yes | Yes
B → b | +22.5% | +21.8% to +25.7% | 8/8 | +22.5% | +23.9% | 8/64 | 64/64 | Yes | No
T → b | +5.9% | +3.9% to +9.1% | 8/8 | +7.1% | +5.9% | 8/64 | 64/64 | Yes | No
A → B | -6.8% | -9.0% to -5.8% | 1/8 | -6.8% | -7.1% | 8/64 | 64/64 | No | No
A → T | +12.6% | +10.9% to +13.0% | 8/8 | +13.1% | +10.2% | 8/64 | 64/64 | Yes | No

[All paired effects](results/M5/Single/revealed/effects.csv) · [Output checks](results/M5/Single/revealed/differences.csv) · [Trial ledger](results/M5/Single/attempts.csv) with 32 scored entries and 0 excluded.

### Transfer

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A | 4,505.2 | 1,204.2 | 119.6 | 241.2 | 308.4 | 886.1 | 0
B | 4,832.0 | 1,590.7 | 239.0 | 1,595.3 | 1,664.8 | 973.7 | 0
T | 4,243.7 | 1,019.9 | 141.8 | 58.9 | 559.7 | 1,667.0 | 0
b | 4,031.4 | 902.1 | 139.3 | 344.5 | 400.8 | 962.5 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → b | +13.1% | +12.2% to +14.4% | 7/8 | +13.7% | +13.0% | 0/224 | 0/224 | Yes | Yes
B → b | +18.2% | +16.2% to +18.8% | 7/8 | +16.2% | +18.6% | 7/224 | 217/224 | Yes | No
T → b | +6.2% | +5.1% to +7.4% | 7/8 | +4.7% | +7.0% | 7/224 | 216/224 | Yes | No
A → B | -5.8% | -7.1% to -4.4% | 0/8 | -6.9% | -4.2% | 7/224 | 217/224 | No | No
A → T | +6.9% | +5.1% to +8.7% | 8/8 | +7.4% | +6.9% | 7/224 | 216/224 | Yes | No

[All paired effects](results/M5/Transfer/revealed/effects.csv) · [Output checks](results/M5/Transfer/revealed/differences.csv) · [Trial ledger](results/M5/Transfer/attempts.csv) with 32 scored entries and 0 excluded.

### Short

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A | 7,163.1 | 2,125.1 | 103.5 | 238.6 | — | 887.7 | 0
B | 5,879.6 | 1,712.4 | 167.9 | 1,597.9 | — | 997.3 | 0
T | 4,681.2 | 849.3 | 113.6 | 61.2 | — | 1,685.5 | 0
b | 5,023.1 | 968.6 | 112.4 | 353.1 | — | 970.4 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → b | +27.1% | +24.7% to +30.2% | 8/8 | +27.1% | +27.2% | 0/528 | 0/528 | Yes | Yes
B → b | +10.4% | +7.8% to +12.2% | 8/8 | +7.1% | +13.4% | 24/528 | 472/528 | Yes | No
T → b | -7.6% | -11.5% to -6.7% | 0/8 | -14.2% | -7.3% | 24/528 | 472/528 | No | No
A → B | +15.7% | +9.9% to +26.0% | 8/8 | +12.1% | +20.3% | 24/528 | 472/528 | Yes | No
A → T | +30.7% | +30.0% to +37.4% | 8/8 | +33.5% | +30.5% | 24/528 | 472/528 | Yes | No

[All paired effects](results/M5/Short/revealed/effects.csv) · [Output checks](results/M5/Short/revealed/differences.csv) · [Trial ledger](results/M5/Short/attempts.csv) with 32 scored entries and 0 excluded.

### Long

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A | 13,338.5 | 3,645.9 | 127.5 | 240.8 | — | 889.9 | 0
B | 14,112.7 | 4,415.4 | 239.9 | 1,625.4 | — | 983.9 | 0
T | 12,071.6 | 2,479.2 | 149.7 | 62.0 | — | 1,658.1 | 0
2 | 5,364.9 | 2,279.0 | 212.7 | 351.1 | — | 426.2 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → 2 | +61.6% | +59.2% to +63.9% | 8/8 | +63.4% | +59.8% | 0/264 | 0/264 | Yes | Yes
B → 2 | +64.3% | +62.2% to +66.9% | 8/8 | +64.1% | +65.0% | 0/264 | 264/264 | Yes | No
T → 2 | +58.0% | +54.8% to +62.4% | 8/8 | +55.7% | +59.8% | 0/264 | 264/264 | Yes | No
A → B | -8.5% | -11.5% to -0.2% | 2/8 | -5.6% | -8.5% | 0/264 | 264/264 | No | No
A → T | +6.7% | +4.2% to +12.0% | 8/8 | +7.3% | +6.7% | 0/264 | 264/264 | Yes | No

[All paired effects](results/M5/Long/revealed/effects.csv) · [Output checks](results/M5/Long/revealed/differences.csv) · [Trial ledger](results/M5/Long/attempts.csv) with 32 scored entries and 3 excluded.

### Capacity

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A | 14,004.8 | 3,936.8 | 128.9 | 234.1 | — | 900.1 | 0
1 | 7,389.5 | 2,445.3 | 132.9 | 349.2 | — | 504.6 | 0
2 | 4,558.1 | 1,825.4 | 212.8 | 346.9 | — | 431.8 | 0
9 | 3,658.8 | 1,403.1 | 406.5 | 350.6 | — | 479.8 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → 1 | +48.0% | +45.6% to +49.1% | 8/8 | +44.6% | +49.8% | 0/264 | 0/264 | Yes | Yes
A → 2 | +66.4% | +62.5% to +68.5% | 8/8 | +64.4% | +67.6% | 0/264 | 0/264 | Yes | Yes
A → 9 | +74.3% | +69.8% to +75.3% | 8/8 | +71.4% | +74.3% | 0/264 | 0/264 | Yes | Yes
1 → 2 | +35.3% | +27.0% to +43.0% | 8/8 | +31.8% | +40.3% | 0/264 | 0/264 | Yes | Yes
2 → 9 | +21.6% | +15.2% to +28.4% | 7/8 | +30.4% | +17.0% | 0/264 | 0/264 | Yes | Yes

[All paired effects](results/M5/Capacity/revealed/effects.csv) · [Output checks](results/M5/Capacity/revealed/differences.csv) · [Trial ledger](results/M5/Capacity/attempts.csv) with 32 scored entries and 0 excluded.

### Scale

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A | 4,873.2 | 1,385.5 | 117.4 | 233.3 | — | 916.2 | 0
b | 3,904.0 | 903.2 | 131.6 | 346.9 | — | 982.6 | 0
1 | 2,422.3 | 903.7 | 115.3 | 353.7 | — | 500.0 | 0
2 | 1,786.0 | 804.7 | 207.1 | 364.9 | — | 432.9 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → b | +17.0% | +14.3% to +19.6% | 7/8 | +17.7% | +16.5% | 0/224 | 0/224 | Yes | Yes
A → 1 | +49.1% | +47.6% to +50.4% | 8/8 | +48.7% | +49.4% | 0/224 | 0/224 | Yes | Yes
A → 2 | +62.7% | +60.9% to +63.7% | 8/8 | +60.8% | +63.1% | 0/224 | 0/224 | Yes | Yes
b → 1 | +38.5% | +37.3% to +41.7% | 8/8 | +43.3% | +37.7% | 0/224 | 0/224 | Yes | Yes
b → 2 | +55.2% | +53.7% to +55.9% | 8/8 | +55.3% | +55.0% | 0/224 | 0/224 | Yes | Yes
1 → 2 | +27.7% | +24.9% to +28.2% | 7/8 | +28.3% | +26.6% | 0/224 | 0/224 | Yes | Yes

[All paired effects](results/M5/Scale/revealed/effects.csv) · [Output checks](results/M5/Scale/revealed/differences.csv) · [Trial ledger](results/M5/Scale/attempts.csv) with 32 scored entries and 0 excluded.

### Prefix1s

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A | 11,941.7 | 3,235.4 | 94.8 | 230.9 | — | 537.8 | 0
p | 8,117.0 | 1,409.4 | 113.7 | 413.9 | — | 947.2 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → p | +29.9% | +25.1% to +33.1% | 8/8 | +25.0% | +31.3% | 0/1340 | — | Yes | Yes

[All paired effects](results/M5/Prefix1s/revealed/effects.csv) · [Output checks](results/M5/Prefix1s/revealed/differences.csv) · [Trial ledger](results/M5/Prefix1s/attempts.csv) with 16 scored entries and 0 excluded.

### Prefix2s

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A | 17,979.0 | 4,651.5 | 98.0 | 233.5 | — | 444.5 | 0
p | 14,228.1 | 2,408.8 | 116.0 | 406.5 | — | 881.3 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → p | +21.0% | +11.9% to +28.5% | 8/8 | +15.4% | +28.4% | 0/1229 | — | Yes | Yes

[All paired effects](results/M5/Prefix2s/revealed/effects.csv) · [Output checks](results/M5/Prefix2s/revealed/differences.csv) · [Trial ledger](results/M5/Prefix2s/attempts.csv) with 16 scored entries and 0 excluded.

## iPhone 12 mini · Confirmation

### Single

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A | 1,581.4 | 457.7 | 64.9 | 1,027.5 | 1,253.7 | 1,692.5 | 0
B | 1,932.9 | 509.4 | 126.4 | 4,361.8 | 4,563.7 | 2,072.2 | 0
T | 1,606.4 | 239.0 | 111.4 | 110.7 | 1,399.4 | 4,065.6 | 0
x | 1,229.3 | 235.0 | 63.2 | 1,235.3 | 1,867.1 | 2,386.7 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → x | +22.4% | +21.3% to +23.4% | 8/8 | +22.4% | +22.9% | 0/64 | 0/64 | Yes | Yes
B → x | +36.5% | +35.9% to +36.7% | 8/8 | +36.7% | +36.1% | 0/64 | 64/64 | Yes | No
T → x | +23.5% | +23.3% to +23.6% | 8/8 | +23.3% | +23.5% | 0/64 | 64/64 | Yes | No
A → B | -21.1% | -23.2% to -20.8% | 0/8 | -21.1% | -22.1% | 0/64 | 64/64 | No | No
A → T | -1.3% | -2.6% to -0.2% | 2/8 | -2.1% | +0.1% | 0/64 | 64/64 | No | No

[All paired effects](results/A14/Single/revealed/effects.csv) · [Output checks](results/A14/Single/revealed/differences.csv) · [Trial ledger](results/A14/Single/attempts.csv) with 32 scored entries and 9 excluded.

### Transfer

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A | 7,630.2 | 2,175.8 | 70.3 | 460.0 | 692.2 | 1,706.5 | 0
x | 6,222.3 | 1,272.2 | 93.1 | 666.5 | 1,252.1 | 2,327.8 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → x | +18.7% | +17.2% to +20.6% | 8/8 | +16.8% | +19.6% | 0/224 | 0/224 | Yes | Yes

[All paired effects](results/A14/Transfer/revealed/effects.csv) · [Output checks](results/A14/Transfer/revealed/differences.csv) · [Trial ledger](results/A14/Transfer/attempts.csv) with 16 scored entries and 0 excluded.

### Scale

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A | 7,656.1 | 2,215.9 | 71.0 | 457.4 | — | 1,662.3 | 0
1 | 4,733.3 | 1,914.1 | 100.5 | 675.5 | — | 1,072.2 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → 1 | +39.5% | +37.5% to +39.8% | 8/8 | +38.6% | +39.5% | 0/224 | 0/224 | Yes | Yes

[All paired effects](results/A14/Scale/revealed/effects.csv) · [Output checks](results/A14/Scale/revealed/differences.csv) · [Trial ledger](results/A14/Scale/attempts.csv) with 16 scored entries and 0 excluded.

### Long

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A | 20,766.1 | 5,952.1 | 71.8 | 527.9 | — | 1,728.2 | 0
T | 23,221.4 | 3,603.0 | 127.4 | 125.7 | — | 4,280.3 | 0
x | 17,576.0 | 3,246.3 | 99.4 | 732.6 | — | 2,396.6 | 0
1 | 10,995.8 | 3,323.2 | 92.0 | 996.9 | — | 1,080.5 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → 1 | +46.8% | +46.4% to +47.2% | 8/8 | +46.2% | +47.5% | 0/264 | 0/264 | Yes | Yes
T → 1 | +52.6% | +52.3% to +52.9% | 8/8 | +52.6% | +52.6% | 8/264 | 264/264 | Yes | No
x → 1 | +37.2% | +36.7% to +37.8% | 8/8 | +37.0% | +37.3% | 0/264 | 0/264 | Yes | Yes
A → T | -12.0% | -13.2% to -10.5% | 0/8 | -13.7% | -10.4% | 8/264 | 264/264 | No | No
A → x | +15.5% | +13.9% to +16.7% | 8/8 | +14.5% | +16.3% | 0/264 | 0/264 | Yes | Yes

[All paired effects](results/A14/Long/revealed/effects.csv) · [Output checks](results/A14/Long/revealed/differences.csv) · [Trial ledger](results/A14/Long/attempts.csv) with 32 scored entries and 0 excluded.

### Prefix1s

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A | 16,972.9 | 3,933.7 | 58.6 | 464.8 | — | 1,018.0 | 0
p | 11,652.9 | 1,369.3 | 62.1 | 784.1 | — | 1,794.9 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → p | +31.2% | +30.8% to +31.7% | 8/8 | +31.2% | +31.3% | 1/1340 | — | Yes | No

[All paired effects](results/A14/Prefix1s/revealed/effects.csv) · [Output checks](results/A14/Prefix1s/revealed/differences.csv) · [Trial ledger](results/A14/Prefix1s/attempts.csv) with 16 scored entries and 0 excluded.

### Prefix2s

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A | 25,951.0 | 6,238.5 | 62.1 | 475.8 | — | 923.1 | 0
p | 19,334.6 | 2,417.5 | 62.1 | 792.8 | — | 1,716.8 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
A → p | +25.8% | +25.0% to +26.2% | 8/8 | +25.9% | +25.4% | 1/1229 | — | Yes | No

[All paired effects](results/A14/Prefix2s/revealed/effects.csv) · [Output checks](results/A14/Prefix2s/revealed/differences.csv) · [Trial ledger](results/A14/Prefix2s/attempts.csv) with 16 scored entries and 8 excluded.

## M5 MacBook Air · Component checks

### Host

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
a | 1,247.5 | 378.5 | 103.1 | 242.0 | 310.3 | 1,043.1 | 0
e | 1,257.4 | 384.4 | 101.5 | 235.5 | 304.7 | 1,009.8 | 0
h | 1,077.6 | 310.5 | 101.4 | 239.9 | 313.0 | 942.4 | 0
k | 1,033.0 | 291.4 | 102.3 | 234.3 | 304.3 | 987.6 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
a → e | -8.5% | -30.5% to +29.9% | 3/8 | -8.5% | +0.9% | 0/64 | 0/64 | No | No
a → h | +12.9% | -16.1% to +22.2% | 5/8 | +24.2% | -18.4% | 0/64 | 0/64 | No | No
e → k | +10.1% | +1.6% to +25.9% | 6/8 | +14.0% | +10.1% | 0/64 | 0/64 | No | No
h → k | +7.8% | -23.0% to +23.4% | 5/8 | -4.9% | +11.1% | 0/64 | 0/64 | No | No
a → k | +5.5% | +2.0% to +15.2% | 7/8 | +2.6% | +8.6% | 0/64 | 0/64 | Yes | Yes

[All paired effects](results/M5/Host/revealed/effects.csv) · [Output checks](results/M5/Host/revealed/differences.csv) · [Trial ledger](results/M5/Host/attempts.csv) with 32 scored entries and 0 excluded.

### Lookups

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
k | 905.1 | 248.3 | 102.1 | 231.1 | 297.6 | 987.8 | 0
w | 1,484.2 | 703.8 | 121.1 | 429.0 | 514.7 | 1,294.5 | 0
v | 892.5 | 243.1 | 109.6 | 414.6 | 481.3 | 946.0 | 0
f | 843.8 | 201.5 | 106.3 | 426.9 | 490.0 | 888.2 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
k → w | -42.8% | -73.1% to -27.1% | 1/8 | -23.8% | -70.2% | 0/64 | 0/64 | No | No
k → v | +3.5% | -3.4% to +9.6% | 6/8 | +3.5% | +11.6% | 0/64 | 0/64 | No | No
w → f | +40.4% | +29.0% to +47.3% | 8/8 | +42.1% | +37.0% | 0/64 | 0/64 | Yes | Yes
v → f | +2.4% | -4.6% to +15.3% | 5/8 | +7.3% | +0.9% | 0/64 | 0/64 | No | No
k → f | +7.5% | +1.1% to +22.8% | 6/8 | +7.5% | +10.0% | 0/64 | 0/64 | No | No

[All paired effects](results/M5/Lookups/revealed/effects.csv) · [Output checks](results/M5/Lookups/revealed/differences.csv) · [Trial ledger](results/M5/Lookups/attempts.csv) with 32 scored entries and 0 excluded.

### Lengths

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
f | 830.5 | 191.7 | 104.5 | 410.5 | 473.2 | 878.4 | 0
m | 810.3 | 186.5 | 123.4 | 426.8 | 729.2 | 1,327.5 | 0
p | 789.7 | 169.5 | 119.0 | 419.5 | 718.1 | 1,298.8 | 0
y | 749.0 | 150.4 | 116.6 | 429.0 | 488.0 | 1,059.3 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
f → m | +3.7% | -1.7% to +8.0% | 5/8 | -1.1% | +6.7% | 0/64 | 0/64 | No | No
m → p | +2.2% | -0.8% to +9.1% | 5/8 | -1.5% | +10.4% | 0/64 | 0/64 | No | No
p → y | +6.9% | -8.2% to +10.3% | 6/8 | +5.1% | +6.9% | 0/64 | 0/64 | No | No
f → y | +10.9% | +7.5% to +12.6% | 7/8 | +10.0% | +12.1% | 0/64 | 0/64 | Yes | Yes

[All paired effects](results/M5/Lengths/revealed/effects.csv) · [Output checks](results/M5/Lengths/revealed/differences.csv) · [Trial ledger](results/M5/Lengths/attempts.csv) with 32 scored entries and 0 excluded.

### Buffers

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
p | 781.9 | 168.2 | 117.6 | 410.9 | 689.1 | 1,277.7 | 0
s | 774.4 | 162.2 | 118.0 | 404.5 | 692.0 | 1,305.0 | 0
t | 772.4 | 159.5 | 118.0 | 415.2 | 699.5 | 1,293.6 | 0
u | 784.8 | 163.1 | 118.3 | 415.6 | 700.8 | 1,282.7 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
s → p | +1.2% | -2.8% to +4.2% | 5/8 | +4.4% | -4.2% | 0/64 | 0/64 | No | No
t → p | -0.9% | -6.0% to +4.7% | 4/8 | -0.5% | -1.1% | 0/64 | 0/64 | No | No
u → p | +2.4% | -2.7% to +5.4% | 5/8 | +1.0% | +2.4% | 0/64 | 0/64 | No | No

[All paired effects](results/M5/Buffers/revealed/effects.csv) · [Output checks](results/M5/Buffers/revealed/differences.csv) · [Trial ledger](results/M5/Buffers/attempts.csv) with 32 scored entries and 0 excluded.

### Changes

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
g | 754.6 | 154.7 | 117.8 | 424.7 | 712.9 | 1,289.9 | 0
p | 756.0 | 155.7 | 117.1 | 424.5 | 705.1 | 1,254.3 | 0
j | 806.7 | 177.4 | 117.7 | 413.1 | 699.4 | 1,225.4 | 0
n | 760.6 | 155.9 | 117.6 | 423.3 | 702.5 | 1,303.2 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
g → p | -0.0% | -4.2% to +4.1% | 4/8 | +2.4% | -0.0% | 0/64 | 0/64 | No | No
j → p | +6.6% | +3.5% to +10.8% | 7/8 | +6.6% | +11.1% | 0/64 | 0/64 | Yes | Yes
n → p | -1.9% | -3.7% to +3.9% | 3/8 | +4.0% | -2.8% | 0/64 | 0/64 | No | No

[All paired effects](results/M5/Changes/revealed/effects.csv) · [Output checks](results/M5/Changes/revealed/differences.csv) · [Trial ledger](results/M5/Changes/attempts.csv) with 32 scored entries and 0 excluded.

### Start

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
p | 775.8 | 157.8 | 117.2 | 415.4 | 699.5 | 1,272.9 | 0
y | 755.6 | 155.4 | 115.5 | 418.2 | 478.2 | 1,083.0 | 0
r | 735.5 | 135.1 | 114.1 | 345.7 | 570.3 | 1,156.1 | 0
b | 747.5 | 142.9 | 112.6 | 342.7 | 399.8 | 997.4 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
p → y | +3.4% | -1.0% to +5.7% | 5/8 | +3.9% | +1.4% | 0/64 | 0/64 | No | No
p → r | +5.1% | +3.1% to +7.1% | 7/8 | +5.1% | +3.8% | 0/64 | 0/64 | Yes | Yes
y → b | +0.7% | -0.7% to +1.4% | 6/8 | +0.6% | +0.9% | 0/64 | 0/64 | No | No
r → b | -0.9% | -3.0% to +0.2% | 3/8 | -2.3% | -0.7% | 0/64 | 0/64 | No | No
p → b | +4.0% | -1.9% to +6.6% | 5/8 | +5.2% | +2.0% | 0/64 | 0/64 | No | No

[All paired effects](results/M5/Start/revealed/effects.csv) · [Output checks](results/M5/Start/revealed/differences.csv) · [Trial ledger](results/M5/Start/attempts.csv) with 32 scored entries and 0 excluded.

### Overlap

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
3 | 5,266.9 | 1,516.0 | 207.3 | 358.2 | — | 485.0 | 0
4 | 4,414.0 | 1,641.4 | 211.9 | 346.5 | — | 474.1 | 0
5 | 4,659.5 | 1,668.9 | 207.5 | 351.6 | — | 450.1 | 0
2 | 4,490.9 | 1,799.4 | 213.2 | 368.3 | — | 435.4 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
3 → 4 | +16.5% | +5.6% to +21.0% | 6/8 | +3.4% | +21.8% | 0/264 | 0/264 | No | No
3 → 5 | +12.8% | +4.3% to +16.7% | 6/8 | +9.1% | +14.6% | 0/264 | 0/264 | No | No
4 → 2 | +3.5% | -2.7% to +11.3% | 5/8 | +1.0% | +11.4% | 0/264 | 0/264 | No | No
5 → 2 | +4.2% | -2.4% to +11.4% | 5/8 | +12.6% | -0.4% | 0/264 | 0/264 | No | No
3 → 2 | +15.7% | +10.2% to +21.5% | 8/8 | +12.5% | +22.1% | 0/264 | 0/264 | Yes | Yes

[All paired effects](results/M5/Overlap/revealed/effects.csv) · [Output checks](results/M5/Overlap/revealed/differences.csv) · [Trial ledger](results/M5/Overlap/attempts.csv) with 32 scored entries and 0 excluded.

### Lanes

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
1 | 6,873.3 | 2,523.4 | 133.9 | 358.1 | — | 503.7 | 0
7 | 7,941.6 | 3,419.5 | 172.4 | 411.8 | — | 532.2 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
1 → 7 | -15.1% | -26.6% to -12.8% | 0/8 | -12.6% | -27.1% | 0/264 | 0/264 | No | No

[All paired effects](results/M5/Lanes/revealed/effects.csv) · [Output checks](results/M5/Lanes/revealed/differences.csv) · [Trial ledger](results/M5/Lanes/attempts.csv) with 16 scored entries and 0 excluded.

[Two-factor estimates for M5 MacBook Air](results/M5/factorial.csv)

## iPhone 12 mini · Component checks

### Host

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
a | 1,581.3 | 459.5 | 64.9 | 442.0 | 631.6 | 1,633.8 | 0
e | 1,450.9 | 432.0 | 68.0 | 442.3 | 630.0 | 1,680.4 | 0
h | 1,543.2 | 423.6 | 65.0 | 445.6 | 634.0 | 1,604.0 | 0
k | 1,426.4 | 402.4 | 67.9 | 442.3 | 623.4 | 1,645.7 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
a → e | +8.2% | +7.6% to +9.1% | 8/8 | +8.2% | +8.3% | 0/64 | 0/64 | Yes | Yes
a → h | +2.2% | +1.7% to +2.5% | 7/8 | +2.4% | +2.2% | 0/64 | 0/64 | No | No
e → k | +1.6% | +0.9% to +2.2% | 6/8 | +2.0% | +1.6% | 0/64 | 0/64 | No | No
h → k | +7.7% | +6.9% to +8.0% | 8/8 | +8.1% | +7.2% | 0/64 | 0/64 | Yes | Yes
a → k | +9.7% | +8.8% to +10.3% | 8/8 | +10.0% | +9.3% | 0/64 | 0/64 | Yes | Yes

[All paired effects](results/A14/Host/revealed/effects.csv) · [Output checks](results/A14/Host/revealed/differences.csv) · [Trial ledger](results/A14/Host/attempts.csv) with 32 scored entries and 0 excluded.

### Lookups

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
k | 1,424.5 | 403.5 | 68.0 | 447.5 | 640.2 | 1,694.6 | 0
w | 1,425.7 | 403.7 | 67.0 | 744.8 | 926.9 | 1,648.1 | 0
v | 1,428.3 | 403.2 | 67.2 | 745.0 | 937.4 | 1,700.2 | 0
f | 1,271.8 | 276.2 | 66.3 | 745.5 | 912.8 | 1,485.5 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
k → w | -0.1% | -1.5% to +0.6% | 4/8 | -1.6% | +0.7% | 0/64 | 0/64 | No | No
k → v | +0.3% | -1.4% to +1.8% | 5/8 | +1.0% | -0.8% | 0/64 | 0/64 | No | No
w → f | +10.8% | +10.5% to +10.9% | 8/8 | +10.8% | +10.7% | 0/64 | 0/64 | Yes | Yes
v → f | +10.8% | +10.3% to +11.1% | 8/8 | +11.1% | +10.6% | 0/64 | 0/64 | Yes | Yes
k → f | +10.7% | +9.6% to +11.3% | 8/8 | +10.3% | +10.8% | 0/64 | 0/64 | Yes | Yes

[All paired effects](results/A14/Lookups/revealed/effects.csv) · [Output checks](results/A14/Lookups/revealed/differences.csv) · [Trial ledger](results/A14/Lookups/attempts.csv) with 32 scored entries and 0 excluded.

### Lengths

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
f | 1,269.4 | 273.8 | 66.3 | 741.7 | 911.7 | 1,478.6 | 0
m | 1,260.4 | 252.0 | 67.8 | 744.0 | 1,346.2 | 2,365.2 | 0
p | 1,233.5 | 233.6 | 66.4 | 743.4 | 1,312.7 | 2,269.0 | 0
y | 1,227.4 | 232.1 | 66.4 | 748.3 | 929.1 | 1,889.3 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
f → m | +0.7% | +0.4% to +1.0% | 7/8 | +0.9% | +0.6% | 0/64 | 0/64 | No | No
m → p | +2.0% | +1.8% to +2.4% | 8/8 | +1.7% | +2.5% | 0/64 | 0/64 | No | No
p → y | +0.4% | +0.1% to +0.6% | 6/8 | +0.4% | +0.6% | 0/64 | 0/64 | No | No
f → y | +3.3% | +2.8% to +3.5% | 8/8 | +3.0% | +3.3% | 0/64 | 0/64 | Yes | Yes

[All paired effects](results/A14/Lengths/revealed/effects.csv) · [Output checks](results/A14/Lengths/revealed/differences.csv) · [Trial ledger](results/A14/Lengths/attempts.csv) with 32 scored entries and 0 excluded.

### Buffers

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
p | 1,230.0 | 233.7 | 66.4 | 739.4 | 1,303.8 | 2,236.8 | 0
s | 1,232.2 | 234.4 | 66.4 | 739.7 | 1,304.3 | 2,262.9 | 0
t | 1,234.3 | 234.1 | 66.4 | 740.0 | 1,303.4 | 2,253.3 | 0
u | 1,248.4 | 253.0 | 66.3 | 740.6 | 1,301.2 | 2,254.3 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
s → p | +0.3% | -0.2% to +0.6% | 5/8 | +0.1% | +0.3% | 0/64 | 0/64 | No | No
t → p | +0.4% | -0.2% to +0.8% | 5/8 | -0.3% | +0.9% | 0/64 | 0/64 | No | No
u → p | +1.2% | +1.0% to +2.0% | 7/8 | +1.1% | +1.5% | 0/64 | 0/64 | No | No

[All paired effects](results/A14/Buffers/revealed/effects.csv) · [Output checks](results/A14/Buffers/revealed/differences.csv) · [Trial ledger](results/A14/Buffers/attempts.csv) with 32 scored entries and 3 excluded.

### Changes

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
g | 1,252.7 | 257.3 | 66.4 | 742.5 | 1,304.9 | 2,274.2 | 0
p | 1,232.3 | 234.3 | 66.4 | 742.1 | 1,304.4 | 2,248.9 | 0
j | 1,362.2 | 263.3 | 66.3 | 740.4 | 1,304.5 | 2,192.5 | 0
n | 1,229.0 | 233.8 | 66.3 | 742.7 | 1,302.3 | 2,232.3 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
g → p | +1.7% | +1.5% to +1.8% | 7/8 | +1.7% | +1.7% | 0/64 | 0/64 | No | No
j → p | +9.2% | +8.0% to +9.7% | 8/8 | +9.8% | +8.1% | 0/64 | 0/64 | Yes | Yes
n → p | -0.1% | -0.6% to +0.1% | 3/8 | -0.1% | -0.2% | 0/64 | 0/64 | No | No

[All paired effects](results/A14/Changes/revealed/effects.csv) · [Output checks](results/A14/Changes/revealed/differences.csv) · [Trial ledger](results/A14/Changes/attempts.csv) with 32 scored entries and 0 excluded.

### Resident

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
p | 1,231.8 | 233.9 | 66.4 | 784.3 | 1,355.9 | 2,294.1 | 0
y | 1,225.9 | 232.0 | 66.4 | 741.6 | 904.6 | 1,854.8 | 0
x | 1,230.5 | 233.3 | 62.5 | 660.9 | 1,223.8 | 2,274.5 | 0
r | 1,223.0 | 228.6 | 78.4 | 661.3 | 1,180.9 | 2,152.9 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
p → y | +0.4% | +0.0% to +0.9% | 6/8 | -0.0% | +0.8% | 0/64 | 0/64 | No | No
y → x | -0.3% | -0.5% to -0.2% | 2/8 | -0.3% | -0.3% | 0/64 | 0/64 | No | No
x → r | +0.5% | +0.1% to +0.9% | 8/8 | +0.6% | +0.3% | 0/64 | 0/64 | No | No
p → r | +0.7% | +0.3% to +1.1% | 8/8 | +0.6% | +0.7% | 0/64 | 0/64 | No | No

[All paired effects](results/A14/Resident/revealed/effects.csv) · [Output checks](results/A14/Resident/revealed/differences.csv) · [Trial ledger](results/A14/Resident/attempts.csv) with 32 scored entries and 1 excluded.

### Overlap

Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
3 | 1,003.3 | 228.3 | 90.3 | 668.5 | — | 1,044.5 | 0
4 | 995.7 | 286.4 | 90.3 | 668.7 | — | 1,003.1 | 0
5 | 972.4 | 260.6 | 91.2 | 665.8 | — | 986.4 | 0
2 | 1,023.7 | 409.7 | 90.4 | 667.2 | — | 1,019.9 | 0

Reference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule
--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:
3 → 4 | +1.1% | -1.6% to +2.2% | 5/8 | +2.3% | -0.3% | 0/64 | 0/64 | No | No
3 → 5 | +2.4% | +0.3% to +3.5% | 6/8 | +2.8% | +2.1% | 0/64 | 0/64 | No | No
4 → 2 | -3.1% | -7.2% to -2.0% | 0/8 | -2.6% | -5.5% | 0/64 | 0/64 | No | No
5 → 2 | -4.5% | -7.4% to -3.6% | 0/8 | -5.2% | -4.1% | 0/64 | 0/64 | No | No
3 → 2 | -3.7% | -5.7% to -1.1% | 2/8 | -5.8% | -2.0% | 0/64 | 0/64 | No | No

[All paired effects](results/A14/Overlap/revealed/effects.csv) · [Output checks](results/A14/Overlap/revealed/differences.csv) · [Trial ledger](results/A14/Overlap/attempts.csv) with 32 scored entries and 0 excluded.

[Two-factor estimates for iPhone 12 mini](results/A14/factorial.csv)
