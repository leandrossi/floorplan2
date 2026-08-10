# Independent review gate

Status: Current

## Outcome

Pull requests receive a stable `independent-review` status check. The check passes only when GitHub reports at least one current effective `APPROVED` review that:

- belongs to a login different from the pull request author;
- targets the pull request's exact current head SHA; and
- remains that reviewer's latest substantive state.

`COMMENTED` and `PENDING` reviews do not erase an approval. `CHANGES_REQUESTED` and `DISMISSED` do. A new commit changes the head SHA, so an older approval fails until the new head is reviewed.

Any reviewer's latest `CHANGES_REQUESTED` state blocks the gate even when another current approval exists. A dismissed review cannot count as approval, but does not invalidate a separate current approval.

The check is evidence of identity separation and current-head approval. It does not prove reviewer expertise or replace review quality expectations in `AGENTS.md`.

## Workflow behavior

`.github/workflows/independent-review.yml` runs on:

- pull request creation, reopening, readiness, and synchronization;
- review submission; and
- review dismissal.

The pull-request activity trigger uses `pull_request_target` deliberately so GitHub loads the workflow from the trusted default branch. The job then checks out the exact pull-request **base SHA**, with persisted Git credentials disabled, and executes only that trusted validator. It never checks out or executes pull-request code. The review-event workflow is likewise loaded from the default branch and uses the same explicit base-SHA checkout.

It uses only `contents: read` and `pull-requests: read`. It does not execute repository writes, merge, comment, or expose credentials to review output. The external actions are pinned to immutable commit SHAs.

The validator reads the pull request event, fetches reviews through GitHub's read-only API, and writes `independent-review-gate.json`. The workflow uploads that report even when the policy fails.

Exit meanings:

- `0`: current independent approval exists;
- `2`: valid evidence was inspected but policy is not satisfied;
- `3`: malformed input or an operational/API error prevented a trustworthy decision.

Every non-zero result blocks the workflow job.

## Required repository setting

After this workflow exists on the default branch, a repository administrator must configure the default-branch ruleset or branch protection to:

1. require a pull request before merging; and
2. require the `independent-review` status check.

Without that GitHub setting, the workflow reports failures accurately but an administrator may still merge or bypass checks according to repository policy. Enabling the setting is an external, credentialed change and must be evidenced separately.

The gate itself rejects stale approvals by exact head SHA. Enabling GitHub's “dismiss stale pull request approvals when new commits are pushed” remains recommended defense in depth.

## Local verification

Run the safe synthetic suite:

```bash
python -m unittest tests/test_validate_independent_review.py -v
```

Run an individual offline fixture without a GitHub token:

```bash
python scripts/validate_independent_review.py \
  --event /path/to/pull-request-event.json \
  --reviews /path/to/reviews.json \
  --output /tmp/independent-review-gate.json
```

Never place a real GitHub token in a fixture, command argument, committed file, or evidence package.

## Risks and limitations

- GitHub login separation does not by itself prove organizational independence or review depth.
- A repository administrator may be able to bypass a ruleset, depending on repository policy.
- The first rollout pull request cannot rely on this workflow until it is merged to the default branch; use existing review controls for that bootstrap merge. After bootstrap, verify that a pull request cannot replace the base-SHA validator or workflow with its own version.
- The API path is fail closed: API outages and malformed payloads produce exit `3`, not a pass.

## Rollback

1. Remove `independent-review` from required status checks before removing the workflow.
2. Revert `.github/workflows/independent-review.yml`.
3. Revert `scripts/validate_independent_review.py`, its tests, and this document.
4. Confirm existing test, security, accessibility, and evidence jobs remain unchanged.

Do not remove the workflow first while it is still a required check, because that can leave pull requests permanently blocked.
