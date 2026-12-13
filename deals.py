import marimo

__generated_with = "0.26.1"
app = marimo.App(width="full")


@app.cell
def _():
    import marimo as mo
    import altair as alt
    import duckdb
    from pathlib import Path
    from jev_rules import MILITARY_LINES, clean_name, military_keyword, product_line

    return (
        MILITARY_LINES,
        Path,
        alt,
        clean_name,
        duckdb,
        military_keyword,
        mo,
        product_line,
    )


@app.cell
def _(mo):
    mo.md("""
    # Brickmo on shöpping.at vs. geizhals.at

    Looks for good deals among the Klemmbaustein sets that Brickmo sells on shöpping.at. The notebook reads
    whatever the fetch scripts have cached in `data/` (see the README for how to fetch), so it also works
    while a fetch is still running. Rerun the setup cell below (it loads `sql/deals.sql`) to pick up new data.

    1. **Classification with Jev**: theme, occasion, military and licence for every listing.
    2. **Listings**: browse all shöpping listings with that classification. Needs no geizhals data.
    3. **Classification review**: answers worth checking by hand.
    4. **Deals**: Brickmo's price compared with the cheapest other seller on geizhals.
    """)


@app.cell
def _(Path, duckdb):
    root = Path(__file__).parent
    con = duckdb.connect()
    con.execute(f"SET file_search_path = '{root}'")
    con.execute((root / "sql" / "deals.sql").read_text())
    _ = con.execute((root / "sql" / "shipping.sql").read_text())  # adds deals_shipping
    return con, root


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## Classification with Jev

    Jev (TypeSafe's decision model, via OpenRouter) answers four typed questions per listing: theme
    (`thema`), real-world military (`militaer`), whether the name names a third-party brand (`lizenz`) and
    occasion (`anlass`). It only sees the cleaned name: brand, set number and the manufacturer's product
    line are removed first (`clean_name()` in `jev_rules.py`), so they can't sway the answers.

    Answers are cached in `data/jev.parquet`, so classification costs money only once. Requests are sent
    only when you press the button; changing the questions below marks the affected listings as
    unclassified again. A listing counts as military if Jev says so (unless it's an animal), or if its
    product line or name says so (`MILITARY_LINES`, `MILITARY_KEYWORDS`).
    """)


@app.cell(hide_code=True)
def jev_config(mo):
    # Jev questions, asked together in one request per listing. Changing anything here marks every
    # listing as unclassified again (the cache is keyed on a hash of QUESTIONS).
    CATEGORIES = {
        "auto": "Landfahrzeuge: Autos, Coupés, Rennwagen, Oldtimer, LKW, Baufahrzeuge, Feuerwehr, Motorräder, auch Filmautos, Panzer und Militärfahrzeuge",
        "flugzeug": "Luftfahrzeuge: Flugzeuge, Kampfjets, Bomber, Hubschrauber, Zeppeline",
        "boot": "Wasserfahrzeuge: Schiffe, Boote, Kriegsschiffe, U-Boote, Segelschiffe",
        "eisenbahn": "Züge, Lokomotiven, Waggons, Straßenbahnen und Bahnhöfe",
        "raumfahrt": "Raketen, Raumstationen, Raumschiffe, auch aus Science-Fiction",
        "gebäude": "Häuser, Geschäfte, Burgen, Tempel, Wahrzeichen und Statuen (z.B. Freiheitsstatue), Szenen und Spielsets mit Gebäuden",
        "tiere": "Tiere aller Art, auch Dinosaurier und Tierbüsten",
        "blumen": "Blumen, Blumensträuße, Pflanzen, Bonsai, Sukkulenten",
        "gaming": "Videospiele, Spielfiguren und Welten aus Games, Konsolen, Controller",
        "musik": "Musikinstrumente (auch als Deko-Nachbau), Spieluhren und Musikboxen, Bühnen, Tonstudios, Konzerte",
        "alltagsgegenstände": "Nachbauten von Alltagsgegenständen (Kamera, Telefon, Schreibmaschine) und nutzbare Gegenstände (Stiftehalter, Spardose, Schmuckkästchen, Fotorahmen, Bentobox)",
        "deko": "reine Dekoration und Wandkunst: Mosaike, Wandbilder, Nachbildungen von Kunstwerken, Kränze, Ornamente, Buchstaben",
        "zubehör": "Zubehör statt Modell: Grundplatten, Steine-Sets, Upgrade-Kits, Beleuchtung, Motoren, Gleise, Schlüsselanhänger, Vitrinen",
        "andere": "alles, was in keine andere Kategorie passt: Figuren, Mechs, Adventskalender und Sonstiges",
    }
    QUESTIONS = {
        "thema": {"type": "choice", "criteria": CATEGORIES, "instructions": (
            "Was stellt dieses Klemmbaustein-Modell dar? Bei Überschneidungen gilt: Musik, Alltagsgegenstände und Wandbilder/Mosaike "
            "gehen vor dem Motiv (Katzen-Stiftehalter = alltagsgegenstände, Clownfisch-Spieluhr = musik, Tiger-Mosaik = deko). "
            "Deko nur, wenn kein anderes Thema passt.")},
        "militaer": {"type": "noul", "instructions": (
            "Zeigt dieses Modell reale Kriegstechnik oder reales Militär, z.B. Panzer, Kampfflugzeuge, Kriegsschiffe, U-Boote, "
            "Militärfahrzeuge, Geschütze oder Soldaten realer Armeen und Kriege (etwa Weltkriege, Bundeswehr)? "
            "Nicht gemeint: Science-Fiction und Fantasy (z.B. Star Wars, Mechs), Ritter, Antike und Mittelalter, "
            "Polizei, Feuerwehr und zivile Fahrzeuge.")},
        "lizenz": {"type": "noul", "instructions": (
            "Nennt diese Produktbezeichnung ausdrücklich den Namen einer Marke, eines Franchise oder eines Produkts eines Dritten? "
            "Zum Beispiel eine Automarke (Porsche, Audi), einen Flugzeughersteller (Boeing), einen Film, eine Serie, ein Videospiel, einen Comic oder eine Band. "
            "Nur Modellkürzel, Abkürzungen oder Beschreibungen ohne ausgeschriebenen Markennamen (z.B. 250 GTO, GT3 Supercar, Sportwagen) zählen nicht, "
            "ebenso wenig Modellnamen ohne Herstellername (Panamera, Mustang, Zonda) sowie historische Personen, Schiffe und Bauwerke.")},
        "anlass": {"type": "choice", "instructions": "Ist dieses Modell für einen bestimmten Anlass oder Feiertag gedacht? Tierarten (z.B. Lovebird) zählen nicht als Anlass.", "criteria": {
            "keiner": "kein bestimmter Anlass",
            "weihnachten": "Weihnachten und Advent: Weihnachtsdeko, Adventskalender, Weihnachtsmann, Krippe, Lebkuchen, Schneemänner",
            "ostern": "Ostern: Osterhase, Ostereier, Osterkorb",
            "halloween": "Halloween: Kürbisse, Geister, Spukhäuser",
            "valentinstag": "Valentinstag: Herzen, Liebesgrüße",
            "geburtstag": "Geburtstag: Geburtstagstorte, Geburtstagszahlen",
            "anderer": "anderer Feiertag oder Anlass, z.B. Mondneujahr, Muttertag",
        }},
    }

    # Listings at or above this P(military), in a MILITARY_LINES product line or with a MILITARY_KEYWORDS match count as military: hidden by
    # default and never fetched from geizhals. In the spot checks harmless sets stayed below 0.31, military ones above 0.9.
    MILITARY_THRESHOLD = 0.5
    # Jev's militaer answer is ignored for these themes: it doesn't see its own thema answer, so animals named like
    # military vehicles (Greyhound, Dingo, Buffalo, Rhino, Tiger) come out military. Lines and keywords still apply.
    NOT_MILITARY_THEMES = ["tiere"]

    classify_limit = mo.ui.number(1, 5000, value=50, label="max. listings per run (random sample)")
    classify = mo.ui.run_button(label="classify unclassified listings with Jev")
    mo.hstack([classify_limit, classify], justify="start")
    return (
        CATEGORIES,
        MILITARY_THRESHOLD,
        NOT_MILITARY_THEMES,
        QUESTIONS,
        classify,
        classify_limit,
    )


@app.cell(hide_code=True)
def jev_categories(
    MILITARY_LINES,
    MILITARY_THRESHOLD,
    NOT_MILITARY_THEMES,
    QUESTIONS,
    classify,
    classify_limit,
    clean_name,
    con,
    military_keyword,
    mo,
    product_line,
    root,
):
    import os
    import json
    import hashlib
    import urllib.request
    from concurrent.futures import ThreadPoolExecutor
    import polars as pl

    _cache = root / "data" / "jev.parquet"  # every answer ever fetched, keyed on (name, clean_name, config)
    _config = hashlib.sha1(json.dumps(QUESTIONS, sort_keys=True).encode()).hexdigest()[:12]
    _key = ["name", "clean_name", "config"]
    _schema = {"name": pl.String, "clean_name": pl.String, "config": pl.String,
               "category": pl.String, "confidence": pl.Float64, "p_militaer": pl.Float64, "p_lizenz": pl.Float64,
               "anlass": pl.String}

    _listings = con.sql("SELECT name, brand, set_number FROM brickmo").fetchall()
    _names = pl.DataFrame([(n, clean_name(n, b, s), _config) for n, b, s in _listings], schema=_key, orient="row")
    _lines = pl.DataFrame(
        [(n, product_line(n, b), product_line(n, b) in MILITARY_LINES.get(b, []), military_keyword(clean_name(n, b, s)))
         for n, b, s in _listings],
        schema={"name": pl.String, "product_line": pl.String, "military_line": pl.Boolean, "military_keyword": pl.Boolean},
        orient="row",
    )
    _cached = pl.DataFrame(schema=_schema)
    if _cache.exists():  # older answers may lack columns added since
        _cached = pl.concat([_cached, pl.read_parquet(_cache)], how="diagonal_relaxed")
    _todo = _names.join(_cached, on=_key, how="anti").sample(fraction=1, shuffle=True, seed=0).rows()
    _apikey = os.environ.get("OPENROUTER_API_KEY")


    def _ask(row):
        name, clean, config = row
        req = urllib.request.Request(
            "https://openrouter.ai/api/alpha/decisions",
            data=json.dumps({"model": "typesafe/jev-1.14", "state": clean, "questions": QUESTIONS}).encode(),
            headers={"Authorization": f"Bearer {_apikey}", "Content-Type": "application/json"},
        )
        try:
            a = json.load(urllib.request.urlopen(req, timeout=60))["answers"]
            if a["thema"]["type"] == a["anlass"]["type"] == "choice" and a["militaer"]["type"] == a["lizenz"]["type"] == "noul":
                return (name, clean, config, a["thema"]["choice"], a["thema"]["confidence"], a["militaer"]["noul"],
                        a["lizenz"]["noul"], a["anlass"]["choice"])
        except Exception:
            pass  # refusals and failed requests aren't cached, so they are retried next time
        return None


    _notes = []
    if classify.value and _todo and _apikey:
        with ThreadPoolExecutor(16) as _ex:
            _batch = _todo[: classify_limit.value]
            _rows = [r for r in mo.status.progress_bar(_ex.map(_ask, _batch), total=len(_batch), title="Jev") if r]
        _cached = pl.concat([_cached, pl.DataFrame(_rows, schema=_schema, orient="row")])
        _cached.write_parquet(_cache)
        _todo = _names.join(_cached, on=_key, how="anti").rows()
    if _todo:
        _notes.append(mo.callout(mo.md(
            f"**{len(_todo)} of {len(_names)} listings** have no Jev answer for the current questions and name cleaning. "
            + ("Press *classify* above (about 900 input tokens each, $0.042 per million: ~11 ct for all)." if _apikey else
               "Set `OPENROUTER_API_KEY` in `.env` (loaded via `[tool.marimo.runtime] dotenv` in `pyproject.toml`) "
               "and restart the kernel to classify them.")
        ), kind="warn"))

    # every listing; Jev columns are null until classified. militaer: Jev OR a military product line OR keyword
    # (null only if Jev hasn't answered and neither line nor keyword says military, which the deals filter treats as "hide").
    categories = (
        _names.join(_cached, on=_key, how="left").drop("config").join(_lines, on="name")
        .with_columns(militaer=((pl.col("p_militaer") >= MILITARY_THRESHOLD) & ~pl.col("category").is_in(NOT_MILITARY_THEMES))
                            | pl.col("military_line") | pl.col("military_keyword"))
    )
    if not _todo:  # only complete results replace what scripts/fetch_geizhals*.py read
        categories.write_parquet(root / "data" / "categories.parquet")
    mo.vstack([*_notes, categories.group_by("category").len().sort("len", descending=True),  # null: unclassified
               categories.sort("category", "name")])
    return categories, json, pl


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## Listings

    Every shöpping listing with its classification. Filter and sort with the column headers of the table.
    `clean_name` is the name Jev saw; `lizenz` means the name names a brand or franchise (Porsche, Star
    Wars), not that the set is officially licensed.
    """)


@app.cell(hide_code=True)
def listings_filter(mo):
    hide_military = mo.ui.checkbox(value=True, label="hide military")
    hide_unclassified = mo.ui.checkbox(value=True, label="hide unclassified")
    mo.hstack([hide_military, hide_unclassified], justify="start")
    return hide_military, hide_unclassified


@app.cell(hide_code=True)
def listings(brickmo, categories, con, hide_military, hide_unclassified, mo):
    listings = mo.sql(
        f"""
        -- every shöpping listing with Jev's answers and the product-line rules (see jev_config)
        SELECT b.image, b.brand, c.product_line, c.clean_name, c.category AS thema, c.anlass, c.militaer,
               c.p_lizenz >= 0.5 AS lizenz, b.brickmo_price, b.brickmo_strike_price, b.name, b.shoepping_url
        FROM brickmo b LEFT JOIN categories c USING (name)
        -- unclassified listings can still be military through a product line or keyword (militaer is then true)
        WHERE NOT ({hide_military.value} AND c.militaer IS TRUE)
          AND NOT ({hide_unclassified.value} AND c.category IS NULL)
        ORDER BY thema, brand, b.brickmo_price
        """,
        engine=con,
        output=False,
    )
    mo.ui.table(listings, selection=None, page_size=25,
                format_mapping={"image": lambda url: mo.image(url, width=64) if url else ""})


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## Classification review

    Jev's answers aren't ground truth. The first table lists themes Jev was unsure about; the second lists
    listings where the manufacturer's product line, which Jev never sees, contradicts its answer (e.g. a
    LEGO Botanicals set that isn't `blumen`). Fix systematic errors in the questions or in `jev_rules.py`.
    """)


@app.cell(hide_code=True)
def uncertain_categories(MILITARY_THRESHOLD, categories, mo, pl):
    uncertain = categories.filter(pl.col("confidence") < 0.7).sort("confidence")

    # where the manufacturer's product line contradicts Jev, which never sees it: check by hand
    _checks = {
        "ART set, but not deko": (pl.col("product_line") == "ART") & (pl.col("category") != "deko"),
        "Botanicals, but not blumen": (pl.col("product_line") == "Botanicals") & (pl.col("category") != "blumen"),
        "Seasons and Occasions, but no anlass": (pl.col("product_line") == "Seasons and Occasions") & (pl.col("anlass") == "keiner"),
        "military product line, but Jev says not military": pl.col("military_line") & (pl.col("p_militaer") < MILITARY_THRESHOLD),
        "military keyword, but Jev says not military": pl.col("military_keyword") & (pl.col("p_militaer") < MILITARY_THRESHOLD),
    }
    line_review = pl.concat([categories.filter(_e).with_columns(check=pl.lit(_k)) for _k, _e in _checks.items()])
    mo.accordion({
        f"Low-confidence categories ({len(uncertain)})": uncertain,
        f"Product line contradicts Jev ({len(line_review)})": line_review.select("check", "name", "category", "anlass", "p_militaer"),
    })


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## Deals: Brickmo vs. geizhals

    `saving` is the cheapest matching geizhals price minus Brickmo's price: **positive means Brickmo is
    cheaper**. *inkl. Versand* compares with the cheapest other seller including shipping (only available
    for catalogue pages fetched with shipping); *ohne Versand* uses the search result price. Brickmo's own
    shipping costs are never included. With shipping, Brickmo's own geizhals offers are left out; without,
    a catalogue page can still show Brickmo's offer as the cheapest, and then the saving is 0.

    Select rows in the deals table and add them to the **shopping list** below it, which keeps them
    across filter changes and restarts (`data/shopping_list.json`) and adds up the savings. The columns `name` (the full shöpping name;
    `clean_name` is shorter), `category` and `anlass` are hidden; show them again from the table's column panel.
    """)


