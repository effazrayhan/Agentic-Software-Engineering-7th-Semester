# Week 02 Report

## Stand-ins and limitations

No official KV-cache answer key, class-1 ledger, or classes 3-6 notice corpus was supplied. `kv_answer_key.json`, `agentlab/lm.py` and `notices/corpus.json` are self-created stand-ins and are flagged as such. A real 2-call smoke test with `qwen2.5:3b` passed on 19 Nov 2026 (one notice, both approaches, both records valid, 120 input / 91 output tokens each). The full 300-call run was executed on 22 Nov 2026 with `qwen2.5:3b`; the numbers below come from `comparison.json` and `results.jsonl`.

## Task 1 — KV-cache size of Qwen2.5-7B

Formula: `2 (K+V) x layers x kv_heads x head_dim x bytes_per_element x context_tokens`.
Config used: 28 layers, 4 KV heads, head_dim 128, fp16 (2 bytes) → 57,344 bytes per token.

| Context | Computed size | My derived key | Official answer key |
|---|---|---|---|
| 8k (8192) | 448 MiB (469,762,048 B) | 448 MiB | TODO — key not supplied |
| 32k (32768) | 1792 MiB = 1.75 GiB (1,879,048,192 B) | 1792 MiB | TODO — key not supplied |

The 32k cache is 4x the 8k cache, as expected from linear scaling.

## Task 2 — Notice extraction

- Corpus: 50 synthetic domain notices, flagged in `notices/corpus.json`; not the real course corpus.
- Schema: `schema_v1.json`, `schema_version` fixed at `1.0`, 7 required fields, enums for `notice_type` and `severity`.
- Approaches: prompt-only (schema described in the system prompt) vs grammar-constrained (same prompt, schema passed as Ollama `format`). Same system prompt, temperature 0, seed 0, `num_predict=256`, `keep_alive=0`.
- Runs: 3 per notice per approach = 300 calls.
- Ledger: stand-in at $0.15/M input and $0.60/M output; every call recorded in `results.jsonl`.

### Measures (from `comparison.json`; mean over 3 runs, min-max in brackets)

| Measure | Prompt-only | Grammar-constrained |
|---|---|---|
| Calls | 150 | 150 |
| Invalid rate | 0.0% [0.0-0.0] | 0.0% [0.0-0.0] |
| Field accuracy (5 scored fields) | 86.0% [86.0-86.0] | 86.0% [86.0-86.0] |
| Cost per run (USD) | $0.0034611 [same] | $0.0034611 [same] |
| Total cost, 150 calls (USD) | $0.0103833 | $0.0103833 |

Total ledger cost for all 300 calls: $0.020767 (notional). Spread (stdev) across runs is 0 for every measure.

### Quality check

Compared all 50 grammar outputs with `notices/answer_key.json`. Errors by field (of 50): severity 21, due_date 8, notice_type 5, domain 1; notice_id was always right. `summary` is not scored. Most severity errors are the model saying `warning` where the gold says `info` for plain notices with no "Warning:"/"Critical:" prefix (e.g. N001, N003, N009). That rule is my own labelling convention, so some of this is label strictness rather than a pure model error. Real errors: N006 returned `example.com` instead of `mail.example.com`; N021 (security certificate) was typed `renewal` not `security`; N004 returned `due_date: null` for a notice whose only date is the event date.

### Surprising case

Both methods produced byte-identical output for all 50 notices (50/50), and all 3 runs were identical. So grammar-constrained decoding gave no benefit here: a 3B model at temperature 0 with seed 0 already emitted valid JSON every time, so there was nothing for the grammar to fix. Zero spread is expected from temperature 0 and a fixed seed, not evidence of robustness. The comparison would likely differ with a weaker model, a higher temperature, or a harder schema. Also, the grammar guarantees validity, not correctness: 14% of field values are wrong under both methods.

## Contract test

`tests/test_contract.py` + `notices.is_compatible`: adding an optional field or an enum value is accepted; removing a field, adding a required field, dropping an enum value or changing a type is rejected.

## What did not work



Ollama was initially unavailable (no sudo for the official installer) and had to be reinstalled before the full run. The experiment cannot separate the two methods: identical outputs mean the spread and the comparison are uninformative. Still stand-ins: the official KV-cache key, the class-1 `agentlab/lm.py` ledger, the real notice corpus; the answer key was labelled by me.
