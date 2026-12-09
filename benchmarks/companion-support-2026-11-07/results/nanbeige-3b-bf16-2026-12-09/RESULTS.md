# Nanbeige4.3-3B BF16 — matched follow-up, 2026-12-09

## Result

| Candidate / deployed precision | Custom EQ mean /20 | EQ scored | Retail passed |
| --- | ---: | ---: | ---: |
| Qwen3.5 9B Q4_K_M (historical) | 4.30 | 10/10 | 8/10 |
| Nanbeige4.3-33B IQ2_M (historical) | 5.57 | 10/10 | 8/10 |
| **Nanbeige4.3-3B BF16 (new)** | **3.48** | **10/10** | **10/10** |

**Finding:** the BF16 3B deployment completed all ten retail tasks, but scored
lower on the EQ rubric than either historical candidate. It was **not faster**
in native-token decode: retail median **17.79 tokens/s**, versus the historical
33B IQ2_M's **19.05 tokens/s** and Qwen's **43.03 tokens/s**. These are descriptive
measurements of different deployments, not a controlled architecture ranking.

This is one trial on ten fixed cases per suite, with a custom CLI judge. It does
not establish statistical superiority, general benchmark leadership, safe policy
compliance, or suitability for natural spoken conversation. No new baseline
inference, retry, regrading, speech synthesis or end-to-end voice test occurred.

## Exact artifact and settings

