# Catalog and ranking

Discovery schedules, source feeds, and the ranking artifacts. See the [reference index](../reference.md) for related sections.

## Catalog contract

A catalog job combines provider model discovery, reviewed pricing, and public benchmark evidence. The selected upstream determines its discovery URL, credential method, supported model IDs, and billing inputs. The eight public feeds are benchmark sources, with a separate exact-variant mapping between their model labels and the provider registry.

## Current Mac example jobs

| LaunchAgent | Local schedule | Primary artifacts under `runtime/` |
| --- | --- | --- |
| `local.opencodestack.model-discovery` | Daily at 10:00 | `model-discovery.json`, `model-discovery-sources.json` |
| `local.opencodestack.catalog` | Daily at 10:15 | `catalog.json` when reviewed inputs change |

Discovery checks the Artificial Analysis Free catalog, credential-visible EnMaaS discovery, and the configured public benchmark feeds. A discovered ID does not itself authorize paid inference or change the production tier map. The scoreboard requires reviewed evidence matched to the model and provider, including effort when the source reports it. The jobs preserve the last valid source data on outages. [Catalog configuration](../../gateway/run-catalog.sh) · [Model intake runbook](../../gateway/README.md#add-or-update-a-model)

## Configured public feeds

| Source key | Benchmark | Workload |
| --- | --- | --- |
| `terminal_bench_4_1` | Terminal-Bench 4.1 | Terminal workflows |
| `swe_bench_pro_v2` | SWE-bench Pro V2 public | Repository implementation |
| `swe_atlas_qna` | SWE Atlas Codebase QnA | Repository comprehension |
| `reviewbench` | GitHub ReviewBench | Code review |
| `longbench_v2` | LongBench v2 | Long context |
| `bfcl_v4` | Berkeley Function Calling Leaderboard V4 | Tool calling |
| `vals_code_migration` | Vals Code Migration v1.1 | Repository migration |
| `livecodebench` | LiveCodeBench code generation | Standalone coding |

The feed importer retains publisher model labels and source status. A count or label from a public feed is report evidence. It can affect the ranking only when the exact variant, provider, and effort are reviewed and mapped separately. [Feed registry](../../gateway/benchmark_sources.py)

## Local ranking inputs

| File | Input |
| --- | --- |
| [public-benchmarks-2026-12-14.json](../../gateway/public-benchmarks-2026-12-14.json) | Pinned reviewed panel for published rankings |
| [deployments.json](../../gateway/deployments.json) | Provider and deployment-to-evidence mappings |
| [ranking-policy.json](../../gateway/ranking-policy.json) | Reference deployments and workload incumbents when configured |
| [enmaas-pricing.csv](../../gateway/enmaas-pricing.csv) | Reviewed company gateway input and output rates per million tokens |

The native routing tiers remain in [litellm.json](../../gateway/litellm.json). Repository snapshots and scores do not replace the live tier file.
