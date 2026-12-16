# MCP access and permissions

Tool surfaces, virtual key grants, and upstream access. See the [reference index](../reference.md) for related sections.

## Current Mac example MCP access

OpenCode uses the `litellm_tools` server and the aggregate LiteLLM `/mcp` endpoint. Its scoped MCP virtual key permits the three configured servers and has no inference grant. OpenCode permissions expose tool search and call, and hide the separate agent and skill search helpers. LiteLLM applies the key grant and the upstream server’s permissions and OAuth scopes.

| Server | Upstream | Scope |
| --- | --- | --- |
| `grounded_docs` | Local Grounded Docs MCP | Read documentation from the configured source catalog |
| `artificial_analysis` | `https://mcp.artificialanalysis.ai/mcp` | Read via the existing OAuth grant. The scheduled catalog API uses its own Keychain-backed API key. |
| `atlassian_rovo` | `https://mcp.atlassian.com/v2/mcp` | OAuth and tool allowlist. Includes discovery, Jira and Confluence reads, and `executeWrite` subject to upstream permissions. |

See the [MCP tool discovery runbook](../../gateway/README.md#opencode-mcp-tool-discovery) and [MCP config](../../gateway/litellm.json) for the exact allowed fields. The live write smoke created and read back a synthetic page in an authorized personal Confluence space.

## Configurable MCP trust boundary

MCP server identities and their OAuth grants are scoped independently from inference-provider credentials. A new deployment profile provides its own MCP allowlists, client key grant, and upstream identities when these tools are enabled.

## Permission boundaries

| Layer | Effect |
| --- | --- |
| OpenCode tool permissions | Limit which local and MCP tool names the model sees and is allowed to invoke. |
| LiteLLM MCP key | Grants an explicit server scope. All three configured MCP servers set `allow_all_keys` to false. |
| LiteLLM server configuration | Can narrow the upstream tool list. The configured Rovo allowlist has no blanket grant for every upstream action. |
| Upstream identity and tool | Apply the OAuth owner's effective product permissions and the selected tool's own restrictions. An allowed write tool does not grant access to an otherwise inaccessible page or Jira issue. |

OpenCode exposes `litellm_tools_mcp_tool_search` and `litellm_tools_mcp_tool_call`. The Rovo allowlist includes `getAccessibleAtlassianResources`, `getJiraIssue`, `listJiraProjects`, `listJiraIssueComments`, `searchJiraIssuesUsingJql`, `getConfluenceContent`, `listConfluenceSpaces`, `searchConfluenceUsingCql`, `discover`, `executeRead`, and `executeWrite`. Tool discovery can succeed even when a resource read or write is denied upstream. [Server definitions and allowlists](../../gateway/litellm.json)
