# Rollback evidence gate

Status: Current

## Outcome

Every non-draft pull request must contain one machine-readable `rollback-evidence` JSON block. The block records whether the safe response is rollback or forward recovery, the trigger, ordered procedure, post-action validation, owner, data implications, and recovery objective.

This gate checks that concrete instructions exist and are structurally complete. It does not execute rollback, prove that commands are correct, authorize a release, or replace human review.

## Safety model

The workflow uses `pull_request_target` only to load trusted default-branch code. It checks out the exact pull-request base SHA, disables persisted Git credentials, never checks out pull-request-head content, uses read-only `contents` permission, and pins external actions to immutable commits.

Draft pull requests are skipped by the workflow. Editing the pull-request body triggers a fresh decision. Synchronizing code also reruns the gate so the evidence remains visible on the current head.

## Evidence contract

Use exactly one fenced block named `rollback-evidence` containing strict JSON with these keys:

- `schema_version`: integer `1`;
- `strategy`: `rollback` or `recovery`;
- `trigger`: observable failure, alert, metric, status, or deployment condition;
- `procedure`: ordered non-empty list naming concrete operations such as revert, restore, switch, restart, or redeploy;
- `validation`: non-empty post-action list naming concrete checks, queries, health probes, tests, or smoke validation;
- `owner`: accountable person or operational role;
- `data_impact`: identifies affected data/schema/queues/requests and compatibility, preservation, restore, replay, or retry handling;
- `recovery_objective`: measurable numeric duration, RTO, or percentage target.

Unknown keys, duplicate blocks, placeholders, malformed JSON, empty lists, and oversized input fail closed. The template contains guidance text, not valid final evidence; authors must replace every example.

## Local verification

```bash
python -m unittest tests/test_validate_rollback_evidence.py -v
python scripts/validate_rollback_evidence.py \
  --event /path/to/pull-request-event.json \
  --output /tmp/rollback-evidence.json
```

Exit `0` passes, `2` means valid input did not satisfy policy, and `3` means the event or input could not be trusted.

## Activation and bootstrap

After the workflow exists on the default branch and has run at least once, require the stable `rollback-evidence` status check in the default-branch ruleset or branch protection. The bootstrap commit must use the existing review and rollback controls because the new workflow cannot protect itself before publication.

Live acceptance must prove both sides with temporary pull requests: missing or placeholder evidence fails and blocks merge; concrete evidence passes the workflow. Close probes without merging and delete their branches.

## Risks and limitations

- Structural completeness cannot prove that the procedure is technically correct or current; reviewers remain accountable for its quality.
- The gate applies to every non-draft pull request because authors could otherwise evade a label- or path-based definition of “release-ready.”
- Repository administrators may bypass protections unless administrator bypass is separately disabled.
- Rollback may be unsafe after destructive data changes; use the `recovery` strategy and describe forward repair, restoration, replay, and compatibility implications.

## Rollback of this gate

1. Remove `rollback-evidence` from required status checks.
2. Revert `.github/workflows/rollback-evidence.yml`.
3. Revert `scripts/validate_rollback_evidence.py`, its tests, the pull-request template, and this document.
4. Confirm the existing `independent-review` protection and all earlier CI checks remain required and unchanged.

Never remove the workflow before the required check, because doing so can leave pull requests permanently blocked.
