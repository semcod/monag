# Error catalog (MONAG)

`wellmanifest/logs` error catalog of Monag. It covers the publication of diagnostics to
Planfile. The program writes the text, not the code;
the table links the two. Findings about observed repositories are not errors of Monag.

- Contract: `wellmanifest.logs/contract/v0.5` (`72e16ac823359879e01722e1e3e7017f50524c8cdf54e8eaec9d8802bc804e36`)
- Catalog: [`catalog.v1.json`](catalog.v1.json)
- Validate: `python3 standard/logs_check.py error-adoption --root <wellmanifest/logs checkout> --catalog <this repo>/errors/catalog.v1.json`

| Code | Text in the result | Severity | Category |
| --- | --- | --- | --- |
| [`MONAG-PUBLICATION-001`](runbooks/MONAG-PUBLICATION-001.md) | `publication_configuration_invalid` | `ERROR` | `CONFIGURATION` |
| [`MONAG-PUBLICATION-002`](runbooks/MONAG-PUBLICATION-002.md) | `planfile_store_unverified` | `ERROR` | `DEPENDENCY` |
| [`MONAG-PUBLICATION-003`](runbooks/MONAG-PUBLICATION-003.md) | `planfile_http_error`, `planfile_publication_unconfirmed` | `ERROR` | `TRANSPORT` |
| [`MONAG-PUBLICATION-004`](runbooks/MONAG-PUBLICATION-004.md) | `diagnostic_scope_unconfirmed` | `WARNING` | `CONTRACT` |
