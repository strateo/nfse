# Layout migration and fiscal acceptance

Produção Restrita selects `Layout.NT009_R2` (`nt009-r2-20261124`).
The [official November 24 archive](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/producao-restrita/esquemas-xsd-producao-restrita-20261124.zip)
has SHA-256 `1ca83c1a7929f6d5684c9a17700fe3d3a375e4ea12b7ccb832bfc369768902c0`.
The new DPS layout requires `indDest` directly under `infDPS`. The restricted
SEFIN DPS lookup accepts the 42-digit numeric ID without its XML `DPS` prefix.
The signed XML and the normalized emission result use the prefixed ID. Earlier
layout identities still select their original builders and schemas. The dated
observations below describe earlier acceptance checks.

Restricted SEFIN can return the NFS-e ID in the emission receipt's `idDps`.
The client derives the DPS identity from the embedded declaration only after
checking it against the submitted DPS. The original receipt stays available
as `EmissionResult.raw`. Cancellation lookups can return a single matching
document under `eventos[].arquivoXml`.

This is the execution record and runbook for [issue #4](https://github.com/strateo/nfse/issues/4).
Offline tests, an HTTP acceptance response and issuer tax compliance are separate
claims. No live government calls were made while preparing this runbook.

For the fiscal deadlines by regime and operation, see the
[Ato Conjunto nº 7/2026 table](research/nfse-nacional-learnings.md#nfs-e-fiscal-deadlines-under-ato-conjunto-72026).
Those dates govern the issuance obligation for IBS/CBS purposes. The release
dates below refer to technical deployment of NT 009.

## Published layouts checked on 2026-11-09

| Public API | Exact bundled release | Officially documented availability |
| --- | --- | --- |
| `Layout.V1_01` | `v1.01-20260209` | Production; NT 004 plus the NT 007 retention domain, per the October 29 notice |
| `Layout.NT009_R1` | `nt009-r1-20261020` | Produção Restrita only; NT 009 v1.0 release 1 |
| `Layout.NT009` | Compatibility alias of `Layout.NT009_R1` | Same release 1; its existing enum name and value remain unchanged |
| `Layout.NT009_R2` | `nt009-r2-20261124` | Produção Restrita; release 2, added after this table was first checked |
| NT 009 releases 3 and 4 | Not implemented | No XSD published as of 2026-12-01 |

`environment.layout.release` identifies the exact bundled release. Neither the
environment nor the alias changes with the calendar. The official schedule,
rechecked on 2026-12-01 below, puts releases 1–3 in production on 2026-12-07;
it does not establish an exact rejection date for old XML.

The published ZIPs were fetched in memory and hashed. All 10 XSD files bundled
from each archive matched their upstream bytes; no official file was edited.
Production's ZIP also contains seven XSDs outside the current package's scope.

| Official archive | SHA-256 |
| --- | --- |
| [Production 2026-02-09](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/documentacao-atual/nfse-esquemas_xsd-v1-01-20260209.zip/@@download/file) | `e7935cbd9470527c6cc32984c1b2263e614183bf0139ce2733eaaed2de9a8072` |
| [Produção Restrita 2026-10-20](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/producao-restrita/esquemas_prod_restrita_20261020.zip/@@download/file) | `25fdcecc651a67a216496ab10d7566631e6ed10f721e37d62c7845dadb0ea267` |

Sources checked: [production documentation](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/documentacao-atual),
[test documentation](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/producao-restrita),
[RTC specifications](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/rtc),
[deployment updates](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/atualizacoes-e-implantacoes),
and the [October 29 notice](https://www.gov.br/nfse/pt-br/noticias/nfs-e-nacional-confira-oas-rientacoes-sobre-leiaute-em-producao-regras-de-preenchimento-de-ibs-cbs-e-status-da-nota-tecnica-009).

## Later-layout implementation boundary

### Official schedule recheck: 2026-12-01

The [NT 009 release schedule](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/atualizacoes-e-implantacoes/cronograma-das-releases-da-nota-tecnica-009),
published 2026-11-27, replaces the October 29 notice's December 1 target.
Releases 1 and 2 enter production on 2026-12-07. Release 3 enters Produção
Restrita and production together on 2026-12-07, and release 4 (Simples
Nacional changes) on 2026-12-24, so neither has a test window. Release 3 also
changes the NFS-e key composition, pending a new NT 009 version. The
[production documentation](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/documentacao-atual)
still links the 2026-02-09 bundle, whose archive hash matches the table above.
The [test documentation](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/producao-restrita)
links the 2026-11-24 bundle bundled here; all 10 XSD files match it, ignoring
line endings. No XSD is published for releases 3 or 4. Details and the cIndOp
date discrepancy are in the [learnings](research/nfse-nacional-learnings.md#nt-009-migration-boundary).

### Official publication recheck: 2026-11-16 UTC

The official [test documentation](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/producao-restrita)
still lists only `NFSe-ESQUEMAS_XSD-PRODREST-v1.01-20261020` (page updated
2026-10-20). The [production documentation](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/documentacao-atual)
still lists `NFSe-ESQUEMAS_XSD-v1.01-20260209` (page updated 2026-11-04).
The [RTC page](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/rtc)
publishes NT 009 v1.01 and its Anexo VI spreadsheet, but no matching later-release
XSD bundle was linked on these pages. The [deployment updates](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/atualizacoes-e-implantacoes)
still identify the 2026-10-20 release-1 changes in Produção Restrita. The
[October 29 notice](https://www.gov.br/nfse/pt-br/noticias/nfs-e-nacional-confira-oas-rientacoes-sobre-leiaute-em-producao-regras-de-preenchimento-de-ibs-cbs-e-status-da-nota-tecnica-009)
continues to target December 1 for releases 1–3, with a formal schedule to follow.

This recheck concerns published links and rollout statements, not freshly
downloaded archive hashes or observed runtime layout support. The archive hashes
above remain the November 9 observations. No later layout is implemented or
enabled on the strength of a spreadsheet, unofficial schema or calendar date.
Issue #4 cannot close on the currently available source evidence.

The [NT 009 v1.01 specification](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/rtc/nota-tecnica-009-se-cgnfs-e-v-1-01.pdf)
describes `opSimpNac=4`, `regApIBSCBSSN`, `cAtvSN`, and relocation of
`indDest`/`dest`. These must not be emitted into the release-1 schemas or enabled
by a date switch. The current IBS/CBS model remains partial.

When the corresponding official XSD is published:

1. Record its URL, download date, SHA-256 and documented environment availability.
2. Add an explicit layout for that release, keeping `V1_01` and `NT009_R1` behavior.
   Copy the upstream schema files unchanged into a separate bundle.
3. Implement the new fields and element positions against that bundle, including
   applicable mandatory recipient/acquirer data. Revisit BM-related guards if
   municipal-benefit support is added.
4. Test build, XSD validation, signing and regression compatibility for every
   supported layout. Confirm `opSimpNac=4` and relocated fields fail under older
   layouts instead of being silently omitted.
5. Change an environment's default only after its deployment is documented and
   acceptance is tested for that exact release. Keep an evidence record below.

## Issuer-authorized Produção Restrita run

Before a live run, obtain explicit issuer authorization for emission and, if
used, cancellation. Use an appropriate A1 certificate and reviewed issuer,
recipient, service and tax inputs. This document and issue #4 grant no such
authorization. The script uses Produção Restrita endpoints only.

Use the checkout's virtual environment with the reviewed package installed.
On this Windows checkout the verified offline command is:

```powershell
.venv\Scripts\python -W error::ResourceWarning -m unittest discover -s tests
```

Start with a private output directory and the dry run below. Replace the
placeholders with reviewed values. The password comes from a hidden prompt or
`NFSE_PFX_PASSWORD`; do not place it in command-line arguments.

```powershell
.venv\Scripts\python scripts/smoke_producao_restrita.py `
  --pfx '<private A1 path>' --c-loc-emi '<issuer IBGE code>' `
  --op-simp-nac 3 --p-tot-trib-sn '<reviewed percentage>' `
  --c-trib-nac '<reviewed national service code>' `
  --out '<private artifact directory>' --dry-run
```

Supply the recipient/address and other fiscal options required for the reviewed
case; `--help` lists them. A successful dry run proves only construction, local
XSD validation, signing and persistence. It makes no SEFIN/ADN requests.

After review and issuer authorization, run the reviewed inputs without
`--dry-run`, adding `--check-dps-absence --check-recovery --cancel --adn-last-nsu <reviewed cursor>
--adn-max-batches 10` for the full probe. `--cancel` registers cancellation of
the newly issued test document. A new invocation allocates a new nDPS; after an
interruption, recover the saved signed DPS with `SefinClient.recover()` instead
of blindly rerunning issuance. The number file is a serial test-run counter,
not a production or concurrent allocator.

The runner records these observations:

- Optional unknown-DPS lookup: `--check-dps-absence` calls `GET /dps/{id}` for
  the reserved, persisted DPS before issuance. It stops before sending if the
  lookup already resolves to an NFS-e or fails. The existing client policy is
  unchanged: only a JSON-object 404 returns `None`; an empty/HTML 404 remains a
  `TransportError`. Failure status/body are retained in the private report;
  the allowlisted summary includes only the outcome, status and recognized codes.
  Success does not invent an HTTP status absent from the client's public return.
  A dry run makes no lookup, even when this flag is set.
- Issuance and query: compare the queried XML to the saved emission response,
  using canonical XML to ignore declaration/attribute-order differences.
- Same-document recovery: re-read the saved signed bytes, recover using the same
  DPS Id, and require the same access key and fiscal XML. This may re-send the
  same bytes if the service reports the Id absent; it never allocates a new Id.
- Cancellation: persist the signed request, register it, then query event 101101
  and compare the returned event with the registration response.
- ADN: follow strictly increasing cursors until exhaustion or the request bound.
  An empty queue without any document batch is `not_observed` for progression.
  Reaching the bound is `not_observed` for exhaustion, not proof of an empty queue.
  There are no retry waits or unbounded polling. This probe does not persist ADN
  documents or a durable cursor; it is not a distribution consumer.

## Additional cases required by issue #4

Review and authorize each live case separately. An issuer certificate does not
authorize impersonating a different tax regime. Use an appropriate issuer for
MEI, ME/EPP and Não Optante checks; one issuer's successful note does not cover
the others.

- Confirm SEFIN accepts an authenticated call with the default
  `Certificate.ssl_context()`, including its TLS renegotiation path. A Windows
  certificate-store request does not establish the Python/OpenSSL behavior.
- Exercise a CNPJ recipient without an address. The smoke CLI now permits
  omitting the entire national address, matching the builder's E0235 behavior;
  partial addresses still fail locally. Foreign recipients still need an address.
- Verify E0713 for a Não Optante using `indTotTrib`, and percent/amount totals
  for MEI and ME/EPP. The current smoke CLI intentionally constructs only its
  existing regime-specific total choices and cannot exercise that whole matrix.
  A separately reviewed case runner is still required; do not bypass offline
  guards implicitly or claim these cases from a default smoke run.
- Verify the NT 009 foreign no-NIF address rule (#12) and municipal agreement
  lookup (#13) independently. The agreement endpoint has no competence-date
  parameter and cannot prove historical agreement validity.

No live acceptance run or real-document fixture was produced by this preparation.
Later-release support, reviewed fiscal inputs, issuer authorization and observed
SEFIN/ADN results remain outstanding.

## Private evidence and public summary

Keep `report.json`, signed DPS, NFS-e XML, cancellation XML and PDF files private.
They can contain tax identifiers, names, addresses, service details, keys and
server response bodies. The output directory and console logs need the same
private handling as the certificate's fiscal data.

`acceptance-summary.json` is an allowlisted summary: package version, environment,
exact layout release, UTC timestamps, mode, fixed check names, outcomes and
recognized response codes. It includes HTTP status only when exposed by a
failure; success HTTP status is not invented. It excludes identifiers, XML,
free-text server descriptions, raw bodies and paths. Review the summary before
publishing it; the tool never uploads it. The package version does not identify
an unreleased checkout: record the reviewed commit separately.

`passed`, `failed`, `not_run` and `not_observed` have distinct meanings. A zero
exit code means the requested operations completed; it does not establish full
acceptance if recovery/cancellation were omitted or ADN progression/exhaustion
was not observed. A recovered transport error remains visible as an earlier
failed observation rather than being erased.

For an authorized public acceptance record, add only:

- Reviewed commit/release and the inspected summary, with its exact environment,
  layout and UTC run date.
- Each requested step's observed result and response codes. Mark unrun or
  unobserved steps explicitly; do not infer eventual ADN availability.
- Fixture provenance and a separate disclosure review before adding any
  sanitized regression fixture. Keep real fiscal documents out of the repository.
- Remaining limits: local signature checks do not establish certificate-chain
  trust; technical API acceptance does not establish issuer tax compliance.

Issue #4 remains open until a selected later layout has been implemented against
its official bundle and the issuer-authorized acceptance evidence is recorded.
