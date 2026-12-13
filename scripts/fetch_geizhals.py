"""Search geizhals.at for every Brickmo product, then fetch its matches' prices including shipping.

geizhals sits behind a bot check, so this drives a real (headless) Chromium via zendriver.
Search pages only show prices without shipping, so right after each search the catalogue pages
of its matches (`matches` view in sql/deals.sql) are opened with "inkl. Versand" too, see
fetch_geizhals_shipping.fetch_offers. Searches are cached in data/geizhals/, offers in
data/geizhals_shipping/; anything cached is skipped, so the script can be interrupted and rerun.
Delete those folders to refresh prices.

Queries run cheapest Brickmo product first, so [limit] handles the N cheapest. --category
restricts to listings with these Jev categories (data/categories.parquet, see deals.py), in the
order given.

Listings Jev classified as military are always skipped.

Usage: uv run python scripts/fetch_geizhals.py [limit] [--category blumen,gaming]
"""

import argparse
import asyncio
import glob
import json
import re
import urllib.parse
from pathlib import Path

import duckdb
import zendriver as zd

DATA = Path(__file__).resolve().parent.parent / "data"
CACHE = DATA / "geizhals"
DELAY = 1.0  # seconds between searches, be polite

# Pull every result card out of the search page (gallery and list layouts share the BEM suffixes).
EXTRACT_JS = """JSON.stringify([...document.querySelectorAll('article')].map(a => {
  const q = s => a.querySelector(s);
  const link = q('[class*="__name-link"]') || q('a[href*="-a"]');
  return {
    title: link ? (link.getAttribute('title') || link.textContent).trim() : null,
    url: link ? link.href : null,
    mpn: q('[class*="__mpn"]') ? q('[class*="__mpn"]').textContent.trim() : null,
    price: q('.price') ? q('.price').textContent.trim() : null,
    offers: q('[class*="__offercount"]') ? q('[class*="__offercount"]').textContent.trim() : null,
  };
}))"""


def query_for(entry: dict) -> str:
    return f"{entry['brand']} {entry['set_number']}"


def cache_path(query: str) -> Path:
    return CACHE / (re.sub(r"[^\w.-]+", "_", query.lower()) + ".json")


async def wait_for_results(tab, query: str) -> None:
    """Wait until the real search page is shown, not a bot check.

    Cloudflare's "Just a moment..." page appears every few searches and clears itself after a few
    seconds, but sometimes hangs until the page is reloaded. Check for the search page's own title
    so no other page gets cached as "no results".
    """
    for attempt in range(4):
        if attempt:
            await tab.reload()
        for _ in range(20):
            if await tab.evaluate("document.title") == f"{query} Geizhals Österreich":
                return
            await asyncio.sleep(1)
    raise RuntimeError(f"no geizhals search page for {query!r}, got title {await tab.evaluate('document.title')!r}")


def categorised(categories: list[str]) -> dict[str, str]:
    """Category of each listing Jev put into one of these categories, by name."""
    rows = duckdb.execute("SELECT name, category FROM read_parquet(?) WHERE list_contains(?, category)",
                          [str(DATA / "categories.parquet"), categories]).fetchall()
    return dict(rows)


def military() -> set[str]:
    """Names of listings classified as military in deals.py (Jev or product line); these are never fetched.

    Empty until deals.py has written data/categories.parquet with a militaer column.
    """
    path = DATA / "categories.parquet"
    if not path.exists():
        return set()
    rel = duckdb.read_parquet(str(path))
    if "militaer" not in rel.columns:
        return set()
    return {n for (n,) in rel.filter("militaer").select("name").fetchall()}


async def main(limit: int | None, categories: list[str] | None):
    # imported here: fetch_geizhals_shipping imports this module
    from fetch_geizhals_shipping import cache_path as offers_path
    from fetch_geizhals_shipping import fetch_offers

    entries = json.loads((DATA / "shoepping_brickmo.json").read_text())
    if categories:
        category_of = categorised(categories)
        entries = [e for e in entries if e["name"] in category_of]
    skip = military()
    entries = [e for e in entries if e["name"] not in skip]
    # categories in the order given, cheapest Brickmo product first within each
    entries.sort(key=lambda e: (categories.index(category_of[e["name"]]) if categories else 0, e["price"]["value"]))
    queries = list(dict.fromkeys(query_for(e) for e in entries))  # dedupe, keep order
    label = {}  # category shown in the progress lines
    for e in entries:
        label.setdefault(query_for(e), category_of[e["name"]] if categories else "")

    con = duckdb.connect()
    con.execute(f"SET file_search_path = '{DATA.parent}'")
    con.execute((DATA.parent / "sql" / "deals.sql").read_text())
    # only catalogue pages list offers; other hits (geizhals.at/<id>) redirect to a single shop
    matched_sql = "SELECT b.query, m.url FROM matches m JOIN brickmo b USING (code) WHERE m.is_catalog"
    offer_urls: dict[str, set[str]] = {}
    for q, url in con.execute(matched_sql).fetchall():
        offer_urls.setdefault(q, set()).add(url)

    todo = [q for q in queries
            if not cache_path(q).exists() or any(not offers_path(u).exists() for u in offer_urls.get(q, ()))][:limit]
    print(f"{len(queries)} unique queries, {len(todo)} with a search or offers to fetch")
    CACHE.mkdir(parents=True, exist_ok=True)

    exe = sorted(glob.glob(str(Path.home() / ".cache/ms-playwright/chromium-*/chrome-linux*/chrome")))
    browser = await zd.start(browser_executable_path=exe[-1] if exe else None, headless=True, sandbox=False)
    try:
        tab = browser.main_tab
        for i, q in enumerate(todo, 1):
            searched = not cache_path(q).exists()
            if searched:
                await tab.get("https://geizhals.at/?" + urllib.parse.urlencode({"fs": q, "hloc": "at"}))
                await asyncio.sleep(DELAY)
                await wait_for_results(tab, q)
                results = json.loads(await tab.evaluate(EXTRACT_JS))
                cache_path(q).write_text(json.dumps({"query": q, "results": results}, ensure_ascii=False, indent=1))
                offer_urls[q] = {u for (u,) in con.execute(f"SELECT url FROM ({matched_sql}) WHERE query = ?", [q]).fetchall()}
            missing = [u for u in sorted(offer_urls.get(q, ())) if not offers_path(u).exists()]
            for url in missing:
                await fetch_offers(tab, url)
            done = (["search"] if searched else []) + ([f"{len(missing)} offer page(s)"] if missing else [])
            print(f"{i}/{len(todo)} {label[q]} {q} ({' + '.join(done) or 'nothing new'})", flush=True)
    finally:
        await browser.stop()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("limit", type=int, nargs="?")
    ap.add_argument("--category", type=lambda s: s.split(","), help="comma-separated, e.g. blumen,gaming")
    args = ap.parse_args()
    asyncio.run(main(args.limit, args.category))
