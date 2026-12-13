"""Fetch shipping-inclusive offers for every geizhals listing that matches a Brickmo product.

geizhals search results only show prices without shipping. A product page opened with ?t=v
("inkl. Versand") sorts its offers by price including shipping to Austria, so this opens the
product page of every listing in the `matches` view (sql/deals.sql) and caches its offers.
One JSON file per listing in data/geizhals_shipping/; existing files are skipped, so the script
can be interrupted and rerun. fetch_geizhals.py already fetches these right after each search
(via fetch_offers), so this script only fills gaps, e.g. after the matching rules changed.

Listings run cheapest Brickmo product first, so [limit] fetches the N cheapest. --category
restricts to listings with these Jev categories (data/categories.parquet, see deals.py).

Listings Jev classified as military are always skipped.

Usage: uv run python scripts/fetch_geizhals_shipping.py [limit] [--category blumen,gaming]
"""

import argparse
import asyncio
import glob
import json
import re
from pathlib import Path

import duckdb
import zendriver as zd
from fetch_geizhals import military

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "geizhals_shipping"
DELAY = 1.0  # seconds between pages, be polite

# One entry per offer; with t=v the first .gh_price of an offer is its price including shipping.
EXTRACT_JS = """JSON.stringify({
  shipping_filter: !!(document.querySelector('#offerfilter-shipping') || {}).checked,
  offers: [...document.querySelectorAll('.offer')].map(o => ({
    price: o.querySelector('.offer__price .gh_price')?.textContent.trim() ?? null,
    merchant: o.querySelector('[data-merchant-name]')?.dataset.merchantName ?? null,
  })),
})"""


def cache_path(url: str) -> Path:
    return CACHE / (re.sub(r"[^\w.-]+", "_", url.split("://", 1)[-1].split("?")[0]) + ".json")


async def wait_for_product_page(tab, url: str) -> None:
    """Wait until the product page is shown, not a bot check (see fetch_geizhals.wait_for_results)."""
    for attempt in range(4):
        if attempt:
            await tab.reload()
        for _ in range(20):
            if (await tab.evaluate("document.title")).endswith("Preisvergleich Geizhals Österreich"):
                return
            await asyncio.sleep(1)
    raise RuntimeError(f"no geizhals product page for {url!r}, got title {await tab.evaluate('document.title')!r}")


async def fetch_offers(tab, url: str) -> None:
    """Open a catalogue page with 'inkl. Versand' and cache its offers."""
    # keep the listing's own region (some search hits are EU shops: ?hloc=eu), default AT
    await tab.get(url + ("&t=v" if "?" in url else "?hloc=at&t=v"))
    await asyncio.sleep(DELAY)
    await wait_for_product_page(tab, url)
    page = json.loads(await tab.evaluate(EXTRACT_JS))
    if not page["shipping_filter"]:
        raise RuntimeError(f"'inkl. Versand' filter not active on {url!r}")
    CACHE.mkdir(parents=True, exist_ok=True)
    cache_path(url).write_text(json.dumps({"url": url, "offers": page["offers"]}, ensure_ascii=False, indent=1))


async def main(limit: int | None, categories: list[str] | None):
    con = duckdb.connect()
    con.execute(f"SET file_search_path = '{ROOT}'")
    con.execute((ROOT / "sql" / "deals.sql").read_text())
    urls = [u for (u,) in con.execute("""
        SELECT m.url FROM matches m JOIN brickmo b USING (code)
        LEFT JOIN read_parquet('data/categories.parquet') c USING (name)
        -- only catalogue pages list offers; other hits (geizhals.at/<id>) redirect to a single shop
        WHERE m.is_catalog AND (len($cats::VARCHAR[]) = 0 OR list_contains($cats::VARCHAR[], c.category))
          AND NOT list_contains($skip::VARCHAR[], b.name)
        GROUP BY m.url ORDER BY min(b.brickmo_price), m.url""", {"cats": categories or [], "skip": sorted(military())}).fetchall()]
    todo = [u for u in urls if not cache_path(u).exists()][:limit]
    print(f"{len(urls)} matched listings, {len(todo)} to fetch")

    exe = sorted(glob.glob(str(Path.home() / ".cache/ms-playwright/chromium-*/chrome-linux*/chrome")))
    browser = await zd.start(browser_executable_path=exe[-1] if exe else None, headless=True, sandbox=False)
    try:
        tab = browser.main_tab
        for i, url in enumerate(todo, 1):
            await fetch_offers(tab, url)
            if i % 25 == 0:
                print(f"{i}/{len(todo)}", flush=True)
    finally:
        await browser.stop()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("limit", type=int, nargs="?")
    ap.add_argument("--category", type=lambda s: s.split(","), help="comma-separated, e.g. blumen,gaming")
    args = ap.parse_args()
    asyncio.run(main(args.limit, args.category))
