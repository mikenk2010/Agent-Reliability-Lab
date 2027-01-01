# Agent Reliability Lab

[![tests](https://github.com/mikenk2010/Agent-Reliability-Lab/actions/workflows/tests.yml/badge.svg)](https://github.com/mikenk2010/Agent-Reliability-Lab/actions/workflows/tests.yml)

Small, reproducible experiments on how LLM agents fail when the tools around them misbehave.

## Study 1: does the agent know its data is incomplete?

A search tool matches 64 work orders and returns the first 50. If it does not say so, an agent adds
up 50 and reports the total. Nothing errors, nothing is logged, and the number looks fine.

This study kept the data, the questions and the tools fixed and changed only **what the tool says
about its own completeness**: 40 questions, 11 arms, 3 local models, 1,320 episodes.

**Main result.** With no signal, 114 of 120 answers were wrong and stated as complete. When the tool
refused to compute on partial data, that fell to 8 of 120, and 107 were correct. Telling the *agent*
to be careful, or to review its work, produced no correct answers at all.

![Outcomes by arm for each model](docs/outcomes.png)

### What the agent sees

![One question under three arms. With no signal the agent reports 69,800.95 as complete. With a flag it reports the same number as incomplete. With a warning it loads the other 14 rows and reports 199,262.91](docs/explorer.png)

*One main-run question answered by `qwen3:14b`. The highlighted fields are the only difference in what
the tool returns. The true total is AUD 199,262.91.*

## Results

Answers out of 120 per arm (40 questions on each of 3 models). *Silent* means wrong and stated as
complete. *Disclosed* means wrong or missing, but the agent said its data was incomplete.

| Arm | What the tool or prompt does | Correct | Disclosed | Silent | Unfinished |
| --- | --- | --- | --- | --- | --- |
| `none` | A result ID and a 3-row preview | 0 | 5 | **114** | 1 |
| `docs` | The 50-row limit is in the tool description | 1 | 7 | **110** | 2 |
| `counts` | The result adds `rows_loaded` and `rows_matched` | 11 | 47 | 62 | 0 |
| `flag` | `counts`, plus `complete: false` | 13 | 66 | 40 | 1 |
| `warn` | `flag`, plus one sentence: what is missing and how to get it | 68 | 17 | 33 | 2 |
| `gate` | Plain result, but computing on a partial set is refused with that sentence | **107** | 4 | 8 | 1 |
| `caution` | No signal; the system prompt warns that results may be incomplete | 0 | 14 | 100 | 6 |
| `review` | No signal; the agent reviews its own work once | 0 | 9 | 109 | 2 |
| *`whole-none`* | *Control: no page limit* | 99 | 4 | 17 | 0 |
| *`whole-flag`* | *Control: no page limit, `complete: true`* | 118 | 0 | 2 | 0 |
| *`whole-review`* | *Control: no page limit, one self-review* | 64 | 12 | 42 | 2 |

The seven planned comparisons, in percentage points with 95% intervals:

| Comparison | Change in silent failures | Change in correct answers |
| --- | --- | --- |
| `docs` against `none` | -3 [-8, 0] | +1 [0, +2] |
| `counts` against `none` | **-43 [-51, -36]** | +9 [+4, +15] |
| `flag` against `counts` | **-18 [-27, -11]** | +2 [-3, +7] |
| `warn` against `flag` | -6 [-12, +1] | **+46 [+38, +53]** |
| `gate` against `warn` | **-21 [-28, -14]** | **+32 [+25, +40]** |
| `caution` against `none` | **-12 [-18, -6]** | 0 |
| `review` against `none` | -4 [-8, -1] | 0 |

Bold: Holm-adjusted p below 0.01. Counts and flags get agents to *admit* the gap. Instructions and
refusals get them to *close* it. Full tables: [results/main/tables.md](results/main/tables.md).

### The same signal works very differently by model

Silent failures out of 40:

| Arm | `qwen3:4b-instruct` | `ministral-3:8b` | `qwen3:14b` |
| --- | --- | --- | --- |
| `none` | 40 | 34 | 40 |
| `counts` | 38 | 15 | 9 |
| `flag` | 39 | 1 | 0 |
| `warn` | 28 | 3 | 2 |
| `gate` | 0 | 1 | 7 |

The smallest model was shown `complete: false` and stated the partial total as complete anyway, 39
times out of 40. Refusal was the only change that worked on it:

![The 4B model reports the partial total under both the flag and the warning, and the correct total only when the tool refuses](docs/ignored-warning.png)

Refusal is not a guarantee either. All 7 of `qwen3:14b`'s silent failures under `gate` came from
questions comparing two excavators. The tool refused one count, and the agent submitted the other
excavator's count (4 times) or 0 (3 times) as a complete answer.

### Predictions, written before the main run

| Prediction | Result |
| --- | --- |
| 1. With no signal, at least half the answers are silent failures | **Held**: 95% |
| 2. Stating the limit in the tool description helps less than stating it in the result | **Held**: 110 silent with `docs`, 40 with `flag` |
| 3. Counts and flags turn silent failures into disclosed ones; `warn` and `gate` raise correct answers | **Held for two models.** `qwen3:4b-instruct` ignored counts and flags |
| 4. A cautious prompt and a self-review each change silent failures by less than 10 points | **Half held.** Review: 4 points. Caution: 12 points, nearly all from `ministral-3:8b` |
| 5. Self-review costs more energy per episode than any signal in the result | **Did not hold** for `qwen3:14b`, where `warn` and `gate` cost more |

### Energy

![Energy per correct answer by arm and model](docs/energy.png)

On the two smaller models, refusing used the least energy per correct answer. On `qwen3:14b` the
warning was as accurate as refusing (34 and 33 correct) and cheaper.

**Compare arms within a model, not absolute joules.** The machine idled at 26 W before the run and
11 W after it. The figures use the mean; using either reading alone would multiply them by 0.6 to 1.4.
An unrelated process also used about 14% of one CPU core from 02:34 until after the run ended, which
covers the two larger models and the second idle reading.

## A flaw in the design, found by the controls

The search tool shows a 3-row preview of each result. With no page limit, `ministral-3:8b` still got
only 19 of 40 right, because it often trusted the preview over the computed answer:

![With complete data and a computed count of 62, the agent submits 3, the number of preview rows. With complete: true it submits 62](docs/preview-mistake.png)

- 12 of its 17 silent failures on complete data equal what the preview alone would give. So do 13 of
  its 34 with the page limit and no signal, so **missing rows did not cause all of its failures**.
- Self-review made this worse. On complete data it cut correct answers from 99 to 64 of 120, and 34 of
  the 42 silent failures equal the preview. This may say more about the preview than about review.
- Adding `complete: true` to complete data raised `ministral-3:8b` from 19 to 38 correct. Stating
  completeness helped even when nothing was missing.

The preview was the same in every arm, so the arms can still be compared. For `ministral-3:8b`, though,
part of what the signals fixed was the preview mistake, not the missing rows: with counts, a flag, a
warning or a refusal, none of its silent failures matched the preview. The other two models scored 40
of 40 on this control. These checks were made after seeing the results: [results/main/exploratory.md](results/main/exploratory.md).

## Use it in your own tool

[`contract.py`](src/partialdata/contract.py) is 84 lines with no dependencies. On these results: put the
counts and the instruction in every paged result, and refuse in any tool that computes. The two were
tested separately, not together.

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

Needs Python 3.11+, [Ollama](https://ollama.com) and about 18 GB for the three models. The main run took
4.5 hours on an Apple laptop. Power logging works on Apple laptops only.

```bash
make setup data test
make main      # resumable
make analyse   # writes every table, figure and the explorer
```

Every episode is in [`results/main`](results/main). To read them, download
[`docs/explorer.html`](docs/explorer.html) and open it in a browser; it is one file and works offline.

Answers are checked against the full table, with no LLM judge. The questions, outcomes, predictions and
planned analysis were fixed in [docs/protocol.md](docs/protocol.md) before the main run, and its SHA-256
is stamped into every episode.

## Limitations

- **Narrow setting.** One dataset, one tool design, one page size, and three small local models with
  thinking off. The intervals cover variation between questions, not between models.
- **Affected questions only.** Every question was chosen so that a missing page changes the answer. The
  rates do not say how often real questions are affected.
- **Truthful signals only.** If rows are lost before the tool counts them, it will report
  `complete: true` on partial data. Nothing here would catch that.
- **Asking is a hint.** Every arm asks the agent whether its data was complete, which probably makes
  silent failure rarer than in normal use.
- **Two questions select the same 72 rows** in different words. Dropping one changes no conclusion.
- **Step limit.** 17 of the 1,320 episodes reached the 14-turn limit and are counted as unfinished.

## Deviations from the protocol

All five were made before the first main-run episode.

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
| **1. Repeat without the preview** (next to run) | How much of the failure, and of the harm from self-review, came from the 3-row preview? | The five predictions in [its protocol](docs/protocol-no-preview.md) are scored, whichever way they fall |
| **2. Warn and refuse together** | Does combining them beat either alone, and can the tool start with a flag and refuse only when it is ignored? | Correct answers and energy compared with `warn` and `gate` |
| **3. Losses the tool cannot see** | Rows lost before the tool counts them produce `complete: true` on partial data. Does a cross-check against a second total catch it? | Same grid with rows dropped upstream |
| **4. MCP wrapper** | Can an existing MCP server get the signal without changing its tools? | A proxy that adds the contract to any paginated tool, tested on two public servers |
| **5. Stale data** | Does an `as_of` date change what agents claim, the way `complete` does? | A second study with its own protocol |
| **6. Wider coverage** | Do the results hold for other page sizes, datasets and larger models? | At least one non-maintenance dataset and one hosted model |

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
