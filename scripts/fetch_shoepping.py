"""Fetch every product the Brickmo merchant lists on shoepping.at.

Uses the public JSON search API the shoepping.at frontend itself calls.
Writes data/shoepping_brickmo.json (raw entries plus derived brand/set_number, sorted by name).
"""

import json
import re
import time
import urllib.request
from pathlib import Path

API = "https://api.shoepping.at/v1/search"
MERCHANT = "Brickmo"
PAGE_SIZE = 200  # largest size the API accepts
OUT = Path(__file__).resolve().parent.parent / "data" / "shoepping_brickmo.json"


def model_code(name: str) -> str:
    """Manufacturer set number: last token of the name, ignoring the 'Klemmbausteine' suffix."""
    name = re.sub(r"\(.*?\)", "", name)
    name = re.sub(r"\bKlemmbausteine?\b", "", name, flags=re.I)
    return name.split()[-1]


def get_page(page: int) -> dict:
    url = (
        f"{API}?deliveryCountry=AT&filter=merchant_name%3A{MERCHANT}&query=*"
        f"&sort=name-asc&pageSize={PAGE_SIZE}&page={page}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["data"]


def main():
    first = get_page(1)
    entries, total = first["entries"], first["totalCount"]
    for page in range(2, first["paging"]["pageCount"] + 1):
        time.sleep(0.5)
        entries += get_page(page)["entries"]
    by_code = {e["code"]: e for e in entries}  # pages can overlap if the catalogue shifts mid-run
    rows = sorted(by_code.values(), key=lambda e: (e["name"], e["code"]))
    for e in rows:  # derived fields, used as the geizhals search key
        e["brand"] = e["brandName"] or e["name"].split()[0]
        e["set_number"] = model_code(e["name"])
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    print(f"{len(rows)} unique products (API totalCount {total}) -> {OUT}")


if __name__ == "__main__":
    assert model_code("Lego City Polizeistation 60535 Klemmbausteine") == "60535"
    assert model_code("Cogo Speed Crossing Rennwagen 3427 Klemmbausteine (3247)") == "3427"
    main()
