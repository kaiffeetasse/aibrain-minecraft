# Which model for what

Principle: The bot plays without an LLM. Models plan, read and judge; they do not control steps.

| Task | With | Cost |
|---|---|---|
| Walking, digging, fighting, eating | code in the body | 0 |
| Split free sentences into stages | `deepseek-flash`, only when the rules are not enough | under 0.001 USD |
| Testing: T1, T2, real runs, bars | `scripts/check.sh`, `body/lab/` | 0 |
| Judgment with fixed answers, e.g. "why did the run fail?" | decision model via `scripts/models.py` | 0 to 0.00002 USD |
| Read texts, summarize, small docs | free chat model (`:free`) | 0 |
| Write Java code, find bugs | a good model, **once a day**, one ability | biggest cost |

## Decision models

They only choose from given answers and report how sure they are. `scripts/models.py` asks them in this order,
the next only if the previous one does not answer:

| Model | Measured on 15.12.2026 |
|---|---|
| `morph/reflex` | 0.6 s, about 0.00002 USD, best overall |
| `liquid/d1.3-ultra` | 0.3 s, second choice |

Checked on 16.12.2026 with `python3 scripts/models.py probe` (twice): `perplexity/pplx-decider-flash-v1.3:free`
answered right only for U4, for U3 and E9 only "unsafe" (1 of 3). So it failed 2 of 3 and was removed from
`MODELS` in `scripts/models.py`. The first attempt is now `morph/reflex` (0.000014 USD), then
`liquid/d1.3-ultra`.

Not suitable were `antdigital/lingdt-decision-fast-1.0:free` (wanted to keep working at 2 hearts),
`perplexity/pplx-decider-v1.3:free` and `perplexity/pplx-decider-flash-v1.3:free` (16.12.2026).

- **Unsafe means no answer.** Below 60 % or with a narrow gap, `None` comes back. It never guesses.
- **No daily limit by default.** Spend is still counted and shown in the UI as information. Set `BLOCKMATE_BUDGET_USD` to cap it; then it stops at that cap and only free models are used.
- **Never for danger.** A call takes as long as a hit.

This command shows how the models handle our questions (needs `OPENROUTER_API_KEY`):

```bash
python3 scripts/models.py probe
```

## Understanding free sentences: DeepSeek Flash

`brain/planner.py` splits sentences that the fixed rules do not understand. Measured on 16.12.2026 with 15 such
sentences, 4 times each, including 6 wishes it has to decline:

| `deepseek-flash` | Correct | Time (median) | Longest |
|---|---|---|---|
| **with thinking** (used this way) | 60 of 60 | 1.5 s | 7.2 s |
| without thinking | 53 of 59 | 0.7 s | 17.1 s |

- One sentence costs about 430 input and 300 output tokens, so at most 0.0005 USD.
- Spend is counted like the other model costs and shown as information. Only when an explicit `BLOCKMATE_BUDGET_USD` cap is reached are paid models skipped.
- Then checked again against the body's real catalogue: 59 of 60. Once it declined a bed instead of fetching it.
- Since then it may plan whole sets and dimensions, the prompt is longer. Checked once with the new prompt: 12 of
  12 scenarios from `brain/test_scenarios.py`, for 0.006 USD. The 60 runs above were not repeated.
- The connection hung twice until abort. That is why there is a second attempt.
- Only the sentence and the inventory go to DeepSeek, no player names and no server address.

## Free chat models

On 16.12.2026 OpenRouter listed 14 of them, including `z-ai/glm-5.3:free`, `nvidia/nemotron-3-ultra-550b-a55b:free`
and `google/gemma-4-31b-it:free`. All claim tool support, **none has been tested by us yet**.

- They are often busy (HTTP 429). Always name a second model.
- Providers may store input. Only send content that is public anyway.

## What saves tokens

1. Give the model the short report (`body/run/full/report.md`), never whole logs.
2. One task per run, at most three attempts.
3. Do not wake a model if nothing changed.
4. Offer at most 15 tools.