@app.cell
def _(con, deals_shipping, mo):
    summary = mo.sql(
        f"""
        SELECT count(*) AS products,
               count(*) FILTER (geizhals_searched) AS searched,
               count(geizhals_price) AS matched,
               count(*) FILTER (saving_eur > 0) AS brickmo_cheaper,
               count(*) FILTER (saving_eur = 0) AS equal,
               count(*) FILTER (saving_eur < 0) AS brickmo_pricier,
               count(geizhals_price_incl_shipping) AS with_shipping_price,
               count(*) FILTER (saving_incl_shipping_eur > 0) AS brickmo_cheaper_incl_shipping
        FROM deals_shipping
        """,
        engine=con,
    )


@app.cell
def _(con, deals, mo):
    by_brand = mo.sql(
        f"""
        SELECT brand,
               count(*) AS products,
               count(geizhals_price) AS matched,
               count(*) FILTER (saving_eur > 0) AS brickmo_cheaper,
               median(saving_pct) AS median_saving_pct
        FROM deals
        GROUP BY brand
        ORDER BY products DESC
        """,
        engine=con,
    )
    return (by_brand,)


@app.cell
def _(CATEGORIES, QUESTIONS, by_brand, mo):
    compare = mo.ui.dropdown(["inkl. Versand", "ohne Versand"], value="inkl. Versand", label="geizhals price")
    min_pct = mo.ui.slider(-50, 50, step=5, value=0, label="min. saving %", show_value=True)
    price_min = mo.ui.number(start=0, step=5, label="Brickmo price from €")
    price_max = mo.ui.number(step=5, label="to € (empty: no limit)")
    brand = mo.ui.dropdown(["(all)", *sorted(by_brand["brand"])], value="(all)", label="brand")
    show_categories = mo.ui.multiselect(list(CATEGORIES), value=list(CATEGORIES), label="categories")
    militaer = mo.ui.dropdown(["(all)", "ja", "nein"], value="nein", label="militär")
    lizenz = mo.ui.dropdown(["(all)", "ja", "nein"], value="(all)", label="lizenz")
    show_anlass = mo.ui.multiselect(list(QUESTIONS["anlass"]["criteria"]), value=list(QUESTIONS["anlass"]["criteria"]),
                                    label="occasions (anlass)")
    mo.hstack([compare, min_pct, price_min, price_max, brand, militaer, lizenz, show_categories, show_anlass], justify="start", wrap=True)
    return (
        brand,
        compare,
        lizenz,
        militaer,
        min_pct,
        price_max,
        price_min,
        show_anlass,
        show_categories,
    )


