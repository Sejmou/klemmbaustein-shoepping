# klemmbaustein-research

Looks for good deals among the ~2,860 Klemmbaustein (brick toy) sets that the Brickmo store sells on
[shöpping.at](https://www.shoepping.at/haendler/Brickmo), by comparing its prices with the cheapest
offer on [geizhals.at](https://geizhals.at).

## Usage

```
uv run python scripts/fetch_shoepping.py   # 1. Brickmo catalogue and prices  -> data/shoepping_brickmo.json
uv run python scripts/fetch_geizhals.py    # 2. one geizhals search per set   -> data/geizhals/*.json
uv run marimo edit deals.py                # 3. explore the comparison
uv run python sql/test_deals.py            # fixture test for the matching SQL
```

All scripts are deterministic and can be rerun. `data/` is not committed.

## How it works

**`scripts/fetch_shoepping.py`** reads the public JSON search API that the shöpping.at frontend uses
(`api.shoepping.at/v1/search`, filtered to the merchant Brickmo, 200 products per page, sorted by
name). It adds two derived fields to every product: `brand` (the shop's brand, or the first word of
the name when the brand is empty) and `set_number` (the last word of the name, ignoring the
"Klemmbausteine" suffix and anything in parentheses).

**`scripts/fetch_geizhals.py`** searches geizhals for `"<brand> <set_number>"` and saves the result
cards of the search page (title, URL, MPN, lowest price, offer count) as one JSON file per query.
geizhals has no public JSON API and blocks plain HTTP requests, so the script drives a headless
Chromium through [zendriver](https://github.com/cdpdriver/zendriver). It uses the Playwright Chromium
in `~/.cache/ms-playwright` when present, otherwise whatever Chrome zendriver finds.

- Cloudflare shows a "Just a moment..." page every few searches. The script only accepts a page whose
  title is exactly `"<query> Geizhals Österreich"`, reloads up to 3 times when a challenge hangs, and
  otherwise stops with an error, so a bot-check page is never cached as "no results".
- Existing files are skipped, so an interrupted run continues where it stopped. Delete
  `data/geizhals/` (or single files) to fetch prices again.
- A full run takes about 1.5–2 hours (about 2 s per search including the Cloudflare waits).

**`sql/deals.sql`** defines DuckDB views directly over the JSON files (paths relative to the repo
root):

| view | contents |
|------|----------|
| `brickmo` | one row per shöpping product |
| `geizhals` | one row per geizhals search result, with the price parsed to a number |
| `matches` | geizhals results that belong to a Brickmo product |
| `deals` | every Brickmo product with its cheapest match, `saving_eur` and `saving_pct` |

A geizhals result matches when the brand appears in its title and its MPN equals the set number (or,
when geizhals shows no MPN, the set number is a whole word of the title). `saving_eur` > 0 means
Brickmo is cheaper than the cheapest matching geizhals listing.

The file ends with sanity checks using DuckDB's `error()`: loading fails on duplicate product codes,
products without price, brand or set number, geizhals prices that can't be parsed, or a `deals` view
that doesn't have exactly one row per product.

**`deals.py`** is a marimo notebook that loads `sql/deals.sql` and shows a summary, results per brand,
a filterable table of deals, a price scatter plot and the products geizhals doesn't list. It reads
whatever is in `data/` at load time, so it also works while the geizhals fetch is still running.

**`sql/test_deals.py`** runs `deals.sql` on a few hand-written fake products and search results and
checks the matching rules and the sanity checks.

## Caveats

- **Brickmo lists its own offers on geizhals.** Single-offer listings whose title equals the shöpping
  name are dropped. When geizhals groups Brickmo's offer with other shops under one product, Brickmo
  can still be the cheapest offer there; then the two prices are equal.
- **Prices exclude shipping**, on both sides.
- **`hloc=at`** is set on every geizhals search. It most likely limits results to shops based in
  Austria (not verified), so German shops shipping to Austria may be missing.
- Only the first page of each geizhals search is read; searches by brand and set number rarely return
  more than a few results.
