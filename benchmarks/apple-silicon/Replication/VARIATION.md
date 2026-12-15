# How much did the same program vary?

The eight audio clips always ran in the same order. Each schedule placed each implementation at every position twice. We paired the two runs for one implementation at one position and compared their repeat times. This gives four same-position pairs per arm in the component tests and six in the six-way comparison per device and session.

We divide the absolute difference by the mean of the two times. This table shows the median of those gaps and the largest observed gap. A larger number means more variation in the same program. These are descriptive checks added after looking at the timings. The blocks may have different predecessors and system conditions. Use the gaps as context when reading small timing differences. We leave the measured time savings unchanged.

| Same path | Mac 1 | Mac 2 | Phone 1 | Phone 2 |
| --- | ---: | ---: | ---: | ---: |
| Six-way, V1 | 46.2% / 76.5% | 1.2% / 11.6% | 3.3% / 4.1% | 2.2% / 8.2% |
| Six-way, V2 | 37.3% / 71.2% | 1.7% / 18.8% | 0.1% / 0.3% | 0.2% / 2.1% |
| Six-way, typealias INT8 | 27.6% / 46.4% | 28.4% / 55.6% | 0.8% / 2.7% | 0.9% / 1.8% |
| Unchanged lookups | 19.5% / 46.1% | 42.8% / 66.8% | 1.5% / 7.6% | 2.0% / 3.6% |
| Token lookup only | 25.5% / 28.8% | 42.8% / 63.3% | 0.2% / 1.0% | 1.0% / 2.7% |
| Both lookups | 13.9% / 27.7% | 14.3% / 46.6% | 0.2% / 0.3% | 0.0% / 0.2% |
| Long function first | 11.6% / 20.5% | 24.8% / 45.3% | 0.5% / 1.1% | 0.2% / 0.6% |
| Short function first | 23.9% / 42.1% | 54.3% / 67.6% | 0.4% / 0.9% | 0.6% / 1.1% |

Each cell shows median / maximum. The Mac is the M5 MacBook Air. The phone is the iPhone 12 mini. Columns 1 and 2 refer to separate schedules. The comparison excludes the first pass, workload groups with different audio per block and all preparation attempts. The [underlying table](same-position.csv) lists the two block numbers, times and gap for all 592 matches.

We ran the first Mac six-way session while the host was also managing phone tests. The follow-up Mac six-way session ran without active phone tests. Other activity on the computer remained possible. The [gate readings](../Six-way/environment.jsonl) and [follow-up readings](../Repeat-panel/environment.jsonl) document how the recorded system conditions varied. We cannot attribute a difference between the sessions to one cause.

Run `python3 -ISB spread.py --check` to recompute this analysis.
