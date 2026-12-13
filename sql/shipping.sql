-- Shipping-inclusive prices from scripts/fetch_geizhals_shipping.py. Load after deals.sql
-- (needs its macros and views, and at least one file in data/geizhals_shipping/).

-- cheapest offer per listing including shipping, not counting Brickmo's (or shöpping's) own offers
CREATE OR REPLACE VIEW geizhals_shipping AS
SELECT url, min(eur(o.price)) AS price_incl_shipping, arg_min(o.merchant, eur(o.price)) AS merchant
FROM (SELECT url, unnest(offers) AS o FROM read_json('data/geizhals_shipping/*.json', columns = {
        url: 'VARCHAR', offers: 'STRUCT(price VARCHAR, merchant VARCHAR)[]'}))
WHERE NOT regexp_matches(norm(o.merchant), 'BRICKMO|SHOPPING|SHOEPPING')
GROUP BY url;

-- deals, plus the cheapest other seller including shipping over all matching listings.
-- NULL: listing pages not fetched yet, or only Brickmo sells it.
CREATE OR REPLACE VIEW deals_shipping AS
SELECT d.*, s.price_incl_shipping AS geizhals_price_incl_shipping, s.merchant AS geizhals_merchant,
       s.url AS geizhals_shipping_url,
       round(s.price_incl_shipping - d.brickmo_price, 2) AS saving_incl_shipping_eur,
       round((s.price_incl_shipping - d.brickmo_price) / s.price_incl_shipping * 100, 1) AS saving_incl_shipping_pct
FROM deals d
LEFT JOIN (SELECT m.code, s.* FROM matches m JOIN geizhals_shipping s USING (url)
           QUALIFY row_number() OVER (PARTITION BY m.code ORDER BY s.price_incl_shipping, s.url) = 1) s USING (code);

SELECT error('unparsed geizhals shipping price for ' || url) FROM
  (SELECT url, unnest(offers) AS o FROM read_json('data/geizhals_shipping/*.json', columns = {
     url: 'VARCHAR', offers: 'STRUCT(price VARCHAR, merchant VARCHAR)[]'}))
WHERE o.price IS NOT NULL AND eur(o.price) IS NULL;
