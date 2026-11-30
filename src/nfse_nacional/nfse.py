"""Read the identity and totals recorded in a national NFS-e XML document."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from lxml import etree

from .documents import is_valid_access_key
from .dps import NFSE_NS

_NS = {"n": NFSE_NS}
_MONEY = re.compile(r"[0-9]{1,15}(?:\.[0-9]{1,2})?")


def _fiscal_xml(payload: bytes, tag: str) -> tuple[etree._Element, etree._Element]:
    try:
        parser = etree.XMLParser(no_network=True, resolve_entities=False, remove_comments=True, remove_pis=True)
        root = etree.fromstring(payload, parser)
    except (TypeError, ValueError, etree.XMLSyntaxError):
        raise ValueError(f"malformed {tag} XML") from None
    if root.tag != f"{{{NFSE_NS}}}{tag}" or root.getroottree().docinfo.doctype:
        raise ValueError(f"expected {tag} XML without a document type")
    children = root.findall(f"n:inf{tag}", _NS)
    if len(children) != 1:
        raise ValueError(f"expected one inf{tag} element")
    return root, children[0]


def _scalar(info: etree._Element, path: str) -> str | None:
    elements = info.findall(path, _NS)
    if not elements:
        return None
    if len(elements) != 1 or len(elements[0]):
        raise ValueError(f"expected one NFS-e scalar {path.rsplit(':', 1)[-1]}")
    return elements[0].text or ""


def _amount(info: etree._Element, path: str) -> Decimal | None:
    value = _scalar(info, path)
    if value is None:
        return None
    if not _MONEY.fullmatch(value):
        raise ValueError(f"invalid NFS-e amount {path.rsplit(':', 1)[-1]}")
    return Decimal(value)


@dataclass(frozen=True)
class NfseSummary:
    access_key: str
    nNFSe: str
    dhProc: datetime
    vLiq: Decimal
    vISSQN: Decimal | None
    vTotalRet: Decimal | None
    vIBSTot: Decimal | None
    vCBS: Decimal | None


def read_nfse(xml: bytes) -> NfseSummary:
    """Read amounts without rounding. A tax group omitted by SEFIN stays ``None``.

    Use this on retained authorized XML. Reading fields does not establish authorization
    or verify the authority's signature.
    """
    _, info = _fiscal_xml(xml, "NFSe")
    identifier = info.get("Id", "")
    if not identifier.startswith("NFS") or not is_valid_access_key(identifier[3:]):
        raise ValueError("invalid NFS-e access key")
    number = _scalar(info, "n:nNFSe")
    if not number or not re.fullmatch(r"[1-9][0-9]{0,12}", number):
        raise ValueError("invalid NFS-e number")
    try:
        processed = datetime.fromisoformat(_scalar(info, "n:dhProc") or "")
    except ValueError:
        raise ValueError("invalid NFS-e processing time") from None
    if processed.tzinfo is None:
        raise ValueError("NFS-e processing time requires a timezone")
    net = _amount(info, "n:valores/n:vLiq")
    if net is None:
        raise ValueError("missing NFS-e net amount")
    return NfseSummary(
        access_key=identifier[3:], nNFSe=number, dhProc=processed, vLiq=net,
        vISSQN=_amount(info, "n:valores/n:vISSQN"),
        vTotalRet=_amount(info, "n:valores/n:vTotalRet"),
        vIBSTot=_amount(info, "n:IBSCBS/n:totCIBS/n:gIBS/n:vIBSTot"),
        vCBS=_amount(info, "n:IBSCBS/n:totCIBS/n:gCBS/n:vCBS"),
    )
