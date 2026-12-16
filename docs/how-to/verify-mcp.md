# Verify the shared MCP connection

Use a known read-only record to check the OpenCode-to-LiteLLM-to-service path. Use a designated test record for any separately authorized write.

## Verify a connected MCP service

Use a read-only request through OpenCode. Ask it to find the appropriate tool using LiteLLM's MCP search tool, then call it to read one known record. This exercises the aggregate gateway endpoint and its scoped key. If no tool appears, inspect the connector's current capability and permission configuration before disturbing the connection. If discovery works and reads fail, check the service's OAuth grant and record access.

To verify an authorized write, choose a designated test record or personal space, make the agreed synthetic change, then read back the exact result. See the [MCP discovery notes](../../gateway/README.md#opencode-mcp-tool-discovery).

## Distinguish discovery from execution

1. Ask OpenCode to identify the tool name through the configured LiteLLM discovery function.
2. Issue a read against a known record you can access.
3. For an authorized write verification only, use the designated target and make the smallest agreed change.
4. Read the result back. Record which connector and operation worked without copying sensitive record contents into the repository.

If search succeeds but the call fails, inspect the target service's record permissions and OAuth grant. If search itself fails, check the aggregate gateway and the model-visible tool list before changing an upstream connector.

[All how-to guides](../how-to.md)
