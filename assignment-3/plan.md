# Assignment 3: evaluate the local model

Lecture 03. Source: `Lecture-03_assignment.pdf`, page 4.

**Done when:** one command runs 20 tasks with 3 fresh trials each, writes 60 run records, and a
summary reports pass@3, pass^3, per-trial pass rate, common failure reasons, median and p95 time,
cost, and the model, prompt, corpus version and settings.

**Needs first:** `../assignment-2/loop.py` and `tools.py`, with their tests passing.

## Files

```
assignment-3/
  tasks.json     20 tasks with fixtures and expected values
  eval.py        model call, grader, runner, summary
  runs.jsonl     generated: one line per attempt
  summary.json   generated: metrics and settings
  summary.md     short results summary, written by you
  README.md      setup, test and evaluation commands
```

## Steps

- [ ] 1. Write `tasks.json` and check every expected value against the notice text, before any model run.
- [ ] 2. Write `eval.py`. Write tests for the grader and the metrics first (course rule).
- [ ] 3. `ollama pull qwen2.5:3b`
- [ ] 4. Smoke run with only two tasks in `tasks.json`; read the traces.
- [ ] 5. Restore all 20 and run: `cd assignment-3 && python3 eval.py`
- [ ] 6. Read the failed traces. Never change an expected value to make the model pass.
- [ ] 7. Write `summary.md` from the real numbers, then the README and `AI_LOG.md` entry.
- [ ] 8. Commit and tag `part1-ref` (Lecture 1: Part 1 deliverable).

## `tasks.json`

A list of entries like this:

```json
[
  {"id": "T01", "prompt": "What is the deadline for notice N001?", "fixture": [],
   "expected": {"notice_id": "N001", "deadline": "2026-03-01"}}
]
```

Expected values stay in this file and never go into the model prompt.

| Type | Tasks and expected deadline |
|---|---|
| Direct lookup (5) | N001 `2026-03-01`, N002 `2026-04-12`, N008 `2026-08-01`, N037 `2026-06-12`, N044 `2026-03-17` |
| Search by topic, no ID in the prompt (5) | unless payment is received: N009 `2026-09-14`; security certificate renewal: N021 `2026-11-11`; no auto-renew: N031 `2026-11-30`; keep the domain active: N022 `2026-12-01`; security patch: N036 `2026-05-26` |
| Absent deadline (4) | N003, N004, N011, N033: `notice_id` set, `deadline` is `null` |
| Missing notice (2) | N099, N777: both fields `null` |
| Multiple dates (4) | fixtures below |

Each fixture goes in its task as `"fixture": [{"id": "F101", "text": "..."}]`.

| ID | Text | Deadline |
|---|---|---|
| F101 | Published 2026-03-01. Renew fixture-a.com before 2026-03-20. | `2026-03-20` |
| F102 | Renewal for fixture-b.net was due 2026-04-10. Amendment: the deadline is extended to 2026-04-24. | `2026-04-24` |
| F103 | Notice dated 2026-05-02: fixture-c.org was registered on 2025-05-30 and expires on 2026-05-30. | `2026-05-30` |
| F104 | Reminder sent 2026-06-01. Submit the transfer form for fixture-d.io by 2026-06-15; processing begins 2026-06-20. | `2026-06-15` |

## Metrics

| Metric | Calculation |
|---|---|
| pass@3 | tasks with at least one pass / 20 |
| pass^3 | tasks with three passes / 20 |
| Per-trial pass rate | passed trials / 60 |
| p95 time | 57th of the 60 sorted times (nearest rank) |

## Settings

- Temperature 0.7 with seed = trial number (1, 2, 3). Temperature 0 would likely give three identical trials.
- No reply cache, or trials get replayed.
- Cost is notional, from the ledger prices in `loop.py`.

## `eval.py`

Reference (try it yourself first):

