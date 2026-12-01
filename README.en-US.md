# NFS-e Nacional

<p align="center">
  <img src="assets/icon.png" width="128" alt="NFS-e Nacional icon">
</p>

<p align="center">
  Python client for issuing, querying, and cancelling Brazil’s national-standard service invoices.
</p>

<p align="center">
  <a href="https://github.com/strateo/nfse/actions/workflows/tests.yml"><img src="https://github.com/strateo/nfse/actions/workflows/tests.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/strateo/nfse/releases/tag/v0.1.4"><img src="https://img.shields.io/badge/release-v0.1.4-104A58" alt="v0.1.4"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-104A58" alt="MIT"></a>
</p>

<p align="center">
  <a href="README.md">Português (Brasil)</a> · <strong>English (US)</strong>
</p>

Python 3.11+ client for Brazil's NFS-e Padrão Nacional. It covers issuing through SEFIN Nacional, cancellation, queries, and DF-e distribution through ADN.

Independent, early-stage software; not an official government SDK. Offline tests do not establish acceptance by SEFIN, production readiness, or the correct tax treatment for a particular issuer. Consult the [official documentation](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica) for current requirements.

Dependencies: `lxml`, `cryptography`, `reportlab` (DANFSe PDF). HTTP uses the standard library.

Install from a checkout with `python -m pip install .`. This repository provides a library, not a hosted issuer service. Persist documents and allocate DPS numbers in your application.

## Highlights

- DPS builders for production and Produção Restrita layouts.
- A1 certificate handling (e-CNPJ holder, validity and key-usage checks), XML signatures and official XSD validation.
- SEFIN issuance, recovery, queries and cancellation; ADN distribution.
- Local DANFSe PDFs with explicit Unicode fallback fonts.
- Decimal amounts and offline validation guards.

## Quick start

Clone this repository, then install it in a virtual environment:

```sh
git clone https://github.com/strateo/nfse.git
cd nfse
python -m venv .venv
.venv/Scripts/python -m pip install .
```

On Linux and macOS, use `.venv/bin/python`. Python 3.11 or newer is required.

## Alphanumeric CNPJ schema limitations

The CPF/CNPJ validators and the recipient CNPJ field accept alphanumeric CNPJ,
but this does not establish full issuance support for an issuer whose CNPJ contains
letters. The production bundle dated 2026-02-09 retains numeric-only DPS, NFS-e
and event identifier patterns. In the 2026-10-20 test bundle, the `chNFSe` pattern
also disagrees with the CNPJ position in related identifiers. These cases can fail
local XSD validation; live SEFIN acceptance is unverified. Official schemas are
preserved without speculative broadening of these patterns. Check the bundles in
the [official documentation](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/documentacao-atual).

## Usage

`build_dps` issues through the own-application channel: use series 1 through 49999
(E0010). Competence must not be after the Brasília emission date (E0015).
Identifiers for other channels remain available through `dps_id`.

The example omits `pAliq`. For ME/EPP with ISS assessed through Simples
(`regApTribSN=1`), the current model, which cannot emit the municipal-benefit
`BM` group, requires omitting the rate without withholding (E0625/E0631).
With withholding (`tpRetISSQN=2` or `3`), it requires a rate between 1.80% and
5.00% (E0621/E0628 and E0595). Invalid values are rejected, never silently removed.
Other municipal rules, such as E0617 for non-optantes, still require municipality
parameter lookup; offline validation does not guarantee SEFIN acceptance.

`totTrib` follows the provider's regime: MEI must not send `pTotTribSN` (E0710),
ME/EPP must not send `indTotTrib` (E0712), and Não Optante must send neither
(E0713), which leaves `TotalTax.percent()` or `TotalTax.amount()`. A CNPJ
recipient's address is optional: SEFIN does not run E0235 on a provider DPS.

The default `dhEmi` is backdated by five seconds to allow for SEFIN clock skew.
During the first five seconds after Brasília midnight, this can fall on the
previous day and reject today's `dCompet` (E0015). Schedule issuance after this
window or retry; the library does not silently change competence or remove the
safety margin.

