# Voice-agent benchmarks

This repository is the canonical home for local voice-agent LLM selection,
Qwen–Nanbeige comparisons, benchmark fixtures/results, timing evidence and charts.
Custom TTS model training, LoRA, dataset preparation and non-speech/animal-sound
synthesis research live separately in
[ideas/expressive-voice-models](https://github.com/gianpaj/ideas/tree/master/expressive-voice-models).

## Growing whole-task timing chart

![Mean and p95 whole-retail-task duration: all attempts included, pass counts shown.](companion-support-2026-11-07/assets/task-completion-timing.svg)

[Append task rows to CSV and regenerate](companion-support-2026-11-07/task-completion-timing/README.md).
Includes customer-simulator/tool time, excludes grading/audio; not a single-call or success-only metric.

## Nanbeige4.3-3B Q8_0 — 2026-12-10

[Audited 8-bit follow-up versus BF16](companion-support-2026-11-07/results/nanbeige-3b-q8-2026-12-10/RESULTS.md):
**3.75/20 EQ, 8/10 retail, 30.01 retail decode tokens/s median, 9.31 GiB sampled peak.**
Same F16 KV, 32K context and runtime; faster observed decode and lower VRAM, with two retained task failures.

## Nanbeige4.3-3B BF16 — 2026-12-09

[Audited follow-up and complete evidence](companion-support-2026-11-07/results/nanbeige-3b-bf16-2026-12-09/RESULTS.md):
**3.48/20 custom EQ, 10/10 retail, 17.79 retail decode tokens/s median, 12.52 GiB sampled GPU peak.**
Same frozen tests, but newer runtime, F16 KV and no resident speech models; not a controlled VRAM/speed ranking.

## Qwen versus Nanbeige — 2026-11-07

- [Audited quality comparison, failures and matching limits](companion-support-2026-11-07/COMPARISON.md)
- [First-text, prompt/cache, decode and p50/p95 performance](companion-support-2026-11-07/PERFORMANCE.md)
- [Fixtures, runtime settings, evaluator route and replay instructions](companion-support-2026-11-07/README.md)
- [Original benchmark-selection research](../docs/benchmark-selection-2026-11-07.md)
- [Migration source revision and per-file preservation hashes](companion-support-2026-11-07/MIGRATION.json)

![Custom EQ means 4.30 versus 5.57 out of 20; both pass 8 of 10 retail cases.](companion-support-2026-11-07/assets/qwen-nanbeige-comparison.svg)

![First-text latency, server prompt processing, native-token decode and complete-call p50/p95 for Qwen and Nanbeige.](companion-support-2026-11-07/assets/qwen-nanbeige-performance.svg)

These are custom ten-case text pilots, not official scores or audio latency.
Quality, support outcomes and performance are distinct metrics. Missing/capped
calls remain auditable; incompatible cache/tokenizer accounting is not ranked
as matched prefill throughput. Nothing was rerun during the repository move.

The [existing component-performance report](../reports/README.md) covers the
separate STT/TTS/pipeline experiments; it is not relabeled as this LLM pilot.

## Local coding at 128K — 2026-11-27 retrospective

- [Results, lessons and proposed next-run protocol](local-coding-128k-2026-11-27/README.md)
- [Compact audited metrics](local-coding-128k-2026-11-27/results-summary.json)

Thirty fixed Python task attempts across Inkling SQ-10, Qwen3.8 IQ3_XXS and
Inkling SQ-15. Timeout-heavy agent outcomes and a long-context drafting fallback
limit model-quality conclusions; this is not a voice benchmark or official
Aider/Terminal-Bench score. No inference was performed to write this retrospective.

## Reproduce charts without inference

From the repository root, with Matplotlib available:

```sh
python3 benchmarks/companion-support-2026-11-07/plot-comparison.py
python3 benchmarks/companion-support-2026-11-07/performance-evidence.py
python3 benchmarks/companion-support-2026-11-07/plot-performance.py
```

The aggregation script is standard-library only. Its optional archive-export
mode reads saved files; none of these commands runs a model or starts a service.
