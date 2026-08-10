## Outcome

Explain the user-visible or operational outcome.

## Verification

List the checks and evidence that support this change.

## Rollback or recovery evidence

Replace every example value below with instructions for this change. Use `strategy: "recovery"` when reverting is unsafe or impossible.

```rollback-evidence
{
  "schema_version": 1,
  "strategy": "rollback",
  "trigger": "Describe the observable evidence that requires rollback or recovery.",
  "procedure": [
    "Describe the first exact, bounded action.",
    "Describe any following action in execution order."
  ],
  "validation": [
    "Describe how restored service and data integrity will be verified."
  ],
  "owner": "Name the accountable person or on-call role.",
  "data_impact": "Explain data compatibility, restoration, replay, or why no data is affected.",
  "recovery_objective": "State the expected recovery time or another measurable completion target."
}
```

## Risks and limitations

List residual risks, exclusions, and assumptions.
