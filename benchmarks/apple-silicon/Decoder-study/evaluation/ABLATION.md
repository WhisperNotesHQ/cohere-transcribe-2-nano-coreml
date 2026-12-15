# Component tests

We choose a configuration for each workload before measuring the reserved set. After the main runs finish on a device, we use the existing eight-clip benchmark to test components. This gives a controlled comparison on familiar audio. The new recordings provide a separate check. No variant is selected by how it scores on the new recordings.

| Study | Arms in design order | What changes |
| --- | --- | --- |
| Host | a e h k | One or up to three encoder handles, crossed with the original or revised Swift loop. The decoder graph is constant. |
| Lookups | k w v f | Move the embedding lookup, the position lookup, or both into Swift. The original token and position tables supply the values. |
| Lengths | f m p y | Full shape, shorter audio context, shorter audio and token context, then the same path with the short function loaded first. |
| Buffers | p s t u | With respect to p, remove the bulk cache copy, feature reuse, or accelerated maximum search in turn. |
| Changes | g p j n | g drops the three Swift loop flags as a group. p, j and n use up to three, one and two encoder handles. |
| Start on Mac | p y r b | Cross the first function loaded with the choice of per-call or resident audio projections. Resident shapes also change padding. |
| Resident on phone | p y x r | Compare the first function loaded, then resident projections for large inputs and for all lengths. This series changes several shapes. |
| Overlap | 3 4 5 2 | Cross encoding the next group early with finishing timing work on a separate queue. The width stays fixed at six on Mac and two on phone. |
| Lanes on Mac | 1 7 | Two simultaneous windows, with resident projections and aligned storage or ordinary per-call inputs. |

Overlap uses 33 independent windows on Mac and the original eight clips on phone. Lanes uses the same 33 windows. Phone scheduling studies require a successful two-window pilot. Each number denotes a program configuration, not a count of threads. The single-window study and the capacity study cover the practical end-to-end result and the throughput ceiling separately.

Host, Lookups, Start and Overlap are two-factor designs. In a block with observations a, b, c, d in the order shown in the table, savings from the first switch are a − b or c − d depending on the other switch. The interaction is b + c − a − d. We report the median of within-block values and the range and sign count for that interaction. These values depend on the workload and machine. Startup is the sum of model loading and the first call only on workloads that measure a single first call.

A variant that emits different text or times stays in the results. Limit equivalence claims to comparisons that pass the explicit checks. No change in this table isolates an accelerator placement percentage, model training, a full application launch or battery life.
