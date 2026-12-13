"""Fixture test for sql/deals.sql: tiny fake data dir, then assert on the views.

Run: uv run python sql/test_deals.py
"""

import json
import os
import tempfile
from pathlib import Path

import duckdb

SQL = (Path(__file__).parent / "deals.sql").read_text()


def product(code, name, brand, set_number, price):
    return {"code": code, "name": name, "brand": brand, "set_number": set_number, "sku": code,
            "price": {"value": price, "strikePrice": 0}, "mainImage": ""}


def hit(title, url, price, mpn=None):
    return {"title": title, "url": url, "mpn": mpn, "price": price, "offers": "1 Angebot"}


COUPE = "BlueBrixx Zeitloses Edelstahl Coupé 109181 Klemmbausteine"
PRODUCTS = [
    product("lego", "Lego City Polizeistation 60535 Klemmbausteine", "LEGO", "60535", 91.75),
    product("coupe", COUPE, "BlueBrixx", "109181", 70.55),
    product("nomatch", "CaDA Auto C1 Klemmbausteine", "CaDA", "C1", 10.0),
    product("unsearched", "Cobi Panzer 2580 Klemmbausteine", "Cobi", "2580", 20.0),
    product("led", "MouldKing Karussell mit Led-Lichtern 11011 Klemmbausteine", "MouldKing", "11011", 50.0),
]
SEARCHES = {
    "LEGO 60535": [
        hit("LEGO City - Polizeistation", "https://geizhals.at/x-a1.html", "€ 84,99", "60535"),
        hit("LEGO City - Polizeistation XL", "https://geizhals.at/y-a2.html", "€ 1.234,56", "60535"),
        hit("LEGO City - Feuerwehr", "https://geizhals.at/z-a3.html", "€ 9,99", "60536"),  # other set
        hit("Cobi Stuka", "https://geizhals.at/c-a4.html", "€ 5,00", "60535"),  # other brand
        hit("LEGO - Minifigs - City - cty001 - Polizist (60535)", "https://geizhals.at/5", "€ 3,99"),  # part
        hit("LEGO City Minifigur Polizist aus Set 60535", "https://geizhals.at/6", "€ 2,99", "60535"),  # part, with MPN
        hit("idisplayit Acryl Vitrine für Lego 60535", "https://geizhals.at/7", "€ 39,99"),  # add-on
    ],
    "BlueBrixx 109181": [
        hit("BlueBrixx Upgrade Kit für 107706/109181 109503", "https://geizhals.at/1", "€ 1,00"),  # only mentions it
        hit(COUPE, "https://geizhals.at/2", "€ 70,55"),  # Brickmo's own listing
        hit("BlueBrixx Zeitloses Edelstahl Coupé 109181", "https://geizhals.at/3", "€ 59,95"),
    ],
    "CaDA C1": [],
    "MouldKing 11011": [  # Brickmo's product has a part word itself, so the rule doesn't apply
        hit("Mould King 11011 Karussell mit LED Lichtern", "https://geizhals.at/8", "€ 45,00"),
    ],
}


def load(products, searches) -> duckdb.DuckDBPyConnection:
    root = Path(tempfile.mkdtemp())
    (root / "data" / "geizhals").mkdir(parents=True)
    (root / "data" / "shoepping_brickmo.json").write_text(json.dumps(products))
    for i, (q, results) in enumerate(searches.items()):
        (root / "data" / "geizhals" / f"{i}.json").write_text(json.dumps({"query": q, "results": results}))
    os.chdir(root)  # relative paths resolve against cwd before file_search_path
    con = duckdb.connect()
    con.execute(SQL)
    return con


def main():
    con = load(PRODUCTS, SEARCHES)
    rows = {r[0]: r[1:] for r in con.sql(
        "SELECT code, geizhals_searched, geizhals_price, geizhals_url, saving_eur FROM deals").fetchall()}
    assert rows["lego"] == (True, 84.99, "https://geizhals.at/x-a1.html", -6.76), rows["lego"]
    assert rows["coupe"] == (True, 59.95, "https://geizhals.at/3", -10.6), rows["coupe"]
    assert rows["nomatch"] == (True, None, None, None), rows["nomatch"]
    assert rows["unsearched"] == (False, None, None, None), rows["unsearched"]
    assert rows["led"] == (True, 45.0, "https://geizhals.at/8", -5.0), rows["led"]
    assert con.execute("SELECT eur('€ 1.234,56')").fetchone()[0] == 1234.56

    for products, searches, msg in [
        (PRODUCTS + PRODUCTS[:1], SEARCHES, "duplicate shoepping product code"),
        (PRODUCTS, {"LEGO 60535": [hit("LEGO x", "https://geizhals.at/x-a1.html", "auf Anfrage")]}, "unparsed geizhals price"),
    ]:
        try:
            load(products, searches)
            raise AssertionError(f"expected error: {msg}")
        except duckdb.Error as e:
            assert msg in str(e), e
    print("ok")


if __name__ == "__main__":
    main()
