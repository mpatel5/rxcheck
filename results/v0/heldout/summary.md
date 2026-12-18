Run `v0` · split `heldout` · n = 525 pairs · model `claude-sonnet-5-5` · prompt `p2` · seed 20261204 · 95% bootstrap CI

| Metric | keyword | openrx_rules | llm_only | rxcheck |
|---|---|---|---|---|
| Major sensitivity (strict) | 0.03 [0.01, 0.06] | 0.07 [0.04, 0.12] | 0.44 [0.36, 0.52] | 0.31 [0.24, 0.38] |
| Major sensitivity (any flag) | 0.07 [0.03, 0.12] | 0.14 [0.09, 0.20] | 0.97 [0.94, 0.99] | 0.93 [0.89, 0.97] |
| Major PPV | 0.50 [0.17, 0.83] | 0.55 [0.32, 0.77] | 0.75 [0.66, 0.84] | 0.84 [0.73, 0.93] |
| Any-interaction sensitivity | 0.05 [0.03, 0.08] | 0.11 [0.08, 0.14] | 0.95 [0.92, 0.97] | 0.88 [0.85, 0.91] |
| Specificity (true None) | 0.99 [0.97, 1.00] | 0.96 [0.92, 0.99] | 0.39 [0.31, 0.47] | 0.60 [0.52, 0.68] |
| Macro-F1 (4 classes) | 0.14 [0.12, 0.16] | 0.16 [0.14, 0.19] | 0.45 [0.41, 0.49] | 0.46 [0.41, 0.50] |
| Failed calls | 0/525 | 0/525 | 9/525 | 13/525 |
