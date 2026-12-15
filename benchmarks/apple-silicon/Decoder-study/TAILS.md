# First use of a longer input

This is a diagnostic added after inspecting the first Mac results. Every valid call stays in the original timing comparison. We also sum all eight folds here. An expensive first call affects that sum even if it barely changes the median. Each fold uses a new process and different recordings. The OS can keep caches between processes.

The first table for each device describes individual calls. Percentiles use nearest rank. The last column measures time to the first token on the slowest call. The second table examines **time to the first token** for inputs above the 1,501-frame encoder shape in Whisper Notes. The eight warm-up items never reach this shape limit. The same input filter is used for all arms, including those with different encoder shapes. Differences can reflect the audio, initialization, system load and specialization. These measurements cannot isolate those effects.

## M5

Arm | All 224 calls (s) | Median (ms) | p95 | p99 | Slowest | ID | Time to first token (ms)
--- | ---: | ---: | ---: | ---: | ---: | --- | ---:
A | 35.955 | 147.3 | 267.5 | 332.7 | 343.3 | confirm02vi | 54.7
B | 37.958 | 156.7 | 281.1 | 313.9 | 345.1 | confirm02vi | 50.8
T | 33.587 | 130.5 | 253.0 | 527.9 | 561.2 | confirm06es | 390.4
b | 32.965 | 120.1 | 243.4 | 422.8 | 2228.7 | confirm06de | 2120.1

Arm | First longer input in each process, in block order (ms) | Other longer inputs (n) | Median for those inputs (ms)
--- | --- | ---: | ---:
A | 73.0 · 66.8 · 76.7 · 68.7 · 67.8 · 68.6 · 69.6 · 77.0 | 36 | 69.8
B | 22.1 · 56.7 · 57.5 · 55.5 · 62.3 · 61.4 · 59.7 · 23.0 | 36 | 51.0
T | 29.5 · 364.9 · 357.2 · 374.8 · 415.7 · 374.5 · 361.5 · 21.2 | 36 | 48.5
b | 2120.1 · 256.5 · 261.9 · 277.8 · 257.9 · 266.4 · 276.7 · 106.0 | 36 | 52.8

## A14

Arm | All 224 calls (s) | Median (ms) | p95 | p99 | Slowest | ID | Time to first token (ms)
--- | ---: | ---: | ---: | ---: | ---: | --- | ---:
A | 61.157 | 244.5 | 457.7 | 502.1 | 567.6 | confirm10ar | 134.7
x | 49.800 | 195.9 | 390.0 | 490.9 | 541.9 | confirm10ar | 198.4

Arm | First longer input in each process, in block order (ms) | Other longer inputs (n) | Median for those inputs (ms)
--- | --- | ---: | ---:
A | 134.7 · 131.3 · 147.2 · 151.9 · 141.5 · 142.3 · 140.8 · 150.3 | 36 | 136.6
x | 198.4 · 201.8 · 212.4 · 204.6 · 205.9 · 204.7 · 200.7 · 205.7 | 36 | 89.1
