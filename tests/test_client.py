import base64
import gzip
import json
import shutil
import ssl
import tempfile
import threading
import unittest
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from lxml import etree

from _certs import PFX_PASSWORD, make_pki
from nfse_nacional.certificate import Certificate
from nfse_nacional.client import AdnClient, ParametrosClient, SefinClient, decode_xml, encode_xml
from nfse_nacional import dps, signing
from nfse_nacional.environment import PRODUCAO, PRODUCAO_RESTRITA
from nfse_nacional.errors import DocumentMismatchError, RejectionError, TransportError
from test_danfse import SEFIN_CERT, make_nfse
from test_dps import me_epp_dps

DPS_ID = "DPS3550308" + "2" + "11222333000181" + "00900" + "0" * 14 + "1"
DPS_RESTRICTED_PATH = f"/SefinNacional/dps/{DPS_ID[3:]}"
KEY = "3550308" + "1" + "2" + "11222333000181" + "0" * 27
NFSE_XML = b'<?xml version="1.0" encoding="UTF-8"?><NFSe xmlns="http://www.sped.fazenda.gov.br/nfse"/>'


class FakeServer:
    """mTLS HTTPS server answering from a {(method, path): (status, body, headers)} table."""

    def __init__(self, pki, tmp: Path):
        (tmp / "ca.pem").write_bytes(pki.ca_pem)
        (tmp / "server.pem").write_bytes(pki.server_cert_pem + pki.server_key_pem)
        self.routes: dict[tuple[str, str], tuple[int, bytes, dict]] = {}
        self.requests: list[tuple[str, str, dict, bytes]] = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def _serve(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                owner.requests.append((self.command, self.path, dict(self.headers), body))
                status, payload, headers = owner.routes.get((self.command, self.path), (500, b"no route", {}))
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(payload)

            do_GET = do_POST = do_HEAD = _serve

            def log_message(self, *args):
                pass

        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(str(tmp / "server.pem"))
        ctx.load_verify_locations(str(tmp / "ca.pem"))
        ctx.verify_mode = ssl.CERT_REQUIRED
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.socket = ctx.wrap_socket(self.httpd.socket, server_side=True)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"https://127.0.0.1:{self.httpd.server_address[1]}"

    def json(self, method, path, status, body, headers=None):
        self.routes[(method, path)] = (status, json.dumps(body).encode(), {"Content-Type": "application/json", **(headers or {})})

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class ClientTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp(prefix="nfse-test-"))
        cls.addClassCleanup(shutil.rmtree, tmp)
        pki = make_pki()
        cls.server = FakeServer(pki, tmp)
        cls.addClassCleanup(cls.server.stop)
        cert = Certificate.from_pfx(pki.client_pfx, PFX_PASSWORD)
        cls.ca_file = str(tmp / "ca.pem")
        cls.context = cert.ssl_context(cafile=cls.ca_file)
        env = replace(PRODUCAO_RESTRITA, sefin_url=cls.server.base + "/SefinNacional",
                      adn_url=cls.server.base + "/contribuintes", parametros_url=cls.server.base + "/parametrizacao")
        cls.sefin = SefinClient(cls.context, env, timeout=10)
        cls.adn = AdnClient(cls.context, env, timeout=10)
        cls.parametros = ParametrosClient(cls.context, env, timeout=10)
        cls.note = me_epp_dps()
        cls.signed_dps = signing.to_bytes(signing.sign(dps.build_dps(cls.note, env), cert))
        cls.authorized = make_nfse(cls.note, env, ibscbs=False)

    def setUp(self):
        self.server.routes.clear()
        self.server.requests.clear()

    def test_emit_success_sends_gzip_base64_envelope(self):
        self.server.json("POST", "/SefinNacional/nfse", 201, {
            "tipoAmbiente": 2, "idDps": DPS_ID[3:], "chaveAcesso": KEY,
            "nfseXmlGZipB64": encode_xml(NFSE_XML), "alertas": [{"codigo": "A001", "descricao": "aviso"}],
        })
        result = self.sefin.emit(b"<DPS/>")
        self.assertEqual(result.access_key, KEY)
        self.assertEqual(result.nfse_xml, NFSE_XML)
        self.assertEqual(result.dps_id, DPS_ID)
        self.assertEqual(result.raw["idDps"], DPS_ID[3:])
        self.assertEqual(result.alerts[0].code, "A001")
        method, path, headers, body = self.server.requests[0]
        self.assertEqual(headers["Content-Type"], "application/json")
        self.assertEqual(gzip.decompress(base64.b64decode(json.loads(body)["dpsXmlGZipB64"])), b"<DPS/>")

    def test_emit_accepts_the_nfse_id_label_only_when_embedded_dps_matches(self):
        def respond(xml):
            self.server.json("POST", "/SefinNacional/nfse", 201, {
                "idDps": "NFS" + KEY, "chaveAcesso": KEY, "nfseXmlGZipB64": encode_xml(xml),
            })

        respond(self.authorized)
        result = self.sefin.emit(self.signed_dps)
        self.assertEqual(result.dps_id, DPS_ID)
        self.assertEqual(result.raw["idDps"], "NFS" + KEY)
        respond(self.authorized.replace(DPS_ID.encode(), (DPS_ID[:-1] + "2").encode()))
        with self.assertRaises(DocumentMismatchError):
            self.sefin.emit(self.signed_dps)

    def test_emit_rejection_carries_codes(self):
        self.server.json("POST", "/SefinNacional/nfse", 400, {
            "idDPS": DPS_ID, "erros": [{"Codigo": "E0014", "Descricao": "DPS já utilizada", "Complemento": None}],
        })
        with self.assertRaises(RejectionError) as ctx:
            self.sefin.emit(b"<DPS/>")
        self.assertEqual(ctx.exception.codes, ["E0014"])
        self.assertFalse(ctx.exception.transient)

    def test_maintenance_rejection_is_transient(self):
        self.server.json("POST", "/SefinNacional/nfse", 400, {"erros": [{"codigo": "E1217", "descricao": "Serviço paralisado"}]})
        with self.assertRaises(RejectionError) as ctx:
            self.sefin.emit(b"<DPS/>")
        self.assertTrue(ctx.exception.transient)

    def test_gateway_error_is_transient_transport_error(self):
        self.server.routes[("POST", "/SefinNacional/nfse")] = (503, b"<html>busy</html>", {"Retry-After": "7"})
        with self.assertRaises(TransportError) as ctx:
            self.sefin.emit(b"<DPS/>")
        self.assertTrue(ctx.exception.transient)
        self.assertEqual(ctx.exception.retry_after, 7.0)

    def test_recover_returns_existing_note_without_resending(self):
        self.server.json("GET", DPS_RESTRICTED_PATH, 200, {"idDps": DPS_ID, "chaveAcesso": KEY})
        self.server.json("GET", f"/SefinNacional/nfse/{KEY}", 200, {"chaveAcesso": KEY, "nfseXmlGZipB64": encode_xml(self.authorized)})
        result = self.sefin.recover(self.signed_dps, DPS_ID)
        self.assertEqual((result.access_key, result.nfse_xml), (KEY, self.authorized))
        self.assertNotIn("POST", [r[0] for r in self.server.requests])

    def test_recover_resends_same_document_when_absent(self):
        self.server.json("GET", DPS_RESTRICTED_PATH, 404, {"erro": [{"codigo": "E404", "descricao": "não encontrada"}]})
        self.server.json("POST", "/SefinNacional/nfse", 201, {"chaveAcesso": KEY, "nfseXmlGZipB64": encode_xml(self.authorized)})
        self.assertEqual(self.sefin.recover(self.signed_dps, DPS_ID).access_key, KEY)
        body = json.loads(self.server.requests[-1][3])
        self.assertEqual(decode_xml(body["dpsXmlGZipB64"]), self.signed_dps)

    def test_recover_rejects_altered_dps_from_lookup_or_resend(self):
        altered = replace(self.note, serv=replace(self.note.serv, xDescServ="Another service"))
        wrong = make_nfse(altered, self.sefin.environment, ibscbs=False)
        body = {"chaveAcesso": KEY, "nfseXmlGZipB64": encode_xml(wrong)}
        self.server.json("GET", DPS_RESTRICTED_PATH, 200, {"chaveAcesso": KEY})
        self.server.json("GET", f"/SefinNacional/nfse/{KEY}", 200, body)
        with self.assertRaises(DocumentMismatchError):
            self.sefin.recover(self.signed_dps, DPS_ID)
        self.assertEqual([r[0] for r in self.server.requests], ["GET", "GET"])
        self.server.requests.clear()
        self.server.json("GET", DPS_RESTRICTED_PATH, 404, {"erros": []})
        self.server.json("POST", "/SefinNacional/nfse", 201, body)
        with self.assertRaises(DocumentMismatchError):
            self.sefin.recover(self.signed_dps, DPS_ID)
        self.assertEqual([r[0] for r in self.server.requests], ["GET", "POST"])

    def test_recover_refuses_wrong_local_identity_before_network(self):
        with self.assertRaisesRegex(ValueError, "id does not match"):
            self.sefin.recover(self.signed_dps, DPS_ID[:-1] + "2")
        with self.assertRaisesRegex(ValueError, "client environment"):
            self.sefin.recover(self.signed_dps.replace(b"<tpAmb>2", b"<tpAmb>1"), DPS_ID)
        self.assertEqual(self.server.requests, [])

    def test_recover_checks_reported_access_key_and_dps_id(self):
        another_key = KEY[:-1] + "1"
        self.server.json("GET", DPS_RESTRICTED_PATH, 200, {"chaveAcesso": another_key})
        self.server.json("GET", f"/SefinNacional/nfse/{another_key}", 200, {"nfseXmlGZipB64": encode_xml(self.authorized)})
        with self.assertRaises(DocumentMismatchError):
            self.sefin.recover(self.signed_dps, DPS_ID)
        self.assertEqual([r[0] for r in self.server.requests], ["GET", "GET"])
        self.server.json("GET", DPS_RESTRICTED_PATH, 404, {"erros": []})
        self.server.json("POST", "/SefinNacional/nfse", 201, {
            "chaveAcesso": KEY, "idDPS": DPS_ID[:-1] + "2", "nfseXmlGZipB64": encode_xml(self.authorized),
        })
        with self.assertRaises(DocumentMismatchError):
            self.sefin.recover(self.signed_dps, DPS_ID)

    def test_recover_accepts_matching_alphanumeric_document_beyond_bundled_output_schema(self):
        env = replace(PRODUCAO, sefin_url=self.sefin.environment.sefin_url)
        client = SefinClient(self.context, env, timeout=10)
        cnpj = "12ABC34501DE35"
        note = replace(self.note, prest=replace(self.note.prest, CNPJ=cnpj))
        signed = signing.to_bytes(signing.sign(dps.build_dps(note, env), SEFIN_CERT))
        key = KEY[:9] + cnpj + KEY[23:]
        ns = {"n": dps.NFSE_NS}
        document = etree.fromstring(make_nfse(note, env, ibscbs=False))
        info = document.find("n:infNFSe", ns)
        info.set("Id", "NFS" + key)
        info.find("n:emit/n:CNPJ", ns).text = cnpj
        document.remove(document.find(f"{{{signing.DSIG_NS}}}Signature"))
        xml = signing.to_bytes(signing.sign(document, SEFIN_CERT))
        self.server.json("GET", f"/SefinNacional/dps/{note.id}", 200, {"chaveAcesso": key})
        self.server.json("GET", f"/SefinNacional/nfse/{key}", 200, {"nfseXmlGZipB64": encode_xml(xml)})
        self.assertEqual(client.recover(signed, note.id).nfse_xml, xml)
        self.assertEqual([request[0] for request in self.server.requests], ["GET", "GET"])

    def test_recover_rejects_ambiguous_embedded_dps(self):
        xml = self.authorized.replace(b"</DPS>", b"</DPS><DPS/>", 1)
        self.server.json("GET", DPS_RESTRICTED_PATH, 200, {"chaveAcesso": KEY})
        self.server.json("GET", f"/SefinNacional/nfse/{KEY}", 200, {"nfseXmlGZipB64": encode_xml(xml)})
        with self.assertRaises(DocumentMismatchError):
            self.sefin.recover(self.signed_dps, DPS_ID)

    def test_recover_accepts_reformatted_embedded_dps(self):
        # Exercise matching on an alternate serialization, independently of signature validation.
        xml = self.authorized.replace(b"</tpAmb>", b"</tpAmb>\n    ", 1)
        prefix = f'<p:infDPS xmlns:p="{dps.NFSE_NS}" '.encode("ascii")
        xml = xml.replace(b"<infDPS ", prefix, 1).replace(b"</infDPS>", b"</p:infDPS>", 1)
        self.assertNotEqual(xml, self.authorized)
        self.server.json("GET", DPS_RESTRICTED_PATH, 200, {"chaveAcesso": KEY})
        self.server.json("GET", f"/SefinNacional/nfse/{KEY}", 200, {"nfseXmlGZipB64": encode_xml(xml)})
        self.assertEqual(self.sefin.recover(self.signed_dps, DPS_ID).nfse_xml, xml)

    def test_unknown_dps_lookup_keeps_json_404_policy(self):
        path = DPS_RESTRICTED_PATH
        self.server.json("GET", path, 404, {"erros": [{"codigo": "E404", "descricao": "não encontrada"}]})
        self.assertIsNone(self.sefin.get_access_key(DPS_ID))
        for body in (b"", b"<html>gateway</html>"):
            with self.subTest(body=body):
                self.server.routes[("GET", path)] = (404, body, {})
                with self.assertRaises(TransportError) as ctx:
                    self.sefin.get_access_key(DPS_ID)
                self.assertEqual(ctx.exception.status, 404)
                self.assertEqual(ctx.exception.body, body)
        self.assertTrue(all(request[0] == "GET" for request in self.server.requests))

    def test_dps_exists_uses_head(self):
        self.server.routes[("HEAD", DPS_RESTRICTED_PATH)] = (200, b"", {})
        self.assertTrue(self.sefin.dps_exists(DPS_ID))
        self.server.routes[("HEAD", DPS_RESTRICTED_PATH)] = (404, b"", {})
        self.assertFalse(self.sefin.dps_exists(DPS_ID))

    def test_production_dps_lookup_preserves_the_xml_id(self):
        env = replace(PRODUCAO, sefin_url=self.sefin.environment.sefin_url)
        client = SefinClient(self.context, env, timeout=10)
        path = f"/SefinNacional/dps/{DPS_ID}"
        self.server.json("GET", path, 200, {"chaveAcesso": KEY})
        self.server.routes[("HEAD", path)] = (200, b"", {})
        self.assertEqual(client.get_access_key(DPS_ID), KEY)
        self.assertTrue(client.dps_exists(DPS_ID))

    def test_event_accepts_double_base64_and_error_list(self):
        double = base64.b64encode(encode_xml(b"<evento/>").encode()).decode()
        self.server.json("POST", f"/SefinNacional/nfse/{KEY}/eventos", 201, {"eventoXmlGZipB64": double})
        self.assertEqual(self.sefin.register_event(KEY, b"<pedRegEvento/>"), b"<evento/>")
        sent = json.loads(self.server.requests[-1][3])
        self.assertIn("pedidoRegistroEventoXmlGZipB64", sent)

        self.server.json("POST", f"/SefinNacional/nfse/{KEY}/eventos", 400, {"erro": [{"codigo": "E0840", "descricao": "já cancelada"}]})
        with self.assertRaises(RejectionError) as ctx:
            self.sefin.register_event(KEY, b"<pedRegEvento/>")
        self.assertEqual(ctx.exception.codes, ["E0840"])

    def test_get_event_accepts_authority_collection_for_the_requested_document(self):
        path = f"/SefinNacional/nfse/{KEY}/eventos/101101/1"
        data = {"chaveAcesso": KEY, "tipoEvento": "101101", "arquivoXml": encode_xml(b"<evento/>")}
        self.server.json("GET", path, 200, {"eventos": [data]})
        self.assertEqual(self.sefin.get_event(KEY, "101101"), b"<evento/>")
        for events in ([data, data], [{**data, "chaveAcesso": "another"}]):
            self.server.json("GET", path, 200, {"eventos": events})
            with self.assertRaises(TransportError):
                self.sefin.get_event(KEY, "101101")

    def test_adn_distribution(self):
        self.server.json("GET", "/contribuintes/DFe/0?lote=true&cnpjConsulta=11222333000181", 200, {
            "StatusProcessamento": "DOCUMENTOS_LOCALIZADOS",
            "LoteDFe": [
                {"NSU": 1, "ChaveAcesso": KEY, "TipoDocumento": "NFSE", "ArquivoXml": encode_xml(NFSE_XML)},
                {"NSU": 2, "ChaveAcesso": KEY, "TipoDocumento": "EVENTO", "TipoEvento": "CANCELAMENTO", "ArquivoXml": encode_xml(b"<e/>")},
            ],
        })
        batch = self.adn.fetch_dfe(0, cnpj="11222333000181")
        self.assertEqual(batch.last_nsu, 2)
        self.assertEqual(batch.documents[0].xml, NFSE_XML)
        self.assertFalse(batch.exhausted)

        self.server.json("GET", "/contribuintes/DFe/2?lote=true", 404, {"StatusProcessamento": "NENHUM_DOCUMENTO_LOCALIZADO", "LoteDFe": []})
        self.assertTrue(self.adn.fetch_dfe(2).exhausted)

        self.server.json("GET", "/contribuintes/DFe/3?lote=true", 400, {"StatusProcessamento": "REJEICAO", "Erros": [{"Codigo": "E2245", "Descricao": "Não há procuração"}]})
        with self.assertRaises(RejectionError) as ctx:
            self.adn.fetch_dfe(3)
        self.assertEqual(ctx.exception.codes, ["E2245"])

        self.server.routes[("GET", "/contribuintes/DFe/4?lote=true")] = (403, b"<html>WAF</html>", {})
        with self.assertRaises(TransportError):
            self.adn.fetch_dfe(4)

    def test_convenio_returns_raw_json_and_uses_parameters_base(self):
        body = {"mensagem": None, "parametrosConvenio": {
            "tipoConvenioDeserializationSetter": 1,
            "aderenteAmbienteNacional": 1, "aderenteEmissorNacional": 0,
            "situacaoEmissaoPadraoContribuintesRFB": -1, "aderenteMAN": -1,
            "permiteAproveitametoDeCreditos": False,
        }}
        self.server.json("GET", "/parametrizacao/3550308/convenio", 200, body)
        self.assertEqual(self.parametros.get_convenio("3550308"), body)
        method, path, headers, payload = self.server.requests[0]
        self.assertEqual((method, path, payload), ("GET", "/parametrizacao/3550308/convenio", b""))
        self.assertEqual(headers["Accept"], "application/json")
        self.assertEqual(len(self.server.requests), 1)

    def test_convenio_rejections_preserve_plain_message(self):
        for status in (400, 404):
            with self.subTest(status=status):
                body = {"mensagem": "Município não localizado", "parametrosConvenio": None}
                self.server.json("GET", "/parametrizacao/3550308/convenio", status, body)
                with self.assertRaises(RejectionError) as ctx:
                    self.parametros.get_convenio("3550308")
                self.assertEqual(ctx.exception.status, status)
                self.assertEqual(ctx.exception.body, body)
                self.assertEqual(ctx.exception.messages[0].description, body["mensagem"])
                self.assertEqual(ctx.exception.codes, ["UNKNOWN"])

    def test_convenio_unusable_responses_are_transport_errors(self):
        path = "/parametrizacao/3550308/convenio"
        for status, body in ((200, {}), (200, {"parametrosConvenio": None}),
                             (200, {"parametrosConvenio": []}), (200, []),
                             (400, {}), (404, {"mensagem": None})):
            with self.subTest(status=status, body=body):
                self.server.json("GET", path, status, body)
                with self.assertRaises(TransportError) as ctx:
                    self.parametros.get_convenio("3550308")
                self.assertEqual(ctx.exception.status, status)
        for status in (200, 400, 401, 403, 404, 429, 503):
            with self.subTest(status=status):
                self.server.routes[("GET", path)] = (status, b"<html>gateway</html>", {"Retry-After": "7"})
                with self.assertRaises(TransportError) as ctx:
                    self.parametros.get_convenio("3550308")
                self.assertEqual(ctx.exception.status, status)
                self.assertEqual(ctx.exception.retry_after, 7.0)

    def test_convenio_rejects_invalid_codes_before_network(self):
        for code in ("", "355030", "35503080", "355030/", "../3550", "３５５０３０８", 3550308, None, True):
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, "seven-digit ASCII IBGE"):
                self.parametros.get_convenio(code)
        self.assertEqual(self.server.requests, [])

    def test_convenio_requires_client_certificate(self):
        no_client_cert = ssl.create_default_context(cafile=self.ca_file)
        client = ParametrosClient(no_client_cert, self.parametros.environment, timeout=5)
        with self.assertRaises(TransportError):
            client.get_convenio("3550308")
        self.assertEqual(self.server.requests, [])

    def test_server_requires_client_certificate(self):
        no_client_cert = ssl.create_default_context(cafile=self.ca_file)
        client = SefinClient(no_client_cert, self.sefin.environment, timeout=5)
        with self.assertRaises(TransportError):
            client.dps_exists(DPS_ID)


if __name__ == "__main__":
    unittest.main()
