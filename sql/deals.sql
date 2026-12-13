-- Brickmo (shoepping.at) vs. cheapest matching geizhals.at search result.
-- Paths are relative to the repo root (set file_search_path or run from there). saving_eur > 0: Brickmo cheaper than geizhals best.
CREATE OR REPLACE MACRO norm(s) AS upper(regexp_replace(coalesce(s, ''), '[^A-Za-z0-9]', '', 'g'));
-- Words that mark a part of or an add-on for a set rather than the set itself: single minifigures, stickers,
-- display cases, lighting kits, wall mounts, "passend für 10281", "aus Set 77073", pick-one offers.
CREATE OR REPLACE MACRO part(s) AS regexp_matches(lower(s),
  '\b(minifigs?|minifigur|aufkleber|sticker|acryl|vitrine|display case|wandhalterung|led|licht|beleuchtung'
  '|passend für|passt zu|für set|aus set|aus [0-9]+|zum auswählen)\b');
CREATE OR REPLACE MACRO eur(s) AS try_cast(replace(replace(regexp_extract(s, '([0-9.]+,[0-9]{2})', 1), '.', ''), ',', '.') AS DOUBLE);

CREATE OR REPLACE VIEW brickmo AS
SELECT code, name, brand, set_number, sku,
       price.value AS brickmo_price,
       nullif(price.strikePrice, 0) AS brickmo_strike_price,
       'https://www.shoepping.at/p/' || code AS shoepping_url,
       mainImage AS image,
       brand || ' ' || set_number AS query
FROM read_json('data/shoepping_brickmo.json');

-- one row per geizhals search result
CREATE OR REPLACE VIEW geizhals AS
SELECT query, r.title, r.url, r.mpn, r.offers, r.price AS price_text, eur(r.price) AS price,
       regexp_matches(r.url, '-a[0-9]+\.html') AS is_catalog
FROM (SELECT query, unnest(results) AS r FROM read_json('data/geizhals/*.json', columns = {
        query: 'VARCHAR',
        results: 'STRUCT(title VARCHAR, url VARCHAR, mpn VARCHAR, price VARCHAR, offers VARCHAR)[]'}));

-- Brand must be in the title; MPN must equal the set number (or, without MPN, the set number is a
-- title token; '/' and '-' don't split, so "für 107706/109181" doesn't match 109181).
-- Brickmo's own single-offer listings (same title as on shoepping) are dropped.
-- is_part: the result is a part of or an add-on for the set (see part()), unless the Brickmo product is one
-- itself (e.g. a big minifigure, a lighting kit). Kept here so the notebook can show what was dropped.
CREATE OR REPLACE VIEW match_candidates AS
SELECT b.code, g.*, part(g.title) AND NOT part(b.name) AS is_part
FROM brickmo b JOIN geizhals g USING (query)
WHERE contains(norm(g.title), norm(b.brand))
  AND CASE WHEN g.mpn IS NOT NULL THEN norm(g.mpn) = norm(b.set_number)
           ELSE list_contains(regexp_split_to_array(upper(g.title), '[^A-Z0-9_/-]+'), upper(b.set_number)) END
  AND NOT (NOT g.is_catalog AND norm(g.title) = norm(b.name))
  AND g.price IS NOT NULL;

-- geizhals results that are the Brickmo product itself
CREATE OR REPLACE VIEW matches AS
SELECT * EXCLUDE (is_part) FROM match_candidates WHERE NOT is_part;

CREATE OR REPLACE VIEW deals AS
SELECT b.*,
       b.query IN (SELECT query FROM read_json('data/geizhals/*.json', columns = {query: 'VARCHAR'})) AS geizhals_searched,
       m.title AS geizhals_title, m.url AS geizhals_url, m.price AS geizhals_price, m.offers AS geizhals_offers,
       m.is_catalog AS geizhals_catalog,
       round(m.price - b.brickmo_price, 2) AS saving_eur,
       round((m.price - b.brickmo_price) / m.price * 100, 1) AS saving_pct
FROM brickmo b
LEFT JOIN (SELECT * FROM matches QUALIFY row_number() OVER (PARTITION BY code ORDER BY price, url) = 1) m USING (code);

-- Sanity checks: error() aborts loading this file when a query returns a row.
SELECT error('duplicate shoepping product code ' || code) FROM brickmo GROUP BY code HAVING count(*) > 1;
SELECT error('bad shoepping row ' || code) FROM brickmo
WHERE NOT (brickmo_price > 0) OR coalesce(set_number, '') = '' OR coalesce(brand, '') = '';
SELECT error('unparsed geizhals price "' || price_text || '" for ' || query) FROM geizhals
WHERE price_text IS NOT NULL AND price IS NULL;
SELECT error('deals must have exactly one row per product') FROM deals
HAVING count(*) <> (SELECT count(*) FROM brickmo) OR count(DISTINCT code) <> count(*);
