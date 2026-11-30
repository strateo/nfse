from datetime import datetime
from decimal import Decimal
import unittest

from nfse_nacional.nfse import read_nfse
from test_danfse import ACCESS_KEY, SAMPLE, make_nfse


class ReadNfseTest(unittest.TestCase):
    def test_reads_authorized_totals_without_rounding(self):
        summary = read_nfse(make_nfse(SAMPLE))
        self.assertEqual((summary.access_key, summary.nNFSe), (ACCESS_KEY, "147"))
        self.assertEqual(summary.dhProc, datetime.fromisoformat("2026-11-03T10:15:07-03:00"))
        self.assertEqual(summary.vLiq.as_tuple(), Decimal("1500.00").as_tuple())
        self.assertEqual((summary.vISSQN, summary.vTotalRet), (Decimal("37.50"), Decimal("0.00")))
        self.assertEqual((summary.vIBSTot, summary.vCBS), (Decimal("1.46"), Decimal("13.17")))

    def test_missing_and_malformed_amounts_are_distinct(self):
        xml = make_nfse(SAMPLE, ibscbs=False)
        summary = read_nfse(xml)
        self.assertIsNone(summary.vIBSTot)
        self.assertIsNone(summary.vCBS)
        with self.assertRaisesRegex(ValueError, "vISSQN"):
            read_nfse(xml.replace(b"<vISSQN>37.50", b"<vISSQN>NaN"))

    def test_comments_do_not_truncate_xml_scalar_values(self):
        xml = make_nfse(SAMPLE).replace(b"<nNFSe>147", b"<nNFSe>1<!-- note -->47")
        xml = xml.replace(b"<vLiq>1500.00", b"<vLiq>15<!-- amount -->00.00")
        summary = read_nfse(xml)
        self.assertEqual((summary.nNFSe, summary.vLiq), ("147", Decimal("1500.00")))
        with self.assertRaisesRegex(ValueError, "vLiq"):
            read_nfse(xml.replace(b"<!-- amount -->", b"<extra/>"))
