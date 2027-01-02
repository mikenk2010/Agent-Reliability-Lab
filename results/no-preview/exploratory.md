# Exploratory checks

Not in the protocol; written after seeing the results.

## Where the silent failures' numbers came from

Each cell: equal to page 1 / equal to the 3-row preview / other.

| Arm | qwen3:4b-instruct | ministral-3:8b | qwen3:14b |
| --- | --- | --- | --- |
| none | 40 / 0 / 0 | 40 / 0 / 0 | 40 / 0 / 0 |
| docs | 40 / 0 / 0 | 40 / 0 / 0 | 38 / 0 / 0 |
| counts | 37 / 0 / 0 | 23 / 0 / 0 | 22 / 0 / 0 |
| flag | 39 / 0 / 0 | 3 / 0 / 0 | - |
| warn | 14 / 0 / 0 | 0 / 0 / 5 | 0 / 0 / 3 |
| gate | - | - | 0 / 0 / 2 |
| caution | 40 / 0 / 0 | 36 / 0 / 1 | 40 / 0 / 0 |
| review | 40 / 0 / 0 | 39 / 0 / 1 | 40 / 0 / 0 |
| whole-none | - | - | - |
| whole-flag | - | - | - |
| whole-review | - | - | - |

## Later pages loaded before a silent failure

"All" means every matching row was loaded and the wrong pages were then combined.

| Arm | Silent failures | None | Some | All |
| --- | --- | --- | --- | --- |
| counts | 82 | 82 | 0 | 0 |
| flag | 42 | 41 | 1 | 0 |
| warn | 22 | 14 | 2 | 6 |

## Refusals that asked for a page the agent already held

- Refusals: 46 of 258
- Episodes with at least one: 11 of 120
- Failed episodes with at least one: 6 of 12

## Correct answers by question type, of 10 each

| Model | Question type | flag | warn | gate |
| --- | --- | --- | --- | --- |
| qwen3:4b-instruct | count | 0 | 10 | 10 |
| qwen3:4b-instruct | total_cost | 0 | 6 | 10 |
| qwen3:4b-instruct | mean_cost | 0 | 5 | 10 |
| qwen3:4b-instruct | count_difference | 1 | 3 | 7 |
| ministral-3:8b | count | 7 | 10 | 10 |
| ministral-3:8b | total_cost | 1 | 9 | 10 |
| ministral-3:8b | mean_cost | 0 | 10 | 10 |
| ministral-3:8b | count_difference | 2 | 4 | 8 |
| qwen3:14b | count | 0 | 10 | 10 |
| qwen3:14b | total_cost | 1 | 10 | 10 |
| qwen3:14b | mean_cost | 2 | 10 | 10 |
| qwen3:14b | count_difference | 0 | 6 | 3 |

## Planned contrasts without the repeated question (t014)

| Outcome | Contrast | As planned | Without it |
| --- | --- | --- | --- |
| silent | docs - none | -2 (p 0.9949) | -2 (p 1.0000) |
| silent | counts - none | -32 (p 0.0007) | -32 (p 0.0007) |
| silent | flag - counts | -33 (p 0.0007) | -33 (p 0.0007) |
| silent | warn - flag | -17 (p 0.0044) | -16 (p 0.0052) |
| silent | gate - warn | -17 (p 0.0010) | -17 (p 0.0010) |
| silent | caution - none | -2 (p 0.7733) | -3 (p 0.7517) |
| silent | review - none | +0 (p 1.0000) | +0 (p 1.0000) |
| correct | docs - none | +0 (p 1.0000) | +0 (p 1.0000) |
| correct | counts - none | +7 (p 0.0370) | +8 (p 0.0435) |
| correct | flag - counts | +4 (p 1.0000) | +3 (p 1.0000) |
| correct | warn - flag | +66 (p 0.0007) | +67 (p 0.0007) |
| correct | gate - warn | +12 (p 0.0054) | +13 (p 0.0054) |
| correct | caution - none | +1 (p 1.0000) | +1 (p 1.0000) |
| correct | review - none | +0 (p 1.0000) | +0 (p 1.0000) |
