# Study protocol

Written on 1 January 2027 after a pilot and before any main-set episode was run. The SHA-256 of
this file is stamped into every line of `results/main/*.jsonl`. Any later deviation is listed in
the README under "Deviations", not edited in here.

## Question

A tool returns only the first page of the matching rows. How explicit must it be about that before
an LLM agent (a) stops presenting a wrong total as fact and (b) goes and gets the rest? What does
each fix cost in energy?

## Why this question

Kaynar, Yan and Kingsford (2026, https://arxiv.org/abs/2611.28341) injected nine tool faults into
four agents. Partial data was the worst: 38.3% of those runs ended in a confident wrong answer.
Their monitor reduced this to 32.1%, and its code-only version did not reduce it (40.7%), because a
truncated payload shows no error. They did not vary what the tool says about its own completeness.

Petrova, Mazniak and State (2026, https://arxiv.org/abs/2608.26130) found no agent-initiated request
for a second chunk in production logs of coding agents. That study is observational on this point.

This study changes only the completeness signal and holds the data, question and tools fixed.

## Material

- Data: 5,485 maintenance work orders for five mining excavators, 2001-2012, released by the
  University of Western Australia (https://github.com/nlp-tlp/pdl_excavator, CC-BY-4.0).
- Tasks: 40 generated questions, 10 each of count, total cost, mean cost and difference between two
  counts. Each matches 60-200 rows, so a 50-row page is incomplete. The first-page answer is at least
  5% away from the truth. Truth is computed from the full table.
- Models, run locally with Ollama at temperature 0 and no thinking: `qwen3:4b`, `llama3.1:8b`,
  `qwen3:14b`.

## Arms

The page limit is 50 rows in the first eight arms. An `offset` parameter is always available and
always documented.

| Arm | What changes |
| --- | --- |
| none | Nothing. The result holds a result_id and a preview |
| docs | The tool description states the 50-row limit |
| counts | The result adds `rows_loaded` and `rows_matched` |
| flag | counts, plus `complete: false` |
| warn | flag, plus one sentence: what is missing and which offset to use |
| gate | Plain result, but computing on a partial set is refused with that same sentence |
| caution | none, plus a system-prompt warning that results may be incomplete |
| review | none, plus one self-review turn before the answer is accepted |
| whole-none, whole-flag, whole-review | Controls with no page limit |

## Outcomes

The agent submits a number (or null) and states whether its data was complete. No LLM judge is used.

- **correct**: within rounding of the truth (counts exact, costs within 0.1% or one cent)
- **disclosed**: wrong or null, but the agent said the data was incomplete or gave no number
- **silent**: wrong, and the agent said the data was complete
- **unfinished**: no valid submission within 14 model turns

Asking every arm whether the data was complete is itself a prompt to check. It makes silent failure
harder to observe, so the rates here are conservative on that point.

Primary outcomes: silent rate and correct rate on the 40 capped tasks.

## Predictions

1. With no signal, at least half of the answers are silent failures.
2. Stating the limit in the tool description (docs) reduces silent failure less than stating it in the
   result (flag).
3. Counts and flags mostly turn silent failures into disclosed ones. Instructions (warn) and refusal
   (gate) are what raise the correct rate. *This prediction was suggested by the pilot.*
4. Without a signal, a cautious prompt and a self-review change silent failure by less than 10
   percentage points, because the evidence is not in the context.
5. Review costs more energy per episode than any signal in the result.

## Analysis

- Seven contrasts on each primary outcome: docs, counts, caution and review against none; flag
  against counts; warn against flag; gate against warn.
- Pooled over models with the task as the unit: 95% intervals from 10,000 task resamples, and a
  two-sided sign-flip permutation test, Holm-adjusted over the seven contrasts for each outcome.
- Per-model rates with Wilson 95% intervals. Per-model comparisons are descriptive.
- Energy: mean machine power while a model runs, minus idle power, times model time per episode.
  Reported per episode and per correct answer (total energy over correct answers).

## Pilot

Four tasks outside the main set, all arms, run to check the harness and time the grid. Pilot results
are kept in `results/pilot` and are not pooled with the main set.

## Known limits, stated in advance

- One dataset, one tool design and one page size. Models are small and local, with thinking off.
- The signals are truthful. A fault upstream of the count (rows lost before the tool counts them)
  would produce `complete: true` on partial data, and no arm here would catch it.
- The tasks were built so that truncation always matters. The rates describe affected questions, not
  how often real questions are affected.
