# Holding the INT8 recognizer fixed

A uses the public Whisper Notes weights. B uses the original typealias INT8 weights and native Swift host. R, S, E, L, F, P, Y, G and T use the **same INT8 recognition weights as B**. The CTC projection and boundary work can differ. Numbers in one row always come from the same eight paired blocks. CPU and memory are process metrics. [Intervention definitions](PLAN-01.md) give the full schedule. [Two-factor contrasts](measurements/interactions.csv) show how effects depend on other changes.

Time saved is the median of eight paired percentage changes. Positive values favor the second implementation. A timing pass needs seven wins or more, at least 3% paired median saving and a positive median in both launch orders. It does not certify accuracy or suitability for an app. Direction can differ by task and device. See [speech quality and timing](quality/README.md) and [missing phone runs](long/MOBILE.md).

## Eight complete clips, 80.22 seconds

R reads padded FP16 rows in bulk. S uses sparse CTC. E adds an embedding lookup at runtime, L defers loading and F combines those changes. P adds faster key and value copies to F. Y vectorizes confidence processing on top of F. T includes both. G uses the dense timing head in place of sparse CTC. Comparing R with S or G with T includes the change in projection precision.

### MacBook Air with M5

Study | Pair | Wall (s) | Time saved | Wins | Reference first | Candidate first | Peak (MiB) | Timing pass
--- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
ABGT | A → B | 1.084 → 1.172 | -6.86% | 3/8 | -0.01% | -14.53% | 101.5 → 176.1 | No
ABGT | A → T | 1.084 → 1.000 | +19.66% | 6/8 | +1.79% | +33.22% | 101.5 → 119.2 | No
ABGT | A → G | 1.084 → 1.098 | +8.13% | 5/8 | +3.51% | +8.13% | 101.5 → 123.5 | No
ABGT | B → T | 1.172 → 1.000 | +22.72% | 8/8 | +22.72% | +18.96% | 176.1 → 119.2 | Yes
ABGT | B → G | 1.172 → 1.098 | +10.56% | 5/8 | +14.17% | +8.53% | 176.1 → 123.5 | No
ABGT | G → T | 1.098 → 1.000 | +7.81% | 5/8 | +1.24% | +9.49% | 123.5 → 119.2 | No
ABRS | A → B | 1.158 → 1.231 | -5.45% | 2/8 | -8.29% | -3.36% | 104.7 → 177.0 | No
ABRS | A → R | 1.158 → 0.987 | +6.71% | 7/8 | +6.71% | +6.59% | 104.7 → 175.8 | Yes
ABRS | A → S | 1.158 → 0.864 | +17.92% | 8/8 | +10.73% | +25.90% | 104.7 → 164.6 | Yes
ABRS | B → R | 1.231 → 0.987 | +13.87% | 8/8 | +12.19% | +14.99% | 177.0 → 175.8 | Yes
ABRS | B → S | 1.231 → 0.864 | +22.07% | 8/8 | +17.74% | +29.67% | 177.0 → 164.6 | Yes
ABRS | R → S | 0.987 → 0.864 | +6.96% | 7/8 | +3.26% | +10.77% | 175.8 → 164.6 | Yes
SELF | S → E | 0.970 → 0.881 | +3.34% | 5/8 | -1.74% | +9.86% | 164.2 → 116.5 | No
SELF | S → L | 0.970 → 0.875 | +7.58% | 7/8 | +4.78% | +11.17% | 164.2 → 166.0 | Yes
SELF | E → F | 0.881 → 0.945 | +0.10% | 4/8 | +6.96% | -7.47% | 116.5 → 119.3 | No
SELF | L → F | 0.875 → 0.945 | -7.62% | 2/8 | -10.34% | -5.05% | 166.0 → 119.3 | No
SELF | S → F | 0.970 → 0.945 | +1.24% | 6/8 | +1.24% | +4.47% | 164.2 → 119.3 | No
FPYT | F → P | 0.983 → 0.999 | +0.09% | 4/8 | +9.98% | -11.60% | 120.2 → 119.9 | No
FPYT | F → Y | 0.983 → 1.028 | -3.67% | 3/8 | -13.27% | +1.63% | 120.2 → 120.4 | No
FPYT | P → T | 0.999 → 0.997 | +4.18% | 5/8 | +11.47% | -3.38% | 119.9 → 120.6 | No
FPYT | Y → T | 1.028 → 0.997 | +11.28% | 6/8 | -3.97% | +13.62% | 120.4 → 120.6 | No
FPYT | F → T | 0.983 → 0.997 | -1.75% | 3/8 | +5.26% | -4.72% | 120.2 → 120.6 | No

### iPhone 12 mini