- [Official BF16 GGUF](https://huggingface.co/Nanbeige/Nanbeige4.3-3B-GGUF/blob/fe50591c889c2beeb957f0bc39a9bec23783846f/Nanbeige4.3-3B-BF16.gguf),
  revision `fe50591c889c2beeb957f0bc39a9bec23783846f`.
- `Nanbeige4.3-3B-BF16.gguf`: **8,343,845,472 bytes / 7.77 GiB**;
  verified SHA-256 `dabbb25b4fb947d991e4a2071fe89216ac7784f0bd6f4058ea75ca8874db350b`.
  The name refers to approximately 3B **non-embedding** parameters; the runtime
  reports **4.17B total parameters**, not a 3B-total model. Architecture is
  `nanbeige`, with looped layers; the runtime reports 44 effective layers.
- NVIDIA RTX 4060 Ti 16GB; CUDA llama.cpp **b13019 / 7f6ead10d**
  (`1.1.1-dev`), versus historical b12064 for the 33B model.
- **32,768 context**, one slot, **BF16 weights and F16 K/V cache**, Flash Attention,
  batch/ubatch 128, six CPU threads. Runtime reports **45/45 layers offloaded**.
  It also retains a **973.50 MiB CPU-mapped model buffer**; full layer offload
  is not a claim that every tensor is exclusively GPU-resident.
- Thinking disabled in both server and per-call template settings; no reasoning
  output observed in any of the **139 scored candidate calls**. Tools use XML.
- Same frozen fixtures, same per-stage sampling and limits: EQ dialogue
  temperature 0.7/min_p 0.1; debrief 0.5/0.0; retail 0.5/0.1. Shared
  top_p 0.95, top_k 20, seed 42, presence 0, repeat penalty 1.
- EQ: 12,000-token cap / 600 seconds per call. Retail: 1,024-token cap /
  180 seconds per candidate call, 1,800 seconds per task, 200 steps, no retries.
- Unchanged independent **gpt-6.1-sol / xhigh** rubric judge, customer simulator
  and semantic checks via fresh tool-disabled Codex CLI sessions using the
  existing ChatGPT login. **68 scored CLI calls** (10 EQ + 58 retail). Separate
  transport and model/tool/debrief smoke checks are excluded from scored totals.
  Candidate inference is local; judging/customer simulation is not offline.

The publisher recommends different, thinking-enabled generation budgets for
maximum capability. This test deliberately follows the earlier low-latency
non-thinking deployment profile instead of reproducing publisher benchmarks.

## Observed memory

- **Sampled whole-GPU peak: 12,824 MiB / 12.52 GiB**; free memory at that sample:
  **3,127 MiB / 3.05 GiB**. Resource samples were taken every two seconds; short
  transient peaks between samples cannot be excluded.
- Runtime buffers: **6,980.03 MiB CUDA model**, **5,632.00 MiB CUDA KV cache**,
  **29.75 MiB CUDA compute**, plus the CPU-mapped model buffer above.
  The F16 32K KV cache alone is **5.50 GiB**, so a smaller model does not imply a
  tiny total footprint. Runtime buffer sizes are not the same as driver totals.
- Minimum observed host available RAM: **14.28 GiB**. This is system available
  memory, not a per-process peak-RSS measurement.
- **Residency differs from the old test:** current idle GPU usage was 2 MiB,
  with no STT/embedding models resident. The historical 33B **14,902 MiB** peak
  included those models and used **Q4_0 K/V**, not F16. Do not interpret the
  difference as a controlled measurement of LLM-only VRAM savings or claim
  co-resident speech-stack fit from this run.
- The owned server was stopped after testing; GPU usage returned to **2 MiB**,
  and port 8083 was independently confirmed closed. No production service was
  started, stopped, frozen or reconfigured. Weights remain local, outside Git.

## Timing and coverage

Each value is **p50 / p95** over saved completed calls. Tokens are backend-native,
not equivalent words or characters across models.

| Suite | Candidate calls | First-text observations | First text (s) | Decode (tokens/s) | Full call (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| EQ | 38 | 38 | 0.230 / 0.742 | 18.705 / 19.323 | 69.622 / 79.709 |
| Retail | 101 | 59 | 0.265 / 1.352 | 17.790 / 18.196 | 6.831 / 35.206 |

Retail has **42 tool-only replies** with no first-text observation; missing values
remain null, not zero. All 139 candidate attempts have completed timing records;
there were **zero candidate cap, context, format or terminal controller failures**.
EQ comprises 28 dialogue calls and ten debriefs. No scored case was retried.

First text is client request to first nonempty content chunk, **not first tool
argument, useful phrase, generated audio or heard audio**. Wall time excludes the
customer simulator, tools and judge. Prompt rendering/token counting occurs
before the timer. Cached and fresh prompt counters are preserved; prompt-time
or prefill-rate rankings across the historical runtimes are not controlled.

## What the outcomes mean

- All ten retail trajectories reached `user_stop` and matched expected database
  state. The applicable four semantic assertions across tasks 16, 19 and 21
  passed. Seven tasks have no such assertions; empty checks do not certify
  policy compliance.
- The action diagnostics are not uniformly perfect: tasks 16, 17 and 21 have
  some unmatched reference action checks even though the final reward is one.
  Full diagnostics are retained rather than relabeling 10/10 as perfect behavior.
- The independent EQ assessments repeatedly identify role/perspective confusion,
  unsupported assumptions about motives, and poor response tailoring. These are
  judge assessments, not independently established psychological conclusions.
- Retail outcomes depend on an interactive customer and reference branch;
  historical task 18 was branch-sensitive. Reusing the same simulator model and
  seed does not force identical conversations across candidates or evaluation
  dates. The CLI version also changed. **10/10 is encouraging, not proof that
  the 3B model is generally better than the 33B.**

## Evidence and verification

- [Audited summary and per-metric denominators](summary.json)
- [Independent audit and detailed retail checks](audit.json)
- [Protocol, differences and frozen fixture hashes](protocol.json)
- [BF16 file verification](weights-verification.json)
- [Observed runtime memory buffers](server-observations.json)
- [Two-second resource samples](resources.csv) and [cleanup](cleanup.json)
- [All candidate timing/counter rows and request/stream hashes](candidate-call-metrics.csv)
- [EQ scores](eq10/codex-judge/scores.csv), [transcripts/debriefs](eq10/scenarios/),
  and [blinded judge prompts, schemas and assessments](eq10/codex-judge/scenarios/)
- [Retail outcomes](retail10/outcomes.json), [synthetic inputs/trajectories](retail10/tasks/)
  and [customer/judge provenance](codex-provenance.json)
- [Source implementation hashes](implementation-hashes.json),
  [exported evidence hashes](evidence-sha256.json),
  [historical quality](../../COMPARISON.md) and [historical timing](../../PERFORMANCE.md)

The audit independently recomputed rubric means, checked every scored candidate
request and raw response for mode/budget/usage consistency, validated all 68
structured CLI answers and prompt hashes, and checked their raw events for tool
execution. It verified identical fixtures and identical non-candidate retail
configuration, all task database outcomes, peak memory and owned-server cleanup.
Original raw streams, CLI diagnostics and machine-specific commands stay local;
only synthetic benchmark content and portable evidence are published. No model
weights, actual conversations, recordings, credentials or authentication files
are committed. Original Qwen/33B evidence is unchanged. Public CSVs use LF line endings;
original resource bytes remain local, with both hashes in the audit. Judge
prompts preserve original whitespace so their provenance hashes remain valid.

## Reproduction

Use the prepared original suite environment and frozen vendor revisions described
in the [suite README](../../README.md), not newly downloaded changing fixtures.
Obtain the exact artifact above, verify its hash, and provide b13019 with matching
CUDA libraries. Keep the output root outside Git and never reuse a scored run.
The driver rechecks the full weight hash itself before loading.

```sh
export RUN_ROOT=/path/to/new-empty-run-root
mkdir -p "$RUN_ROOT"
cp fixtures/nanbeige-3b-bf16.json "$RUN_ROOT/weights-verification.json"
CODEX_JUDGE_HOME="$HOME/.codex" /path/to/prepared-suite/.venv/bin/python   run_nanbeige_3b.py   --suite-root /path/to/prepared-suite   --output-root "$RUN_ROOT"   --weights /path/to/Nanbeige4.3-3B-BF16.gguf   --runtime /path/to/llama-b13019   --cuda-lib /path/to/matching-cuda-libraries
```

This is an inference replay, not an instruction to rerun the saved results. The
driver deliberately refuses an existing output `run/`, occupied endpoint or
unexpected GPU residency. It does not silently reduce context or quantize weights.

To audit/export the **already retained** results without any model calls:

```sh
/path/to/prepared-suite/.venv/bin/python publish_nanbeige_3b.py   --run-root /path/to/retained-dated-run
```
