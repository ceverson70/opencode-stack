# OpenCode stack

Local OpenCode V2 and LiteLLM routing with Strands, Engram feedback, catalog refresh, and the curated skill catalog. See the [gateway runbook](gateway/README.md) and [checklist](gateway/CHECKLIST.md).

## Run tests

Run `./test.sh` for Python unit and regression tests plus OpenCode plugin unit tests. The runner needs Node.js with TypeScript test support and Python 3.12 with the pinned LiteLLM Community dependency in [versions.json](gateway/versions.json). It reuses the existing gateway virtual environment when available. On a clean checkout, install the pinned dependency into `.venv`, or set `OPENCODE_STACK_TEST_PYTHON` to a compatible executable. Default tests use fixtures without company credentials or paid calls.

`./test.sh --integration` also runs the installed OpenCode V2 loopback integration tests. It requires the local OpenCode binary, Engram, and Strands listener used by the Engram form fixture. Live provider smoke checks are separate and opt-in.

## Deployment files

This checkout is the local Git source baseline. The running installation still uses `~/.config/rex/gateway`, the active OpenCode configuration in `~/.config/opencode`, and existing user LaunchAgents. Changes here do not deploy automatically. The tracked LaunchAgent plists are templates with `__OPENCODE_STACK_GATEWAY__` in place of the installation path. The tracked OpenCode config reads its key through an environment reference.

Keep Keychain items, local credentials, databases, logs, model weights, private exports, and runtime state outside Git. The repo contains company deployment metadata and should be reviewed before adding any remote.

## Work profile in this repository

This copy omits employer-specific endpoints and rates. The personal profile does not use them. Work deployments need their own approved endpoint and pricing configuration. Credentials and runtime state are not included.
