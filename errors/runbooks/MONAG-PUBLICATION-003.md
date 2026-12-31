# MONAG-PUBLICATION-003: The publication of a diagnostic is not confirmed

## Error DSL

```log-error-dsl
{"category":"TRANSPORT","causes":["Planfile refused the request","The connection ended before the answer","The answer or the GitHub receipt names another ticket or repository"],"code":"MONAG-PUBLICATION-003","doNot":["Do not create the ticket by hand before you looked for the dedupe label","Do not report the diagnostic as published without a receipt"],"meaning":"The request failed or the answer did not match the diagnostic. The ticket may already exist: saved_local means that Planfile has it.","owner":"service:monag","relatedEventTypes":["validation_failed","error_raised"],"remediation":["Read state, ticket_id and http_status in the github_sync row","Look for the dedupe label of the diagnostic in Planfile","Run the command again after the cause is fixed; the same key is used"],"schema":"wellmanifest.logs/error/v1","severity":"ERROR","title":"The publication of a diagnostic is not confirmed","verification":["curl -s 'http://127.0.0.1:<port>/tickets?view=summary&label=dedupe:<key>' | jq length","monag autodiagnose --feed-planfile"],"version":1}
```

## Situation

`monag autodiagnose --feed-planfile` listed `planfile_http_error` or `planfile_publication_unconfirmed`. The row in `github_sync` has the state and, if known, `ticket_id` and `http_status`.

## Meaning

The request failed or the answer did not match the diagnostic. The ticket may already exist: saved_local means that Planfile has it.

## Safe resolution

1. Read state, ticket_id and http_status in the github_sync row.
2. Look for the dedupe label of the diagnostic in Planfile.
3. Run the command again after the cause is fixed; the same key is used.

## Verification

Run:

```sh
curl -s 'http://127.0.0.1:<port>/tickets?view=summary&label=dedupe:<key>' | jq length
monag autodiagnose --feed-planfile
```

## Do not

- Do not create the ticket by hand before you looked for the dedupe label.
- Do not report the diagnostic as published without a receipt.

## Related events

- `validation_failed`: a check did not pass.
- `error_raised`: the message was written to the result.