@app.cell
def _(
    brand,
    categories,
    compare,
    con,
    deals_shipping,
    lizenz,
    militaer,
    min_pct,
    mo,
    price_max,
    price_min,
    show_anlass,
    show_categories,
):
    # price and saving columns of the chosen comparison: with shipping (sql/shipping.sql) or without
    _p, _s, _pct = (("geizhals_price_incl_shipping", "saving_incl_shipping_eur", "saving_incl_shipping_pct")
                    if compare.value == "inkl. Versand" else ("geizhals_price", "saving_eur", "saving_pct"))
    good = mo.sql(
        f"""
        SELECT code, image, brand, product_line, category, anlass, militaer, p_militaer, p_lizenz, name, clean_name, brickmo_price,
               {_p} AS geizhals, {_s} AS saving, {_pct} AS saving_pct, geizhals_merchant, geizhals_price, geizhals_offers,
               geizhals_title, shoepping_url, geizhals_url
        FROM deals_shipping LEFT JOIN categories USING (name)
        WHERE {_pct} >= {min_pct.value}  -- sets without a price for this comparison drop out
          AND brickmo_price >= {price_min.value or 0}
          AND ({price_max.value is None} OR brickmo_price <= {price_max.value or 0})
          AND ('{brand.value}' = '(all)' OR brand = '{brand.value}')
          -- unclassified sets (NULL) aren't filtered here; the militär filter hides them by default
          AND (category IS NULL OR list_contains({list(show_categories.value)}, category))
          AND ('{militaer.value}' = '(all)' OR militaer = ('{militaer.value}' = 'ja'))
          AND (anlass IS NULL OR list_contains({list(show_anlass.value)}, anlass))
          AND ('{lizenz.value}' = '(all)' OR (p_lizenz >= 0.5) = ('{lizenz.value}' = 'ja'))
        ORDER BY saving_pct DESC NULLS LAST, saving DESC
        """,
        engine=con,
        output=False,
    )
    # hidden by default (clean_name is shorter, the filters above cover category and anlass);
    # show them again from the column panel of the table
    deals_table = mo.ui.table(good, selection="multi", hidden_columns=["code", "name", "category", "anlass"], format_mapping={"image": lambda url: mo.image(url, width=64) if url else ""})
    deals_table
    return (deals_table,)


