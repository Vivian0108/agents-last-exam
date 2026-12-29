# Month-end reconciliation prototype

The agent reconciles synthetic accounts receivable records for a fixed cutoff.
The task card and `input/` contain the public contract and inputs. The evaluator
requires `reference/expected.json`, staged by ALE after the agent completes.
The reference is not part of this source package.

## Data staging

Create a task-data directory with this layout:

```text
<data-root>/business_finance/month_end_reconciliation/base/
├── input/             # copy the files from this package's input/
└── reference/
    └── expected.json  # obtained separately from the task operator
```

For the Docker `local:` backend, keep the data root on the host and configure
`task_data_source: local:<data-root>`. ALE copies only `input/` before the
agent run and copies `reference/` for evaluation. For a baked image, package
the reference separately as the framework's password-protected `reference.7z`
and supply the password through the standard host environment. Other backends
must provide an access-controlled reference staging location.

The current case and reference have been exposed during development; they
should not be treated as a secret benchmark test set. Create and validate new
cases before a public benchmark release.

## Validation status

This is a small prototype, not part of the published task lists. A local
Docker smoke has exercised the local data-staging backend, setup, a
non-agent solver, reference staging, and evaluation. It has not been
reviewed by an accounting professional or validated in a full ALE agent run.

## GitHub Actions trial

`.github/workflows/reconciliation-agent.yml` runs manually on a standard
Ubuntu runner using a task-specific lightweight container rather than the
official ALE image. The container and its Codex launch have been smoke-tested;
an authenticated agent run has not yet been validated.

In the repository's Actions secrets, add:

- `OPENAI_API_KEY`: a key with access to the configured Codex model.
- `ALE_RECONCILIATION_REFERENCE`: the complete JSON content of the separate
  `reference/expected.json`. Never commit it or paste it into a workflow log.

The current development reference is under the operator's ignored
`.logs/reconciliation-task-data/` directory. Set the secrets through GitHub's
web interface, push the task and workflow to a trusted branch, and start
**Reconciliation agent trial** from the Actions tab. Do not run this workflow
from an untrusted branch: the workflow receives the secrets and runs an agent.
GitHub runner minutes and model API calls may be billed separately.

The lightweight runner calls ALE's per-unit lifecycle and performs checks
for this task's host imports, Docker, and judge requirements. It deliberately
does not run the standard CLI's all-task dependency preflight. This is a
task-specific trial, not validation of the official ALE Docker image or
the full benchmark.
