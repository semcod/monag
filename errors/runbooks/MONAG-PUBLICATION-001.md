# MONAG-PUBLICATION-001: The publication settings are not valid

## Error DSL

```log-error-dsl
{"category":"CONFIGURATION","causes":["MONAG_PLANFILE_PUBLICATION_ROUTES is not a JSON object of repository names and addresses","An address is not a plain http loopback address with a port","The sprint name has characters that are not allowed"],"code":"MONAG-PUBLICATION-001","doNot":["Do not put a user name or a password in the address","Do not route diagnostics to a remote address"],"meaning":"Monag stopped before it sent anything. The routes or the sprint name could not be used.","owner":"service:monag","relatedEventTypes":["validation_failed","error_raised"],"remediation":["Correct MONAG_PLANFILE_PUBLICATION_ROUTES, for example {\"owner/repo\": \"http://127.0.0.1:18769\"}","Use letters, digits, - and _ in the sprint name","Run the command again"],"schema":"wellmanifest.logs/error/v1","severity":"ERROR","title":"The publication settings are not valid","verification":["echo \"$MONAG_PLANFILE_PUBLICATION_ROUTES\" | jq .","monag autodiagnose --feed-planfile"],"version":1}
```

## Situation

`monag autodiagnose --feed-planfile` listed `publication_configuration_invalid` under `errors`.

## Meaning

Monag stopped before it sent anything. The routes or the sprint name could not be used.

## Safe resolution

1. Correct MONAG_PLANFILE_PUBLICATION_ROUTES, for example {"owner/repo": "http://127.0.0.1:18769"}.
2. Use letters, digits, - and _ in the sprint name.
3. Run the command again.

## Verification

Run:

```sh
echo "$MONAG_PLANFILE_PUBLICATION_ROUTES" | jq .
monag autodiagnose --feed-planfile
```

## Do not

- Do not put a user name or a password in the address.
- Do not route diagnostics to a remote address.

## Related events

- `validation_failed`: a check did not pass.
- `error_raised`: the message was written to the result.