@app.cell(hide_code=True)
def shopping_list_state(json, mo, root):
    # the shopping list: product codes, kept in data/shopping_list.json across filter changes and restarts
    shopping_list_path = root / "data" / "shopping_list.json"
    get_shopping_list, _set = mo.state(json.loads(shopping_list_path.read_text()) if shopping_list_path.exists() else [])


    def set_shopping_list(codes):
        codes = sorted(set(codes))
        if shopping_list_path.exists():  # keep the previous version, to restore by hand after a mistake
            shopping_list_path.replace(shopping_list_path.with_suffix(".json.bak"))
        shopping_list_path.write_text(json.dumps(codes))
        _set(codes)

    return get_shopping_list, set_shopping_list


@app.cell(hide_code=True)
def add_to_shopping_list(
    deals_table,
    get_shopping_list,
    mo,
    set_shopping_list,
):
    _codes = deals_table.value["code"].to_list()
    add_button = mo.ui.button(label=f"add {len(_codes)} selected to shopping list", disabled=not _codes,
                              on_click=lambda _: set_shopping_list(get_shopping_list() + _codes))
    add_button


@app.cell(hide_code=True)
def shopping_list(compare, con, get_shopping_list, mo):
    # the shopping list with totals; prices follow the comparison chosen in the filters
    _p, _s, _pct = (("geizhals_price_incl_shipping", "saving_incl_shipping_eur", "saving_incl_shipping_pct")
                    if compare.value == "inkl. Versand" else ("geizhals_price", "saving_eur", "saving_pct"))
    shopping = con.sql(f"""
        SELECT code, image, name, shoepping_url, brickmo_price, geizhals_url, {_p} AS geizhals, geizhals_merchant,
               {_s} AS saving, {_pct} AS saving_pct
        FROM deals_shipping WHERE list_contains({get_shopping_list()}::VARCHAR[], code) ORDER BY name""").pl()
    _brickmo, _geizhals, _saving = (shopping[c].sum() for c in ("brickmo_price", "geizhals", "saving"))
    def _link(url):
        """The full URL as a real link: click or middle-click opens it in a new tab."""
        return mo.Html(f'<a href="{url}" target="_blank" rel="noopener">{url}</a>') if url else ""


    shopping_table = mo.ui.table(
        shopping, selection="multi", page_size=50, hidden_columns=["code"],
        format_mapping={"image": lambda url: mo.image(url, width=64) if url else "",
                        "shoepping_url": _link, "geizhals_url": _link})
    mo.vstack([
        mo.md("### Shopping list"),
        mo.hstack([
            mo.stat(len(shopping), label="sets"),
            mo.stat(f"{_brickmo:.2f} €", label="Brickmo total"),
            mo.stat(f"{_geizhals:.2f} €", label=f"geizhals total ({compare.value})"),
            mo.stat(f"{_saving:.2f} €", label="saving",
                    caption=f"{_saving / _geizhals * 100:.1f} % of the geizhals total" if _geizhals else None),
        ], justify="start"),
        shopping_table,
    ]) if len(shopping) else mo.md("### Shopping list\n\n*Empty. Select deals in the table above and press the add button.*")
    return shopping, shopping_table