```python
from datetime import date
from decimal import Decimal

from nfse_nacional import dps as d, schemas, signing
from nfse_nacional.certificate import Certificate
from nfse_nacional.client import SefinClient
from nfse_nacional.environment import PRODUCAO_RESTRITA as ENV
from nfse_nacional.errors import RejectionError, TransportError

cert = Certificate.from_pfx_file("empresa.pfx", "senha")
cert.check(cnpj="11222333000181")  # e-CNPJ holder, validity and key usage
sefin = SefinClient(cert.ssl_context(), ENV)

note = d.Dps(
    cLocEmi="3550308", serie="900", nDPS=next_number(),  # atomic counter per (CNPJ, serie)
    dCompet=date(2026, 11, 3),
    prest=d.Provider(opSimpNac=d.OP_SIMP_NAC_ME_EPP, CNPJ="11222333000181", regApTribSN="1"),
    serv=d.Service(cTribNac="010101", xDescServ="Consultoria em TI", cLocPrestacao="3550308"),
    vServ=Decimal("1500.00"),
    tribMun=d.MunicipalTax(),
    totTrib=d.TotalTax.simples(Decimal("6.00")),
    toma=d.Taker(xNome="Acme Ltda", CNPJ="11444777000161",
                 end=d.Address(xLgr="Av. Paulista", nro="1000", xBairro="Bela Vista",
                               cMun="3550308", CEP="01310100")),
)

root = d.build_dps(note, ENV)          # offline rule checks
signing.sign(root, cert)
schemas.validate(root, ENV.layout)     # official XSD for this environment
xml = signing.to_bytes(root)
save_pending(note.id, xml)             # persist BEFORE sending

try:
    result = sefin.emit(xml)
except TransportError:
    result = sefin.recover(xml, note.id)  # same XML, never a new nDPS
except RejectionError as e:
    print(e.codes)                         # e.g. ['E0712']
```

Cancellation uses `events.build_cancellation(...)`, then `signing.sign` and `sefin.register_event(key, xml)`. Distribution uses `AdnClient(cert.ssl_context(), ENV).fetch_dfe(last_nsu)` in a loop until `batch.exhausted`, persisting `batch.last_nsu` after each batch only when it is not `None`.

### Common rejections

| Answer | Meaning | What to do |
| --- | --- | --- |
| HTTP 403 with an HTML body | SEFIN refused or never received the client certificate. | Check the certificate with `cert.check()` and use `cert.ssl_context()` unchanged. |
| E0008 | `dhEmi` is later than SEFIN's processing time. | Keep the default `dhEmi`; fix the machine clock. |
| E0014 | The DPS identifier already produced an NFS-e. | Call `sefin.recover(xml, note.id)` with the saved XML; never renumber first. |
| E0015 | `dCompet` is after the emission date. | Retry after the first seconds past Brasília midnight. |
| E0116 | The municipality has a CNC record for the provider and `IM` is missing. | Send `Provider.IM`. |
| E0120 | `IM` was sent but the municipality has no CNC record for the provider. | Omit `Provider.IM`. |
| E0710, E0712, E0713 | The `totTrib` choice does not match the regime. | Use the `TotalTax` constructor allowed for the regime. |

Recovery checks the returned access key and embedded DPS against the saved DPS
and client environment. If it raises `DocumentMismatchError`, keep the saved
bytes and reconcile with the authority before another issuance attempt.
The identity check works independently of the bundled output XSD.

### Read an authorized NFS-e

```python
from nfse_nacional.nfse import read_nfse

summary = read_nfse(result.nfse_xml)
print(summary.nNFSe, summary.dhProc, summary.vLiq)
```

Amounts are `Decimal`, and absent tax totals return `None`. The reader extracts
fields from retained XML. It does not verify authorization or the signature.

### Check the municipal agreement before issuing

Use the same mTLS context and environment as issuance:

```python
from nfse_nacional.client import ParametrosClient

parameters = ParametrosClient(cert.ssl_context(), ENV)
agreement = parameters.get_convenio("3550308")  # seven-digit IBGE municipality code
print(agreement["parametrosConvenio"])
```

The method returns the original JSON, including `mensagem` and
`parametrosConvenio`, without converting flags to booleans. HTTP 400/404 responses
with `mensagem` raise `RejectionError`; inspect `exception.messages` for the
message and `exception.body` for the JSON. This API does not document E-codes in
these responses, so the message code is `UNKNOWN`. Connection failures and
unexpected responses raise `TransportError`, as with the other clients.