```python
import hashlib
import json
import math
import statistics
import sys
import urllib.request
import uuid
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "assignment-2"))
from loop import run_agent
from tools import CORPUS, make_tools

MODEL, MAX_STEPS = "qwen2.5:3b", 5
OPTIONS = {"temperature": 0.7, "num_predict": 256}
PROMPT = """You answer questions about domain notices. Reply with one JSON object only, either
{"type":"tool_call","name":NAME,"arguments":{...}} or
{"type":"final","answer":{"notice_id":ID or null,"deadline":"YYYY-MM-DD" or null}}
Tools:
search_notices {"query": string} - keyword search, returns IDs and titles
get_notice {"notice_id": string} - returns the notice text
list_notices {"limit": integer} - lists IDs and titles
A deadline is the date by which action is required or on which the domain expires.
Dates of past events (suspended, submitted, completed, detected, published) are not deadlines.
A later amendment replaces an earlier deadline. If there is no deadline use null.
If the notice does not exist, use null for both fields."""


def ollama(seed):
    def model(messages):
        chat = [{"role": "system", "content": PROMPT}]
        for m in messages:
            text = m["content"] if isinstance(m["content"], str) else json.dumps(m["content"])
            if m["role"] == "tool":
                chat.append({"role": "user", "content": "Observation: " + text})
            else:
                chat.append({"role": m["role"], "content": text})
        body = {"model": MODEL, "messages": chat, "stream": False, "format": "json",
                "options": {**OPTIONS, "seed": seed}}
        request = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=120) as response:
            data = json.load(response)
        content = data["message"]["content"]
        try:
            reply = json.loads(content)
        except ValueError:
            reply = None
        if not isinstance(reply, dict):
            reply = {"type": "invalid", "raw": content}
        reply.pop("usage", None)  # token counts come from the server only
        if "prompt_eval_count" in data and "eval_count" in data:
            reply["usage"] = {"input_tokens": data["prompt_eval_count"],
                              "output_tokens": data["eval_count"]}
        return reply

    return model


def grade(record, expected):
    if record["status"] != "completed":
        return False, record["status"]
    wrong = [k for k in expected if record["final_answer"][k] != expected[k]]
    return (False, "wrong " + ", ".join(wrong)) if wrong else (True, "ok")


def summarize(rows):
    by_task = {}
    for row in rows:
        by_task.setdefault(row["task_id"], []).append(row["passed"])
    times = sorted(r["wall_clock_ms"] for r in rows)
    costs = [r["cost_usd"] for r in rows if r["cost_usd"] is not None]
    return {
        "pass@3": sum(any(v) for v in by_task.values()) / len(by_task),
        "pass^3": sum(all(v) for v in by_task.values()) / len(by_task),
        "per_trial": sum(r["passed"] for r in rows) / len(rows),
        "failures": Counter(r["reason"] for r in rows if not r["passed"]).most_common(),
        "median_ms": statistics.median(times),
        "p95_ms": times[math.ceil(0.95 * len(times)) - 1],
        "cost_usd": sum(costs) if costs else None,
        "attempts_without_cost": len(rows) - len(costs),
    }


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    # Fails here, before any attempt, if Ollama is down or the model is not pulled.
    with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=10) as response:
        digest = next((m["digest"] for m in json.load(response)["models"] if m["name"] == MODEL), None)
    if digest is None:
        sys.exit(f"Model missing: run `ollama pull {MODEL}`")

    tasks = json.loads(Path("tasks.json").read_text(encoding="utf-8"))
    rows = []
    with open("runs.jsonl", "w", encoding="utf-8") as out:
        for task in tasks:
            for trial in (1, 2, 3):
                record = run_agent(task["prompt"], ollama(trial), make_tools(task["fixture"]), MAX_STEPS)
                passed, reason = grade(record, task["expected"])
                row = {"task_id": task["id"], "run_id": uuid.uuid4().hex, "trial": trial,
                       "passed": passed, "reason": reason, **record}
                out.write(json.dumps(row) + "\n")
                out.flush()
                rows.append(row)
                print(task["id"], trial, reason)

    summary = {**summarize(rows), "model": MODEL, "digest": digest, "options": OPTIONS,
               "seeds": [1, 2, 3], "max_steps": MAX_STEPS, "prompt": PROMPT,
               "corpus_sha256": sha256(CORPUS), "tasks_sha256": sha256("tasks.json")}
    Path("summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
```
