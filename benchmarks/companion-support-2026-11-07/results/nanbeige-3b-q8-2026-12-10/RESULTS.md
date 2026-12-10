# Nanbeige4.3-3B Q8_0 — follow-up, 2026-12-10

## Result versus the same model at BF16

| Metric | Q8_0 weights (new) | BF16 weights (previous) |
| --- | ---: | ---: |
| Custom EQ rubric mean /20 | **3.75** | 3.48 |
| EQ scenarios graded | 10/10 | 10/10 |
| Retail tasks passed | **8/10** | 10/10 |
| EQ median decode, native tokens/s | **33.00** | 18.71 |
| Retail median decode, native tokens/s | **30.01** | 17.79 |
| Sampled whole-GPU peak | **9,538 MiB / 9.31 GiB** | 12,824 MiB / 12.52 GiB |
| File size | **4.13 GiB** | 7.77 GiB |

**Observed tradeoff:** Q8_0 decoded about **1.76× faster in EQ** and **1.69× faster
in retail**, with **3.21 GiB less sampled peak VRAM**, while passing two fewer
retail tasks in this single trial. The small EQ-score increase is not evidence
that quantization improves quality. The retail failures below also need nuanced
interpretation; the test does not isolate a causal quantization effect on quality.

This is the same custom ten-case-per-suite text pilot, not an official leaderboard
score, repeated-trial quality study, fixed-input speed test or audio-latency test.
No old case was regenerated, retried or regraded for this follow-up.

## Exact selected artifact

