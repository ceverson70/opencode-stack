# Follow a decision into the Engram export

In this lesson, trace an explicit preference review and the review of a tool choice. You will see which actions create training labels and which actions simply complete a tool call.

## Exercise the preference form

Use the installed OpenCode CLI, Engram, and local Strands listener. In the checkout, run:

```sh
cd "$HOME/Development/opencode-stack"
python3.12 -B gateway/opencode/test_engram_form_integration.py
```

The fixture drives the real OpenCode form API with synthetic preferences and a temporary Engram store. It submits Approve, Reject, and Defer, then exercises dismissal. Expect the check to report **one memory and three explicit labels**. Approval saved the memory. Rejection and deferral provided labels while leaving the proposed memory unsaved. Dismissal provided no label.

## Exercise a model, tool, and skill review

```sh
python3.12 -B gateway/opencode/test_decision_review_integration.py
```

The fixture uses an actual local read, a synthetic model decision in a fixture ledger, and one loaded skill. It exercises approval, rejection, and deferral against the OpenCode forms. Find the export assertions in [the fixture](../../gateway/opencode/test_decision_review_integration.py). The export records the reviewed choice without the path the read tool received. Ordinary tool activity produced no label before review.

## Try reviewing a choice during ordinary work

In a fresh regular OpenCode process, finish a small task in a repo, then say **Review the tool choice from my previous task**. The form shows the latest eligible choice observed in that session. Choose an explicit label only if you want a training record for that decision. If the form says no observation is available, use a task that actually made a tool call.

The fixture does not add rows to your personal store. Use the [how-to guides](../how-to.md) to export actual reviews from your profile, and the [reference](../reference.md) to interpret each label.
