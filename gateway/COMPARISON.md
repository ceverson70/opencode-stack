# Model evidence and cost

Checked December 14, 2026. The supplied [EnMaaS pricing table](enmaas-pricing.csv) records company input and output rates by exact EnMaaS model ID and provider. Separately billed cache rates and invoice reconciliation are pending. Vendor list prices are shown in the public benchmark table below. GLM 5.3, Muse Spark Open, and Inkling 2 Small are listed as free candidates. The DeepSeek exclusion applies even though the pricing table lists it as free. All candidates below are research-only. The benchmarks use the named variant and the listed evaluator. Exact deployment IDs and compatibility require provider verification before activation.

| Public candidate and reasoning | Evaluation and scope | Public input / cache read / cache write / output, USD per million tokens | Actual provider rate | Company marginal rate |
| --- | --- | --- | --- | --- |
| Anthropic Claude Opus 5.5, Max with default fallback | Intelligence Index 59. Terminal-Bench 4.0 59.6% in the release analysis. Coding Agent Index 58 with **Claude Code**, according to the documented API example. The Anthropic provider table shows 1M context, 374.03 s first answer token and 0% observed error rate for this variant. | 4 / 0.20 / 5 (five-minute TTL) / 20 | Unknown | Unknown |
| OpenAI GPT-6 Astra, Max | Intelligence Index 57 and 45 output tokens/s in the public API comparison. Terminal-Bench comparison in the Opus release analysis uses **Xhigh**, so that value is unavailable for the Max row. Harness-specific coding, context, tool calling and provider availability still need confirmation for the exact deployment. | 10 / unknown / unknown / 50 | Unknown | Unknown |
| Google Gemini 3.8 Flash, High | Intelligence Index 31 and 111 output tokens/s in the public API comparison. Harness-specific coding, context, tool calling and provider availability still need confirmation for the exact deployment. | 0.75 / unknown / unknown / 3.75 | Unknown | Unknown |

