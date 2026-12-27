# Local workflow experiment

This is a small, read-only experiment for deciding whether Agent OS needs workflow coordination. It uses a real evidence snapshot from Civilization OS and one model already installed in local Ollama.

## Run

From the repository root:

```sh
python3 benchmarks/run_ollama.py \
  --model qwen2.5:3b \
  --output reports/esp-wdi-first-run.json
```

Ollama must already be running at `127.0.0.1:11434`, and the selected model must be installed. The runner does not pull models, contact hosted APIs, or use credentials. It writes raw outputs and token/latency measurements to a new file; it refuses to overwrite an earlier run.

## Compared workflows

- **Single:** one direct answer.
- **Independent ensemble:** three separate drafts receive identical task/evidence, then one same-model pass selects or combines them.
- **Coordinated:** same-model checklist, answer draft, and reviewer/finalizer.

Each workflow has the same maximum generated-token allowance (768 by default). Actual input tokens and elapsed time are reported because multi-step workflows repeat context. All conditions use one model, so this experiment isolates workflow shape rather than model diversity. The independent drafts run concurrently; this can affect latency and local resource pressure.

## Case and scoring

The case asks for a short evidence-based audit of Spain indicators. The source artifact declares 2015–2024 coverage, while the included CO2 record is dated 2025; other indicators have different observation years. The rubric is stored in the case file but is not sent to the model.

A first run is only a smoke-sized observation. It is not evidence that one workflow is generally better. For a useful comparison, preserve the raw JSON, repeat with multiple seeds, then have a reviewer score anonymized final answers against the case rubric. Record factual errors and unsupported claims as well as word-limit and citation failures. Do not treat the ensemble's model-as-judge step as independent ground truth.

Quality rubric dimensions: correct years/units, detection of the 2025 coverage mismatch, no invented trend or forecast, valid evidence IDs, no unsupported causality, and <=150 words.

No result is claimed until an actual local run and review are recorded.