[Official Nanbeige4.3-3B-Q8_0.gguf](https://huggingface.co/Nanbeige/Nanbeige4.3-3B-GGUF/blob/fe50591c889c2beeb957f0bc39a9bec23783846f/Nanbeige4.3-3B-Q8_0.gguf)
from `Nanbeige/Nanbeige4.3-3B-GGUF`, revision
`fe50591c889c2beeb957f0bc39a9bec23783846f` — the **same repository revision** used
for the official BF16 artifact, not a community-modified model.

- Size **4,434,786,912 bytes / 4.13 GiB**.
- SHA-256 verified before loading:
  `ce7e36fe9782fbe45d960d3dcca0fce46026b7cffdc7c209ddb8b10b75aad097`.
- Runtime confirmed **156 Q8_0 tensors**, `nanbeige` architecture and
  **45/45 layers offloaded**. The model has approximately 3B non-embedding / 4.17B
  total parameters; its runtime has looped/effective layers.

## What was held constant against BF16

The only candidate deployment changes were the **weight file and model alias**.
The saved server argument vectors match after excluding those two fields.
The audit also compared **all ten first EQ request payloads**: they are identical
apart from the alias. This is stronger matching than the historical 3B–33B
comparison, but subsequent histories and retail conversations still diverge.

- Same RTX 4060 Ti 16GB and llama.cpp **b13019 / 7f6ead10d**, matching CUDA libs.
- Same **32,768 context**, one slot, **F16 K/V cache**, Flash Attention,
  batch/ubatch 128, six CPU threads and no context shifting.
- **Only weights are 8-bit. KV remains 16-bit.** We did not also switch to
  Q8 K/V, because that would change a second setting relative to BF16.
- Same non-thinking mode and XML tool format, both server/per-request controls.
- Same byte-identical frozen EQ and English retail fixtures, sampling and seeds.
  EQ dialogue temperature 0.7/min_p 0.1; debrief 0.5/0.0; retail 0.5/0.1;
  top_p 0.95, top_k 20, seed 42, presence 0, repeat penalty 1.
- Same caps and deadlines: EQ 12,000 tokens / 600 seconds per call; retail
  1,024 tokens / 180 seconds per candidate call, 1,800 seconds per task, 200 steps.
- Same independent **gpt-6.1-sol / xhigh** CLI rubric judge, customer simulator
  and semantic checks via the existing ChatGPT login; fresh tool-disabled
  structured sessions. No separate API-key fallback or paid API setup.
- Same **2 MiB idle GPU baseline**, no resident STT/embedding models and no
  production-service changes. This residency matches BF16, not the old 33B test.

## Timing and prompt-processing evidence

Values are **p50 / p95** over saved completed calls. Native token rates are not
words/s or audible response rates.

| Q8_0 suite | Calls | First-text n | First text (s) | Server prompt processing (s) | Decode (tokens/s) | Full call (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EQ | 38 | 38 | 0.154 / 0.632 | 0.131 / 0.396 | 32.998 / 34.888 | 36.170 / 45.463 |
| Retail | 110 | 61 | 0.194 / 1.223 | 0.061 / 0.880 | 30.009 / 31.311 | 4.238 / 23.011 |

For orientation, BF16 median prompt processing was **0.198s EQ / 0.079s retail**;
first text **0.230s / 0.265s**; full candidate call **69.622s / 6.831s**.

- There are **148 candidate calls**, all with completed timing records, and
  **70 scored CLI calls** (10 EQ + 60 retail). Separate smoke/preflight calls
  are excluded. There were **zero candidate cap/context/format failures**,
  no scored retries and no terminal controller error.
- EQ has 28 dialogue calls plus ten debriefs. Retail has **49 tool-only calls**;
  their missing first-text observations stay null, not zero. BF16 retail had
  101 candidate calls, illustrating that the conversations are not fixed replay.
- First text means request to first nonempty content chunk, not first tool
  argument, useful phrase or heard audio. Full-call wall time excludes customer
  simulation, judging, tools, STT and TTS. Prompt rendering/counting is outside
  the timer. Response lengths differ, so wall-time differences are not pure speed.
- Actual total/cached/fresh input counters are preserved and reconciled per call.
  **Prompt processing is cache-affected**, not controlled full-prompt prefill.
  Identical initial requests do not make all subsequent histories identical.
  These are observed workload timings, not a claim that every matched input
  would receive exactly this speedup.

## Memory and cleanup

- Sampled peak **9,538 MiB / 9.31 GiB**, leaving **6,413 MiB / 6.26 GiB** free
  at that sample. Sampling interval: two seconds; short unobserved peaks remain
  possible. Minimum observed host available RAM: **14.41 GiB**, not process RSS.
- Runtime buffers: **3,708.39 MiB CUDA model**, **5,632.00 MiB CUDA KV**,
  **29.75 MiB CUDA compute**, plus **517.17 MiB CPU-mapped model buffer**.
  Full layer offload does not mean every tensor is exclusively GPU-resident.
- F16 KV still occupies **5.50 GiB**, unchanged from BF16. Quantizing only the
  weights therefore does not halve the total VRAM requirement.
- Compared with BF16, the sampled whole-GPU peak fell **3,286 MiB / 3.21 GiB**.
  Both runs had the same near-empty GPU baseline; neither demonstrates fit with
  a simultaneously loaded speech stack.
- The owned inference server was stopped, port 8083 independently confirmed
  closed and GPU usage returned to **2 MiB**. Model files remain local; no
  weights are committed or production services reconfigured.

## Retained retail failures and interpretation

**Task 14: database/reference-branch mismatch.** The reference returns only the
mechanical keyboard from the first order, plus the gaming mouse from the second.
In the actual Q8_0 conversation, the customer explicitly requested returning
*everything* from delivered orders. Q8_0 returned all four items in the first
order, plus the mouse; this differs from the frozen expected database state.
The upstream zero is retained. The broader customer request makes this
branch-sensitive, not clean evidence of an 8-bit model defect.

**Task 19: missed cheapest variant / failed semantic assertion.** The model
selected a pet bed priced at **$184.25** instead of the available **$180.93**
variant, and reported total exchange savings of **$38.32** instead of **$41.64**.
The independent semantic check failed that savings assertion; the **$54.04**
water-bottle-refund assertion passed, and the task's database check passed.
An exchange tool call was also rejected after the return changed order status;
that behavior occurred in BF16 too and is not the scored reason for the Q8_0 zero.

The other eight tasks passed. Four semantic assertions applied across tasks 16,
19 and 21: **three passed, one failed**. Empty assertion lists on other tasks do
not certify policy compliance; action diagnostics and complete synthetic
trajectories are retained. The EQ score changed only **+0.27/20** on a single
judge/subset; do not conclude that Q8 is more emotionally capable than BF16.

## Evidence and reproduction

- [Summary and per-metric distributions](summary.json), [independent audit](audit.json)
- [Exact protocol and deliberate differences](protocol.json), [weight verification](weights-verification.json)
- [All candidate timing/cache/usage rows with source hashes](candidate-call-metrics.csv)
- [Two-second resource samples](resources.csv), [runtime buffers](server-observations.json), [cleanup](cleanup.json)
- [EQ scores](eq10/codex-judge/scores.csv), [transcripts/debriefs](eq10/scenarios/),
  [blinded judge prompts, schemas and assessments](eq10/codex-judge/scenarios/)
- [Retail inputs/trajectories](retail10/tasks/), [outcomes and checks](retail10/outcomes.json)
- [CLI judge/customer provenance](codex-provenance.json), [implementation hashes](implementation-hashes.json),
  [exported evidence hashes](evidence-sha256.json)
- [BF16 report](../nanbeige-3b-bf16-2026-12-09/RESULTS.md),
  [historical Qwen/33B comparison](../../COMPARISON.md)

The audit recomputed scores, validated all 70 CLI answers and prompt hashes,
checked raw no-tool events, verified every candidate request/stream and budget,
matched deployment controls and initial EQ payloads against BF16, and checked all
retail rewards and failure components. Original BF16/33B evidence is unchanged.
Raw streams, CLI diagnostics and absolute machine paths stay local. Public
content is synthetic benchmark evidence, not actual user conversations. CSVs
are LF-normalized with original/published hashes; judge prompt bytes stay intact.

Use the prepared original suite environment and frozen vendor revisions in the
[suite README](../../README.md). Provide the exact Q8_0 file and b13019 runtime.
The inference driver rechecks its full hash and refuses existing output runs.

```sh
export RUN_ROOT=/path/to/new-empty-q8-run
mkdir -p "$RUN_ROOT"
cp fixtures/nanbeige-3b-q8.json "$RUN_ROOT/weights-verification.json"
CODEX_JUDGE_HOME="$HOME/.codex" /path/to/prepared-suite/.venv/bin/python \
  run_nanbeige_3b_q8.py \
  --suite-root /path/to/prepared-suite \
  --output-root "$RUN_ROOT" \
  --weights /path/to/Nanbeige4.3-3B-Q8_0.gguf \
  --runtime /path/to/llama-b13019 \
  --cuda-lib /path/to/matching-cuda-libraries
```

Audit/export already retained results without new model calls, with the BF16
local archive retained alongside the Q8 dated archive for paired-control checks:

```sh
/path/to/prepared-suite/.venv/bin/python publish_nanbeige_3b_q8.py \
  --run-root /path/to/retained-q8-dated-run
```
