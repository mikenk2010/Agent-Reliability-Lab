# Protocol for the repeat without a preview

Written on 1 January 2027, after the first study was finished and before any episode without a
preview was run, including pilots. The SHA-256 of this file is stamped into every line of
`results/no-preview/*.jsonl` and `results/repeat/*.jsonl`. Any later change is listed in the README
under "Deviations", not edited in here.

## Question

In the first study the search tool returned a 3-row preview with each result. The controls showed that
`ministral-3:8b` often answered from the preview even when the data was complete and the computed
answer was right. How much of the first study's failures, and of the harm from self-review, came from
the preview?

## What changes

One thing: the search tool no longer returns a preview, and its description no longer mentions one.
The result holds a `result_id` and whatever completeness signal the arm adds.

Everything else is as in [protocol.md](protocol.md) and the deviations listed in the README: the same
40 questions, 11 arms, three models (`qwen3:4b-instruct`, `ministral-3:8b`, `qwen3:14b`), prompts,
14-turn limit, outcomes and scoring.

## Repeat check

The two studies run on different days. To check that the models still behave the same, 12 questions (the
first three of each type) are run again **with** the preview in `whole-none` and `whole-review`, with
saved replies ignored: 72 episodes. If fewer than 65 of them have the same outcome as in the first
study, a difference between the studies cannot be put down to the preview alone, and the README will
say so.

## Predictions

Written knowing the results of the first study, shown in brackets.

1. With complete data and no signal, `ministral-3:8b` answers at least 32 of 40 correctly (19).
2. With complete data, self-review lowers correct answers by less than 10 percentage points, pooled over
   models (29).
3. With the page limit and no signal, at least 80% of answers are still silent failures (95%).
4. The four clear steps of the first study repeat, each with the same sign and a 95% interval that
   excludes zero: `counts` against `none` and `flag` against `counts` on silent failures; `warn`
   against `flag` and `gate` against `warn` on correct answers.
5. `qwen3:14b` still gives at least one silent failure under `gate` on the questions that compare two
   excavators (7 of 10).

If 3 or 4 fails, the main result of the first study depends on the preview, and the README will narrow
or withdraw it.

## Analysis

- Three comparisons between the studies, paired by question, Holm-adjusted together:
  correct answers in `whole-none` for `ministral-3:8b` (the other two models were already at 40 of 40);
  the effect of self-review on correct answers with complete data, pooled; and silent failures in
  `none`, pooled.
- Within this study, the same seven contrasts on the same two primary outcomes as before, with their
  own Holm adjustment.
- Intervals from 10,000 question resamples and two-sided sign-flip tests, as before. Per-model numbers
  are descriptive.
- Energy is not measured. The first study showed that the idle reading moves it too much.

## Pilot

The four pilot questions of the first study, all arms, to check the harness. Kept in
`results/no-preview-pilot` and not pooled.

## Known limits, stated in advance

- The same questions are used so that the studies can be paired. This is not an independent replication,
  and two of the 40 questions select the same 72 rows.
- The preview was also the agent's only view of actual rows. Removing it may change behaviour for reasons
  other than the mistake described above.
