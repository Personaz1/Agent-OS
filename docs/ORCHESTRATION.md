# Orchestration milestone

Start dashboard and worker separately:
```sh
python agent_os.py
# second terminal, same venv and AGENT_OS_STATE
python orchestrator.py
```

Jobs are durable, FIFO, atomically claimed in SQLite and reviewed after inference. Owner can cancel queued jobs. Running jobs are not replayed after a stale lease. Worker produces analysis/drafts, not code execution. This is a task ledger, not a DAG or autonomous deployment engine.

Local Ollama is first. Optional Kilo anonymous fallback (kilo-auto/free, no account credentials, 200 requests per rolling hour) precedes optional OpenRouter fallback. Enable Kilo with AGENT_OS_KILO_ENABLE=1 in both processes after reviewing current terms. Only non-confidential owner text is eligible; free endpoints may collect data. OpenRouter fallback only for owner-entered text explicitly marked eligible. Create a dedicated zero-spend key/account configuration, verify current terms, then set AGENT_OS_OPENROUTER_ENABLE=1 and OPENROUTER_API_KEY in the worker environment (and dashboard environment for accurate status). No key in repository. Fixed openrouter/free model, maximum prompt/completion price zero, no paid fallback. The 50/24h and 20/min caps are conservative local rolling limits shared across workers in one state directory, not actual remaining provider quota; other clients can consume quota. Failed calls count. Cooldown after 429/402. Never rotate accounts to circumvent provider quotas.

Sources: https://kilo.ai/docs/gateway/authentication and https://kilo.ai/docs/getting-started/rate-limits-and-costs and https://openrouter.ai/openrouter/free and https://openrouter.ai/docs/api/reference/limits

Client-derived jobs stay local, and all outputs require review. No auto-send. Agent CLI runners remain disabled until sandbox, per-run provider policy and credential isolation are verified. No CLI subprocesses launched in this milestone.

## Test
python -m unittest discover -s tests -v
CI runs offline queue tests and syntax checks. Live credentials, macOS permissions, and provider calls require separate owner-side integration tests.
