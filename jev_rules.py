"""Name cleaning and military rules for the Jev classification in deals.py.

Pure functions, no I/O. The asserts at the bottom run on every import, so a broken rule fails the notebook.
"""

import re

# Manufacturer information is stripped before asking Jev, so it can't influence any answer:
# brand prefix, set number, the manufacturer's own product lines and per-brand variant codes.
PRODUCT_LINES = {
    "LEGO": ["Speed Champions", "Creator Expert", "Seasons and Occasions", "Heartlake City", "Creator", "Technic", "Ninjago",
             "Icons", "Iconic", "Ideas", "DreamZzz", "VIDIYO", "Friends", "Duplo", "BrickHeadz", "Classic", "City",
             "Architecture", "Minifigures", "Botanicals", "ART", "Exklusiv Set"],
    "Cobi": ["Historical Collection", "HC", "Armed Forces", "Action Town", "Cars", "Youngtimer", "Executive Edition", "Easy Planes"],
    "Sluban": ["Army", "Girls Dream", "Girl´s Dream", "ModelBricks", "Model Bricks", "Power Bricks", "Mini Szene", "City", "Metropolis"],
    "Wange": ["Armed Forces", "Hui Style"],
    "MouldKing": ["Architecture"],
    "MATTEL": ["Brick Shop", "Elite"],
    "Revell": ["Brick System"],
    "Jekca": ["Limited"],
}
_lines_re = {b: re.compile(r"\b(" + "|".join(map(re.escape, ls)) + r")\b", re.IGNORECASE) for b, ls in PRODUCT_LINES.items()}
VARIANT_CODES = {"Jekca": re.compile(r"\b\d{2}[A-Z]{0,2}(-[A-Z]\d{2}[A-Z]?)?(?![\w-])")}  # 01S, 02SB, 04-M03, 01-M01B


def clean_name(name: str, brand: str, set_number: str) -> str:
    s = re.sub(rf"^{re.escape(brand)}(\s+Bricks)?\s+", "", name, flags=re.IGNORECASE)
    s = re.sub(r"\bKlemmbausteine?\b|\(\d+\)", "", s, flags=re.IGNORECASE)
    s = s.replace(set_number, "") if set_number != "Set" else s  # "Set": unparsed set number, see fetch_shoepping.py
    for pattern in (_lines_re.get(brand), VARIANT_CODES.get(brand)):
        if pattern:
            s = pattern.sub("", s)
    return " ".join(s.split())


def product_line(name: str, brand: str) -> str | None:
    """The manufacturer's own product line named in the listing, as spelled in PRODUCT_LINES."""
    m = _lines_re[brand].search(name) if brand in _lines_re else None
    return next(l for l in PRODUCT_LINES[brand] if l.lower() == m.group(1).lower()) if m else None


# Product lines that are military through and through: hidden whatever Jev says (safety net).
MILITARY_LINES = {"Cobi": ["Armed Forces"], "Sluban": ["Army"], "Wange": ["Armed Forces"]}

# Words in the cleaned name that always mean real-world military, whatever Jev says (safety net).
# Fiction and antiquity are excluded, as in the militaer question.
MILITARY_KEYWORDS = re.compile(
    r"\b(Panzer\w*|Pzkpfw|Tanks?|Kampf(jet|flugzeug|hubschrauber|helikopter|panzer)\w*|Schützenpanzer|Bomber|Jagdflugzeug"
    r"|Kriegsschiff|Flugzeugträger|Aircraft Carrier|Zerstörer|Destroyer|Haubitze\w*|Artillerie|Raketenwerfer"
    r"|Militär\w*|Military|Army|Armee|Wehrmacht|Bundeswehr|World War|Weltkrieg|WW ?II|WW ?2|Soldat\w*)\b",
    re.IGNORECASE,
)
MILITARY_KEYWORD_EXCEPTIONS = re.compile(r"\b(Star Wars|Marvel|Ninjago|Mech\w*|Römisch\w*|Roman|Imperium|Space)\b", re.IGNORECASE)


def military_keyword(clean: str) -> bool:
    return bool(MILITARY_KEYWORDS.search(clean)) and not MILITARY_KEYWORD_EXCEPTIONS.search(clean)


assert military_keyword("Panzer ZTS-99AS") and military_keyword("M850 Tank Grizzly") and military_keyword("Panzerhaubitze 2000")
assert not military_keyword("Shell Tankstelle") and not military_keyword("Star Wars TIE Bomber")
assert not military_keyword("Römisches Imperium Kriegsschiff") and not military_keyword("Police gepanzertes Polizeifahrzeug")
assert product_line("Lego ART LOVE 31214 Klemmbausteine", "LEGO") == "ART"
assert product_line("Lego Creator Expert Bonsai Baum 10281 Klemmbausteine", "LEGO") == "Creator Expert"
assert product_line("Jekca Bricks Dolphin 01S ST19ML03 Klemmbausteine", "Jekca") is None
assert clean_name("Jekca Bricks Dolphin 01S ST19ML03 Klemmbausteine", "Jekca", "ST19ML03") == "Dolphin"
assert clean_name("Lego Creator Porsche 911 10295 Klemmbausteine", "LEGO", "10295") == "Porsche 911"
assert clean_name("Lego ART LOVE 31214 Klemmbausteine", "LEGO", "31214") == "LOVE"
assert clean_name("COBI Armed Forces M1A2 Abrams PL 2622 Klemmbausteine", "Cobi", "2622") == "M1A2 Abrams PL"
assert clean_name("MouldKing 1964 RR Silver Cloud Building Set Klemmbausteine (10006)", "MouldKing", "Set") == "1964 RR Silver Cloud Building Set"
