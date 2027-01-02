# Exploratory checks

Not in the protocol; written after seeing the results.

## Where the silent failures' numbers came from

Each cell: equal to page 1 / equal to the 3-row preview / other.

| Arm | qwen3:4b-instruct | ministral-3:8b | qwen3:14b |
| --- | --- | --- | --- |
| none | 40 / 0 / 0 | 16 / 13 / 5 | 40 / 0 / 0 |
| docs | 40 / 0 / 0 | 14 / 10 / 7 | 39 / 0 / 0 |
| counts | 38 / 0 / 0 | 14 / 0 / 1 | 9 / 0 / 0 |
| flag | 39 / 0 / 0 | 0 / 0 / 1 | - |
| warn | 28 / 0 / 0 | 1 / 0 / 2 | 0 / 0 / 2 |
| gate | - | 0 / 0 / 1 | 0 / 0 / 7 |
| caution | 39 / 1 / 0 | 10 / 3 / 8 | 39 / 0 / 0 |
| review | 23 / 14 / 1 | 10 / 17 / 4 | 36 / 1 / 3 |
| whole-none | - | 0 / 12 / 5 | - |
| whole-flag | - | 0 / 1 / 1 | - |
| whole-review | 0 / 17 / 0 | 1 / 14 / 4 | 0 / 3 / 3 |

## Later pages loaded before a silent failure

"All" means every matching row was loaded and the wrong pages were then combined.

| Arm | Silent failures | None | Some | All |
| --- | --- | --- | --- | --- |
| counts | 62 | 61 | 0 | 1 |
| flag | 40 | 39 | 0 | 1 |
| warn | 33 | 29 | 3 | 1 |

## Refusals that asked for a page the agent already held

- Refusals: 26 of 240
- Episodes with at least one: 12 of 120
- Failed episodes with at least one: 5 of 13

## Correct answers by question type, of 10 each

| Model | Question type | flag | warn | gate |
| --- | --- | --- | --- | --- |
| qwen3:4b-instruct | count | 0 | 8 | 10 |
| qwen3:4b-instruct | total_cost | 0 | 0 | 10 |
| qwen3:4b-instruct | mean_cost | 0 | 0 | 10 |
| qwen3:4b-instruct | count_difference | 1 | 0 | 9 |
| ministral-3:8b | count | 9 | 9 | 10 |
| ministral-3:8b | total_cost | 0 | 6 | 8 |
| ministral-3:8b | mean_cost | 1 | 7 | 10 |
| ministral-3:8b | count_difference | 1 | 4 | 7 |
| qwen3:14b | count | 0 | 10 | 10 |
| qwen3:14b | total_cost | 1 | 10 | 10 |
| qwen3:14b | mean_cost | 0 | 10 | 10 |
| qwen3:14b | count_difference | 0 | 4 | 3 |

## Planned contrasts without the repeated question (t014)

| Outcome | Contrast | As planned | Without it |
| --- | --- | --- | --- |
| silent | docs - none | -3 (p 0.2944) | -3 (p 0.2808) |
| silent | counts - none | -43 (p 0.0007) | -44 (p 0.0007) |
| silent | flag - counts | -18 (p 0.0010) | -18 (p 0.0015) |
| silent | warn - flag | -6 (p 0.2944) | -6 (p 0.2808) |
| silent | gate - warn | -21 (p 0.0007) | -21 (p 0.0007) |
| silent | caution - none | -12 (p 0.0028) | -11 (p 0.0072) |
| silent | review - none | -4 (p 0.1806) | -4 (p 0.1812) |
| correct | docs - none | +1 (p 1.0000) | +1 (p 1.0000) |
| correct | counts - none | +9 (p 0.0215) | +9 (p 0.0200) |
| correct | flag - counts | +2 (p 1.0000) | +2 (p 1.0000) |
| correct | warn - flag | +46 (p 0.0007) | +46 (p 0.0007) |
| correct | gate - warn | +32 (p 0.0007) | +32 (p 0.0007) |
| correct | caution - none | +0 (p 1.0000) | +0 (p 1.0000) |
| correct | review - none | +0 (p 1.0000) | +0 (p 1.0000) |

## How the idle reading moves the energy figures

Idle power averaged 26.1 W and 11.1 W in the stretches before and after the run. Using one stretch alone multiplies a model's joules by:

- ministral-3:8b: 0.60 to 1.40
- qwen3:14b: 0.62 to 1.38
- qwen3:4b-instruct: 0.66 to 1.34
