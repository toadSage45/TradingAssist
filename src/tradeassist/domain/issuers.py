"""Resolve exchange-feed items to instruments (NSE feeds carry names, BSE feeds codes).

Resolution order for NSE: normalised legal name (sec_list "Security Name") -> normalised
broker name -> the symbol prefix of an NSE attachment file name
(``/corporate/KHFM_28112026153415_...pdf``). BSE: scrip code -> ISIN. Unresolved items are
kept in the ledger with ``isin = NULL`` (mostly mutual-fund and debt schemes).
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from tradeassist.domain.instruments import Instrument, MasterSnapshot

_TOKEN_MAP = {"LTD": "LIMITED", "CO": "COMPANY", "CORP": "CORPORATION", "PVT": "PRIVATE"}
_NSE_FILE_SYMBOL = re.compile(r"^/corporate/([A-Z0-9&\-]+)_\d{14}_")


def normalize_company_name(name: str) -> str:
    text = re.sub(r"[^A-Z0-9 ]", " ", name.upper().replace("&", " AND "))
    tokens = [_TOKEN_MAP.get(t, t) for t in text.split()]
    if tokens and tokens[0] == "THE":
        tokens = tokens[1:]
    return " ".join(tokens)


class IssuerDirectory:
    def __init__(self, master: MasterSnapshot) -> None:
        equities = [i for i in master.instruments.values() if i.series in ("EQ", "BE", "BZ")]
        # EQ wins over BE/BZ when two series share a name.
        equities.sort(key=lambda i: (i.series != "EQ", i.symbol))
        self._by_name: dict[str, Instrument] = {}
        self._by_symbol: dict[str, Instrument] = {}
        self._by_bse: dict[str, Instrument] = {}
        for inst in equities:
            for name in (inst.legal_name, inst.name):
                if name:
                    self._by_name.setdefault(normalize_company_name(name), inst)
            self._by_symbol.setdefault(inst.symbol, inst)
            code = inst.broker_tokens.get("bse")
            if code:
                self._by_bse.setdefault(code, inst)

    def resolve_nse(self, company: str, link: str = "") -> Instrument | None:
        found = self._by_name.get(normalize_company_name(company))
        if found is not None:
            return found
        match = _NSE_FILE_SYMBOL.match(urlsplit(link).path)
        return self._by_symbol.get(match.group(1)) if match else None

    def resolve_bse(self, scrip_code: str | None, company: str = "") -> Instrument | None:
        if scrip_code and scrip_code in self._by_bse:
            return self._by_bse[scrip_code]
        return self._by_name.get(normalize_company_name(company)) if company else None

    def resolve(
        self, exchange: str, company: str, link: str, bse_code: str | None
    ) -> Instrument | None:
        if exchange == "BSE":
            return self.resolve_bse(bse_code, company)
        return self.resolve_nse(company, link)
