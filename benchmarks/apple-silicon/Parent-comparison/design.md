# Thermal policy

This is the original M5 thermal rule referenced in the [protocol](PROTOCOL.md), excerpted from the earlier test plan. The phone ran at nominal thermal state. See the [attempt ledger](measurements/attempts.csv) for passes and exclusions.

> Freeze steady fair M5 stratum separately after nominal precondition failed continuously for over five minutes. Check previous five samples for pressure 1, thermal 1, normal power, no swapouts and idle median >=42% with no sample <25%, load1 <=10, in-block pre-start median spread <=8 pp idle, <=3 load and <=512 MiB compressed. Keep all raw attempts. Retry complete block only for environment/protocol failure. No cherry picking on speed. Compute time by paired ratios, median, range, order splits and counts, no population generalization.
