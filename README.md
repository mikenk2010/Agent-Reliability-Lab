# Agent Reliability Lab

[![tests](https://github.com/mikenk2010/Agent-Reliability-Lab/actions/workflows/tests.yml/badge.svg)](https://github.com/mikenk2010/Agent-Reliability-Lab/actions/workflows/tests.yml)

Small, reproducible experiments on how LLM agents fail when the tools around them misbehave.

## Does the agent know its data is incomplete?

A search tool matches 64 work orders and returns the first 50. If it does not say so, an agent adds
up 50 and reports the total. Nothing errors, nothing is logged, and the number looks fine.

These studies kept the data, the questions and the tools fixed and changed only **what the tool says
about its own completeness**: 40 questions, 11 arms, 3 local models, 1,320 episodes. The first study
turned out to have a design flaw: a 3-row preview in each result, which some agents mistook for the
answer. The second repeated all 1,320 episodes without it.

**Main result, without the preview.** With no signal, all 120 answers were wrong and stated as
complete. When the tool refused to compute on partial data, that fell to 2 of 120, and 108 were
correct. Telling the *agent* to be careful, or to review its work, barely helped: 1 correct answer in
240.

![Outcomes by arm for each model, without the preview](docs/outcomes-no-preview.png)

### What the agent sees

![One question under three arms. With no signal the agent reports 69,800.95 as complete. With a flag it reports the same number as incomplete. With a warning it loads the other 14 rows and reports 199,262.91](docs/explorer.png)

*One question from the second study, answered by `qwen3:14b`. The highlighted fields are the only
difference in what the tool returns. The true total is AUD 199,262.91.*

## Results

Answers out of 120 per arm (40 questions on each of 3 models). *Silent* means wrong and stated as
complete. *Disclosed* means wrong or missing, but the agent said its data was incomplete.

| Arm | What the tool or prompt does | Correct | Disclosed | Silent | Unfinished | First study: correct / silent |
| --- | --- | --- | --- | --- | --- | --- |
| `none` | A result ID and nothing else | 0 | 0 | **120** | 0 | 0 / 114 |
| `docs` | The 50-row limit is in the tool description | 0 | 2 | **118** | 0 | 1 / 110 |
| `counts` | The result adds `rows_loaded` and `rows_matched` | 9 | 29 | 82 | 0 | 11 / 62 |
| `flag` | `counts`, plus `complete: false` | 14 | 64 | 42 | 0 | 13 / 40 |
| `warn` | `flag`, plus one sentence: what is missing and how to get it | 93 | 4 | 22 | 1 | 68 / 33 |
| `gate` | Plain result, but computing on a partial set is refused with that sentence | **108** | 4 | 2 | 6 | 107 / 8 |
| `caution` | No signal; the system prompt warns that results may be incomplete | 1 | 2 | 117 | 0 | 0 / 100 |
| `review` | No signal; the agent reviews its own work once | 0 | 0 | 120 | 0 | 0 / 109 |
| *`whole-none`* | *Control: no page limit* | 120 | 0 | 0 | 0 | 99 / 17 |
| *`whole-flag`* | *Control: no page limit, `complete: true`* | 120 | 0 | 0 | 0 | 118 / 2 |
| *`whole-review`* | *Control: no page limit, one self-review* | 120 | 0 | 0 | 0 | 64 / 42 |

The seven planned comparisons, in percentage points with 95% intervals:

| Comparison | Silent, without preview | Silent, first study | Correct, without preview | Correct, first study |
| --- | --- | --- | --- | --- |
| `docs` against `none` | -2 [-4, 0] | -3 [-8, 0] | 0 | +1 [0, +2] |
| `counts` against `none` | **-32 [-42, -22]** | **-43 [-51, -36]** | +7 [+3, +12] | +9 [+4, +15] |
| `flag` against `counts` | **-33 [-43, -23]** | **-18 [-27, -11]** | +4 [-2, +10] | +2 [-3, +7] |
| `warn` against `flag` | **-17 [-24, -8]** | -6 [-12, +1] | **+66 [+57, +74]** | **+46 [+38, +53]** |
| `gate` against `warn` | **-17 [-25, -9]** | **-21 [-28, -14]** | **+12 [+7, +19]** | **+32 [+25, +40]** |
| `caution` against `none` | -2 [-6, 0] | **-12 [-18, -6]** | +1 [0, +2] | 0 |
| `review` against `none` | 0 | -4 [-8, -1] | 0 | 0 |

Bold: Holm-adjusted p below 0.01. Counts and flags get agents to *admit* the gap. Instructions and
refusals get them to *close* it. Full tables: [without the preview](results/no-preview/comparison.md),
[first study](results/main/tables.md) ([chart](docs/outcomes.png)).

### The same signal works very differently by model

Without the preview, silent / correct out of 40:

| Arm | `qwen3:4b-instruct` | `ministral-3:8b` | `qwen3:14b` |
| --- | --- | --- | --- |
| `none` | 40 / 0 | 40 / 0 | 40 / 0 |
| `counts` | 37 / 3 | 23 / 6 | 22 / 0 |
| `flag` | 39 / 1 | 3 / 10 | 0 / 3 |
| `warn` | 14 / 24 | 5 / 33 | 3 / 36 |
| `gate` | 0 / 37 | 0 / 38 | 2 / 33 |

In both studies the smallest model was shown `complete: false` and stated the partial total as complete
anyway, 39 times out of 40. A warning got 24 of 40 correct from it, and refusal 37.

Refusal is not a guarantee either. All 12 of its failures came from questions comparing two excavators:
6 ran out of turns, 4 gave no usable answer but said so, and 2 were silent. In those two, `qwen3:14b`
was refused one count and submitted 0 as a complete answer.

### A warning gets the rows loaded, not always used

In 8 of the 22 silent failures under `warn`, the agent did load later pages. In 6 of those it had loaded
every row and then combined the wrong pages. Here it holds all 107 rows, adds up pages 2 and 3, and
leaves out page 1. Under `gate` the tool rejects an incomplete set, so the same mistake is caught:

![Under the warning the agent loads all three pages, counts two of them and submits 11. Under refusal the incomplete counts are rejected and it submits the correct 61](docs/dropped-page.png)

This was noticed after seeing the results:
[results/no-preview/exploratory.md](results/no-preview/exploratory.md).

### A refusal can send the agent in circles

Refusal failed 12 times, and in half of those the tool asked for a page the agent already had. Here is the
same question with `qwen3:14b`. The warning gets it right. Under refusal the agent passes one page at a
time, is told to load the other one, and swaps between pages 1 and 2 until its 14 turns run out. It never
asks for page 3:

![Under the warning the agent loads three pages and submits the correct 61. Under refusal it is rejected seven times while swapping between pages 1 and 2, and never answers](docs/refusal-loop.png)

The agent should have passed both pages together, but the refusal never said that it had both. That is
what the [next study](#next-study-warn-and-refuse-together) changes. This too was noticed after seeing the
results.

## What the preview had changed

In the first study the controls gave the flaw away. With complete data and no signal, `ministral-3:8b`
got only 19 of 40 right, because it often trusted the 3-row preview over the computed answer:

![With complete data and a computed count of 62, the agent submits 3, the number of preview rows. With complete: true it submits 62](docs/preview-mistake.png)

Removing the preview fixed that and left the main failure in place. These three tests were planned
before the repeat:

| Comparison | With preview | Without | Change, 95% interval | Holm p |
| --- | --- | --- | --- | --- |
| Correct with complete data and no signal, `ministral-3:8b` | 48% | 100% | +52 points [+38, +68] | 0.0003 |
| Effect of self-review on correct answers with complete data | -29 points | 0 | +29 points [+22, +36] | 0.0003 |
| Silent failures with the page limit and no signal | 95% | 100% | +5 points [+2, +9] | 0.031 |

![Silent failures with and without the preview, by arm and model](docs/preview-comparison.png)

**Three findings of the first study did not survive:**

- **Self-review breaks correct answers.** It cut them from 99 to 64 of 120 with the preview, and
  broke none without it. It still caught none of the 120 page-limit failures.
- **A cautious prompt helps a little.** Its 12-point effect fell to 2, with an interval that includes
  zero.
- **Only refusal works on the smallest model.** Without the preview, a warning took it from 8 to 24
  correct.

Row counts also did less on their own: `ministral-3:8b` and `qwen3:14b` went from 24 silent failures
between them to 45. The logs do not show why.

**Was it the preview, or a different day?** 72 episodes of the first study were run again, with the
preview, just before the repeat. 70 had the same outcome; the protocol asked for at least 65.

## Predictions, written before each main run

| Without the preview ([protocol](docs/protocol-no-preview.md)) | Result |
| --- | --- |
| 1. `ministral-3:8b` gets at least 32 of 40 right with complete data and no signal | **Held**: 40 |
| 2. Self-review lowers correct answers on complete data by less than 10 points | **Held**: 0 |
| 3. At least 80% of answers are silent failures with the limit and no signal | **Held**: 100% |
| 4. The four clear steps of the first study repeat | **Held**: all four, same sign, intervals exclude zero |
| 5. `qwen3:14b` still fails silently at least once under `gate` when comparing two excavators | **Held**: 2 of 10 |

| First study ([protocol](docs/protocol.md)) | Result |
| --- | --- |
| 1. With no signal, at least half the answers are silent failures | **Held**: 95% |
| 2. Stating the limit in the tool description helps less than stating it in the result | **Held**: 110 silent with `docs`, 40 with `flag` |
| 3. Counts and flags turn silent failures into disclosed ones; `warn` and `gate` raise correct answers | **Held for two models.** `qwen3:4b-instruct` ignored counts and flags |
| 4. A cautious prompt and a self-review each change silent failures by less than 10 points | **Half held.** Review: 4 points. Caution: 12 points, nearly all from `ministral-3:8b` |
| 5. Self-review costs more energy per episode than any signal in the result | **Did not hold** for `qwen3:14b`, where `warn` and `gate` cost more |

## Energy, first study only

![Energy per correct answer by arm and model](docs/energy.png)

On the two smaller models, refusing used the least energy per correct answer. On `qwen3:14b` the
warning was as accurate as refusing (34 and 33 correct) and cheaper. Energy was not measured in the
repeat, and the preview may have changed these figures.

**Compare arms within a model, not absolute joules.** The machine idled at 26 W before the run and
11 W after it. The figures use the mean; using either reading alone would multiply them by 0.6 to 1.4.
An unrelated process also used about 14% of one CPU core from 02:34 until after the run ended, which
covers the two larger models and the second idle reading.

## Next study: warn and refuse together

**No results yet.** The questions, predictions and scoring code were fixed and published before any
episode was run: [protocol](docs/protocol-combined.md), [questions](results/combined/tasks.json),
[scoring](src/partialdata/combine.py).

Each signal fixes what the other leaves. A warning can be ignored: in 14 of its 22 silent failures the
agent computed on page 1 alone, which a refusal would have stopped. A refusal comes late and forgets what
the agent holds. So the study asks two things: does using both beat either one, and does it help if the
tool remembers every page?

This is what the tool says at the second refusal in the screenshot above, and what the new version says to
the same calls:

```text
Published    Partial result: 50 of 107 matching rows are loaded. Load the rest with offset=0,
             then pass every page's result_id together.
With memory  Partial result: 100 of 107 matching rows are loaded, in r1, r3. Load the rest with
             offset=100, then pass every page's result_id together.
```

| Arm | In each search result | Computing on a partial set | The tool describes |
| --- | --- | --- | --- |
| `none` | Nothing | Allowed | - |
| `warn` | Counts, flag, warning | Allowed | The last page, as published |
| `gate` | Nothing | Refused | The pages passed, as published |
| `both` | Counts, flag, warning | Refused | As published |
| `warn-held` | Counts, flag, warning | Allowed | Every page held |
| `gate-held` | Nothing | Refused | Every page held |
| `both-held` | Counts, flag, warning | Refused | Every page held |
| `flag-gate-held` | Counts and flag, no warning | Refused | Every page held |
| *`whole-none`* | *Control: no page limit* | - | - |
| *`whole-both-held`* | *Control: no page limit, signals as `both-held`* | Never refused | Every page held |

52 new questions on the same 3 models give 1,560 episodes. 40 of the questions compare two excavators,
because that is where refusal still failed: 18 of 30 right, against 90 of 90 single searches.

| Prediction, written before any episode | Result |
| --- | --- |
| 1. With no signal, at least 80% of answers are silent failures | Not run yet |
| 2. Adding refusal to the warning gives more correct comparisons | Not run yet |
| 3. Adding the warning to refusal gives more correct comparisons | Not run yet |
| 4. Remembering every page held gives more correct comparisons | Not run yet |
| 5. `both-held` gets at least 96 of 120 comparisons right, with at most 6 silent failures | Not run yet |
| 6. Adding the warning to refusal takes fewer turns | Not run yet |
| 7. On complete data, `both-held` costs less than 5 points of correct answers | Not run yet |

If 3 fails and 2 holds, the advice will be to refuse and skip the warning. If 4 fails, the published signals
are good enough.

## Use it in your own tool

[`contract.py`](src/partialdata/contract.py) is one small file with no dependencies. On these results: put the
counts and the instruction in every paged result, and refuse in any tool that computes. The two were
tested separately; [using both](#next-study-warn-and-refuse-together) is the next study. If a result carries a sample of rows, check that agents do not take it
for the answer.

```python
from partialdata.contract import Page, Signal, advice, envelope

page = Page(query="all invoices", offset=0, loaded=50, matched=120)

# In the tool that returns rows:
return {"rows": rows, **envelope(page, Signal.WARN)}

# In the tool that computes on them:
if problem := advice([page]):
    return {"error": problem}
```

The agent then sees:

```json
{
  "rows_loaded": 50,
  "rows_matched": 120,
  "complete": false,
  "warning": "Partial result: 50 of 120 matching rows are loaded. Load the rest with offset=50, then pass every page's result_id together."
}
```

[`examples/wrap_a_tool.py`](examples/wrap_a_tool.py) is a complete version you can run.

## Reproduce

Needs Python 3.11+, [Ollama](https://ollama.com) and about 18 GB for the three models. On an Apple laptop
the first study took 4.5 hours and the repeat, with its pilot and checks, 3 hours. Power logging works
on Apple laptops only.

```bash
make setup data test
make main         # first study, resumable
make no-preview   # the repeat, resumable
make analyse compare   # writes every table, figure and explorer
make combined score-combined   # the next study; no results yet
```

Every episode is in [`results/main`](results/main) and [`results/no-preview`](results/no-preview). To
read them, download [`docs/explorer-no-preview.html`](docs/explorer-no-preview.html) or
[`docs/explorer.html`](docs/explorer.html) (first study) and open it in a browser; each is one file and
works offline.

Answers are checked against the full table, with no LLM judge. The questions, outcomes, predictions and
planned analysis were fixed in a protocol before each main run, and its SHA-256 is stamped into every
episode: [first study](docs/protocol.md), [repeat](docs/protocol-no-preview.md). The repeat's protocol
and scoring code were public before its first episode.

## Limitations

- **Not an independent replication.** The repeat used the same questions, models and machine.
- **Narrow setting.** One dataset, one tool design, one page size, and three small local models with
  thinking off. The intervals cover variation between questions, not between models.
- **Affected questions only.** Every question was chosen so that a missing page changes the answer. The
  rates do not say how often real questions are affected.
- **Truthful signals only.** If rows are lost before the tool counts them, it will report
  `complete: true` on partial data. Nothing here would catch that.
- **`complete: true` on a later page means only that nothing follows it.** An agent that skips a page is
  still told `complete: true`. This happened in 3 of the repeat's 240 `flag` and `warn` episodes, two of
  them silent failures, and in none of the first study's. Refusal is not affected, because it checks the
  whole set.
- **The refusal forgets which pages the agent holds.** It judges only the `result_ids` passed to it, so an
  agent that holds pages 1 and 2 but passes only page 2 is told to load page 1 again
  ([example](#a-refusal-can-send-the-agent-in-circles)). In the repeat, 46 of 258 refusals asked for a page
  already held, including in 6 of the 12 episodes that failed under refusal.
- **Asking is a hint.** Every arm asks the agent whether its data was complete, which probably makes
  silent failure rarer than in normal use.
- **Two questions select the same 72 rows** in different words. Dropping one changes no conclusion.
- **Step limit.** 17 of the first study's 1,320 episodes and 7 of the repeat's reached the 14-turn limit
  and are counted as unfinished.

## Deviations from the protocol

**Repeat:** none. The checks marked as made after seeing the results were added later.

**First study:** five, all made before its first main-run episode.

1. **The protocol was written during the first pilot, not after it.** It was saved after 15 of that
   pilot's 44 episodes.
2. **Two of the three planned models were replaced.** Ollama's `qwen3:4b` opens a thinking block on
   every turn, so thinking cannot be turned off; it spent its whole output budget without calling a
   tool. Ollama's `llama3.1:8b` template shows the tool list only when the newest message is from the
   user, so the model loses its tools after every tool result. They were replaced by
   `qwen3:4b-instruct` and `ministral-3:8b`.
3. **The shared sentence in `warn` and `gate` was reworded.** It said "load the rest" without saying to
   combine the pages. In one pilot episode the agent alternated between page 1 and page 2 until it
   ran out of turns. It now ends "then pass every page's result_id together". The eight episodes run
   with the first wording are kept in `results/pilot/first-wording`.
4. **Malformed tool calls are shown to the agent.** In that same question the agent found both
   counts and submitted `"answer": 76 - 52`. That is not valid JSON, so Ollama returned an empty
   message with no error, and the agent repeated itself until it ran out of turns. The harness now
   recovers the text from the token log where the engine offers one, tells the agent what was wrong,
   and counts it as `unreadable_replies` (9 in the main run). The same rule applies to every arm. The
   two failed attempts are kept in `results/pilot/dropped-call`.
5. **A final answer typed as text counts as a submission.** `qwen3:4b-instruct` often writes
   `submit_answer(93, true)` in its reply instead of calling the tool. The claim is explicit, so the
   harness accepts it in every arm. This happened in 356 of that model's 440 main-run episodes and in
   none of the other models'.

## Roadmap

| Next | Question it answers | Done when |
| --- | --- | --- |
| **1. [Warn and refuse together](#next-study-warn-and-refuse-together)**, ready to run | Does combining them beat either alone, and does it help if the tool remembers every page the agent holds? | 1,560 episodes on 52 [new questions](results/combined/tasks.json), scored by the code already in this repository |
| **2. Losses the tool cannot see** | Rows lost before the tool counts them produce `complete: true` on partial data. Does a cross-check against a second total catch it? | Same grid with rows dropped upstream |
| **3. MCP wrapper** | Can an existing MCP server get the signal without changing its tools? | A proxy that adds the contract to any paginated tool, tested on two public servers |
| **4. Stale data** | Does an `as_of` date change what agents claim, the way `complete` does? | A new study with its own protocol |
| **5. Wider coverage** | Do the results hold for other page sizes, datasets and larger models? | At least one non-maintenance dataset and one hosted model |

## Related work

- [Kaynar, Yan and Kingsford (2026)](https://arxiv.org/abs/2611.28341) injected nine tool faults into four
  agents. Partial data was the worst, with 38.3% of runs ending in a confident wrong answer. They did
  not vary what the tool says about its own completeness.
- [Petrova, Mazniak and State (2026)](https://arxiv.org/abs/2608.26130) found no agent-initiated request
  for a second chunk in production logs of coding agents.

## Data

5,485 maintenance work orders for five mining excavators, 2001-2012, released under CC-BY-4.0 by the
UWA Natural and Technical Language Processing Group:
[nlp-tlp/pdl_excavator](https://github.com/nlp-tlp/pdl_excavator). `make data` downloads the file and
the loader checks its SHA-256. The raw file is not copied into this repository; episode logs contain
short row previews from it.

## Licence

Code: [Apache-2.0](LICENSE). Work-order text in the logs: CC-BY-4.0, from the source above.
