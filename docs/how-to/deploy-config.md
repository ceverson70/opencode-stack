# Deploy a configuration change and roll it back

Use this procedure for reviewed changes to a running Mac installation. Repository edits take effect only when you apply them to the installed configuration.

## Apply a gateway config change and roll it back

This example applies a reviewed edit to `litellm.json` while keeping existing service paths, Keychain references, and the persistent database. Coordinate with anyone running active requests before restarting LiteLLM.

1. From the checkout, edit the tracked configuration and run the tests. Inspect the difference against `~/.config/rex/gateway/litellm.json`. Merge intentional installed settings into the reviewed candidate before proceeding. Deploy changed callback code with the config if the JSON references it.
2. In the same shell, validate the candidate and back up the active file before writing anything into the installation. Keep `backup_dir` available for rollback.

   ```sh
   checkout="$HOME/Development/opencode-stack"
   live_gateway="$HOME/.config/rex/gateway"
   candidate="$checkout/gateway/litellm.json"
   python3 -B "$checkout/gateway/policy.py" "$candidate"
   backup_dir=$(mktemp -d)
   chmod 700 "$backup_dir"
   cp -p "$live_gateway/litellm.json" "$backup_dir/litellm.json"
   ```

3. After policy validation and backup succeed, stage the candidate as a private temporary file beside the active config. The rename places the new file atomically.

   ```sh
   replace_gateway_config() {
     staged_config=$(mktemp "$live_gateway/.litellm.next.XXXXXX") || return 1
     if install -m 600 "$1" "$staged_config" &&
       mv -f "$staged_config" "$live_gateway/litellm.json"; then
       return 0
     fi
     rm -f "$staged_config"
     return 1
   }
   replace_gateway_config "$candidate"
   ```

4. Restart the installed LaunchAgent only after replacement succeeds. Wait up to about 30 seconds for liveness before proceeding to the affected workload's approved verification.

   ```sh
   wait_for_gateway() {
     attempt=0
     while [ "$attempt" -lt 10 ]; do
       if curl --fail --silent --max-time 2 \
         http://127.0.0.1:4412/health/liveliness >/dev/null; then
         printf '%s\n' 'LiteLLM is ready.'
         return 0
       fi
       attempt=$((attempt + 1))
       sleep 1
     done
     printf '%s\n' 'LiteLLM did not become ready.' >&2
     return 1
   }
   launchctl kickstart -k "gui/$(id -u)/local.opencodestack.litellm" &&
     wait_for_gateway
   ```

5. If startup fails or approved verification fails, restore the backup through the same atomic replacement helper, restart, and wait again.

   ```sh
   replace_gateway_config "$backup_dir/litellm.json" &&
     launchctl kickstart -k "gui/$(id -u)/local.opencodestack.litellm" &&
     wait_for_gateway
   ```

Apply OpenCode changes to the active configuration in `~/.config/opencode` only after backing it up and merging the relevant settings from the [tracked template](../../gateway/opencode/opencode.json). Preserve the live Keychain and MCP credential references and the installed plugin paths. Start a fresh OpenCode process so it loads the new settings. For version changes, update [versions.json](../../gateway/versions.json) alongside every affected pin, test against the intended binaries, and save the installed configurations and the previous working release before changing the installation.

## Check for common deployment mistakes

- If the staged file and active checkout live on different filesystems, create a new temporary file beside the active config before renaming. The helper above already does this.
- A healthy restart confirms the process started. Check the changed route or connector with its corresponding fixture and approved smoke procedure before treating the deployment as complete.
- For an OpenCode-only configuration change, restore the backed-up user config and start a fresh OpenCode process if selection, tools, or policy resolution changes unexpectedly.
- Leave installed launch labels, persistent data paths, and credential references in place unless the deployment explicitly changes them.

[All how-to guides](../how-to.md)