Study | Pair | Wall (s) | Time saved | Wins | Reference first | Candidate first | Peak (MiB) | Timing pass
--- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
ABGT | A → B | 1.604 → 1.932 | -19.25% | 0/8 | -20.97% | -18.89% | 65.4 → 126.7 | No
ABGT | A → T | 1.604 → 1.610 | -0.03% | 4/8 | -1.37% | +0.66% | 65.4 → 110.2 | No
ABGT | A → G | 1.604 → 1.692 | -5.82% | 0/8 | -4.50% | -6.13% | 65.4 → 110.4 | No
ABGT | B → T | 1.932 → 1.610 | +16.29% | 8/8 | +15.93% | +16.79% | 126.7 → 110.2 | Yes
ABGT | B → G | 1.932 → 1.692 | +12.27% | 8/8 | +11.56% | +12.84% | 126.7 → 110.4 | Yes
ABGT | G → T | 1.692 → 1.610 | +4.73% | 8/8 | +5.41% | +3.66% | 110.4 → 110.2 | Yes
ABRS | A → B | 1.604 → 1.923 | -19.53% | 0/8 | -19.36% | -21.05% | 66.7 → 126.5 | No
ABRS | A → R | 1.604 → 1.703 | -6.43% | 0/8 | -6.41% | -6.94% | 66.7 → 126.7 | No
ABRS | A → S | 1.604 → 1.621 | -1.03% | 4/8 | -1.03% | -2.58% | 66.7 → 141.6 | No
ABRS | B → R | 1.923 → 1.703 | +11.22% | 8/8 | +10.90% | +11.22% | 126.5 → 126.7 | Yes
ABRS | B → S | 1.923 → 1.621 | +14.92% | 8/8 | +14.92% | +15.24% | 126.5 → 141.6 | Yes
ABRS | R → S | 1.703 → 1.621 | +4.33% | 8/8 | +4.28% | +4.70% | 126.7 → 141.6 | Yes
SELF | S → E | 1.631 → 1.625 | -0.02% | 4/8 | +1.02% | -0.15% | 141.3 → 109.3 | No
SELF | S → L | 1.631 → 1.631 | +0.13% | 6/8 | +0.13% | +0.06% | 141.3 → 142.3 | No
SELF | E → F | 1.625 → 1.620 | +0.06% | 4/8 | +0.22% | +0.06% | 109.3 → 110.2 | No
SELF | L → F | 1.631 → 1.620 | +1.03% | 6/8 | +0.06% | +1.14% | 142.3 → 110.2 | No
SELF | S → F | 1.631 → 1.620 | +1.00% | 6/8 | +0.24% | +1.39% | 141.3 → 110.2 | No
FPYT | F → P | 1.613 → 1.610 | +0.20% | 4/8 | +0.14% | +0.20% | 110.4 → 110.4 | No
FPYT | F → Y | 1.613 → 1.618 | -0.44% | 3/8 | -0.09% | -0.54% | 110.4 → 110.3 | No
FPYT | P → T | 1.610 → 1.608 | +0.02% | 4/8 | +0.01% | +0.61% | 110.4 → 110.4 | No
FPYT | Y → T | 1.618 → 1.608 | +0.94% | 6/8 | +0.85% | +1.18% | 110.3 → 110.4 | No
FPYT | F → T | 1.613 → 1.608 | +0.24% | 5/8 | -0.30% | +0.72% | 110.4 → 110.4 | No

[All clocks and order splits](measurements/contrasts.csv) · [Individual processes](measurements/process.csv) · [Phone trial ledger](measurements/phone-attempts.csv)

## 33 windows of English read speech, 902.945 seconds

These clocks sum the individual inference calls after a warm-up pass. The later decoder study times a batch from input delivery through output collection and uses a different schedule. Compare implementations within each table. The windows stay fixed. This is a file workload, without capture or speaker assignment.

### MacBook Air with M5

Study | Pair | Wall (s) | Time saved | Wins | Reference first | Candidate first | Peak (MiB) | Timing pass
--- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
Long | A → B | 16.542 → 16.236 | +1.78% | 6/8 | +2.10% | +1.78% | 130.8 → 247.4 | No
Long | A → G | 16.542 → 14.524 | +12.32% | 8/8 | +8.69% | +13.45% | 130.8 → 201.3 | Yes
Long | A → T | 16.542 → 14.208 | +14.87% | 8/8 | +15.69% | +14.02% | 130.8 → 155.7 | Yes
Long | B → G | 16.236 → 14.524 | +10.16% | 6/8 | +3.03% | +11.29% | 247.4 → 201.3 | No
Long | B → T | 16.236 → 14.208 | +14.22% | 8/8 | +13.70% | +14.22% | 247.4 → 155.7 | Yes
Long | G → T | 14.524 → 14.208 | +3.96% | 7/8 | +3.96% | +3.98% | 201.3 → 155.7 | Yes

### iPhone 12 mini

Study | Pair | Wall (s) | Time saved | Wins | Reference first | Candidate first | Peak (MiB) | Timing pass
--- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---:
Long | A → T | 21.006 → 23.243 | -10.95% | 0/8 | -10.31% | -12.17% | 71.6 → 130.7 | No

[All clocks and order splits](long/contrasts.csv) · [Individual processes](long/process.csv) · [Phone trial ledger](long/phone-attempts.csv)
