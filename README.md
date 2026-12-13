# klemmbaustein-shoepping

A vibe-coded toolkit for finding great deals for "Klemmbausteine" ([building blocks](https://en.wikipedia.org/wiki/Building_blocks_(toy)) by LEGO and other, usually significantly cheaper, manufacturers) on the [store page of a seller at shöpping.at](https://www.shoepping.at/haendler/Brickmo) by comparing prices against [geizhals.at](https://geizhals.at/?o=119).

> NOTE: Confusingly, there is also a website called [BRICKMO](https://www.brickmo.com/). I'm not 100% sure whether it's the same company as the product listings there don't exactly match up (the prices are sometimes different, too); comparing them systematically was out-of-scope; geizhals.at usually should have the listings from that website anyway.

You can:
1. fetch raw product listings as JSON
2. find price comparisons for each listing
3. combine and explore the data locally in an interactive [marimo](https://marimo.io/) notebook and, finally
4. compile your actual shopping list there too (incl. estimates for your savings!)

## Tipp (deutsch)

Aktuell (13.12.2026) gibt es bei der Bestellung im [shöpping-Store von Brickmo](https://www.shoepping.at/haendler/Brickmo) folgende zusätzliche Vergünstigungen:

1. Versand innerhalb Österreichs ist ab einer Bestellung von € 49,- gratis (Deutschland: € 69,-; in andere Länder wird NICHT geliefert)
2. mit dem Gutscheincode `TANNE` gibt's ab € 149,- Bestellwert sogar € 20,- Rabatt obendrauf! Sollte der nicht (mehr) funktionieren, gibt's über die Landing Page alternativ auch einen € 5,- Neukunden-Gutschein bei Newsletter-Anmeldung (ab einem Bestellwert von € 49,-; Gutscheine sind nicht kombinierbar)

## Installation

Needs [uv](https://docs.astral.sh/uv/) (it also installs the Python version from `.python-version`).
Steps 1–3 and 6 are always needed; steps 4 and 5 only if you fetch or classify data yourself.

1. Install uv (skip if `uv --version` works):
   ```
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```
2. Clone the repo and enter it:
   ```
   git clone <repo-url> klemmbaustein-research
   cd klemmbaustein-research
   ```
3. Create `.venv` with Python 3.12 and all dependencies from `uv.lock`:
   ```
   uv sync
   ```
4. Optional, only for fetching from geizhals yourself (not needed with a [data zip](#sharing-data-without-re-scraping)):
   install a headless Chromium for `scripts/fetch_geizhals.py` (skip if Chrome, Chromium or Brave is
   already installed; zendriver finds it, preferring Chrome and Chromium over Brave):
   ```
   uvx playwright install chromium
   ```
5. Optional, only for classifying listings with Jev yourself (not needed with a data zip): put your
   OpenRouter API key into `.env`:
   ```
   echo 'OPENROUTER_API_KEY=sk-or-...' > .env
   ```
6. Check the setup:
   ```
   uv run python sql/test_deals.py
   ```

## Sharing data without re-scraping

`data/` is not committed, but everything in it except your shopping list can be passed on as one zip.
The recipient then needs no OpenRouter key (Jev's answers are cached in `data/jev.parquet`) and no
browser (geizhals results are cached too). Both sides use Python's built-in `zipfile` module, so this
works the same on Linux, macOS and Windows. Run the commands from the repo root.

**Packaging your results** (leaves out `data/shopping_list.json` and its `.bak`):
```
uv run python -m zipfile -c klemmbaustein-data.zip data/shoepping_brickmo.json data/jev.parquet data/categories.parquet data/geizhals data/geizhals_shipping
```

**Setting up from a zip you received** (after steps 1–3 of the installation; steps 4 and 5 are only
needed to fetch or classify more yourself):
```
uv run python -m zipfile -e klemmbaustein-data.zip data/
uv run marimo edit deals.py
```
Extracting overwrites files of the same name in `data/`; your own shopping list is never in the zip.
The data is as old as the zip: run the fetch scripts (see Usage) to add or refresh listings.

## Usage

```
uv run python scripts/fetch_shoepping.py   # 1. Brickmo catalogue and prices  -> data/shoepping_brickmo.json
uv run marimo edit deals.py                # 2. classify listings with Jev (button in the jev_config cell)
                                           #    -> data/jev.parquet, data/categories.parquet
uv run python scripts/fetch_geizhals.py --category musik,blumen,deko
                                           # 3. geizhals search + offers incl. shipping per set
                                           #    -> data/geizhals/*.json, data/geizhals_shipping/*.json
uv run marimo edit deals.py                # 4. explore the comparison
uv run python sql/test_deals.py            # fixture test for the matching SQL
```

Classification needs an [OpenRouter](https://openrouter.ai) API key in `.env` as
`OPENROUTER_API_KEY=...`. `pyproject.toml` tells marimo to load `.env` (`[tool.marimo.runtime] dotenv`);
the kernel has to be restarted after the file changes. Without a key the notebook still works and
shows an explanation instead of classifying.

All scripts are deterministic, cache what they fetch and can be interrupted and rerun. `data/` and
`.env` are not committed.

## How it works

**`scripts/fetch_shoepping.py`** reads the public JSON search API that the shöpping.at frontend uses
(`api.shoepping.at/v1/search`, filtered to the merchant Brickmo, 200 products per page, sorted by
name). It adds two derived fields to every product: `brand` (the shop's brand, or the first word of
the name when the brand is empty) and `set_number` (the last word of the name, ignoring the
"Klemmbausteine" suffix and anything in parentheses). Each product also has a `mainImage` (300×300
thumbnail, shown in the notebook) and a free-text `description` that is not used yet.

**`scripts/fetch_geizhals.py`** searches geizhals for `"<brand> <set_number>"` and saves the result
cards of the search page (title, URL, MPN, lowest price, offer count) as one JSON file per query.
Right after each search it opens the catalogue page of every match (see `matches` below) with
"inkl. Versand" and caches its offers including shipping, so shipping prices arrive while the run is
still going. geizhals has no public JSON API and blocks plain HTTP requests, so the script drives a
headless Chromium through [zendriver](https://github.com/cdpdriver/zendriver). It uses the Playwright
Chromium in `~/.cache/ms-playwright` when present, otherwise whatever Chrome zendriver finds.

- `--category a,b,c` restricts the run to listings with these Jev themes, processed in the order
  given; within a theme the cheapest Brickmo product comes first, so `[limit]` handles the N cheapest.
  Listings classified as military are always skipped (needs `data/categories.parquet`).
- It prints one line per set, e.g. `12/163 deko LEGO 40825 (search + 1 offer page(s))`.
- Cloudflare shows a "Just a moment..." page every few pages. The script only accepts a page with the
  expected title, reloads up to 3 times when a challenge hangs, and otherwise stops with an error, so
  a bot-check page is never cached as "no results". Just rerun it a bit later.
- Existing files are skipped, so an interrupted run continues where it stopped; sets whose search is
  cached but whose offers are missing are picked up too. Delete `data/geizhals/` and
  `data/geizhals_shipping/` (or single files) to fetch prices again.
- Expect about 1.5–3 s per page (search or offer page) including the Cloudflare waits.

**`scripts/fetch_geizhals_shipping.py`** fetches missing offer pages for all matches without searching.
`fetch_geizhals.py` already does this per set, so this is only for filling gaps, e.g. after the
matching rules changed. It shares the page logic (`fetch_offers`).

**`sql/deals.sql`** defines DuckDB views directly over the JSON files (paths relative to the repo
root):

| view | contents |
|------|----------|
| `brickmo` | one row per shöpping product |
| `geizhals` | one row per geizhals search result, with the price parsed to a number |
| `match_candidates` | geizhals results that pass the brand and set number rules, with `is_part` |
| `matches` | the candidates that aren't parts or add-ons: geizhals results that belong to a Brickmo product |
| `deals` | every Brickmo product with its cheapest match, `saving_eur` and `saving_pct` |

A geizhals result matches when the brand appears in its title and its MPN equals the set number (or,
when geizhals shows no MPN, the set number is a whole word of the title), and its title doesn't mark it
as a part or add-on (see Caveats). `saving_eur` > 0 means
Brickmo is cheaper than the cheapest matching geizhals listing.

The file ends with sanity checks using DuckDB's `error()`: loading fails on duplicate product codes,
products without price, brand or set number, geizhals prices that can't be parsed, or a `deals` view
that doesn't have exactly one row per product.

**`sql/shipping.sql`** (load after `deals.sql`) adds `geizhals_shipping`, the cheapest offer including
shipping per catalogue page, ignoring Brickmo's and shöpping's own offers, and `deals_shipping`, which
is `deals` plus `geizhals_price_incl_shipping`, `geizhals_merchant`, `saving_incl_shipping_eur` and
`saving_incl_shipping_pct`.

**`deals.py`** is a marimo notebook that loads `sql/deals.sql` and `sql/shipping.sql`, classifies the
listings (next section) and shows a `listings` table of every shöpping listing with thumbnail, price and
Jev's answers (no geizhals data needed; military and unclassified listings hidden by default). For the
comparison it shows a summary, results per brand, a deals table with thumbnails and filters (geizhals
price with or without shipping, saving, Brickmo price range, brand, military, licence, categories and
occasions to show; only sets with a price for the chosen comparison; selected rows can be added to a
shopping list with links to both shops and the total saving, kept in `data/shopping_list.json`, the
version before the last change in `shopping_list.json.bak`), a price scatter plot, the products geizhals
doesn't list and, collapsed, the matches dropped as parts or add-ons and the kept matches below 50 % of
Brickmo's price. Its sections, in order: classification, listings, classification review (collapsed),
deals. It reads whatever is in `data/` at load time, so it also works while a fetch is still running.

**`sql/test_deals.py`** runs `deals.sql` on a few hand-written fake products and search results and
checks the matching rules and the sanity checks.

## Classification with Jev

[Jev](https://openrouter.ai/typesafe/jev-1.14) is TypeSafe's "decision model": it gets a text
(`state`) and typed questions and returns typed answers with probabilities, no prose. The notebook
calls it through OpenRouter's decisions endpoint (`POST https://openrouter.ai/api/alpha/decisions`,
model `typesafe/jev-1.14`). That endpoint is not OpenAI-compatible. Question types are `choice`,
`noul` (yes/no; the answer is P(yes) in the field `noul`), `score` and `box`. All four questions go
into one request per listing; a full run of all listings costs about 11 cents and takes 1–2 minutes.

The `jev_config` cell holds everything that is sent, plus the thresholds. Name cleaning, product lines and
the military keywords and lines are plain functions in **`jev_rules.py`**, with assert checks that run on
import (restart the kernel or turn on marimo's module autoreload after changing it):

| question | type | meaning |
|----------|------|---------|
| `thema` | choice | what the set shows: auto, flugzeug, boot, eisenbahn, raumfahrt, gebäude, tiere, blumen, gaming, musik, alltagsgegenstände, deko, zubehör, andere |
| `militaer` | yes/no | real-world war machinery or military (tanks, fighter jets, warships, soldiers of real wars). Not fiction (Star Wars, mechs), knights, antiquity, police or fire brigade |
| `lizenz` | yes/no | the name explicitly names a third-party brand or franchise (Porsche, Boeing, Star Wars, Minecraft) |
| `anlass` | choice | keiner, weihnachten, ostern, halloween, valentinstag, geburtstag, anderer |

`thema` has precedence rules in its instructions: music, everyday objects and wall art/mosaics win
over the motif (a cat-shaped pencil cup is `alltagsgegenstände`, a clownfish music box `musik`), and
`deko` is only used when nothing else fits. Occasion is a separate question because it cuts across
themes (a gingerbread house is `gebäude` + `weihnachten`).

### Design decisions

- **Jev never sees manufacturer information.** `clean_name()` strips the brand prefix, the set number,
  "Klemmbausteine", the manufacturer's own product lines (`PRODUCT_LINES`, e.g. LEGO Creator, COBI
  Armed Forces) and Jekca's variant codes before asking, so that e.g. "LEGO" in front of a name can't
  make Jev say "licensed". Manufacturer and product line are only used afterwards, in explicit rules.
- **`lizenz` means "names a brand", not "is licensed".** Lookalike sets deliberately avoid brand
  names ("250 GTO" instead of Ferrari 250 GTO, "Panamera Sportauto"), so the name is a good proxy for
  licence costs. It misses licensed sets that don't name the licensor (LEGO Art "LOVE" after Robert
  Indiana) and can't tell whether a manufacturer that does name a brand actually holds the licence.
- **Military is decided by Jev plus rules** (column `militaer`), because hiding a harmless set is
  cheaper than missing a military one. A listing is military if any of these hold:
  - Jev's P(military) ≥ `MILITARY_THRESHOLD` (0.5), unless Jev put it into a theme in
    `NOT_MILITARY_THEMES` (`tiere`). The questions are answered independently, so animals named like
    military vehicles (Greyhound, Dingo, Buffalo, Rhino, Tiger) came out military even though `thema`
    said `tiere` with near certainty.
  - its product line is in `MILITARY_LINES` (COBI and Wange Armed Forces, Sluban Army);
  - its cleaned name matches `MILITARY_KEYWORDS` (Panzer, Tank, Kampfjet, Bundeswehr, World War, ...),
    except for fiction and antiquity (Star Wars, Marvel, Roman, ...).

  Military listings are hidden in the deals table by default and never fetched from geizhals.
- **Disagreements are listed, not overridden.** The `uncertain_categories` cell shows answers with
  low confidence and a review table where the product line contradicts Jev (an ART set that isn't
  `deko`, Botanicals that aren't `blumen`, a Seasons and Occasions set without occasion, a military
  line or keyword that Jev rates as not military).

### Cache

- **`data/jev.parquet`** holds Jev's raw answers: one row per listing and question version, keyed on
  `(name, clean_name, config)` where `config` is a hash of `QUESTIONS`. This is the only part that
  costs money. Changing the questions, labels or `clean_name()` marks the affected listings as
  unclassified; older answers stay in the file and apply again if a change is reverted.
- **`data/categories.parquet`** is derived: the current answers plus `product_line`,
  `military_line`, `military_keyword` and the final `militaer`. The notebook rewrites it only when
  every listing has an answer for the current questions; the fetch scripts read it.
- Thresholds, keywords, product lines and theme rules only reinterpret cached answers and need no
  new requests.
- Classification only runs when the button is pressed, never on a cell rerun. The number next to it
  limits a run to a random sample (fixed seed, so the same sample comes back after a question change,
  which makes before/after comparisons easy).

## Caveats

- **Brickmo lists its own offers on geizhals.** Single-offer listings whose title equals the shöpping
  name are dropped. When geizhals groups Brickmo's offer with other shops under one product, Brickmo
  can still be the cheapest offer there; then the two prices are equal. `sql/shipping.sql` ignores
  Brickmo's own offers, so a set only Brickmo sells has no shipping-inclusive geizhals price.
- **Shipping.** geizhals search pages only ever show prices without shipping (also with `t=v` or
  `v=e`); shipping-inclusive prices exist only on catalogue pages opened with `?t=v`. Matches that are
  single marketplace offers (`geizhals.at/<id>` instead of a catalogue page) have no offer page, so no
  shipping price. Brickmo's own price is compared without its shipping costs, which haven't been
  checked yet.
- **Parts and add-ons.** geizhals also lists single minifigures, sticker sheets, display cases, lighting
  kits and wall mounts whose title names the set (e.g. "Minifigur ... aus 10306", "Acryl Vitrine für
  Lego 10281"). `part()` in `sql/deals.sql` drops matches with such words (listed in the notebook)
  unless the Brickmo product has one in its own name. *As of 2026-12-13* this removed 129 of 923
  matches. Known misses: minifigures whose title has no such word ("LEGO Ideas - Rob Vangansewinkel -
  21358"), the single-figure catalogue entry "LEGO Minifigures - Serie 28" with the same MPN as
  Brickmo's box of 36, and the COBI "D-Day 6. Juni 1944" set whose set number was parsed as 1944.
  Bundles of several sets still match too, but they are more expensive than the set, so they rarely
  become the cheapest match.
- **`hloc=at`** is set on every geizhals search. It most likely limits results to shops based in
  Austria (not verified), so German shops shipping to Austria may be missing.
- Only the first page of each geizhals search is read; searches by brand and set number rarely return
  more than a few results.
- **Jev's answers are not ground truth.** Probabilities show how concentrated an answer is, not how
  often it is right, and short or ambiguous cleaned names (an animal named like a tank) can mislead
  it. Check the low-confidence and review tables before relying on a filter.

### Based on incomplete data (re-examine once more is fetched)

- *As of 2026-12-13:* geizhals coverage differs a lot by theme. Of the non-military listings searched
  so far, a matching geizhals listing was found for 96 % in `gaming`, 77 % `blumen`, 73 % `deko`,
  56 % `alltagsgegenstände`, 52 % `musik`, but only 13 % in `tiere` (Jekca animals are rarely listed),
  so fetching more `tiere` barely pays off. At that point `auto` (24 %), `gebäude` (15 %) and most
  other themes were largely unsearched, and their few searches mostly predate the per-set shipping
  fetch, so their shipping coverage is near zero.
- *As of 2026-12-13:* in the full classification run, Jev's military scores overlapped between about
  0.5 and 0.8: that range held harmless sets (animals, seaplanes, a Dodge Challenger) as well as real
  military ones (a J-20 stealth fighter at 0.73, a minesweeper at 0.75). Some real tanks scored as low
  as 0.14 and are only caught by the keyword and product-line rules. The threshold of 0.5 and the
  rules above were chosen from that run; re-check the 0.2–0.9 range after the questions,
  `clean_name()` or the catalogue change.
- *As of 2026-12-13:* compared without shipping, Brickmo was never cheaper than the cheapest geizhals
  match. With shipping on the geizhals side, it was cheaper for 81 of the 259 sets with a shipping
  price (39 of the `blumen`/`gaming` sets in an earlier, smaller fetch).
