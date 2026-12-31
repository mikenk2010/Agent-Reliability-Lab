## Outcomes pooled over models (95% task-bootstrap interval)

| Arm | Correct | Disclosed | Silent | Unfinished |
| --- | --- | --- | --- | --- |
| none | 0% [0, 0] | 4% [1, 8] | 95% [91, 98] | 1% [0, 2] |
| docs | 1% [0, 2] | 6% [2, 10] | 92% [87, 97] | 2% [0, 4] |
| counts | 9% [4, 15] | 39% [32, 46] | 52% [44, 60] | 0% [0, 0] |
| flag | 11% [6, 16] | 55% [50, 60] | 33% [31, 36] | 1% [0, 2] |
| warn | 57% [48, 66] | 14% [8, 21] | 28% [22, 33] | 2% [0, 4] |
| gate | 89% [82, 95] | 3% [1, 7] | 7% [2, 11] | 1% [0, 2] |
| caution | 0% [0, 0] | 12% [7, 17] | 83% [78, 88] | 5% [2, 9] |
| review | 0% [0, 0] | 8% [3, 12] | 91% [86, 96] | 2% [0, 4] |
| whole-none | 82% [77, 88] | 3% [1, 7] | 14% [9, 19] | 0% [0, 0] |
| whole-flag | 98% [96, 100] | 0% [0, 0] | 2% [0, 4] | 0% [0, 0] |
| whole-review | 53% [43, 63] | 10% [6, 15] | 35% [23, 47] | 2% [0, 4] |

## Planned contrasts (percentage points)

| Outcome | Contrast | Difference | Holm p |
| --- | --- | --- | --- |
| silent | docs - none | -3 [-8, +0] | 0.2944 |
| silent | counts - none | -43 [-51, -36] | 0.0007 |
| silent | flag - counts | -18 [-27, -11] | 0.0010 |
| silent | warn - flag | -6 [-12, +1] | 0.2944 |
| silent | gate - warn | -21 [-28, -14] | 0.0007 |
| silent | caution - none | -12 [-18, -6] | 0.0028 |
| silent | review - none | -4 [-8, -1] | 0.1806 |
| correct | docs - none | +1 [+0, +2] | 1.0000 |
| correct | counts - none | +9 [+4, +15] | 0.0215 |
| correct | flag - counts | +2 [-3, +7] | 1.0000 |
| correct | warn - flag | +46 [+38, +53] | 0.0007 |
| correct | gate - warn | +32 [+25, +40] | 0.0007 |
| correct | caution - none | +0 [+0, +0] | 1.0000 |
| correct | review - none | +0 [+0, +0] | 1.0000 |

## By model: silent / correct, of 40 tasks

| Arm | qwen3:4b-instruct | ministral-3:8b | qwen3:14b |
| --- | --- | --- | --- |
| none | 40 / 0 | 34 / 0 | 40 / 0 |
| docs | 40 / 0 | 31 / 1 | 39 / 0 |
| counts | 38 / 2 | 15 / 9 | 9 / 0 |
| flag | 39 / 1 | 1 / 11 | 0 / 1 |
| warn | 28 / 8 | 3 / 26 | 2 / 34 |
| gate | 0 / 39 | 1 / 35 | 7 / 33 |
| caution | 40 / 0 | 21 / 0 | 39 / 0 |
| review | 38 / 0 | 31 / 0 | 40 / 0 |
| whole-none | 0 / 40 | 17 / 19 | 0 / 40 |
| whole-flag | 0 / 40 | 2 / 38 | 0 / 40 |
| whole-review | 17 / 22 | 19 / 8 | 6 / 34 |

## Energy above idle: joules per episode / per correct answer

| Arm | qwen3:4b-instruct | ministral-3:8b | qwen3:14b |
| --- | --- | --- | --- |
| none | 118 / none correct | 311 / none correct | 298 / none correct |
| docs | 122 / none correct | 365 / 14590 | 293 / none correct |
| counts | 122 / 2445 | 232 / 1031 | 292 / none correct |
| flag | 123 / 4930 | 252 / 916 | 294 / 11775 |
| warn | 164 / 819 | 457 / 704 | 520 / 611 |
| gate | 322 / 330 | 403 / 460 | 727 / 881 |
| caution | 127 / none correct | 408 / none correct | 294 / none correct |
| review | 351 / none correct | 634 / none correct | 428 / none correct |
| whole-none | 117 / 117 | 303 / 638 | 293 / 293 |
| whole-flag | 118 / 118 | 143 / 150 | 290 / 290 |
| whole-review | 339 / 617 | 752 / 3761 | 447 / 525 |

## Behaviour on capped tasks, pooled

| Arm | Asked for a later page | Mean model turns | Silent answers equal to page 1 |
| --- | --- | --- | --- |
| none | 3% | 3.5 | 84% |
| docs | 10% | 3.8 | 85% |
| counts | 8% | 3.5 | 98% |
| flag | 14% | 3.6 | 98% |
| warn | 67% | 4.8 | 88% |
| gate | 95% | 6.9 | 0% |
| caution | 15% | 4.1 | 88% |
| review | 9% | 5.1 | 63% |

Mean power above idle: ministral-3:8b 18.9 W, qwen3:14b 19.6 W, qwen3:4b-instruct 22.3 W
