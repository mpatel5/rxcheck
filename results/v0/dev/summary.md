Run `v0` · split `dev` · n = 40 pairs · model `claude-sonnet-5-5` · prompt `p2` · seed 20261204 · 95% bootstrap CI

| Metric | keyword | openrx_rules | llm_only | rxcheck |
|---|---|---|---|---|
| Major sensitivity (strict) | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.50 [0.22, 0.82] | 0.33 [0.09, 0.62] |
| Major sensitivity (any flag) | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] |
| Major PPV | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.67 [0.33, 1.00] | 0.67 [0.25, 1.00] |
| Any-interaction sensitivity | 0.04 [0.00, 0.12] | 0.07 [0.00, 0.18] | 0.96 [0.88, 1.00] | 0.93 [0.82, 1.00] |
| Specificity (true None) | 1.00 [1.00, 1.00] | 0.92 [0.72, 1.00] | 0.67 [0.38, 0.92] | 0.58 [0.29, 0.88] |
| Macro-F1 (4 classes) | 0.12 [0.07, 0.16] | 0.15 [0.08, 0.24] | 0.49 [0.37, 0.60] | 0.49 [0.32, 0.65] |
| Failed calls | 0/40 | 0/40 | 1/40 | 1/40 |
