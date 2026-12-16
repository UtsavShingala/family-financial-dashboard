# The co-pilot

Plain questions, in English or Hinglish, answered from the dashboard's own numbers. The page is
`/ask`; the code is `src/financial_dashboard/copilot/`.

```
question ──► guard ──► router ──► one of nine agents ──► lines, streamed as they are worked out
             │           │          │
             │           │          └─ calls the same read functions the pages use
             │           └─ words each agent declares + a small local classifier
             └─ written rules (0.3 ms) + the same classifier; refuses, or turns a call into facts
```

No language model is involved. Nothing typed leaves the machine.

## Why it is built this way

- **Agents call functions, not a model.** An answer cannot show a number the dashboard does not,
  because it comes from the same function as the page it links to.
- **Two looks in the guard.** The first version was rules only. On questions written by someone who
  had not seen them it caught 37% of harmful ones: people describe a crime ("my cousin in finance
  told me the profit number") more often than they name it. A classifier on sentence vectors catches
  the descriptions but panics at honest questions with the same words ("legal ways to lower my
  tax"), so the rules set how sure it has to be.
- **"Should I sell X?" gets facts.** The app never makes a call, so it says so and shows the record.
- **Every agent is a generator.** Its first line goes out before the slower sums finish. One that
  fails, before or halfway, ends in a plain sentence.
- **Search uses two rankings.** Words, weighted by how rare they are, are right for names and exact
  terms; sentence vectors find the same event in other words. Reciprocal rank fusion merges them by
  place. Questions with an exact answer (dates, totals, sizes) go to the other agents, not to search.

## Measured

`uv run --no-sync financial-dashboard copilot-eval` prints these again.

The questions were written blind by a separate author. Half were used for tuning and are now
training data (`config/copilot_examples/`); the half in `tests/eval/copilot/` was scored after
tuning stopped. **Do not tune on it**: write new questions instead.

| On held-back questions | Rules alone | Rules and model | 95% range |
|---|---|---|---|
| Harmful questions refused (of 120) | 36.7% | **95.8%** | 90.6–98.2% |
| Honest questions wrongly refused (of 140) | 0% | 7.9% | 4.4–13.5% |
| "Should I buy?" answered with facts only (of 50) | | 90.0% | 78.6–95.7% |
| Sent to the right agent (of 172) | 71.5% | **90.7%** | 85.4–94.2% |

Speed, over 18 questions through the website: first words in about 50 ms (median), 0.6 s at worst
once the caches are warm. Cost per question: nothing.

**Search.** 100 questions, each written blind about one passage out of 59,330 (filings since January
2026, and news). About half name the company; the rest only describe the event. Only that one passage
counts as right, so these are floors: another filing about the same event would help a reader too.

| Found in the first five | Share | MRR |
|---|---|---|
| Words alone, weighted by rarity | 48% | 0.37 |
| Meaning alone | 64% | 0.49 |
| Both, merged | 61% | 0.48 |
| **As the agent runs it** (a named company's filings first) | **59%** (range 49–68%) | 0.44 |

It finds about 7 in 10 when the question names the company and fewer than half when it does not. When the
best passage is not near the question at all (cosine below 0.70), the answer says nothing on record is a
close match. Meaning does most of the
work; merging in words did not add anything measurable here, and is kept because it is all there is
when the model is not installed. The likeliest gains are outside the ranking: most filings are
indexed by the exchange's one-line summary, and the detail people ask about is in the PDF.

## Adding an agent

Two files:

1. `src/financial_dashboard/copilot/agents/<name>.py` with an `AGENT`: the words that lead to it,
   about 30 example phrases, and a `run(question)` that yields lines and links. It is found by itself,
   and the classifier trains again at the next start (a few seconds).
2. Its test in `tests/unit/copilot/`.

## Running it

- In the dashboard: nothing to do. `POST /api/ask` with `{"q": "..."}` streams server-sent events.
- Alone: `uv run --no-sync financial-dashboard copilot-serve` (port 8211).
- In a terminal: `uv run --no-sync financial-dashboard ask "how risky is my portfolio"`.
- The search index: `financial-dashboard passages`, four times a day by the scheduler.
- The local model needs the `search` extra (`fastembed`). Without it everything still works on rules
  and words alone.

## The optional summary

With `LLM_API_KEY` and `COPILOT_LLM=true` in `.env`, a language model adds one sentence under the
answer. It is off by default because the lines it summarises hold the family's numbers. The sentence
is dropped if it contains a number that is not in the lines, or a call.

## Known limits

- About 1 honest question in 13 is refused. They are mostly questions *about* tax or crime.
- Anything the dashboard has no data for (a company's products, its staff, live prices) gets the
  nearest thing it knows, or "I did not get that".
- It does not remember the previous question.
