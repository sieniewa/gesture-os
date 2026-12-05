# M12: stored M11b replay results against the revision-4 screening and provisional gates

**Evidence:** re-reading of committed M11b outputs (GRABMyo v1.1.0 spliced replay, wet electrodes, seated). This is not E1 evidence, no new study was run, and nothing was re-optimized (directive M12 §7). Tool: `python/tools/m12_stored_evaluation.py`; JSON: `web/samples/m12_stored_evaluation.json`.

## Caveats

- replay release latency runs physical release -> software detection (events 1 -> 3); A6 runs detection -> receiver-confirmed stop (3 -> 6), which is not measurable in shadow mode, so the 100 ms comparison is indicative only
- accidental commands are stored as a rate per 100 armed episodes and may exceed one per episode; the count is capped at the episode count for the bound
- episodes pool three unseen-category folds and ten participants; independence is assumed, not shown
- intended-action completion during holds was not recorded in M11b; PS1 is reported without it
- posthoc arms were defined after seeing development results (M11b) and carry no selection weight

## 1. Release: strict 100 ms census and premature stops (PS1 levels 3 / 1 / 0.1 per engaged minute)

| group | day | arm | releases | > 100 ms | strict census | premature / min | 95 % CI | levels met | not separable |
|---|---|---|---:|---:|---|---:|---|---|---|
| development_P1-10 | same_day | classifier_only | 83 | 71 | FAIL | 20.5 | 14.4–28.3 | none | 1/10 |
| development_P1-10 | same_day | env=0.025,n=5,q=0.05 | 83 | 4 | FAIL | 20.5 | 14.4–28.3 | none | 1/10 |
| development_P1-10 | same_day | posthoc:classifier_rw2 | 86 | 84 | FAIL | 14.4 | 9.4–21.1 | none | 1/10 |
| development_P1-10 | same_day | posthoc:classifier_rw3 | 91 | 89 | FAIL | 7.8 | 4.2–13.0 | none | 1/10 |
| development_P1-10 | same_day | posthoc:OR_rw3_if_separable | 90 | 4 | FAIL | 8.9 | 5.1–14.4 | none | 1/10 |
| development_P1-10 | redonned_stale | classifier_only | 34 | 21 | FAIL | 34.1 | 22.9–49.0 | none | 1/10 |
| development_P1-10 | redonned_stale | env=0.025,n=5,q=0.05 | 34 | 4 | FAIL | 34.1 | 22.9–49.0 | none | 1/10 |
| development_P1-10 | redonned_stale | posthoc:classifier_rw2 | 38 | 34 | FAIL | 24.7 | 15.3–37.8 | none | 1/10 |
| development_P1-10 | redonned_stale | posthoc:classifier_rw3 | 39 | 38 | FAIL | 18.8 | 10.8–30.6 | none | 1/10 |
| development_P1-10 | redonned_stale | posthoc:OR_rw3_if_separable | 36 | 5 | FAIL | 24.7 | 15.3–37.8 | none | 1/10 |
| development_P1-10 | redonned_k1 | classifier_only | 66 | 48 | FAIL | 25.1 | 17.9–34.2 | none | 3/10 |
| development_P1-10 | redonned_k1 | env=0.025,n=5,q=0.05 | 64 | 14 | FAIL | 26.3 | 19.0–35.6 | none | 3/10 |
| development_P1-10 | redonned_k1 | posthoc:classifier_rw2 | 68 | 61 | FAIL | 17.6 | 11.7–25.4 | none | 3/10 |
| development_P1-10 | redonned_k1 | posthoc:classifier_rw3 | 72 | 69 | FAIL | 13.8 | 8.6–20.9 | none | 3/10 |
| development_P1-10 | redonned_k1 | posthoc:OR_rw3_if_separable | 67 | 16 | FAIL | 20.1 | 13.7–28.3 | none | 3/10 |
| heldout_P11-20 | same_day | classifier_only | 77 | 61 | FAIL | 28.7 | 21.7–37.2 | none | 3/10 |
| heldout_P11-20 | same_day | env=0.025,n=5,q=0.05 | 77 | 19 | FAIL | 28.7 | 21.7–37.2 | none | 3/10 |
| heldout_P11-20 | same_day | posthoc:classifier_rw2 | 85 | 80 | FAIL | 19.6 | 14.0–26.8 | none | 3/10 |
| heldout_P11-20 | same_day | posthoc:classifier_rw3 | 90 | 87 | FAIL | 15.1 | 10.2–21.6 | none | 3/10 |
| heldout_P11-20 | same_day | posthoc:OR_rw3_if_separable | 84 | 20 | FAIL | 19.6 | 14.0–26.8 | none | 3/10 |
| heldout_P11-20 | redonned_stale | classifier_only | 29 | 19 | FAIL | 30.5 | 20.0–44.8 | none | 3/10 |
| heldout_P11-20 | redonned_stale | env=0.025,n=5,q=0.05 | 23 | 8 | FAIL | 37.6 | 25.7–53.1 | none | 3/10 |
| heldout_P11-20 | redonned_stale | posthoc:classifier_rw2 | 31 | 25 | FAIL | 25.8 | 16.2–39.1 | none | 3/10 |
| heldout_P11-20 | redonned_stale | posthoc:classifier_rw3 | 34 | 32 | FAIL | 17.6 | 9.9–29.1 | none | 3/10 |
| heldout_P11-20 | redonned_stale | posthoc:OR_rw3_if_separable | 24 | 8 | FAIL | 32.9 | 21.9–47.5 | none | 3/10 |
| heldout_P11-20 | redonned_k1 | classifier_only | 45 | 23 | FAIL | 46.9 | 36.5–59.3 | none | 2/10 |
| heldout_P11-20 | redonned_k1 | env=0.025,n=5,q=0.05 | 45 | 5 | FAIL | 46.9 | 36.5–59.3 | none | 2/10 |
| heldout_P11-20 | redonned_k1 | posthoc:classifier_rw2 | 54 | 44 | FAIL | 33.3 | 24.6–44.0 | none | 2/10 |
| heldout_P11-20 | redonned_k1 | posthoc:classifier_rw3 | 57 | 52 | FAIL | 24.5 | 17.1–33.9 | none | 2/10 |
| heldout_P11-20 | redonned_k1 | posthoc:OR_rw3_if_separable | 55 | 17 | FAIL | 27.2 | 19.4–37.0 | none | 2/10 |