This query accepts no competence date and does not establish historical agreement
validity or determine a service's tax rate. Assess the parameters before calling
`sefin.emit`; the client does not alter the DPS or automatically apply tax rules.
Rate and benefit queries do not yet have methods in this library. See the
[verified official contract and its limits](docs/research/nfse-nacional-learnings.md#municipal-parameters-api).

### DANFSe (PDF)

The PDF is rendered locally as a single A4 page targeting NT 008/2026 v1.02:

```python
from nfse_nacional.danfse import Watermark, render_danfse

pdf = render_danfse(result.nfse_xml)                       # authorized NFS-e XML from emit()
pdf = render_danfse(result.nfse_xml, watermark=Watermark.CANCELLED)  # after a 101101 cancellation event
```

Cancellation and substitution are separate events, not part of the NFS-e XML, so pass the watermark yourself. In Produção Restrita the document says "NFS-e SEM VALIDADE JURÍDICA" automatically.

## Smoke test in Produção Restrita

`scripts/smoke_producao_restrita.py` runs the whole cycle against the test environment with your real A1 certificate:
- certificate check
- ADN mTLS check
- `HEAD /dps`
- build, validate and sign the DPS
- emit, then render the DANFSe
- query the note back
- with `--cancel`, cancel it

It only ever targets Produção Restrita, where notes have no legal validity. The PFX password comes from `NFSE_PFX_PASSWORD` or a hidden prompt.

```bash
.venv/Scripts/python scripts/smoke_producao_restrita.py --pfx empresa.pfx --c-loc-emi 3550308 --op-simp-nac 3 --p-tot-trib-sn 6.00 --c-trib-nac 010101 --toma-cnpj 11444777000161 --toma-street "Av. Paulista" --toma-number 1000 --toma-district "Bela Vista" --toma-c-mun 3550308 --toma-cep 01310100 --cancel
```

Output:
- Documents, `report.json` (each step with its E-codes) and the DPS number state go to `smoke-output/`.
- `--check-recovery` verifies recovery of the same saved DPS. With `--cancel`, the
  script also queries the registered event. ADN requests are bounded and distinguish
  NSU progression from queue exhaustion. `acceptance-summary.json` excludes
  identifiers, XML and free-text server details; other artifacts and logs remain
  private. See the [acceptance procedure and supported layouts](docs/acceptance.md).
- Every signed document is saved before it is sent.
- `--dry-run` stops before the network.
- `--profile RSA_SHA256` tests the alternative signature profile.

The smoke counter is a single-operator test helper, not a concurrent production
allocator. A real A1/Produção Restrita run is an external fiscal action requiring its
own approval. Its XSD dry run does not prove CEP consistency, account authority or tax
classification. Automated smoke tests use throwaway PKI and dry runs or mocked
clients; they make no government requests.

## Development

### Production layout transition

Status checked on 2026-12-01: the [official NT 009 schedule](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/atualizacoes-e-implantacoes/cronograma-das-releases-da-nota-tecnica-009)
puts releases 1 through 3 in production on 2026-12-07 and release 4 (Simples
Nacional changes) on 2026-12-24. Releases 3 and 4 have no XSD yet and no test
window. `PRODUCAO` still uses the 2026-02-09 layout; `Layout.NT009_R2` covers
test release 2, and `Layout.NT009_R1` (also available as `Layout.NT009`) release 1.
`environment.layout.release` identifies the exact bundled package.
This version does
not implement releases 3 or 4 or switch layouts by date.
Production deployment requires checking the schedule and matching official
bundle; compatibility after the transition has not been established.

### IBS/CBS fiscal deadlines

Ato Conjunto RFB/CGIBS nº 7/2026 updates the NFS-e fiscal deadlines by tax regime
and operation. The release dates above refer to technical deployment of
NT 009. See the [fiscal deadline table](docs/research/nfse-nacional-learnings.md#nfs-e-fiscal-deadlines-under-ato-conjunto-72026).

ADN can accept missing IBS/CBS data even from obligated issuers. Supplying the
group requires the applicable fields and classifications; the current model is
partial, and technical acceptance does not establish tax compliance.
See the [official notice](https://www.gov.br/nfse/pt-br/noticias/nfs-e-nacional-confira-oas-rientacoes-sobre-leiaute-em-producao-regras-de-preenchimento-de-ibs-cbs-e-status-da-nota-tecnica-009)
and [verified rules](docs/research/nfse-nacional-learnings.md).

### Local tests

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e .
.venv/Scripts/python -W error::ResourceWarning -m unittest discover -s tests
```

On Linux and macOS, use `.venv/bin/python` instead of `.venv/Scripts/python`.
The usage example is an application sketch: implement `next_number()` and
`save_pending()` with durable storage before using it.

See [CONTRIBUTING.md](CONTRIBUTING.md) for development and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for bundled material. See [PUBLICATION.md](PUBLICATION.md) for outstanding publication gates.

## License

Project code is available under the [MIT License](LICENSE). Bundled third-party
material retains its own terms; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
