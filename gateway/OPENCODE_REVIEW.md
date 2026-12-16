# OpenCode V2 setup review

The local setup pins OpenCode V2.5.0. The official documentation index covers configuration, the CLI, extension development, and hosted Console features. The release documents MCP connection pooling and exact-source plugin policies, both relevant when moving the current setup. [Documentation index](https://opencode.ai/docs/llms.txt) · [V2.5.0 release](https://github.com/anomalyco/opencode/releases/tag/v2.5.0)

| Area | Current setup | Follow-up |
| --- | --- | --- |
| Configuration, providers, and agents | One `local-gateway/work` model for normal work, plus a read-only free subagent. Global instructions and permission rules are configured. | During the deferred Git migration, verify configuration precedence and exact plugin source rules from a clean OpenCode profile. |
| Skills and plugin hooks | Strands selects from 59 approved skills. Local server hooks cover request and response handling, task signals, and skill selection. | Preserve the pinned versions and existing loopback integration test during migration. |
| Context management | DCP 3.2.2, native auto-compaction, sprint checkpoints, and bounded shell previews are configured. | Review snapshots as an optional rollback tool. |
| MCP | One `litellm_tools` connection uses the legacy transport. LiteLLM supplies search and call. | Check the effective tool inventory before changing pooling or connection settings. |
| CLI and repo-specific configuration | The current stack runs through the local CLI. | Review commands, keybinds, and formatters per repository as needed. |
| Extension development and hosted Console | This stack uses server hooks and local services. | The desktop, GUI extensions, SDKs, hosted workspaces, and billing are optional for this setup. |

[Config](https://opencode.ai/docs/config/) · [Agents](https://opencode.ai/docs/agents/) · [Skills](https://opencode.ai/docs/skills/) · [Server hooks](https://opencode.ai/docs/build/plugins/server/) · [Compaction](https://opencode.ai/docs/compaction/) · [MCP servers](https://opencode.ai/docs/mcp-servers/) · [Policies](https://opencode.ai/docs/policies/) · [Snapshots](https://opencode.ai/docs/snapshots/)

## Supplied Intro and Configure list

| OpenCode sections | Status for this setup |
| --- | --- |
| Intro, Config, Migrate from V1 | The local terminal setup already runs V2.5.0. Test a clean config and launch paths during the deferred Git migration. |
| Enterprise, Troubleshooting | The current stack uses local OpenCode and LiteLLM with the company gateway upstream. Use troubleshooting guidance when diagnosing startup, routing, or plugin issues. |
| Agents, Models, Providers | Configured. The main agent uses `local-gateway/work`, and the read-only helper uses free Muse. LiteLLM and Strands choose the backend for `work`. |
| Skills, Plugins, Compaction | Configured. Strands selects among 59 skills. Local hooks, DCP, native auto-compaction, and sprint notes are in place. |
| Tools, MCP servers | Configured through one LiteLLM MCP connection and the gateway's search and call tools. Leave transport changes to a compatibility check. |
| Permissions, Policies, Instructions | Configured globally. Verify rules and config precedence in a clean profile during migration. |
| Attachments | The `work` alias accepts images. LiteLLM routes image-bearing requests to Muse Spark Open with Inkling 2 Small as the image-capable fallback. Both deployments passed live image checks, and the installed OpenCode CLI read an attached PNG end to end. [Attachments](https://opencode.ai/docs/attachments/) |
| Formatters, References, Commands | No global entries for these in the active user config. Review individual repo workflows before choosing shared defaults. |
| Snapshots | Consider for rollback when reviewing repo workflows. Sprint notes and compaction already cover session continuity. |
| Themes | Optional terminal customization. |
| Web search, Network | No project change identified for these settings in this review. |
| Warming | Disabled by default and absent from the active global config. It periodically sends the current conversation to the model and can incur charges. Keep it off while measuring EnMaaS cache behavior and whole-task costs. [Warming](https://opencode.ai/docs/warming/) |
| Desktop, Web pairing, Docker, Connect, Learn | The terminal and loopback setup already fits the workflow. Desktop and pairing are optional, and hosted subscriptions and additional provider connections are separate choices. |

The supplied text covers the full review scope, including Intro and Warming.
