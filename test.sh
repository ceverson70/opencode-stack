#!/bin/sh
set -eu
cd "$(dirname "$0")"

if [ "$#" -gt 1 ] || { [ "$#" -eq 1 ] && [ "$1" != "--integration" ]; }; then
    printf 'Usage: %s [--integration]\n' "$0" >&2
    exit 2
fi

if [ -n "${OPENCODE_STACK_TEST_PYTHON:-}" ]; then
    test_python=$OPENCODE_STACK_TEST_PYTHON
elif [ -x .venv/bin/python ]; then
    test_python=.venv/bin/python
elif [ -x "$HOME/.config/rex/gateway/runtime/litellm-venv/bin/python" ]; then
    test_python=$HOME/.config/rex/gateway/runtime/litellm-venv/bin/python
else
    test_python=python3
fi
export LITELLM_LOCAL_MODEL_COST_MAP=True
export LITELLM_LOG=CRITICAL

if ! "$test_python" -B -c 'from importlib.metadata import version; assert version("litellm") == "1.113.4"' 2>/dev/null; then
    printf '%s\n' 'Install the pinned LiteLLM dependency or set OPENCODE_STACK_TEST_PYTHON.' >&2
    exit 1
fi

"$test_python" -B -m unittest discover -s gateway -p 'test_*.py'
"$test_python" -B -m unittest discover -s gateway/opencode -p 'test_*feedback.py'
node --test gateway/opencode/task-signals.test.ts gateway/opencode/free-budget-fallback.test.ts
if [ "$#" -eq 1 ]; then
    "$test_python" -B gateway/opencode/test_routing_integration.py
    "$test_python" -B gateway/opencode/test_engram_form_integration.py
    "$test_python" -B gateway/opencode/test_decision_review_integration.py
fi
