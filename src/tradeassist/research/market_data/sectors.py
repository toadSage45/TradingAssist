"""Stock -> sector index map from NSE's published constituent files (``nsearchives``).

A stock in several sector indices gets the **first** one in ``SECTORS`` (most specific
first: PSU Bank before Bank before Financial Services). Stocks in none map to ``MARKET``,
whose Stage A sector gap is the median of the whole universe and whose Stage B candle is
NIFTY 50. Nifty Consumer Durables has no Upstox index key, so its candle also falls back to
NIFTY 50 (recorded in ``candle_key``).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

NIFTY50_KEY = "NSE_INDEX|Nifty 50"
INDIA_VIX_KEY = "NSE_INDEX|India VIX"
MARKET = "MARKET"


@dataclass(frozen=True, slots=True)
class Sector:
    name: str
    slug: str  # nsearchives ind_<slug>list.csv
    index_key: str | None  # Upstox NSE_INDEX key for the sector candle


SECTORS: tuple[Sector, ...] = (
    Sector("PSU_BANK", "niftypsubank", "NSE_INDEX|Nifty PSU Bank"),
    Sector("BANK", "niftybank", "NSE_INDEX|Nifty Bank"),
    Sector("IT", "niftyit", "NSE_INDEX|Nifty IT"),
    Sector("AUTO", "niftyauto", "NSE_INDEX|Nifty Auto"),
    Sector("PHARMA", "niftypharma", "NSE_INDEX|Nifty Pharma"),
    Sector("HEALTHCARE", "niftyhealthcare", "NSE_INDEX|NIFTY HEALTHCARE"),
    Sector("FMCG", "niftyfmcg", "NSE_INDEX|Nifty FMCG"),
    Sector("METAL", "niftymetal", "NSE_INDEX|Nifty Metal"),
    Sector("OIL_GAS", "niftyoilgas", "NSE_INDEX|NIFTY OIL AND GAS"),
    Sector("ENERGY", "niftyenergy", "NSE_INDEX|Nifty Energy"),
    Sector("REALTY", "niftyrealty", "NSE_INDEX|Nifty Realty"),
    Sector("MEDIA", "niftymedia", "NSE_INDEX|Nifty Media"),
    Sector("CONSUMER_DURABLES", "niftyconsumerdurables", None),
    Sector("INFRA", "niftyinfra", "NSE_INDEX|Nifty Infra"),
    Sector("FIN_SERVICES", "niftyfinance", "NSE_INDEX|Nifty Fin Service"),
)


def build_sector_map(constituents: Mapping[str, set[str]]) -> dict[str, str]:
    """``constituents[slug]`` = ISINs in that index -> {ISIN: sector name}."""
    out: dict[str, str] = {}
    for sector in SECTORS:
        for isin in sorted(constituents.get(sector.slug, set())):
            out.setdefault(isin, sector.name)
    return out


def candle_key(sector_name: str) -> str:
    for sector in SECTORS:
        if sector.name == sector_name and sector.index_key:
            return sector.index_key
    return NIFTY50_KEY
