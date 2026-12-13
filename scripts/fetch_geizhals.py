"""Search geizhals.at for every Brickmo product and cache the raw search results.

geizhals sits behind a bot check, so this drives a real (headless) Chromium via zendriver.
One JSON file per search query in data/geizhals/; existing files are skipped, so the
script can be interrupted and rerun. Delete data/geizhals/ to refresh prices.

Usage: uv run python scripts/fetch_geizhals.py [limit]
"""

import asyncio
import glob
import json
import re
import sys
import urllib.parse
from pathlib import Path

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


async def main(limit: int | None):
    entries = json.loads((DATA / "shoepping_brickmo.json").read_text())
    queries = sorted({query_for(e) for e in entries})
    todo = [q for q in queries if not cache_path(q).exists()][:limit]
    print(f"{len(queries)} unique queries, {len(todo)} to fetch")
    CACHE.mkdir(parents=True, exist_ok=True)

    exe = sorted(glob.glob(str(Path.home() / ".cache/ms-playwright/chromium-*/chrome-linux*/chrome")))
    browser = await zd.start(browser_executable_path=exe[-1] if exe else None, headless=True, sandbox=False)
    try:
        tab = browser.main_tab
        for i, q in enumerate(todo, 1):
            await tab.get("https://geizhals.at/?" + urllib.parse.urlencode({"fs": q, "hloc": "at"}))
            await asyncio.sleep(DELAY)
            await wait_for_results(tab, q)
            results = json.loads(await tab.evaluate(EXTRACT_JS))
            cache_path(q).write_text(json.dumps({"query": q, "results": results}, ensure_ascii=False, indent=1))
            if i % 25 == 0:
                print(f"{i}/{len(todo)}", flush=True)
    finally:
        await browser.stop()


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else None))