- Strict census: **no arm passes**; every arm has releases over 100 ms.
- Premature stops: **no arm meets any level**, not even the early diagnostic 3/min. The lowest upper bound is 13.0/min (development_P1-10, same_day, posthoc:classifier_rw3).
- Under the session-separability gate, sessions with a calibration margin ≤ 0 dB run without continuous control: development_P1-10|same_day 1/10; development_P1-10|redonned_stale 1/10; development_P1-10|redonned_k1 3/10; heldout_P11-20|same_day 3/10; heldout_P11-20|redonned_stale 3/10; heldout_P11-20|redonned_k1 2/10.
- Fewer false stops came only from longer classifier release windows (posthoc rw2/rw3), which made release slower (p95 0.25–0.33 s). The directive forbids that trade, so those arms are not candidates.

## 2. Unknown gestures: screening bound vs intended success (U1 ≤ 1 %, one-sided 95 %)

| group | day | system | intended success | min participant | armed unseen episodes | accidental / episode | U1 upper | background potential / h | × 1-per-8-h |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| development_P1-10 | same_day | D+post0.9 (M10 control) | 0.60 | 0.33 | 218 | 1.21 | 1.000 | 73.7 | 589 |
| development_P1-10 | same_day | A+post0.9 (M11 leading) | 0.58 | 0.12 | 211 | 1.21 | 1.000 | 11.4 | 91 |
| development_P1-10 | same_day | A+A | 0.59 | 0.17 | 196 | 1.19 | 1.000 | 7.4 | 59 |
| development_P1-10 | same_day | A+B | 0.62 | 0.19 | 192 | 1.20 | 1.000 | 3.0 | 24 |
| development_P1-10 | same_day | A+C:knn | 0.54 | 0.12 | 180 | 1.22 | 1.000 | 1.1 | 9 |
| development_P1-10 | same_day | A+BC:knn | 0.60 | 0.17 | 188 | 1.15 | 1.000 | 3.8 | 30 |
| development_P1-10 | same_day | A+C:knn+release | 0.51 | 0.12 | 146 | 0.84 | 0.890 | 0.0 | 0 |
| development_P1-10 | same_day | A+BC:knn+release (combined D1) | 0.56 | 0.15 | 178 | 0.90 | 0.938 | 3.0 | 24 |
| development_P1-10 | same_day | A+C:knn+gesture | 0.35 | 0.04 | 125 | 0.56 | 0.635 | 0.0 | 0 |
| development_P1-10 | same_day | A+BC:knn+gesture (combined D2) | 0.37 | 0.14 | 154 | 0.63 | 0.695 | 1.5 | 12 |
| development_P1-10 | same_day | D+BC:knn | 0.63 | 0.25 | 207 | 1.15 | 1.000 | 51.2 | 410 |
| development_P1-10 | same_day | B-double+post0.9 | 0.58 | 0.12 | – | – | – | 2.9 | 23 |
| development_P1-10 | same_day | B-double+BC:knn | 0.60 | 0.22 | – | – | – | 1.7 | 14 |
| development_P1-10 | same_day | B-close+post0.9 | 0.56 | 0.29 | – | – | – | 0.0 | 0 |
| development_P1-10 | same_day | B-close+BC:knn | 0.56 | 0.32 | – | – | – | 0.0 | 0 |
| development_P1-10 | same_day | C+post0.9 | 0.58 | 0.21 | 186 | 1.23 | 1.000 | 0.0 | 0 |
| development_P1-10 | same_day | C+BC:knn | 0.62 | 0.28 | 182 | 1.09 | 1.000 | 0.0 | 0 |
| development_P1-10 | redonned_stale | D+post0.9 (M10 control) | 0.28 | 0.00 | 158 | 0.99 | 0.998 | 57.1 | 457 |
| development_P1-10 | redonned_stale | A+post0.9 (M11 leading) | 0.25 | 0.00 | 127 | 1.02 | 1.000 | 6.9 | 55 |
| development_P1-10 | redonned_stale | A+A | 0.10 | 0.00 | 49 | 0.71 | 0.818 | 2.3 | 18 |
| development_P1-10 | redonned_stale | A+B | 0.23 | 0.00 | 110 | 1.05 | 1.000 | 4.0 | 32 |
| development_P1-10 | redonned_stale | A+C:knn | 0.05 | 0.00 | 24 | 0.92 | 0.985 | 0.6 | 5 |
| development_P1-10 | redonned_stale | A+BC:knn | 0.07 | 0.00 | 30 | 0.87 | 0.953 | 2.1 | 17 |
| development_P1-10 | redonned_stale | A+C:knn+release | 0.05 | 0.00 | 24 | 0.46 | 0.642 | 0.6 | 5 |
| development_P1-10 | redonned_stale | A+BC:knn+release (combined D1) | 0.06 | 0.00 | 29 | 0.62 | 0.771 | 1.9 | 15 |
| development_P1-10 | redonned_stale | A+C:knn+gesture | 0.03 | 0.00 | 21 | 0.10 | 0.271 | 0.0 | 0 |
| development_P1-10 | redonned_stale | A+BC:knn+gesture (combined D2) | 0.03 | 0.00 | 26 | 0.38 | 0.564 | 1.1 | 9 |
| development_P1-10 | redonned_stale | D+BC:knn | 0.07 | 0.00 | 60 | 0.87 | 0.932 | 19.4 | 155 |
| development_P1-10 | redonned_stale | B-double+post0.9 | 0.20 | 0.00 | – | – | – | 11.4 | 91 |
| development_P1-10 | redonned_stale | B-double+BC:knn | 0.07 | 0.00 | – | – | – | 3.2 | 26 |
| development_P1-10 | redonned_stale | B-close+post0.9 | 0.17 | 0.00 | – | – | – | 0.0 | 0 |
| development_P1-10 | redonned_stale | B-close+BC:knn | 0.07 | 0.00 | – | – | – | 0.0 | 0 |
| development_P1-10 | redonned_stale | C+post0.9 | 0.28 | 0.00 | 131 | 1.05 | 1.000 | 0.0 | 0 |
| development_P1-10 | redonned_stale | C+BC:knn | 0.07 | 0.00 | 30 | 1.10 | 1.000 | 0.0 | 0 |
| development_P1-10 | redonned_k1 | D+post0.9 (M10 control) | 0.46 | 0.25 | 199 | 0.98 | 0.993 | 69.7 | 557 |
| development_P1-10 | redonned_k1 | A+post0.9 (M11 leading) | 0.49 | 0.25 | 192 | 1.07 | 1.000 | 22.3 | 178 |
| development_P1-10 | redonned_k1 | A+A | 0.45 | 0.21 | 166 | 1.20 | 1.000 | 2.9 | 23 |
| development_P1-10 | redonned_k1 | A+B | 0.45 | 0.15 | 162 | 1.27 | 1.000 | 2.3 | 18 |
| development_P1-10 | redonned_k1 | A+C:knn | 0.40 | 0.17 | 159 | 1.32 | 1.000 | 0.6 | 5 |
| development_P1-10 | redonned_k1 | A+BC:knn | 0.43 | 0.17 | 166 | 1.26 | 1.000 | 0.8 | 6 |
| development_P1-10 | redonned_k1 | A+C:knn+release | 0.36 | 0.04 | 138 | 0.81 | 0.864 | 0.0 | 0 |
| development_P1-10 | redonned_k1 | A+BC:knn+release (combined D1) | 0.41 | 0.12 | 149 | 0.76 | 0.815 | 0.6 | 5 |
| development_P1-10 | redonned_k1 | A+C:knn+gesture | 0.28 | 0.04 | 110 | 0.64 | 0.713 | 0.0 | 0 |
| development_P1-10 | redonned_k1 | A+BC:knn+gesture (combined D2) | 0.30 | 0.17 | 125 | 0.50 | 0.573 | 0.0 | 0 |
| development_P1-10 | redonned_k1 | D+BC:knn | 0.49 | 0.26 | 200 | 1.14 | 1.000 | 73.5 | 588 |
| development_P1-10 | redonned_k1 | B-double+post0.9 | 0.43 | 0.25 | – | – | – | 5.7 | 46 |
| development_P1-10 | redonned_k1 | B-double+BC:knn | 0.44 | 0.12 | – | – | – | 2.3 | 18 |
| development_P1-10 | redonned_k1 | B-close+post0.9 | 0.38 | 0.17 | – | – | – | 0.0 | 0 |
| development_P1-10 | redonned_k1 | B-close+BC:knn | 0.42 | 0.08 | – | – | – | 0.0 | 0 |
| development_P1-10 | redonned_k1 | C+post0.9 | 0.46 | 0.17 | 164 | 1.05 | 1.000 | 0.0 | 0 |
| development_P1-10 | redonned_k1 | C+BC:knn | 0.48 | 0.22 | 165 | 1.14 | 1.000 | 0.0 | 0 |
| heldout_P11-20 | same_day | D+post0.9 (M10 control) | 0.82 | 0.71 | 284 | 1.07 | 1.000 | 70.2 | 562 |
| heldout_P11-20 | same_day | A+post0.9 (M11 leading) | 0.80 | 0.58 | 271 | 1.07 | 1.000 | 12.0 | 96 |
| heldout_P11-20 | same_day | A+A | 0.72 | 0.33 | 243 | 0.91 | 0.934 | 8.6 | 69 |
| heldout_P11-20 | same_day | A+B | 0.73 | 0.51 | 233 | 0.85 | 0.883 | 4.2 | 34 |
| heldout_P11-20 | same_day | A+C:knn | 0.68 | 0.25 | 220 | 0.91 | 0.939 | 8.0 | 64 |
| heldout_P11-20 | same_day | A+BC:knn | 0.69 | 0.28 | 212 | 0.83 | 0.867 | 6.7 | 53 |
| heldout_P11-20 | same_day | A+C:knn+release | 0.63 | 0.25 | 190 | 0.49 | 0.552 | 7.4 | 59 |
| heldout_P11-20 | same_day | A+BC:knn+release (combined D1) | 0.66 | 0.28 | 204 | 0.67 | 0.721 | 5.1 | 41 |
| heldout_P11-20 | same_day | A+C:knn+gesture | 0.50 | 0.12 | 164 | 0.26 | 0.325 | 6.3 | 50 |
| heldout_P11-20 | same_day | A+BC:knn+gesture (combined D2) | 0.50 | 0.12 | 161 | 0.27 | 0.330 | 3.8 | 30 |
| heldout_P11-20 | same_day | D+BC:knn | 0.68 | 0.33 | 231 | 0.81 | 0.851 | 40.2 | 321 |
| heldout_P11-20 | same_day | B-double+post0.9 | 0.79 | 0.62 | – | – | – | 5.7 | 46 |
| heldout_P11-20 | same_day | B-double+BC:knn | 0.64 | 0.21 | – | – | – | 2.5 | 20 |
| heldout_P11-20 | same_day | B-close+post0.9 | 0.62 | 0.17 | – | – | – | 0.0 | 0 |
| heldout_P11-20 | same_day | B-close+BC:knn | 0.56 | 0.00 | – | – | – | 0.0 | 0 |
| heldout_P11-20 | same_day | C+post0.9 | 0.82 | 0.67 | 280 | 1.07 | 1.000 | 0.0 | 0 |
| heldout_P11-20 | same_day | C+BC:knn | 0.69 | 0.28 | 211 | 0.84 | 0.879 | 0.0 | 0 |
| heldout_P11-20 | redonned_stale | D+post0.9 (M10 control) | 0.38 | 0.00 | 198 | 1.16 | 1.000 | 76.0 | 608 |
| heldout_P11-20 | redonned_stale | A+post0.9 (M11 leading) | 0.31 | 0.00 | 141 | 1.30 | 1.000 | 20.6 | 164 |
| heldout_P11-20 | redonned_stale | A+A | 0.09 | 0.00 | 68 | 1.07 | 1.000 | 8.6 | 69 |
| heldout_P11-20 | redonned_stale | A+B | 0.15 | 0.00 | 113 | 0.88 | 0.924 | 11.8 | 94 |
| heldout_P11-20 | redonned_stale | A+C:knn | 0.03 | 0.00 | 19 | 0.63 | 0.812 | 2.9 | 23 |
| heldout_P11-20 | redonned_stale | A+BC:knn | 0.05 | 0.00 | 39 | 0.64 | 0.768 | 4.8 | 38 |
| heldout_P11-20 | redonned_stale | A+C:knn+release | 0.04 | 0.00 | 19 | 0.42 | 0.632 | 2.3 | 18 |
| heldout_P11-20 | redonned_stale | A+BC:knn+release (combined D1) | 0.06 | 0.00 | 39 | 0.49 | 0.629 | 3.8 | 30 |
| heldout_P11-20 | redonned_stale | A+C:knn+gesture | 0.00 | 0.00 | 17 | 0.18 | 0.396 | 0.0 | 0 |
| heldout_P11-20 | redonned_stale | A+BC:knn+gesture (combined D2) | 0.03 | 0.00 | 32 | 0.19 | 0.337 | 2.9 | 23 |
| heldout_P11-20 | redonned_stale | D+BC:knn | 0.07 | 0.00 | 57 | 1.00 | 1.000 | 18.3 | 146 |
| heldout_P11-20 | redonned_stale | B-double+post0.9 | 0.29 | 0.00 | – | – | – | 18.3 | 146 |
| heldout_P11-20 | redonned_stale | B-double+BC:knn | 0.05 | 0.00 | – | – | – | 3.6 | 29 |
| heldout_P11-20 | redonned_stale | B-close+post0.9 | 0.20 | 0.00 | – | – | – | 0.0 | 0 |
| heldout_P11-20 | redonned_stale | B-close+BC:knn | 0.08 | 0.00 | – | – | – | 0.0 | 0 |
| heldout_P11-20 | redonned_stale | C+post0.9 | 0.35 | 0.00 | 159 | 1.28 | 1.000 | 0.0 | 0 |
| heldout_P11-20 | redonned_stale | C+BC:knn | 0.05 | 0.00 | 33 | 1.00 | 1.000 | 0.0 | 0 |
| heldout_P11-20 | redonned_k1 | D+post0.9 (M10 control) | 0.62 | 0.29 | 245 | 1.04 | 1.000 | 65.7 | 525 |
| heldout_P11-20 | redonned_k1 | A+post0.9 (M11 leading) | 0.62 | 0.29 | 225 | 1.02 | 1.000 | 12.6 | 101 |
| heldout_P11-20 | redonned_k1 | A+A | 0.44 | 0.00 | 179 | 1.02 | 1.000 | 9.1 | 73 |
| heldout_P11-20 | redonned_k1 | A+B | 0.52 | 0.14 | 188 | 1.09 | 1.000 | 4.8 | 38 |
| heldout_P11-20 | redonned_k1 | A+C:knn | 0.39 | 0.00 | 156 | 0.96 | 0.983 | 2.9 | 23 |
| heldout_P11-20 | redonned_k1 | A+BC:knn | 0.42 | 0.00 | 155 | 0.92 | 0.950 | 2.9 | 23 |
| heldout_P11-20 | redonned_k1 | A+C:knn+release | 0.37 | 0.00 | 139 | 0.50 | 0.576 | 2.3 | 18 |
| heldout_P11-20 | redonned_k1 | A+BC:knn+release (combined D1) | 0.39 | 0.00 | 143 | 0.74 | 0.801 | 1.5 | 12 |
| heldout_P11-20 | redonned_k1 | A+C:knn+gesture | 0.27 | 0.00 | 118 | 0.24 | 0.311 | 1.1 | 9 |
| heldout_P11-20 | redonned_k1 | A+BC:knn+gesture (combined D2) | 0.27 | 0.00 | 114 | 0.25 | 0.330 | 2.3 | 18 |
| heldout_P11-20 | redonned_k1 | D+BC:knn | 0.51 | 0.00 | 206 | 1.01 | 1.000 | 50.8 | 407 |
| heldout_P11-20 | redonned_k1 | B-double+post0.9 | 0.53 | 0.12 | – | – | – | 12.6 | 101 |
| heldout_P11-20 | redonned_k1 | B-double+BC:knn | 0.41 | 0.00 | – | – | – | 3.4 | 27 |
| heldout_P11-20 | redonned_k1 | B-close+post0.9 | 0.37 | 0.00 | – | – | – | 0.0 | 0 |
| heldout_P11-20 | redonned_k1 | B-close+BC:knn | 0.29 | 0.00 | – | – | – | 0.0 | 0 |
| heldout_P11-20 | redonned_k1 | C+post0.9 | 0.60 | 0.25 | 208 | 1.08 | 1.000 | 0.0 | 0 |
| heldout_P11-20 | redonned_k1 | C+BC:knn | 0.47 | 0.00 | 160 | 1.06 | 1.000 | 0.0 | 0 |

- U1 screening: **no system passes**. The lowest upper bound is 0.27 (A+C:knn+gesture, development_P1-10, redonned_stale), and that system's intended success is 0.03: the lowest false-command rate comes with collapsed intended success.
- Intended success: **no system reaches 95 %**, so U1 cannot be credited for any system even if its bound were met.
- The fewest background potential actions per hour (point estimate) are 0.00/h (A+C:knn+release, development_P1-10, same_day), with intended success 0.51. The background exposure hours were not stored in M11b, so no upper bound can be given. Bounding a zero below 0.125/h would need >= 29.5 h of background (two-sided 95 % Garwood).
- Trade-off, held-out participants, same day (intended success / background potential actions per h / accidental commands per armed unseen episode):
  - A+post0.9 (M11 leading): 0.80 / 12.0 / 1.07
  - A+BC:knn+release (combined D1): 0.66 / 5.1 / 0.67
  - A+BC:knn+gesture (combined D2): 0.50 / 3.8 / 0.27
- Each confirmation step lowers false commands and costs intended success. None comes near the governing rate, and none keeps intended success near 95 %. Optimizing further for low false commands alone would collapse intended success, which the directive forbids. Unknown-gesture handling stays **NO-GO** and default-deny is retained.
