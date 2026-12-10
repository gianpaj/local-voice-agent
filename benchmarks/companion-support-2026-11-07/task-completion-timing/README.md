# Appendable retail task-duration results

![Mean and p95 whole-task duration: BF16 167.1/232.5 seconds, Q8_0 145.1/255.9 seconds. All ten attempts per run included; success 10/10 versus 8/10.](../assets/task-completion-timing.svg)

[PNG preview](../assets/task-completion-timing.png) ·
[Appendable task CSV](task-results.csv) · [Generated run-summary CSV](run-summary.csv) ·
[Exact plotted values and metric definitions](../assets/task-completion-timing.json) ·
[Plot/validation script](../plot-task-completion.py)

## What the chart measures

The mean and p95 are calculated over **all ten frozen retail task attempts per
run**, including failed outcomes. These are whole simulated conversation durations,
not single LLM calls and not guaranteed time-to-success. The timer includes local
candidate inference, customer-simulator waits and tools; post-task grading, model
startup, STT/TTS and audio are excluded.

| Run | Mean (seconds) | p95 (seconds) | Attempts | Passed |
| --- | ---: | ---: | ---: | ---: |
| Nanbeige4.3-3B BF16 | 167.07 | 232.53 | 10 | 10 |
| Nanbeige4.3-3B Q8_0 | 145.13 | 255.88 | 10 | 8 |

p95 uses linear interpolation at `0.95 * (n - 1)`, not a confidence interval.
With only ten tasks, it is descriptive, not a reliable production tail estimate.
For Q8_0, task 21 lasted 319.83 seconds versus BF16's 236.75 seconds, driving the
higher p95 despite the lower mean. Interactive histories and simulator waits differ.
Lines connect categorical recorded runs in date/run-ID order; they are not a
continuous model-size axis or proof that quantization caused a timing difference.

The initial dataset contains only these two 3B precision runs. Historical Qwen/33B
rows have not been mixed in or given invented/missing task durations.

## Add the next result

1. Keep the next run's complete synthetic task JSON evidence under `results/`.
   Do not add weights, credentials, actual conversations or recordings.
2. **Append ten rows to `task-results.csv`**, one per task in the unchanged frozen
   retail set. Use one unique `run_id` per trial/configuration; repeats get a new
   ID, not an overwritten row. Include every failed outcome. Do not mix a different
   benchmark or task subset into this CSV.
3. Set `run_date`, model, quantization, runtime, context, KV precision and thinking
   mode consistently within the run. `duration_seconds` is the recorded task
   `duration`, not the sum of LLM calls or an estimated value. `reward` is the
   saved task reward, zero or one; retain the termination reason.
4. Set `source` to the task JSON path **relative to the benchmark directory**,
   and `source_sha256` to the original file's SHA-256. For example:
   `sha256sum benchmarks/companion-support-2026-11-07/results/RUN/retail10/tasks/6.json`.
5. From the repository root, regenerate with Matplotlib installed:

   ```sh
   python3 benchmarks/companion-support-2026-11-07/plot-task-completion.py
   python3 benchmarks/companion-support-2026-11-07/test-task-completion.py
   ```

   This automatically adds the next run to both lines and updates `run-summary.csv`,
   SVG, PNG and JSON. **Do not edit the generated summary or chart points manually.**
6. Inspect the PNG and commit the appended CSV, retained evidence and regenerated
   files to the authorized feature branch. If a new run's long labels collide,
   adjust layout rather than hiding settings or changing the data.

Validation rejects duplicate run/task pairs, incomplete cohorts, invalid durations,
inconsistent run settings and source/hash mismatches. Generation makes no model
calls and never modifies source trajectories. For budget interruptions without a
complete task record, keep that evidence separately and repair the exporter to
represent its true measured duration/censoring; do not silently drop it or invent a
completion duration just to make this ten-row chart validate.

## CSV columns

- `run_id`, `run_date`: unique recorded run/trial identity and ISO date.
- `model`, `quantization`, `runtime`, `context_tokens`, `kv_cache`, `thinking`:
  deployment labels, identical across rows of one run.
- `task_id`: frozen task ID; exactly one row per run/task.
- `duration_seconds`, `reward`, `termination_reason`: retained simulation outcome.
- `source`, `source_sha256`: repository-local provenance for each row.

[BF16 evidence](../results/nanbeige-3b-bf16-2026-12-09/RESULTS.md) ·
[Q8_0 evidence and retained failures](../results/nanbeige-3b-q8-2026-12-10/RESULTS.md)
