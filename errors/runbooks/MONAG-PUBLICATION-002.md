# MONAG-PUBLICATION-002: The Planfile store could not be verified

## Error DSL

```log-error-dsl
{"category":"DEPENDENCY","causes":["Planfile is not running or answers too slowly","The route points to the store of another repository","The Planfile version does not send the X-Planfile-Repository and X-Planfile-Store-Identity headers"],"code":"MONAG-PUBLICATION-002","doNot":["Do not disable the store check","Do not create the ticket in another repository"],"meaning":"The address did not answer as the Planfile store of that repository. The diagnostic stays a local proposal.","owner":"service:monag","relatedEventTypes":["validation_failed","error_raised"],"remediation":["Read the two headers from the configured address","Correct the route, or start the Planfile service of that repository","Run the command again; the diagnostic key prevents a duplicate"],"schema":"wellmanifest.logs/error/v1","severity":"ERROR","title":"The Planfile store could not be verified","verification":["curl -sI 'http://127.0.0.1:<port>/tickets?view=summary&limit=1' | grep -i x-planfile","monag autodiagnose --feed-planfile"],"version":1}
```

## Situation

`monag autodiagnose --feed-planfile` listed `planfile_store_unverified` under `errors`.

## Meaning

The address did not answer as the Planfile store of that repository. The diagnostic stays a local proposal.

## Safe resolution

1. Read the two headers from the configured address.
2. Correct the route, or start the Planfile service of that repository.
3. Run the command again; the diagnostic key prevents a duplicate.

## Verification

Run:

```sh
curl -sI 'http://127.0.0.1:<port>/tickets?view=summary&limit=1' | grep -i x-planfile
monag autodiagnose --feed-planfile
```

## Do not

- Do not disable the store check.
- Do not create the ticket in another repository.

## Related events

- `validation_failed`: a check did not pass.
- `error_raised`: the message was written to the result.
