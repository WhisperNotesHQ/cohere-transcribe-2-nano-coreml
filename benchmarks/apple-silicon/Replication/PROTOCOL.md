# Independent schedules for a second measurement session

We added this check after seeing device differences in the first decoder study and while the first six-way comparison was in progress. It is a follow-up on the **same hardware and inputs**, not a new sample of people or devices. We keep the original study intact. We do not replace candidates or choose the best run.

## Reasons for repeating a comparison

A change of direction, a gap of five percentage points in paired time saved, a median that depends on which version went first, or any disagreement in an output prompts a closer look. To avoid selective retesting we repeat the full set of component groups shared by the devices and both preview paths, even for groups that did not trigger those checks. We also repeat the single and long-file comparisons and the full panel. We stop after the second complete schedule regardless of the result. Safeguards for pressure, heat, power and invalid output remain in force. We do not retry the typealias INT8 long-file path on the phone, which previously hit a memory warning.

## Decoder schedules

The same W6 binaries, fixtures, comparison code, masking and scoring rules apply. The seed is `WN-device-repeat-20261215-r2`. We chose the first numbered seed that changed the full order of arms for every repeated group, before collecting additional timings. Seed r1 reproduced the phone Transfer order. Use the original study names with the new seed in the published `paired_plan.py`. Each row has eight blocks per device. Each pair runs in each order four times. The order of folds for the 224-clip tests is also generated anew. Use the same A14 cooldown as before. We use the device's existing system caches, no new downloads or live microphone.

* Repeat Host, Lookups, Lengths, Buffers, Changes, Start (Mac) and Resident (phone) with their original settings.
* In Profiles, compare A, p, b and x on **both** devices. This isolates the effect of taking the Mac and phone single-clip choices across devices. Transfer compares A with the chosen single-clip profile over the same 224 clips. Prefix1s and Prefix2s replay the same audio prefixes with A and p. Match outputs by recording, length and language, independent of the new fold order.
* On the Mac, repeat Capacity (A, 1, 2, 9) on the fixed long file. On the phone, compare A, 1, 3 and 4 on the same file. These include the selected path on each device and the same two-lane path on both. Report different arm sets explicitly. Repeat Overlap under the old per-device workloads. Add a Mac run of the shorter eight-clip queue as Matched, with the normal six lanes.

### Additional controls fixed before launching this follow-up

The first Overlap test differed in **two** ways. It used the long file and six lanes on Mac and the eight-clip queue and two lanes on the phone. Run two more Mac groups, TwoShort (3, 4, 5, 2) and TwoLong (A, 1, 3, 4), with exactly two lanes. The only file that changes in this Mac fixture is the roster mapping of tags 2 through 5 to the existing cross2 decoder. These two groups and the phone groups now share the workload and lane count. On both devices 3 disables overlap, 4 prepares the next input, 5 defers alignment, and 2 enables both. Configuration 1 uses two lanes with both enabled.

The phone's original profile list did not include b, although the required graph functions were present. For Profiles only, a separate signed copy of the same W6 program adds the Mac b declaration to the phone profile list. The other groups use the original phone fixture. The byte checks for all three choices cover the program before signing and the input files, and the accompanying configuration excerpts identify the only changed files.

## Six-way schedules

Repeat all six implementations with the corrected PN2 build. Repeat cache preparation and both six-row Williams squares. Change only the schedule prefix to `WN-panel-29`. Retain the original gates and denominator. Record all outcomes, including preparation and interrupted blocks, independently. A second schedule on the same machine tests repeatability over time, not generality across machines.

## Reading the comparison

Keep the two sessions separate. Report per-session paired medians, win counts, order-specific medians and changes in outputs. Do not average effects from different devices, add component savings or select the larger of two estimates. Flag any direction reversal or a strongly order-dependent result. The earlier descriptive criterion for a clear reduction is at least 3% paired median time saved, at least seven of eight wins and positive medians in both orders, assessed separately in each eight-block session. No significance threshold applies to the six-way results. A repeat on the same inputs cannot establish recognition accuracy or rule out a regression in another language.