Sources [Artificial Analysis API comparison](https://artificialanalysis.ai/data-api), [Opus 5.5 release assessment](https://artificialanalysis.ai/articles/claude-opus-5-5), [Anthropic endpoint measurements](https://artificialanalysis.ai/providers/anthropic), [Coding Agent Index API example](https://artificialanalysis.ai/data-api/docs/reference).

## Current-generation EnMaaS shortlist

The price snapshot supplied for EnMaaS lists the following general-use candidates. Vendor releases and published capabilities were checked December 14, 2026. Listing an ID does not establish account access, compatibility, or authorization to enable a billable route.

| Provider | EnMaaS models and company input/output rates per million tokens | Public catalog update |
| --- | --- | --- |
| OpenAI | `gpt-6-luna` $0.08/$0.40, `gpt-6.1-terra` $0.80/$4, `gpt-6.2-sol` $1.60/$8, `gpt-6.2-astra` $6.40/$32 | OpenAI released GPT-6.3 Astra on December 11. It is absent from the supplied EnMaaS list. [OpenAI model release notes](https://help.openai.com/en/articles/9624314-model-release-notes) |
| Anthropic | `claude-haiku-5-5` $0.09/$0.45, `claude-sonnet-5-5` $1.80/$9, `claude-opus-5-5` $3.60/$18, `claude-fable-5-1` $9/$45 | Fable 5.2 is the current Fable public release. It is absent from the supplied EnMaaS list. [Anthropic model catalog](https://platform.claude.com/docs/en/models/overview) |
| Google | `gemini-3.8-flash` $0.585/$2.925, `gemini-4-hydrogen` $1.17/$5.85, `gemini-4-neon` $2.34/$11.70, `gemini-4-carbon` $3.12/$15.60, `gemini-4-argon` $3.12/$15.60 | Flash is half Hydrogen's price on each supplied metric. Neon, Carbon, Hydrogen and Argon are distinct catalog entries. The Flash-Lite rolling alias needs an exact resolved version and rates before comparison. [Google model catalog](https://docs.cloud.google.com/gemini/platform/models/google-models) |
| Hosted | `rits/zai-org/glm-5-3`, `rits/meta-models/Muse-Spark-Open-816B-A42B-NVFP4`, `rits/thinkingmachines/Inkling-2-Small`, each listed at $0/$0 | Confirm text/tool behavior and reasoning output on EnMaaS. Inkling 2 Mini is a distinct public offering absent from the supplied list. DeepSeek is blocked. [Meta model card](https://huggingface.co/meta-models/Muse-Spark-Open-816B-A42B-NVFP4), [Thinking Machines catalog](https://thinkingmachines.ai/inkling/) |

### Security and review entries

| EnMaaS ID | Company input/output rates per million tokens | Assessment |
| --- | --- | --- |
| `gpt-daybreak-blue-latest` | $4/$24 | OpenAI labels the rolling alias deprecated and names GPT-5.6 Sol in its alias reference. Keep the listing for defensive review research and verify any EnMaaS-specific mapping separately. [OpenAI alias reference](https://developers.openai.com/api/docs/models/gpt-daybreak-blue-latest) |
| `gpt-daybreak-red-latest` | $10/$60 | OpenAI labels the rolling alias deprecated and names GPT-5.6 Cyber. Its EnMaaS listing may overlap with the explicit Cyber entry. [OpenAI alias reference](https://developers.openai.com/api/docs/models/gpt-daybreak-red-latest) |
| `gpt-5.6-cyber` | $10/$60 | OpenAI documents it as a restricted model. The newer GPT-6 Cyber also requires specific approval and is absent from the supplied EnMaaS list. [GPT-5.6 Cyber](https://developers.openai.com/api/docs/models/gpt-5.6-cyber), [GPT-6 Cyber](https://developers.openai.com/api/docs/models/gpt-6-cyber) |
| `codex-auto-review` | $4/$24 | Codex Auto-review evaluates proposed agent actions. The EnMaaS rate does not establish an OpenCode-compatible approval integration. [OpenAI Auto-review](https://openai.com/safety-alignment/auto-review/) |

Other vendor catalog entries absent from the supplied EnMaaS list include Claude Mythos 5.2 and Google's designated cyber variants of Gemini 4 Argon, Carbon, Neon, and 3.8 Flash. Anthropic also lists separate verification for advanced security capabilities on Sonnet 5.5 and Opus 5.5. Track those as public lineup differences. [Anthropic security model information](https://www.anthropic.com/claude/mythos), [Google model lifecycle](https://docs.cloud.google.com/gemini/platform/models/model-versions)

For one published cost-quality comparison, GPT-6.2 Sol at xhigh scored 50 at $0.90 per task and GPT-6.2 Astra at max scored 53 at $5.12, both in Codex. In Claude Code, Sonnet 5.5 at max with default fallback scored 56 at $11.40, and Opus 5.5 at max with default fallback scored 58 at $12.61. Differences in harness and reasoning setting matter. These are benchmark-run costs. [Artificial Analysis Coding Agent Index comparison](https://artificialanalysis.ai/agents/coding-agents/comparisons/claude-code-vs-codex/)

For completeness, OpenAI's media catalog also includes newer GPT-Image-2.6 Sunburst, GPT-Image-2.6 Flare, and GPT-Live-1.1. The supplied EnMaaS media rows include GPT-Image-2.5 Sunburst and GPT-Realtime-2.1. These have distinct API and billing requirements outside the coding alias. [OpenAI model catalog](https://developers.openai.com/api/docs/models)

## Local decision-model comparison

The test Mac has an Apple M2 Pro and 32 GB of unified memory. Screened candidates across the open-weight decision-model benchmarks, with priority on compact artifacts, Apache-2.0 or MIT licensing, native typed decisions, and a usable Apple Silicon runtime. Candidate download sizes exclude working buffers and context memory. [Ollaya comparison](https://bench.ollaya.dev/), [independent Apple Silicon benchmark](https://blog.mornati.net/system-one-benchmark/)

| First-round candidate | Published download | Reason to test |
| --- | ---: | --- |
| Ollama `strands-decider:2b-mxfp8` | 2.0 GB | Best first balance of small size and relevant evidence. LiteLLM reported 69/80 for a Strands 2B model on its October tier test. Ollama packages the v1-2610 checkpoint, which should be evaluated independently of any newer Strands revision. [LiteLLM decision benchmark](https://docs.litellm.ai/docs/decisions/benchmark), [Ollama checkpoint and formats](https://ollama.com/library/strands-decider:2b) |
| Ollama `kev:0.8b-q8_0` | 812 MB | Small Apache-2.0 model with an FP32 decision head in this quantized build. A useful test of how much accuracy can be retained below 1 GB. [Ollama Kev](https://ollama.com/library/kev:0.8b-q8_0) |
| Ollama `pplx-decider-flash:4b-mxfp8` | 5.6 GB | Stronger comparison candidate with a published MLX build. The Ollama artifact has its own digest and must not be scored under another Flash revision's published result. [Ollama Flash tags](https://ollama.com/library/pplx-decider-flash/tags), [benchmark comparison](https://ollaya.dev/docs/faq) |
| Ollaya `d3:nano` | 8.2 GB observed peak RSS on the publisher's benchmark host | Another 2B Apache-2.0 model with competitive public results, worth testing if the Ollama round leaves room for improvement. The benchmark's hardware and runtime differ from this Mac. [Ollaya Nano results](https://bench.ollaya.dev/models/d3%3Anano) |

Measured locally using LiteLLM's September 18 archive. The English encoder and Vega took the original rendered System One requests. DeBERTa used the same rendered states and treated each original tier description as a separate entailment hypothesis, trimming old context from the left when the 512-token window was exceeded. Managed execution could not access Metal, so these are CPU runs. LiteLLM's heuristic saw each case's authored current ask, matching its plain-prompt interface.

| Classifier | Correct / 80 | Under | Over | Median | p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| D3 9B NVFP4 | 75 | 3 | 2 | 1,065 ms | 4.75 s |
| Kev 4B Q4_K_M | 71 | 9 | 0 | 478 ms | 2.79 s |
| AutoTrust JEV 9B NVFP4 | 70 | 8 | 2 | 792 ms | 4.03 s |
| Perplexity Decider Flash 4B NVFP4 | 69 | 10 | 1 | 609 ms | 2.77 s |
| Strands Decider 2B MXFP8 | 68 | 5 | 7 | 254 ms | 1.35 s |
| Perplexity Decider Flash 4B MXFP8 | 68 | 11 | 1 | 716 ms | 3.44 s |
| Strands Decider 2B NVFP4 | 67 | 5 | 8 | 186 ms | 0.91 s |
| Kev 9B Q4_K_M | 66 | 14 | 0 | 833 ms | 4.93 s |
| Plumb 4B v5 Q4_K_M | 63 | 17 | 0 | 607 ms | 2.80 s |
| Kev 0.8B Q8_0 | 57 | 14 | 9 | 95 ms | 0.61 s |
| DeBERTa v3 base NLI | 50 | 20 | 10 | 507 ms | 4.91 s |
| Laya English | 39 | 18 | 23 | 283 ms | 572 ms |
| Vega | 23 | 1 | 56 | 713 ms | 2.85 s |
| LiteLLM heuristic | 25 | 54 | 1 | 0.155 ms | 2.63 ms |

Vega's accuracy uses its tentative top choice. It abstained in every case. DeBERTa improved agreement with the authored tier, with more under-routing than English Laya. [DeBERTa model card](https://huggingface.co/MoritzLaurer/deberta-v3-base-zeroshot-v2.0)

All ten Ollama builds completed the replay with no abstentions or unclassified cases. D3 under-routed one of 20 `COMPLEX` cases and none of 20 `REASONING` cases. AutoTrust under-routed four `COMPLEX` cases and no `REASONING` cases. Kev 4B under-routed three `COMPLEX` and four `REASONING` cases. Plumb under-routed 11 `COMPLEX` and three `REASONING` cases. Both Strands builds under-routed five `REASONING` cases and no `COMPLEX` cases.

The ten-build report is `runtime/replay-4bit-test-without-winnow.Npe6l3v8/results/summary.json`. Plumb used the publisher's GGUF through the local chat endpoint with single-token log probabilities. Its earlier run had the same classifications and a 582 ms median. Winnow's result is pending. [Plumb GGUF model card](https://huggingface.co/crh225/plumb-4b-GGUF)

An offline ensemble replay gave one vote each to the fastest measured build from four distinct model families. Kev 0.8B Q8, Strands 2B NVFP4, Laya English, and DeBERTa v3 base NLI scored 66/80 when ties favored the higher tier, with five under-routes, nine over-routes, and 16/20 `REASONING` cases correct. Ties occurred on eight cases. Favoring the lower tier scored 63/80 with 11 under-routes and six over-routes. Summing the saved per-case times estimates a sequential median of 1.08 s and p95 of 6.94 s, before model switching. This replay used completed predictions and did not measure live ensemble latency.

| Task | Uncached input | Cache reads | Separately billed cache writes | Output | Opus public-price estimate |
| --- | ---: | ---: | ---: | ---: | ---: |
| Repo debugging | 30,000 | 100,000 | 20,000 | 5,000 | $0.340 |
| Feature implementation | 45,000 | 160,000 | 35,000 | 12,000 | $0.627 |
| Long-context work | 100,000 | 400,000 | 80,000 | 15,000 | $1.180 |
| High-risk review | 60,000 | 180,000 | 40,000 | 12,000 | $0.716 |

These amounts model aggregate tokens across turns. The four buckets are billed separately. Other prices remain unknown where a selected mix involves an unverified rate. The benchmark cost per task uses the evaluator’s own workload and cache profile. For repo debugging and feature work, use exact-variant execution benchmarks with streaming tool-call verification. For long-context work, use the deployed input ceiling and long-context retrieval evidence. For high-risk review, require correctness evidence from the review workload and a human acceptance decision. Provider-specific latency and error rates can distinguish candidates that meet those requirements.

## EnMaaS free coding routes

| Artificial Analysis benchmark | GLM-5.3 Max | Inkling 2 Small | Muse Spark Open Xhigh |
| --- | ---: | ---: | ---: |
| Terminal-Bench 4.1 | 40.9% | 13.6% | 8.1% |
| Terminal-Bench 4.0 | 41.9% | 13.1% | 8.1% |
| Terminal-Bench 2.1 | 83.9% | 81.3% | 76.4% |
| FrontierCode-AA 2.0 | 21.6% | 25.4% | 7.6% |
| FrontierCode 1.1 | 40.1% | Unavailable | 27.6% |
| SciCode | 59.0% | 52.3% | 58.4% |

GLM-5.3 leads the terminal benchmarks and Inkling 2 Small leads FrontierCode-AA 2.0. The initial free routing tiers use Muse Spark Open for routine requests, Inkling 2 Small for complex requests, and GLM-5.3 for critical requests. The published models' providers, quantization, and effort settings have not been matched to the EnMaaS deployments. The scores are model-level evaluations. A shared Coding Agent Index harness result for all three was unavailable. All three EnMaaS deployments passed a synthetic streaming tool-call check. [GLM-5.3](https://artificialanalysis.ai/models/glm-5-3) · [Inkling 2 Small](https://artificialanalysis.ai/models/inkling-2-small) · [Muse Spark Open](https://artificialanalysis.ai/models/muse-spark-open)

## Coding benchmarks for the 16 EnMaaS deployments

The shared mean weights Terminal-Bench 4.1 and FrontierCode-AA 2.0 equally. Those two cover 15 of the 16 deployments and give terminal workflows and repository implementation one vote each. The available mean uses the observed scores among the six columns and has different coverage by model. An em dash marks missing evidence. Neither mean is an Artificial Analysis index score. These are model-level evaluations at the published settings. EnMaaS performance, quantization, reasoning defaults, and exact benchmark harness parity have not been established.

🟢 Free · 🔵 Paid at EnMaaS company rates.

| Model | Published effort | Terminal-Bench 4.1 | Terminal-Bench 4.0 | Terminal-Bench 2.1 | FrontierCode-AA 2.0 | FrontierCode 1.1 | SciCode | Shared mean | Available mean (tests) | EnMaaS input / output ($ per 1M tokens) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 🔵 [GPT‑6.2 Astra](https://artificialanalysis.ai/models/gpt-6-2-astra) | Max | 64.6% | 64.1% | — | 45.4% | — | — | 55.0% | 58.0% (3) | $6.4 / $32 |
| 🔵 [Gemini 4 Neon](https://artificialanalysis.ai/models/gemini-4-neon) | Xhigh | 65.2% | 63.6% | — | 44.4% | — | — | 54.8% | 57.7% (3) | $2.34 / $11.7 |
| 🔵 [Claude Sonnet 5.5](https://artificialanalysis.ai/models/claude-sonnet-5-5) | Max, default fallback | 65.2% | 63.6% | — | 41.9% | 45.8% | 61.0% | 53.6% | 55.5% (5) | $1.8 / $9 |
| 🔵 [Gemini 4 Carbon](https://artificialanalysis.ai/models/gemini-4-carbon) | High | 66.2% | 65.2% | — | 40.6% | — | — | 53.4% | 57.3% (3) | $3.12 / $15.6 |
| 🔵 [Claude Opus 5.5](https://artificialanalysis.ai/models/claude-opus-5-5) | Max, default fallback | 59.1% | 59.6% | — | 46.9% | 52.2% | 66.9% | 53.0% | 56.9% (5) | $3.6 / $18 |
| 🔵 [GPT‑6.2 Sol](https://artificialanalysis.ai/models/gpt-6-2-sol) | Max | 60.1% | 60.1% | — | 44.4% | — | — | 52.3% | 54.9% (3) | $1.6 / $8 |
| 🔵 [GPT‑6.1 Terra](https://artificialanalysis.ai/models/gpt-6-1-terra) | Max | 56.6% | 55.6% | — | 42.1% | 36.0% | 55.1% | 49.4% | 49.1% (5) | $0.8 / $4 |
| 🔵 [Gemini 4 Hydrogen](https://artificialanalysis.ai/models/gemini-4-hydrogen) | Xhigh | 55.1% | 53.5% | — | 39.0% | — | — | 47.1% | 49.2% (3) | $1.17 / $5.85 |
| 🔵 [Gemini 4 Argon](https://artificialanalysis.ai/models/gemini-4-argon) | High | 58.1% | 57.1% | — | 25.7% | 43.5% | 61.8% | 41.9% | 49.2% (5) | $3.12 / $15.6 |
| 🔵 [Claude Haiku 5.5](https://artificialanalysis.ai/models/claude-haiku-5-5) | Max | 33.3% | 32.8% | — | 34.9% | 41.8% | 55.0% | 34.1% | 39.6% (5) | $0.09 / $0.45 |
| 🟢 [GLM‑5.3](https://artificialanalysis.ai/models/glm-5-3) | Max | 40.9% | 41.9% | 83.9% | 21.6% | 40.1% | 59.0% | 31.3% | 47.9% (6) | $0 / $0 |
| 🟢 [Inkling 2 Small](https://artificialanalysis.ai/models/inkling-2-small) | Published setting | 13.6% | 13.1% | 81.3% | 25.4% | — | 52.3% | 19.5% | 37.1% (5) | $0 / $0 |
| 🔵 [GPT‑6 Luna](https://artificialanalysis.ai/models/gpt-6-luna) | Max | 12.6% | 12.6% | — | 25.2% | 41.9% | 54.6% | 18.9% | 29.4% (5) | $0.08 / $0.4 |
| 🔵 [Gemini 3.8 Flash](https://artificialanalysis.ai/models/gemini-3-8-flash) | High | 18.2% | 19.7% | 87.6% | 18.7% | 36.4% | 56.6% | 18.5% | 39.5% (6) | $0.585 / $2.925 |
| 🟢 [Muse Spark Open](https://artificialanalysis.ai/models/muse-spark-open) | Xhigh | 8.1% | 8.1% | 76.4% | 7.6% | 27.6% | 58.4% | 7.9% | 31.0% (6) | $0 / $0 |
| 🔵 Codex Auto Review | — | — | — | — | — | — | — | — | — | $4 / $24 |

GPT-6.2 Astra leads the shared mean. Gemini 4 Carbon leads Terminal-Bench 4.1, and Claude Opus 5.5 leads FrontierCode-AA 2.0. Among the free models, GLM-5.3 leads the shared mean and Inkling 2 Small leads FrontierCode-AA 2.0. No matching Artificial Analysis coding score was found for the EnMaaS Codex Auto Review alias. This comparison leaves the existing routing configuration and paid model status unchanged. [Artificial Analysis evaluation methodology](https://artificialanalysis.ai/methodology)

## Engineering work beyond implementation

| Workflow | What to test | Public evidence |
| --- | --- | --- |
| Scoping and architecture | Identify requirements, dependency constraints, trade-offs, acceptance criteria, and rollout order from a repo and issue brief. | AA-Briefcase v1.1 is a proxy for producing plans and deliverables from supporting materials. Use a repo-specific fixture for architecture quality. |
| Repo and sprint orientation | Recover decisions and relevant source locations across long conversations, docs, code, and test logs. | AA-LCR v1.1 measures reasoning over long inputs. Check handoff completeness with a sprint fixture. |
| Test design and release planning | Select regression cases, identify coverage gaps, and write rollout, verification, and rollback steps. | Score engineering fixtures against known failure modes and acceptance criteria. |
| Tool workflows and coordination | Find the relevant Jira issue or documentation, sequence tool calls, and complete the requested updates within permissions. | AutomationBench-AA benchmarks simulated SaaS workflows. OpenCode MCP tests verify real integration behavior. |
| Independent review and release sign-off | Catch seeded regressions, cite evidence, and flag missing information before release. | AA-Omniscience adds a narrow factual-calibration signal. Score review using seeded engineering defects and a false-positive budget. |
| Documentation and handoff | Produce an ADR, release note, or sprint checkpoint with accurate decisions, test results, and remaining work. | AA-Briefcase covers artifact-backed deliverables. A sprint fixture checks whether the output supports the next session. |

Scores below use the same published model settings as the coding table. The reports for these settings had no score where a cell shows an em dash. Each benchmark answers a different question. There is no aggregate across these columns. [AA-Briefcase](https://artificialanalysis.ai/evaluations/aa-briefcase) · [AA-LCR](https://artificialanalysis.ai/evaluations/artificial-analysis-long-context-reasoning) · [AutomationBench-AA](https://artificialanalysis.ai/evaluations/automationbench-aa) · [AA-Omniscience](https://artificialanalysis.ai/evaluations/omniscience)

🟢 Free · 🔵 Paid at EnMaaS company rates.

| Model | Published effort | Briefcase Elo | Long-context reasoning | SaaS workflows | Factual accuracy | Non-hallucination rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 🔵 [GPT‑6.2 Astra](https://artificialanalysis.ai/models/gpt-6-2-astra) | Max | 1637 | — | 77.2% | 68.57% | 40.93% |
| 🔵 [Gemini 4 Neon](https://artificialanalysis.ai/models/gemini-4-neon) | Xhigh | 1692 | — | 79.3% | 60.47% | 85.58% |
| 🔵 [Claude Sonnet 5.5](https://artificialanalysis.ai/models/claude-sonnet-5-5) | Max, default fallback | 1805 | 82.7% | 71.8% | 51.47% | 56.73% |
| 🔵 [Gemini 4 Carbon](https://artificialanalysis.ai/models/gemini-4-carbon) | High | 1611 | — | 77.8% | 58.27% | 88.58% |
| 🔵 [Claude Opus 5.5](https://artificialanalysis.ai/models/claude-opus-5-5) | Max, default fallback | 1790 | 84.7% | 69.5% | 65.50% | 49.66% |
| 🔵 [GPT‑6.2 Sol](https://artificialanalysis.ai/models/gpt-6-2-sol) | Max | 1607 | — | 71.3% | 61.63% | 44.57% |
| 🔵 [GPT‑6.1 Terra](https://artificialanalysis.ai/models/gpt-6-1-terra) | Max | 1396 | 82.7% | 60.2% | 47.63% | 65.50% |
| 🔵 [Gemini 4 Hydrogen](https://artificialanalysis.ai/models/gemini-4-hydrogen) | Xhigh | 1562 | — | 76.1% | 50.47% | 91.52% |
| 🔵 [Gemini 4 Argon](https://artificialanalysis.ai/models/gemini-4-argon) | High | 1481 | 79.7% | 77.5% | 48.30% | 95.74% |
| 🔵 [Claude Haiku 5.5](https://artificialanalysis.ai/models/claude-haiku-5-5) | Max | 1568 | 82.7% | 35.4% | 34.67% | 65.77% |
| 🟢 [GLM‑5.3](https://artificialanalysis.ai/models/glm-5-3) | Max | 1494 | 79.7% | 62.2% | 32.33% | 61.13% |
| 🟢 [Inkling 2 Small](https://artificialanalysis.ai/models/inkling-2-small) | Published setting | 1527 | 83.3% | 45.6% | 33.77% | 73.33% |
| 🔵 [GPT‑6 Luna](https://artificialanalysis.ai/models/gpt-6-luna) | Max | 1335 | 83.3% | 53.2% | 39.63% | 20.65% |
| 🔵 [Gemini 3.8 Flash](https://artificialanalysis.ai/models/gemini-3-8-flash) | High | 1206 | 81.3% | 59.9% | 50.53% | 44.88% |
| 🟢 [Muse Spark Open](https://artificialanalysis.ai/models/muse-spark-open) | Xhigh | 1281 | 78.3% | 49.7% | 42.03% | 72.00% |
| 🔵 Codex Auto Review | — | — | — | — | — | — |

## Free-tier benchmark panel and source verification

The change-gated catalog refresh fetches the Free model endpoint and recomputes the report from the [December 14 public measurements](public-benchmarks-2026-12-14.json). The pinned panel retains all 16 EnMaaS-listed rows. The Free catalog matched 15 published variant IDs, and Codex Auto Review has no matching published score. The Free catalog supplies current identity and headline metadata. The component measurements are dated public observations from the original comparison.

The simple mean includes every one of the six observed coding test columns. The weighted available mean averages versions within each family, then weights repository implementation at 60%, terminal workflows at 25%, and SciCode at 15%. The reference score is a modeled win probability against the three public free-model variants and uses the newest shared result within each family. Unavailable measurements remain blank. Published model runs and EnMaaS deployment measurements retain separate identities, so this report does not promote routes. The engineering benchmark columns remain visible as reference metrics.

When reviewed inputs change, the catalog job reads the Artificial Analysis Free endpoint and imports all eight public sources below under `external_benchmarks`. The verified live run imported 59 Harbor, 18 SWE-bench Pro V2, 34 SWE Atlas QnA, 24 ReviewBench, 38 LongBench v2, 109 BFCL, 33 Vals, and 28 LiveCodeBench rows. The Scale parser keeps each score with its model card and retains displayed intervals. The HTML parser retains both LongBench header tiers with their column spans. A failed publisher refresh retains the previous good import and marks it stale. The pinned December 14 panel and the new publisher imports are report-only. Route ranking still requires verified deployment identity and evidence.

| Source | Public data verified | Closest published evidence | Deployment comparison |
| --- | --- | --- | --- |
| [Terminal-Bench 4.1](https://hub.harborframework.com/orgs/terminal-bench/datasets/terminal-bench/5/leaderboard) | The direct leaderboard URL returns a server-rendered HTML table. | GLM-5.3 Max is labeled Claude Code. Inkling Small 2 Xhigh is labeled mini-swe-agent. | Both specify an alternate harness. Our Inkling route also leaves effort at the gateway default. |
| [SWE-bench Pro V2](https://labs.scale.com/leaderboard/swe_bench_pro_public_v2) | Public HTML score cards and a dataset link. No documented public score API found. | The main leaderboard labels GLM-5.3 Max, Muse Spark Open Xhigh, and Inkling 2 Small Xhigh as mini-swe-agent runs. A [separate cross-harness study](https://labs.scale.com/blog/swe-bench-pro-v2) includes OpenCode runs for GLM-5.3 and Inkling. | The source identifies the main harness and effort. The cross-harness write-up does not establish our EnMaaS endpoint and exact OpenCode setup. The original importer paired some display labels incorrectly and its output was discarded. |
| [SWE Atlas Codebase QnA](https://labs.scale.com/leaderboard/swe-atlas?tab=qna) | The current public HTML page has score cards. The earlier linked page shows an older panel. | Current rows name GLM-5.3 Max and Inkling 2 Small Xhigh with mini-swe-agent, and Muse Spark Open Xhigh with Muse Code. | The published harnesses differ from our OpenCode setup and Inkling's published effort differs from our unspecified default. |
| [ReviewBench](https://review-bench.ai/) | Public HTML table of submitted reviewer systems. No documented public score API found. | The board identifies some models, such as Claude Opus 5.5 in Laude RevEngine, and also contains products with no model breakdown. | No verified active EnMaaS route with our reviewer setup was identified. |
| [LongBench v2](https://longbench2.github.io/) | Public HTML table separates model revisions and CoT settings. No documented public score API found. | Examples include GPT-4o dated 2024-11-20 and 2024-08-06. | The captured board had no verified active deployment match. |
| [Berkeley Function Calling Leaderboard](https://gorilla.cs.berkeley.edu/leaderboard.html) | The publisher's [CSV](https://gorilla.cs.berkeley.edu/data_overall.csv) returned HTTP 200 without credentials. It includes published model labels, scores, and links. | The verified export identifies function-calling modes for published models. | No row was verified against the active EnMaaS models and tool execution path. |
| [Vals Code Migration](https://www.vals.ai/benchmarks/code-migration-v1-1) | Public HTML leaderboard and an effort breakdown for selected models. No documented public score API found. | GLM 5.3 and Muse Spark Open are named. Inkling 2 Mini and the older Inkling Small are separate rows. | The captured overall rows do not establish our EnMaaS deployment, effort, and harness together. |
| [LiveCodeBench](https://livecodebench.github.io/leaderboard.html) | The publisher's [JSON export](https://livecodebench.github.io/performances_generation.json) returned HTTP 200 without credentials. It identifies published models, tasks, dates, and Pass@1. | OpenCodeReasoning-Nemotron-1.1-32B is a model on the leaderboard. | That model is unrelated to our OpenCode harness, and no published active EnMaaS route match was identified. |

To admit future routing evidence, record the exact LiteLLM alias, upstream provider and model ID, applied reasoning setting, harness and version, test-set version, scoring rule, and task count. Use the same fixture set and method across the incumbent and challengers. A verified local run uses the existing ranking evidence gate and the current budget and deployment allowlists.

### Published workload rankings

The coding ranking uses the **available mean** of published coding scores, giving each available test equal weight. Missing scores stay blank. The comparison also retains equal-family weighting, fixed 60/25/15 weighting, and the head-to-head estimate. Across the 15 exact public variants with an Artificial Analysis Intelligence Index score on December 14, the available mean had the highest Spearman rank correlation among the three methods compared (0.981).

The catalog publishes the following tracks in their native units. SWE-bench Pro V2 and SWE Atlas include reviewed rows published for the mini-swe-agent harness and retain the publisher's effort labels. ReviewBench has an empty ranked set because the reviewed candidates lack same-harness matches. All tracks use saved publisher results, scope, and relevant coverage metadata.

| Track | Scored entries | Highest published score |
| --- | ---: | --- |
| Free coding composite | 3/3 | GLM-5.3 (Max), 47.90% |
| Paid coding composite | 12/13 | GPT-6.2 Astra (Max), 58.03% |
| AA-Briefcase planning proxy | 15/16 | Claude Sonnet 5.5 (Max, default fallback), 1805 Elo |
| AA-LCR long context | 10/16 | Claude Opus 5.5 (Max, default fallback), 84.7% |
| AutomationBench-AA tool workflows | 15/16 | Gemini 4 Neon (Xhigh), 79.3% |
| AA-Omniscience factual accuracy | 15/16 | GPT‑6.2 Astra (Max), 68.57% |
| AA-Omniscience non-hallucination | 15/16 | Gemini 4 Argon (High), 95.74% |
| SWE-bench Pro V2 repository patching | 7/7 | Gemini 4 Argon (mini-swe-agent) high, 92.16% |
| SWE Atlas repository comprehension | 2/2 | Inkling 2 Small (mini-swe-agent) xhigh, 74.19% |
| ReviewBench | 0 | — |

Codex Auto Review has no published coding evidence in the pinned panel and remains unscored. This is an offline publication of the stored panel and publisher imports. The report supports model comparisons at the published variants and harnesses. [Saved catalog](runtime/catalog.json)

### Scoring replay against the refreshed catalog

Recomputed the 16-model Artificial Analysis panel from the pinned raw scores and verified the available and weighted means independently. Codex Auto Review remained unscored. The refreshed catalog supplied eight public feeds and emitted no live route recommendations.

| Public variant | All-available coding mean | Family-weighted mean | Reference score |
| --- | ---: | ---: | ---: |
| GLM-5.3 Max | 47.90% | 41.25% | 59.30 |
| Inkling 2 Small, published setting | 37.14% | 32.09% | 48.46 |
| Muse Spark Open Xhigh | 31.03% | 27.04% | 42.25 |

The ordering of the three published free variants held at 60/25/15, 50/35/15, and 70/15/15 weights. Removing the repository implementation family moved Muse above Inkling. Removing SciCode moved Inkling above GLM. This demonstrates sensitivity to the evidence mix even though the nearby weight tests agreed. The reference score is an estimated relative win score against the pinned panel.

The imported SWE-bench Pro V2 mini-swe-agent display values put Inkling 2 Small Xhigh ahead of GLM-5.3 Max and Muse Spark Open Xhigh. The SWE Atlas mini-swe-agent rows also put Inkling Xhigh ahead of GLM Max. SWE Atlas runs Muse under Muse Code, so its Muse score is outside that same-harness comparison. These observations are retained with their publisher settings. They did not enter the Artificial Analysis composite or contribute to production route recommendations. [Scale SWE-bench Pro V2](https://labs.scale.com/leaderboard/swe_bench_pro_public_v2) · [SWE Atlas Codebase QnA](https://labs.scale.com/leaderboard/swe-atlas?tab=qna)

### Cross-validation of the published benchmark weights

The refresh evaluates three fixed weighting recipes against two published benchmark folds. It uses only exact published model and effort matches, compares pairs within the same harness, and holds all harnesses for a benchmark out together. In each fold, it selects every recipe tied for first on the other benchmark and records the selected recipes' held-out results. Agreement is the share of model pairs ordered the same way. A tied publisher result contributes no pair. A tied prediction receives half credit. This is a retrospective check of published evidence. Scale reports that SWE Atlas draws on the same production repositories and environments as SWE-bench Pro, so these folds share a benchmark lineage. Repository-level disjointness would need verification before using them as independent validation. [SWE Atlas methodology](https://scale.com/blog/swe-atlas)

| Held-out benchmark | Pairs | 60/25/15 | Equal families | Repository only | Selected on the other benchmark |
| --- | ---: | ---: | ---: | ---: | --- |
| SWE-bench Pro V2, mini-swe-agent | 6 | 5/6 | 5/6 | 5/6 | Repository only |
| SWE Atlas Codebase QnA, Codex and Antigravity CLI | 16 | 14/16 | 14/16 | 15/16 | Three-way tie |

Removing pairs with overlapping displayed intervals in SWE Atlas leaves four pairs, and all three schemes agree on all four. Repository-only's one-pair advantage on the full Atlas fold did not improve results on SWE-bench Pro V2. Two benchmark folds offer preliminary evidence and the pairs share models. The [catalog](runtime/catalog.json) publishes counts and selection under `public_weight_validation`.

A retrospective sensitivity sweep considered all 231 nonnegative weight settings in five-percentage-point steps. Pure SciCode left some matched models without a score, so 230 settings could compare every pair on both folds.

| Weights, repo / terminal / SciCode | SWE-bench Pro V2 | SWE Atlas QnA |
| --- | ---: | ---: |
| 40/40/20 | 5/6 | 14/16 |
| 50/35/15 | 5/6 | 14/16 |
| 60/25/15 | 5/6 | 14/16 |
| 70/15/15 | 5/6 | 14/16 |
| 80/10/10 | 5/6 | 15/16 |
| 100/0/0 | 5/6 | 15/16 |

When SWE-bench Pro V2 was the selection fold, six settings tied at 6/6. Their held-out Atlas results ranged from 5/16 to 12/16. When Atlas was the selection fold, 29 settings tied at 15/16 and all scored 5/6 on held-out SWE-bench. No setting led both folds.

A continuous optimization check used SciPy SLSQP and pairwise logistic loss, with nonnegative weights summing to one. It used the same published folds and missing-family normalization. The score margin in the loss was scaled to one unit per ten percentage points.

| Trained on | Fitted repo / terminal / SciCode | Held-out agreement, fitted | Held-out agreement, 60/25/15 |
| --- | --- | ---: | ---: |
| SWE Atlas QnA | 45.98 / 54.02 / 0.00 | 5/6 | 5/6 |
| SWE-bench Pro V2 | 0.00 / 84.63 / 15.37 | 13/16 | 14/16 |

The fitted settings lowered held-out logistic loss in both folds. The model ordering tied fixed 60/25/15 in one fold and lost one pair in the other. This was an offline comparison of published scores. [SciPy SLSQP](https://docs.scipy.org/doc/scipy/reference/optimize.minimize-slsqp.html) · [Pairwise ranking with gradients](https://www.microsoft.com/en-us/research/publication/learning-to-rank-using-gradient-descent/)

A five-fold check also held out model variants in disjoint groups. Each fit used pairs with both models outside the held-out group and was scored on pairs with both models inside it. Pairs still require the same benchmark and harness. The held-out groups were Astra/Sol, Terra/Luna, Carbon/Hydrogen/Neon, Flash/Argon, and GLM/Muse. I chose these groups manually to retain comparable pairs. This diagnostic measures transfer to unseen model variants within the same published outcome sources. A future model against an existing incumbent calls for holding out the new model and testing pairs with one unseen endpoint. [Evaluation for paired inputs](https://pubmed.ncbi.nlm.nih.gov/23223166/)

| Method | Correct held-out pairs |
| --- | ---: |
| Five-point grid search | 6/8 |
| Pairwise logistic gradient fit | 6/8 |
| Fixed 60/25/15 | 7/8 |
| Equal family weights | 7/8 |

All grid-search ties within a training fold predicted the same number of held-out pairs correctly. Four folds had only one or two held-out pairs. The five-fold result supports retaining the current preference and leaves equal weighting tied on this sample.

The incumbent comparison reran the same five model folds with one unseen endpoint per test pair. Every pair involving a held-out model was excluded from training. Each scored pair compared one held-out model with a known model that appeared in the training fold, within the same publisher benchmark and harness. Fourteen unique publisher pairs yielded 28 judgments because each pair was evaluated once with each endpoint held out.

| Method | Correct held-out judgments |
| --- | ---: |
| Five-point grid search, range across training ties | 20–24 / 28 |
| Pairwise logistic gradient fit | 24/28 |
| Fixed 60/25/15 | 24/28 |
| Equal family weights | 24/28 |

The grid range describes training ties and does not select a weight using held-out scores. The judgments reuse model endpoints and benchmark sets. This is a new-model-versus-incumbent diagnostic on the existing published data. Fixed 60/25/15, equal weights, and the gradient fit tied in that rerun.

### Equal-weight combinations

The incumbent comparison also evaluated all 15 nonempty subsets of the four scoring methods. For a combination, average the methods' score difference for each held-out pair and check which model the resulting difference favors. The grid method averages the predictions of the weights tied on training. The grid and gradient methods are refitted inside each training fold. All methods use the same published scores.

| Method or equal-weight combination | Correct held-out judgments |
| --- | ---: |
| 60/25/15 | 24/28 |
| Equal family weights | 24/28 |
| Grid search | 23/28 |
| Pairwise gradient | 24/28 |
| 60/25/15 + Equal family weights | 24/28 |
| 60/25/15 + Grid search | 24/28 |
| 60/25/15 + Pairwise gradient | 24/28 |
| Equal family weights + Grid search | 24/28 |
| Equal family weights + Pairwise gradient | 24/28 |
| Grid search + Pairwise gradient | 24/28 |
| 60/25/15 + Equal family weights + Grid search | 24/28 |
| 60/25/15 + Equal family weights + Pairwise gradient | 24/28 |
| 60/25/15 + Grid search + Pairwise gradient | 24/28 |
| Equal family weights + Grid search + Pairwise gradient | 24/28 |
| 60/25/15 + Equal family weights + Grid search + Pairwise gradient | 24/28 |

All combinations of two or more methods matched 60/25/15 at 24/28 on these folds. The grid method alone returned 23/28 after averaging its training ties. As above, 28 judgments come from 14 distinct published comparisons. Equal-family weighting became the scoreboard default because it tied the alternatives and needs no fit or manual weight allocation when the benchmark-family definition changes. Adding a model does not change the score of any existing model. Adding a reviewed benchmark family changes the scope of the score and is a separate version of the comparison.

### Combining the three reported scores

A production blend would first calibrate each of the three signals to the same outcome, such as whether the challenger wins a held-out repo task against the incumbent. Fit nonnegative weights that sum to one on out-of-fold predictions. Group folds by repository or benchmark family so related tasks and alternate benchmark versions stay together. Compare the blend to each individual signal and an equal blend on untouched tasks. [Predictive stacking](https://arxiv.org/abs/1704.02030) · [Forecast combination](https://arxiv.org/abs/1505.00475) · [Uncertainty-aware task ranking](https://arxiv.org/abs/2605.29395)

As an exploratory check, leave one coding family out of all three calculations, put the remaining model rankings on a common percentile scale, then predict the winner of each pair on the excluded family. Only non-tied outcomes with usable training evidence for both models enter the comparison. A tied prediction receives half credit. Blends use the same within-fold model pool.

| Held-out family | Comparable pairs | Available mean | Weighted mean | Reference score | Equal blend | 15/35/50 blend |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Repository implementation | 98 | 77.6% | 76.5% | 74.5% | 75.5% | 73.5% |
| Terminal workflows | 97 | 79.9% | 85.1% | 86.6% | 85.1% | 85.6% |
| SciCode | 40 | 80.0% | 75.0% | 61.2% | 72.5% | 70.0% |

The pairs share models and benchmark data. This is a three-family diagnostic using the historical public panel, so the percentages measure agreement on those held-out benchmarks. None of the tested blends led a held-out family. Routing weights remain pending matched EnMaaS workload outcomes.

### Free-route calibration pilot

The persistent OpenCode key completed 80 live requests through LiteLLM. Each route answered the same 20 synthetic tasks with an exact JSON rubric and a 4,096-token output cap. Five tasks covered each workload.

| Free route | Debug | Feature | Planning | Review | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Inkling 2 Small | 4/5 | 5/5 | 3/5 | 5/5 | 17/20 |
| Muse Spark Open Xhigh | 3/5 | 4/5 | 4/5 | 4/5 | 15/20 |
| GLM 5.3 Max | 2/5 | 2/5 | 3/5 | 3/5 | 10/20 |
| GLM 5.3 High | 0/5 | 0/5 | 1/5 | 2/5 | 3/20 |

For each coding case, a challenger win required the challenger alone to pass. The fitted available mean, family-weighted mean, and Bradley–Terry reference score each assigned a constant win probability. Their Brier scores tied the equal blend and the training win-rate baseline at 0.095679 on four held-out coding tasks (24 directed comparisons). Three routes had published score proxies, which provided only two independent dimensions of score differences. GLM 5.3 High had live results but lacked a published score for that effort. Estimating three-way weights requires more independently scored variants and more held-out repo workloads. Live routing continues on the existing tiers.

#### Revised rubric and output headroom

The second run used the same workloads, stated the expected ID lists explicitly for `paged-checkpoint`, and raised the output cap from 4,096 to 8,192 tokens for all four routes. All 80 direct LiteLLM requests returned HTTP 200. Failed responses were classified by output limit, JSON validity, answer envelope, and answer value.

| Free route | Passes, first → second run | Output limit | Invalid JSON | Wrong answer |
| --- | ---: | ---: | ---: | ---: |
| Inkling 2 Small | 17 → 17 / 20 | 0 | 0 | 3 |
| Muse Spark Open Xhigh | 15 → 17 / 20 | 0 | 0 | 3 |
| GLM 5.3 Max | 10 → 14 / 20 | 2 | 0 | 4 |
| GLM 5.3 High | 3 → 3 / 20 | 1 | 13 | 3 |

Three routes passed the clarified checkpoint case. At least one route passed 18 of 20 cases in the second run. No route passed `cache-precedence` or `retry-invariants` on that run. This is retrospective fixture coverage. The three public scores and their equal blend tied the held-out baseline at a Brier score of 0.077160. The sample covers one attempt per route per case, so score changes can reflect normal response variation alongside the harness changes. Live routing continues on the existing tiers.

#### GLM token and JSON diagnostics

Retesting the three completions truncated at 8,192 tokens with 12,288 tokens yielded one correct GLM Max cache-key answer. Both GLM tiers timed out on the TTL/LRU case under the original text response format. With JSON mode, both subsequently answered TTL/LRU correctly. High used 5,183 completion tokens and took 55 seconds. Max used 6,523 and took 80 seconds. A higher output limit allowed one recovery and exposed the request deadline on the longer case.

At the same 8,192-token cap as the previous full run, GLM High with `response_format.type=json_object` scored 15 correct, four wrong-answer rubric results, one output-limit result, and zero invalid JSON responses across 20 requests. The prior text-format run scored three correct and had 13 invalid JSON responses. Z.ai documents JSON mode for GLM 5.3, and LiteLLM documents the same per-request parameter. The live test verified that the parameter worked via the configured EnMaaS deployment. The calibration CLI exposes `--json-model enmaas-glm-5-3-high` and `--max-output-tokens` for reproducible runs. Production chat and tool requests continue to use their existing response formats. [Z.ai Chat Completion API](https://docs.z.ai/api-reference/llm/chat-completion) · [LiteLLM JSON mode](https://docs.litellm.ai/docs/completion/json_mode)

Two original prompts had plausible readings that the answer key rejected. `cache-precedence` now explicitly requires removing the compatibility reader after verification. `retry-invariants` distinguishes queue redelivery from handler dispatch and requires fenced authority over side effects. Results on the original wording are retained for diagnosis and should be excluded from routing decisions. A targeted follow-up with JSON mode and 12,288 tokens passed the formerly capped release-order case and the clarified cache-precedence case. GLM High still missed the clarified retry-invariants case in that attempt. A routing evaluation should use fresh repo tasks with a verifier that checks the requested behavior and regressions, then measure the share of first-route failures recovered by escalation, along with added latency and cost. [SWE-bench grading](https://github.com/SWE-bench/SWE-bench/blob/main/swebench/harness/grading.py) · [Coding evaluation audit](https://openai.com/index/separating-signal-from-noise-coding-evaluations/)

### Uniform 20-task comparison

All scored variants ran the same 20 fixture revisions, with JSON object mode, a 12,288-token output cap, a 150-second request timeout, one attempt and no fallback. A case scores one point for an exact correct answer in the required JSON envelope. Timeouts and truncations count as unsuccessful attempts. They are recorded alongside answer errors in the [runtime results](runtime/routing-calibration-uniform-v3.json). Paused or unavailable deployments have no score.

| EnMaaS deployment or tested variant | Score | Status |
| --- | ---: | --- |
| `rits/thinkingmachines/Inkling-2-Small` | 17/20 | Tested |
| `rits/meta-models/Muse-Spark-Open-816B-A42B-NVFP4` · Xhigh | 2/20 | Tested |
| `rits/zai-org/glm-5-3` · Max | 14/20 | Tested |
| `rits/zai-org/glm-5-3` · High (additional effort variant) | 16/20 | Tested |
| `gpt-6-luna` | — | Paused pending budget verification |
| `gpt-6.1-terra` | — | Paused pending budget verification |
| `gpt-6.2-sol` | — | Paused pending budget verification |
| `gpt-6.2-astra` | — | Paused pending budget verification |
| `claude-haiku-5-5` | — | Paused pending budget verification |
| `claude-sonnet-5-5` | — | Paused pending budget verification |
| `claude-opus-5-5` | — | Paused pending budget verification |
| `gemini-3.8-flash` | — | Paused pending budget verification |
| `gemini-4-hydrogen` | — | Paused pending budget verification |
| `gemini-4-neon` | — | Paused pending budget verification |
| `gemini-4-carbon` | — | Paused pending budget verification |
| `gemini-4-argon` | — | Paused pending budget verification |
| `codex-auto-review` | — | Paused pending budget verification |
| `claude-fable-5-1` | — | Removed after HTTP 404 in the original smoke test |
| `gpt-daybreak-blue-latest` | — | Removed after HTTP 404 in the original smoke test |
| `gpt-daybreak-red-latest` | — | Removed after HTTP 404 in the original smoke test |
| `gpt-5.6-cyber` | — | Removed after HTTP 404 in the original smoke test |

The four tested variants collectively covered 18 of 20 cases. Muse Xhigh had seven wrong-envelope responses, ten wrong answers in the required envelope, and one timeout. This run measures performance under the shared JSON protocol. A separate plain-text match with identical fixtures and budgets would be needed to isolate the effect of JSON mode. The benchmark used only free calls. Production routing continues on the current tiers.

#### Model-compatible JSON delivery

Meta documents JSON support and separate reasoning content for supported Muse deployments. On the actual EnMaaS route, a strict answer schema was accepted but still yielded wrong answers and a truncation in a four-case probe. Muse answered reliably in the required envelope when the request used the same JSON instruction in the prompt and left the API response format unset. The calibration defaults now use that path for Muse and JSON object mode for Inkling and GLM. The prompt, expected envelope, exact-answer grader, 12,288-token output cap, and timeout are common to all routes. [Meta Muse deployment guide](https://dev.meta.ai/docs/muse-spark-open/deploy) · [LiteLLM JSON mode](https://docs.litellm.ai/docs/completion/json_mode)

| Free variant | Correct | Valid answer envelope | Streamed tool call and final reply |
| --- | ---: | ---: | --- |
| Muse Spark Open Xhigh | 17/20 | 20/20 | Passed |
| GLM 5.3 High | 17/20 | 20/20 | Passed |
| Inkling 2 Small | 16/20 | 20/20 | Passed |
| GLM 5.3 Max | 15/20 | 20/20 | Passed |

The routes collectively covered 19 of 20 cases. Every route missed `retry-invariants`. The [matched outcomes](runtime/routing-calibration-compatible-v3.json) and the [synthetic tool round trips](runtime/routing-calibration-free-tool-roundtrip.json) used the persistent OpenCode key through LiteLLM. Production routing continues on the existing tiers. Paid and unavailable routes have no matched score.

#### Incremental comparisons and paid coverage

The [frozen baseline](runtime/routing-calibration-baseline.json) contains the four tested variants and all 80 outcomes. Use `--resume-from` with the last baseline and a new output path. The runner reuses a complete deployment result when the fixture hash, grader version, budget, timeout, deployment configuration, and response format still match. Missing results and changed deployments need a run. A change to the shared comparison protocol starts a new baseline. Bootstrapping this baseline reused all 80 outcomes with zero inference calls.

The 13 paid deployments in production are paused. The isolated benchmark key has a verified $40 monthly limit. Before running the 260 paid requests, the supplied rates gave a $36.84 estimate at 1,024 input and 12,288 output tokens per request. The estimate covers the two supplied token rates. Upstream cache rates, billing caps, and remaining calendar-month spend need verification before enabling production paid routes. LiteLLM's whole-proxy budget has no reservation scope, and reservations depend on the request being fully priceable. [LiteLLM budget reservation](https://docs.litellm.ai/docs/proxy/budget_reservation)

#### Paid benchmark results

The isolated LiteLLM instance completed the 260 paid attempts on the frozen fixtures and reused the 80 free outcomes. Paid routes received the same grader, 12,288-token cap, and 150-second timeout. The $40 testing key recorded $1.37 in LiteLLM after the 41 targeted follow-up requests. Production OpenCode still uses its existing routes.

| Paid model | Correct / 20 | Invalid JSON |
| --- | ---: | ---: |
| `gemini-4-argon` | 19/20 | 0 |
| `gemini-3.8-flash` | 18/20 | 0 |
| `gpt-6.2-astra` | 18/20 | 0 |
| `gpt-6.2-sol` | 18/20 | 0 |
| `gemini-4-neon` | 17/20 | 1 |
| `gpt-6.1-terra` | 17/20 | 0 |
| `claude-haiku-5-5` | 16/20 | 1 |
| `gemini-4-carbon` | 16/20 | 3 |
| `gemini-4-hydrogen` | 16/20 | 0 |
| `claude-opus-5-5` | 15/20 | 4 |
| `codex-auto-review` | 15/20 | 0 |
| `gpt-6-luna` | 13/20 | 0 |
| `claude-sonnet-5-5` | 7/20 | 13 |

Gemini 3.8 Flash improved from 0/20 with prompt-only formatting to 18/20 with JSON object mode. Luna passed its one retry after a 503. Sonnet scored 7/20 on the original run. Its structured-schema requests all returned HTTP 400, so the original measured score is retained. No other model was rerun.

Gemini 4 Argon led at 19/20. Argon and Carbon solved `retry-invariants`, the case all four free variants missed. This shows a recovery opportunity on one synthetic task. Repo changes, long sessions, and real escalation still need executable evaluation before production promotion.

See the [combined baseline](runtime/routing-calibration-paid-baseline.json), [initial paid run](runtime/routing-calibration-paid.json), and [targeted checks](runtime/routing-calibration-paid-json-check.json).

## Free model workflow pilots

The pilots exercised the four existing free LiteLLM deployments with synthetic inputs. Their evidence supports workflow checks. Production model rankings require a larger matched workload set.

| Check | Scope | Observed result |
| --- | --- | --- |
| Long repository context | Two cross-file comprehension tasks across three snapshot lengths. The largest prompts were 359,452–361,026 bytes and 101,001–136,893 reported input tokens. | All four routes scored 6/6. The 24 responses met an 8,192-token output cap and 150-second request timeout. The largest contexts took 4.7–14.4 seconds. |
| Multi-step tool calls | Each model located a synthetic record, then used the returned identifier in a second tool call. | All four routes passed both tool steps. |
| Recovery driven by the evaluation harness | Two retryable tool failures were injected on the Inkling route. Each candidate received the same failed history and the recovered tool response. | All four routes completed the remaining tool step and returned the expected answer. The evaluation harness chose which route to try. |

The long-context pilot sends a repository snapshot in one request. Live multi-turn repository sessions and compaction are separate follow-up tests. [Long-context results](runtime/eval-long-context-free.json) · [Tool and recovery results](runtime/free-tool-recovery.json)

### Repository patches with executable checks

The four routes each patched six synthetic Python modules. The fixtures kept an existing caller in place and checked three regression behaviors and three requested behaviors per patch. All six fixtures had a passing reference implementation. Across the 24 live attempts, 20 generated patches passed and every task was solved by at least one route.

| Free variant | Passes | Other outcomes | Median request time |
| --- | ---: | --- | ---: |
| Inkling 2 Small | 6/6 | — | 14.0 s |
| Muse Spark Open Xhigh | 5/6 | 1 invalid patch | 33.4 s |
| GLM 5.3 High | 5/6 | 1 invalid patch | 5.7 s |
| GLM 5.3 Max | 4/6 | 2 output limits | 84.0 s |

All accepted patches passed their regression and acceptance checks. This pilot used small synthetic modules and existing callers. Production repo coverage and escalation decisions require a held-out repository task set. [Repository patch results](runtime/free-repo-task-pilot.json)

### Native LiteLLM tool recovery

The initial check used the live `work` alias and two synthetic failed-call histories. Varied call arguments recovered in 6.4 seconds. Routing headers reported the classifier's COMPLEX and REASONING choices. Repeated arguments timed out at 90 seconds before any routing header or recovery step was captured. Native stall-triggered recovery remains unverified in this attempt. [Native recovery results](runtime/free-native-tool-recovery.json)

A follow-up streaming probe opened both responses. With varied arguments, the router returned COMPLEX. With repeated arguments, it returned REASONING. Both routing headers reported `jev_classifier` as the cause. This confirms a tier change in the probe. Evidence of the stall detector triggering and completing the workflow remains open. [Native routing headers](runtime/free-native-tool-routing.json)

## Paired EnMaaS routing checks

Synthetic tasks were scored against fixed expected answers. The requests used the configured EnMaaS model IDs directly, with strict JSON output. These tests measure fixture performance and API availability. Production repository, full-agent, and paid-route budget behavior need separate evidence.

| EnMaaS model | Correct / attempted | Passed cases missed by every tested free model |
| --- | ---: | --- |
| `claude-haiku-5-5` | 16 / 18 | postgres-retry-scope |
| `claude-sonnet-5-5` | 7 / 14 | — |
| `gpt-6.1-terra` | 17 / 18 | backfill-concurrent-write, postgres-retry-scope |
| `gpt-6.2-sol` | 13 / 14 | — |
| `rits/meta-models/Muse-Spark-Open-816B-A42B-NVFP4` | 15 / 18 | — |
| `rits/thinkingmachines/Inkling-2-Small` | 15 / 18 | — |
| `rits/zai-org/glm-5-3` | 11 / 18 | — |

GPT-6.1 Terra (high) is the leading candidate for a narrow paid branch covering database migration concurrency review. Haiku 5.5 matched Terra on the first hard set and did not repeat the paid-only gain on the focused migration cases. The free pool solved all eight baseline tasks. The live native LiteLLM route still uses free deployments.

The evaluation recorded 64 successful paid completions. The provided company input and output rates imply about $0.07 for those responses. Invoice totals and cache charges were not verified. EnMaaS discovery did not expose cache pricing fields.

The reusable evaluation runner defaults to free models. Its `--include-paid` flag includes the paid comparison set. It saves a local report with status, score, token usage, and latency. Prompt and response bodies are omitted from those reports.
