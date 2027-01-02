# Protocol for warning and refusal together

Written on 2 January 2027, after the first two studies were published and before any episode of this
one was run, including pilots. The SHA-256 of this file is stamped into every line of
`results/combined/*.jsonl`. Any later change is listed in the README under "Deviations", not edited in
here.

## Question

A warning in the result and a refusal to compute on partial data each fixed most failures, and each
left some. Does using both beat either alone, and does it help if the tool remembers which pages the
agent already holds?

## Why these two changes

All of this comes from reading the logs of the repeat study after its results were known.

- **A warning can be ignored.** In 14 of its 22 silent failures the agent computed on page 1 alone.
  A refusal would have stopped all 14.
- **A refusal comes late.** All 120 agents were refused at least once, which costs a turn.
- **The published refusal forgets.** It looks only at the `result_ids` passed to it. An agent that holds
  pages 1 and 2 but passes only page 2 is told to load page 1 again. 46 of 258 refusals asked for a page
  the agent already held, and this happened in 6 of the 12 episodes that failed under refusal. Some
  agents then swapped between the two pages until their turns ran out.
- **The published flag forgets too.** After a skipped page, the last page still says `complete: true`.

## Arms

| Arm | In each search result | When computing on a partial set | Describes |
| --- | --- | --- | --- |
| `none` | nothing | allowed | - |
| `warn` | counts, flag, warning | allowed | the last page (as published) |
| `gate` | nothing | refused | the pages passed (as published) |
| `both` | as `warn` | as `gate` | as published |
| `warn-held` | counts, flag, warning | allowed | every page held for that search |
| `gate-held` | nothing | refused | every page held for that search |
| `both-held` | as `warn-held` | as `gate-held` | every page held for that search |
| `flag-gate-held` | counts and flag, no warning | as `gate-held` | every page held for that search |
| `whole-none` | nothing; no page limit | - | - |
| `whole-both-held` | as `both-held`; no page limit | never refused, since nothing is missing | - |

With memory, a result after page 2 of a 107-row search reads:

```json
{"result_id": "r3", "rows_loaded": 100, "rows_matched": 107, "complete": false,
 "result_ids": ["r1", "r3"],
 "warning": "Partial result: 100 of 107 matching rows are loaded, in r1, r3. Load the rest with offset=100, then pass every page's result_id together."}
```

After the last page the warning is replaced by
`"note": "All 107 matching rows are loaded. Pass r1, r3, r4 together."`, and a refusal of `r3` and `r4`
alone reads `Partial result: 57 of 107 matching rows are in r3, r4. The rest are already loaded: pass
r1, r3, r4 together.`

So memory changes several things at once: cumulative counts, the list of `result_ids`, the closing note
and the refusal. This study measures them together and cannot say which one matters.

Models, prompts, tools, page size, outcomes and scoring are as in
[protocol-no-preview.md](protocol-no-preview.md). There is no preview.

## Questions

52 new questions, listed in `results/combined/tasks.json` before the run: 40 comparisons of two
excavators and 4 each of the three single-search types. None was asked in an earlier study or pilot, and
none shares its larger search with another question of its type, old or new.

Most are comparisons because that is where failures remain: in the repeat, refusal got all 90
single-search answers right but only 18 of 30 comparisons. The planned effects are measured on the 40
comparisons. The 12 single searches check that nothing gets worse where refusal already worked.

52 questions, 10 arms and 3 models give 1,560 episodes.

## Turn limit

20, up from 14. A scripted agent that makes one call per turn and does exactly what the tool says needs
up to 15 turns under refusal, so a limit of 14 would count against those arms by design. The same script
answers all 52 questions correctly in every arm that has a signal or complete data, and none in `none`.
The effects are also reported as if every episode had stopped after 14 turns.

## Predictions

Written knowing the earlier results. An effect holds if its 95% interval excludes zero in the stated
direction.

1. With no signal, at least 80% of the 156 answers are silent failures. This repeats the main result on
   new questions.
2. Adding refusal to the warning gives more correct comparisons.
3. Adding the warning to refusal gives more correct comparisons.
4. Remembering every page held gives more correct comparisons.
5. `both-held` gets at least 96 of 120 comparisons right, with at most 6 silent failures.
6. Adding the warning to refusal takes fewer turns.
7. On complete data, `both-held` loses less than 5 percentage points of correct answers against no
   signal, over all 52 questions.

If 3 fails and 2 holds, the advice will be to refuse and not bother with a warning. If 4 fails, the
published signals are good enough and the README will say so.

## Analysis

- Four effects on the comparisons, paired by question and averaged over models: (`both`, `both-held`)
  against (`warn`, `warn-held`); (`both`, `both-held`) against (`gate`, `gate-held`); the three arms
  with memory against the same three without; and `flag-gate-held` against `both-held`.
- Each effect on correct answers, on silent failures and on turns, Holm-adjusted over the four effects
  within each measure.
- Intervals from 10,000 question resamples and two-sided sign-flip tests, as before. Single arms, single
  models and the single-search questions are descriptive.
- No prediction is made about `flag-gate-held`. An interval that includes zero will not be reported as
  "a flag is just as good".
- Cost is reported as turns and model seconds. Energy is not measured: the first study showed that the
  idle reading moves it too much.
- The code is in `src/partialdata/combine.py`, committed with this file.

## Sample size

`scripts/sample_size.py` resamples the earlier comparisons (10 questions in each of two studies) and supposes that each change fixes
some failures and breaks 5% of successes. With 40 questions, a 12 to 13 point gain from adding the
warning is detected about 80% of the time, and a 7 point gain only about 30%. With 24 questions the
first figure is about 50%. Refusal added to the warning, and memory, are detected at least 98% of the
time in every case tried. Finding no gain from the warning would therefore not rule out a small one.

## Pilot

Four other new questions, one of each type, in all arms: 120 episodes, kept in
`results/combined-pilot` and not pooled. If the pilot shows a fault in the harness or in a new message,
the fix is listed as a deviation and the pilot is run again before the main run. A poor result is not a
fault.

## Known limits, stated in advance

- The new messages were designed from failures of these same three models, so they may suit them better
  than others. The questions are new; the models, dataset and page size are not.
- Comparisons are over-represented on purpose. The rates do not describe a normal mix of questions.
- The refusal allows two complete searches to be combined, because that can be what the user wants. An
  agent that adds two excavators together instead of subtracting them will not be stopped.
