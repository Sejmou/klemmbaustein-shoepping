import marimo

__generated_with = "0.26.1"
app = marimo.App(width="full")


@app.cell
def _():
    import marimo as mo
    import altair as alt
    import duckdb
    from pathlib import Path

    return Path, alt, duckdb, mo


@app.cell
def _(mo):
    mo.md("""
    # Brickmo on shöpping.at vs. geizhals.at

    Refresh the raw data with:

    ```
    uv run python scripts/fetch_shoepping.py   # Brickmo catalogue + prices
    uv run python scripts/fetch_geizhals.py    # geizhals search per set (cached, resumable)
    ```

    The views `brickmo`, `geizhals`, `matches` and `deals` are defined in `sql/deals.sql`.
    `saving_eur` / `saving_pct` > 0 means Brickmo is cheaper than the cheapest matching geizhals listing
    (excluding Brickmo's own single-offer listings; prices without shipping).
    """)
    return


@app.cell
def _(Path, duckdb):
    root = Path(__file__).parent
    con = duckdb.connect()
    con.execute(f"SET file_search_path = '{root}'")
    con.execute((root / "sql" / "deals.sql").read_text())
    return (con,)


@app.cell
def _(con, mo):
    summary = mo.sql(
        f"""
        SELECT count(*) AS products,
               count(*) FILTER (geizhals_searched) AS searched,
               count(geizhals_price) AS matched,
               count(*) FILTER (saving_eur > 0) AS brickmo_cheaper,
               count(*) FILTER (saving_eur = 0) AS equal,
               count(*) FILTER (saving_eur < 0) AS brickmo_pricier
        FROM deals
        """,
        engine=con,
    )
    return


@app.cell
def _(con, mo):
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
def _(by_brand, mo):
    min_pct = mo.ui.slider(-50, 50, value=0, label="min. saving %")
    brand = mo.ui.dropdown(["(all)", *sorted(by_brand["brand"])], value="(all)", label="brand")
    mo.hstack([min_pct, brand], justify="start")
    return brand, min_pct


@app.cell
def _(brand, con, min_pct, mo):
    good = mo.sql(
        f"""
        SELECT brand, name, brickmo_price, geizhals_price, saving_eur, saving_pct,
               geizhals_offers, geizhals_title, shoepping_url, geizhals_url
        FROM deals
        WHERE saving_pct >= {min_pct.value}
          AND ('{brand.value}' = '(all)' OR brand = '{brand.value}')
        ORDER BY saving_eur DESC
        """,
        engine=con,
    )
    return


@app.cell
def _(alt, con, mo):
    matched = con.sql("SELECT * FROM deals WHERE geizhals_price IS NOT NULL").pl()
    mo.ui.altair_chart(
        alt.Chart(matched)
        .mark_circle(opacity=0.6)
        .encode(
            x=alt.X("geizhals_price:Q", scale=alt.Scale(type="log"), title="geizhals best (€)"),
            y=alt.Y("brickmo_price:Q", scale=alt.Scale(type="log"), title="Brickmo (€)"),
            color="brand:N",
            tooltip=["name", "brickmo_price", "geizhals_price", "saving_pct"],
        )
        + alt.Chart(matched).mark_line(color="gray").encode(x="geizhals_price:Q", y="geizhals_price:Q")
    )
    return


@app.cell
def _(con, mo):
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
    return


if __name__ == "__main__":
    app.run()
