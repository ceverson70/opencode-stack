# Trace a routed task in OpenCode

Follow one synthetic task through OpenCode's repair and escalation loop. You will see which events form an escalation signal and how free recovery appears when a gateway rejects a request at the budget cap.

## Start the local fixture

On the Mac with the OpenCode binary installed in `~/.local/bin`, run from the checkout:

```sh
cd "$HOME/Development/opencode-stack"
python3.12 -B gateway/opencode/test_routing_integration.py
```

The fixture starts an isolated OpenCode server and a temporary loopback model. It exercises the installed CLI with synthetic data and does not access EnMaaS. The server fixture and its temporary project are cleaned up after the run.

## Follow the signal

Open [the fixture](../../gateway/opencode/test_routing_integration.py) and find `steps`. The task runs a check, edits the fixture, and runs the same check again. Two checks with an edit between them exercise the `check_failed_after_repair` path. A first failed check alone leaves room for normal debugging.

Find `signaled` in the assertions. The simulated gateway withholds the first acknowledgment, so OpenCode sends the same outcome ID again. It stops sending that ID after the gateway acknowledges it. This shows why a failed network attempt need not lose an escalation signal.

Finally, find the assertions for `cap_test`. The fake gateway returns a native budget-denial response for `work`. The client retries with the same scoped credential on the free Muse alias. The final output confirms the retry, the bounded shell output, and the pinned read-only helper. There are no real spend records in this exercise.

Use the [routing reference](../reference.md) to compare those client events with the live tier and budget rules.
