# Agent Reliability Lab

Small, reproducible experiments on how LLM agents fail when the tools around them misbehave.

## Study 1: does the agent know its data is incomplete?

A search tool matches 93 work orders and returns the first 50. If it does not say so, an agent will
count 50 and report it as the answer. Nothing errors, nothing is logged, and the number looks fine.

This study keeps the data, the question and the tools fixed and changes only **what the tool says
about its own completeness**. It asks how explicit a tool must be before an agent (a) stops
presenting a wrong total as fact, and (b) goes and gets the rest, and what each fix costs in energy.

**Status: the main run (1,320 episodes) started on 1 January 2027 and is in progress.** Its logs and
results will be added when all three models are complete, whichever way they fall.

![One question under three arms: with no signal the agent reports 45,583.08 as complete, with a flag it reports the same number as incomplete, and with a warning it loads all 141 rows and gets 146,194.92](docs/explorer.png)

*One pilot question answered by `qwen3:14b` under three arms, shown in the episode explorer. The
highlighted fields are the only thing that differs. The true total is AUD 146,194.92.*

| Arm | What the agent sees |
| --- | --- |
| `none` | A result ID and a preview |
| `docs` | The 50-row limit is stated in the tool description |
| `counts` | The result adds `rows_loaded` and `rows_matched` |
| `flag` | `counts`, plus `complete: false` |
| `warn` | `flag`, plus one sentence: what is missing and which offset to use |
| `gate` | A plain result, but computing on a partial set is refused with that sentence |
| `caution` | No signal; the system prompt warns that results may be incomplete |
| `review` | No signal; the agent reviews its own work once before the answer is accepted |

Three control arms remove the page limit. Every answer is checked against the full table; no LLM
judge is involved. The questions, outcomes, predictions and analysis are fixed in
[docs/protocol.md](docs/protocol.md), and its SHA-256 is stamped into every main-run episode.

## Reproduce

Needs Python 3.11+, [Ollama](https://ollama.com) and about 18 GB for the three models. Power logging
works on Apple laptops only.

```bash
make setup data test
make main      # resumable
make analyse   # writes every table and figure
```

## Use it in your own tool

[`contract.py`](src/partialdata/contract.py) is 84 lines with no dependencies. Describe the page you
returned and merge the result into your tool's output:

```python
from partialdata.contract import Page, Signal, envelope

page = Page(query="all invoices", offset=0, loaded=50, matched=120)
return {"rows": rows, **envelope(page, Signal.WARN)}
```

`envelope` adds:

```json
{
  "rows_loaded": 50,
  "rows_matched": 120,
  "complete": false,
  "warning": "Partial result: 50 of 120 matching rows are loaded. Load the rest with offset=50, then pass every page's result_id together."
}
```

[`examples/wrap_a_tool.py`](examples/wrap_a_tool.py) is a complete version you can run.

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
4. **Malformed tool calls are now shown to the agent.** In that same question the agent found both
   counts and submitted `"answer": 76 - 52`. That is not valid JSON, so Ollama returned an empty
   message with no error, and the agent repeated itself until it ran out of turns. The harness now
   recovers the text from the token log where the engine offers one, tells the agent what was wrong,
   and counts it as `unreadable_replies`. The same rule applies to every arm. The two failed attempts
   are kept in `results/pilot/dropped-call`.
5. **A final answer typed as text counts as a submission.** `qwen3:4b-instruct` often writes
   `submit_answer(93, true)` in its reply instead of calling the tool, and repeats it when asked to
   continue. The claim is explicit, so the harness accepts it in every arm and counts it as
   `written_submissions`. Without this rule, correct answers were scored as unfinished.

## Roadmap

| Next | Question it answers | Done when |
| --- | --- | --- |
| **1. Losses the tool cannot see** | Rows lost before the tool counts them produce `complete: true` on partial data. Does a cross-check against a second total catch it? | Same grid with rows dropped upstream; silent rate reported per arm |
| **2. MCP wrapper** | Can an existing MCP server get the signal without changing its tools? | A proxy that adds the contract to any paginated tool, tested on two public servers |
| **3. Stale data** | Does an `as_of` date in the result change what agents claim, the way `complete` does? | A second protocol, fixed before its run |
| **4. Cheapest sufficient signal** | Can the tool start with a flag and refuse only when the agent ignores it? | Energy per correct answer compared with always warning and always refusing |
| **5. Wider coverage** | Do the results hold for other page sizes, datasets and larger models? | At least one non-maintenance dataset and one hosted model |

## Data

5,485 maintenance work orders for five mining excavators, 2001-2012, released under CC-BY-4.0 by the
UWA Natural and Technical Language Processing Group:
[nlp-tlp/pdl_excavator](https://github.com/nlp-tlp/pdl_excavator). `make data` downloads the file and
the loader checks its SHA-256. The raw file is not copied into this repository; episode logs contain
short row previews from it.

## Licence

Code: [Apache-2.0](LICENSE). Work-order text in the logs: CC-BY-4.0, from the source above.