@app.cell(hide_code=True)
def shopping_list_remove(
    get_shopping_list,
    mo,
    set_shopping_list,
    shopping,
    shopping_table,
):
    _codes = shopping_table.value["code"].to_list() if len(shopping) else []
    remove_button = mo.ui.button(label=f"remove {len(_codes)} selected", disabled=not _codes,
                                 on_click=lambda _: set_shopping_list([c for c in get_shopping_list() if c not in _codes]))
    clear_button = mo.ui.button(label="clear list", disabled=not len(shopping), on_click=lambda _: set_shopping_list([]))
    mo.hstack([remove_button, clear_button], justify="start")


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ### Prices compared

    One dot per set with a geizhals price for the chosen comparison. Dots below the grey line are sets
    where Brickmo is cheaper.
    """)


@app.cell
def _(alt, compare, con, mo):
    _p = "geizhals_price_incl_shipping" if compare.value == "inkl. Versand" else "geizhals_price"
    matched = con.sql(f"SELECT * FROM deals_shipping WHERE {_p} IS NOT NULL").pl()
    mo.ui.altair_chart(
        alt.Chart(matched)
        .mark_circle(opacity=0.6)
        .encode(
            x=alt.X(f"{_p}:Q", scale=alt.Scale(type="log"), title=f"geizhals best, {compare.value} (€)"),
            y=alt.Y("brickmo_price:Q", scale=alt.Scale(type="log"), title="Brickmo (€)"),
            color="brand:N",
            tooltip=["name", "brickmo_price", _p, "geizhals_merchant"],
        )
        + alt.Chart(matched).mark_line(color="gray").encode(x=f"{_p}:Q", y=f"{_p}:Q")
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ### Searched, but not on geizhals

    No matching geizhals listing was found, so Brickmo may be the only seller.
    """)


