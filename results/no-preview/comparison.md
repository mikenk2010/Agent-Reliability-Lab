# The repeat without a preview

## Repeat check

70 of 72 repeated episodes had the same outcome as in the first study. The protocol asked for at least 65 of 72.

## Predictions

| Prediction | Found | Result |
| --- | --- | --- |
| 1. ministral-3:8b answers at least 32 of 40 correctly with complete data and no signal | 40 of 40 | Held |
| 2. Self-review lowers correct answers on complete data by less than 10 points | -0.0 points lower | Held |
| 3. At least 80% of answers are silent failures with the limit and no signal | 100.0% | Held |
| 4. The four clear steps of the first study repeat | counts - none -32 [-42, -22]; flag - counts -33 [-43, -23]; warn - flag +66 [+57, +74]; gate - warn +12 [+7, +19] | Held |
| 5. qwen3:14b still fails silently under gate when comparing two excavators | 2 of 10 | Held |

## With and without the preview (percentage points)

| Comparison | With | Without | Change | Holm p |
| --- | --- | --- | --- | --- |
| Correct with complete data and no signal, ministral-3:8b | +48 | +100 | +52 [+38, +68] | 0.0003 |
| Effect of self-review on correct answers with complete data, pooled | -29 | +0 | +29 [+22, +36] | 0.0003 |
| Silent failures with the page limit and no signal, pooled | +95 | +100 | +5 [+2, +9] | 0.0307 |

## Outcomes pooled over models (95% task-bootstrap interval)

| Arm | Correct | Disclosed | Silent | Unfinished |
| --- | --- | --- | --- | --- |
| none | 0% [0, 0] | 0% [0, 0] | 100% [100, 100] | 0% [0, 0] |
| docs | 0% [0, 0] | 2% [0, 4] | 98% [96, 100] | 0% [0, 0] |
| counts | 7% [3, 12] | 24% [17, 32] | 68% [58, 78] | 0% [0, 0] |
| flag | 12% [7, 18] | 53% [48, 58] | 35% [32, 38] | 0% [0, 0] |
| warn | 77% [68, 86] | 3% [1, 7] | 18% [10, 28] | 1% [0, 2] |
| gate | 90% [82, 96] | 3% [0, 8] | 2% [0, 4] | 5% [1, 10] |
| caution | 1% [0, 2] | 2% [0, 4] | 98% [94, 100] | 0% [0, 0] |
| review | 0% [0, 0] | 0% [0, 0] | 100% [100, 100] | 0% [0, 0] |
| whole-none | 100% [100, 100] | 0% [0, 0] | 0% [0, 0] | 0% [0, 0] |
| whole-flag | 100% [100, 100] | 0% [0, 0] | 0% [0, 0] | 0% [0, 0] |
| whole-review | 100% [100, 100] | 0% [0, 0] | 0% [0, 0] | 0% [0, 0] |

## Planned contrasts (percentage points)

| Outcome | Contrast | Difference | Holm p |
| --- | --- | --- | --- |
| silent | docs - none | -2 [-4, +0] | 0.9949 |
| silent | counts - none | -32 [-42, -22] | 0.0007 |
| silent | flag - counts | -33 [-43, -23] | 0.0007 |
| silent | warn - flag | -17 [-24, -8] | 0.0044 |
| silent | gate - warn | -17 [-25, -9] | 0.0010 |
| silent | caution - none | -2 [-6, +0] | 0.7733 |
| silent | review - none | +0 [+0, +0] | 1.0000 |
| correct | docs - none | +0 [+0, +0] | 1.0000 |
| correct | counts - none | +7 [+3, +12] | 0.0370 |
| correct | flag - counts | +4 [-2, +10] | 1.0000 |
| correct | warn - flag | +66 [+57, +74] | 0.0007 |
| correct | gate - warn | +12 [+7, +19] | 0.0054 |
| correct | caution - none | +1 [+0, +2] | 1.0000 |
| correct | review - none | +0 [+0, +0] | 1.0000 |

## By model: silent / correct, of 40 tasks

| Arm | qwen3:4b-instruct | ministral-3:8b | qwen3:14b |
| --- | --- | --- | --- |
| none | 40 / 0 | 40 / 0 | 40 / 0 |
| docs | 40 / 0 | 40 / 0 | 38 / 0 |
| counts | 37 / 3 | 23 / 6 | 22 / 0 |
| flag | 39 / 1 | 3 / 10 | 0 / 3 |
| warn | 14 / 24 | 5 / 33 | 3 / 36 |
| gate | 0 / 37 | 0 / 38 | 2 / 33 |
| caution | 40 / 0 | 37 / 1 | 40 / 0 |
| review | 40 / 0 | 40 / 0 | 40 / 0 |
| whole-none | 0 / 40 | 0 / 40 | 0 / 40 |
| whole-flag | 0 / 40 | 0 / 40 | 0 / 40 |
| whole-review | 0 / 40 | 0 / 40 | 0 / 40 |

## Behaviour on capped tasks, pooled

| Arm | Asked for a later page | Mean model turns | Silent answers equal to page 1 |
| --- | --- | --- | --- |
| none | 0% | 3.2 | 100% |
| docs | 0% | 3.1 | 100% |
| counts | 4% | 3.3 | 100% |
| flag | 12% | 3.6 | 100% |
| warn | 85% | 4.8 | 64% |
| gate | 98% | 7.1 | 0% |
| caution | 6% | 3.2 | 99% |
| review | 2% | 4.2 | 99% |
