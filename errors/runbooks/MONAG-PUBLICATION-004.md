# MONAG-PUBLICATION-004: The scope of a diagnostic is not confirmed

## Error DSL

```log-error-dsl
{"category":"CONTRACT","causes":["The repository has no route","The observed and the target repository differ","The diagnostic has no valid code or its scope text is too long"],"code":"MONAG-PUBLICATION-004","doNot":["Do not change the target to a repository that was not observed"],"meaning":"Monag could not show that the observed repository, the target and a configured route are the same. It keeps the diagnostic as a local proposal.","owner":"service:monag","relatedEventTypes":["validation_failed","error_raised"],"remediation":["Compare observed_repository, target_repo and code of the diagnostic","Add a route if this repository may receive diagnostics"],"schema":"wellmanifest.logs/error/v1","severity":"WARNING","title":"The scope of a diagnostic is not confirmed","verification":["monag autodiagnose --json","echo \"$MONAG_PLANFILE_PUBLICATION_ROUTES\" | jq keys"],"version":1}
```

## Situation

`monag autodiagnose --feed-planfile` listed `diagnostic_scope_unconfirmed` under `errors`.

## Meaning

Monag could not show that the observed repository, the target and a configured route are the same. It keeps the diagnostic as a local proposal.

## Safe resolution

1. Compare observed_repository, target_repo and code of the diagnostic.
2. Add a route if this repository may receive diagnostics.

## Verification

Run:

```sh
monag autodiagnose --json
echo "$MONAG_PLANFILE_PUBLICATION_ROUTES" | jq keys
```

## Do not

- Do not change the target to a repository that was not observed.

## Related events

- `validation_failed`: a check did not pass.
- `error_raised`: the message was written to the result.