@app.cell
def _(con, deals, mo):
    not_on_geizhals = mo.sql(
        f"""
        -- searched, but no matching geizhals listing: Brickmo may be the only seller
        SELECT brand, name, set_number, brickmo_price, shoepping_url
        FROM deals
        WHERE geizhals_searched AND geizhals_price IS NULL
        ORDER BY brand, name
        """,
        engine=con,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ### Matching check

    A geizhals result matches a set when the brand is in its title and its MPN (or, without MPN, a word of
    its title) equals the set number. Results that are parts or add-ons for the set (minifigures, stickers,
    display cases, lighting kits) are dropped by `part()` in `sql/deals.sql`. Check both lists after
    fetching more data: the first should contain no real sets, the second no parts.
    """)


@app.cell(hide_code=True)
def match_review(con, mo):
    # check the matching rules: what part() dropped, and kept matches that are suspiciously cheap
    dropped_parts = con.sql("""
        SELECT b.name, b.brickmo_price, c.title AS geizhals_title, c.price AS geizhals_price, c.mpn, c.url
        FROM match_candidates c JOIN brickmo b USING (code)
        WHERE c.is_part ORDER BY b.name, c.price""").pl()
    cheap_matches = con.sql("""
        SELECT round(m.price / b.brickmo_price * 100) AS pct_of_brickmo, b.name, b.brickmo_price,
               m.title AS geizhals_title, m.price AS geizhals_price, m.mpn, m.url
        FROM matches m JOIN brickmo b USING (code)
        WHERE m.price < 0.5 * b.brickmo_price ORDER BY pct_of_brickmo""").pl()
    mo.accordion({
        f"Matches dropped as part or add-on ({len(dropped_parts)})": dropped_parts,
        f"Kept matches below 50 % of Brickmo's price ({len(cheap_matches)})": cheap_matches,
    })


if __name__ == "__main__":
    app.run()
