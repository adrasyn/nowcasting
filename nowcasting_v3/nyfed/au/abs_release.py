"""Publisher metadata for ABS release pages (standard library only)."""

from datetime import datetime
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

SYDNEY = ZoneInfo("Australia/Sydney")

TRADE_RELEASE_URL = (
    "https://www.abs.gov.au/statistics/economy/international-trade"
    "/international-trade-goods/latest-release"
)


ABS_RELEASES = {
    "5368.0": TRADE_RELEASE_URL,
    "8731.0": "https://www.abs.gov.au/statistics/industry/building-and-construction/building-approvals-australia/latest-release",
    "5682.0": "https://www.abs.gov.au/statistics/economy/finance/monthly-household-spending-indicator/latest-release",
    "6401.0": "https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/consumer-price-index-australia/latest-release",
    "6202.0": "https://www.abs.gov.au/statistics/labour/employment-and-unemployment/labour-force-australia/latest-release",
}


def parse_abs_release(html: str, catalogue: str) -> tuple[str, str]:
    """Read the reference month and actual Sydney publication instant."""
    class Metadata(HTMLParser):
        def __init__(self):
            super().__init__()
            self.values = {}

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "meta" and (attrs.get("name") or "").startswith("dcterms."):
                self.values[attrs["name"]] = attrs.get("content") or ""

    parser = Metadata()
    parser.feed(html)
    meta = parser.values
    try:
        if meta.get("dcterms.isPartOf") != catalogue:
            raise ValueError(f"not the ABS {catalogue} release")
        month = datetime.strptime(meta["dcterms.temporal"], "%B %Y").date()
        issued = datetime.strptime(meta["dcterms.issued"].split(", ", 1)[1],
                                   "%d/%m/%Y - %H:%M").replace(tzinfo=SYDNEY)
        if issued.date() <= month:
            raise ValueError("issue date precedes its reference month")
    except (KeyError, IndexError, ValueError) as exc:
        raise ValueError(f"ABS release metadata is missing or invalid: {exc}") from exc
    return month.isoformat(), issued.isoformat()
