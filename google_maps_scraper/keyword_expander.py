"""
keyword_expander.py
~~~~~~~~~~~~~~~~~~~
Maps broad business category keywords to a rich set of synonyms and
sub-categories that Google Maps recognises.  Using all variants for a
given area dramatically increases the number of unique listings discovered.
"""

# ─────────────────────────────────────────────────────────────────────────────
# Expansion dictionary  (case-insensitive matching on keys)
# Add or extend entries freely.
# ─────────────────────────────────────────────────────────────────────────────

KEYWORD_MAP: dict[str, list[str]] = {
    # ── Accommodation ──────────────────────────────────────────────────────
    "hotel": [
        "hotel", "hotels", "boutique hotel", "luxury hotel", "budget hotel",
        "business hotel", "resort", "lodge", "guesthouse", "guest house",
        "hostel", "inn", "motel", "serviced apartment", "apart hotel",
        "bed and breakfast", "B&B", "eco lodge",
    ],
    "hotels": [
        "hotel", "hotels", "boutique hotel", "luxury hotel", "budget hotel",
        "business hotel", "resort", "lodge", "guesthouse", "guest house",
        "hostel", "inn", "motel", "serviced apartment", "apart hotel",
        "bed and breakfast", "B&B", "eco lodge",
    ],

    # ── Food & Drink ───────────────────────────────────────────────────────
    "restaurant": [
        "restaurant", "restaurants", "eatery", "diner", "bistro",
        "steakhouse", "grill", "buffet", "food court", "canteen",
        "brasserie", "carvery", "rotisserie", "tavern", "pub food",
        "fast food", "fast casual", "food truck",
    ],
    "restaurants": [
        "restaurant", "restaurants", "eatery", "diner", "bistro",
        "steakhouse", "grill", "buffet", "food court", "canteen",
        "brasserie", "carvery", "rotisserie", "tavern", "pub food",
        "fast food", "fast casual", "food truck",
    ],
    "cafe": [
        "cafe", "cafes", "café", "coffee shop", "coffee house", "espresso bar",
        "bakery café", "tea room", "patisserie", "brunch spot",
        "juice bar", "smoothie bar",
    ],
    "cafes": [
        "cafe", "cafes", "café", "coffee shop", "coffee house", "espresso bar",
        "bakery café", "tea room", "patisserie", "brunch spot",
        "juice bar", "smoothie bar",
    ],
    "bar": [
        "bar", "bars", "pub", "lounge", "nightclub", "club", "cocktail bar",
        "sports bar", "wine bar", "rooftop bar", "beer garden",
        "taproom", "brewery", "gastropub",
    ],
    "bars": [
        "bar", "bars", "pub", "lounge", "nightclub", "club", "cocktail bar",
        "sports bar", "wine bar", "rooftop bar", "beer garden",
        "taproom", "brewery", "gastropub",
    ],

    # ── Retail ─────────────────────────────────────────────────────────────
    "shop": [
        "shop", "store", "boutique", "retail store", "supermarket",
        "convenience store", "pharmacy", "hardware store", "electronics store",
        "clothing store", "fashion store", "gift shop",
    ],
    "shops": [
        "shop", "store", "boutique", "retail store", "supermarket",
        "convenience store", "pharmacy", "hardware store", "electronics store",
        "clothing store", "fashion store", "gift shop",
    ],
    "supermarket": [
        "supermarket", "grocery store", "hypermarket", "minimarket",
        "wholesale store", "market", "food market",
    ],

    # ── Health & Beauty ────────────────────────────────────────────────────
    "salon": [
        "salon", "hair salon", "beauty salon", "barber", "barbershop",
        "nail salon", "spa", "day spa", "massage parlor", "wellness center",
    ],
    "spa": [
        "spa", "day spa", "wellness center", "massage", "massage center",
        "beauty spa", "thermal spa", "hammam",
    ],
    "gym": [
        "gym", "fitness center", "fitness club", "health club", "crossfit",
        "yoga studio", "pilates studio", "martial arts", "swimming pool",
    ],

    # ── Services ───────────────────────────────────────────────────────────
    "hospital": [
        "hospital", "clinic", "medical center", "health center",
        "private hospital", "nursing home", "maternity hospital",
        "dental clinic", "eye clinic", "physiotherapy",
    ],
    "school": [
        "school", "primary school", "secondary school", "high school",
        "international school", "college", "university", "academy",
        "training center", "tutoring center",
    ],
    "bank": [
        "bank", "microfinance", "savings and credit", "sacco",
        "forex bureau", "money transfer", "insurance company",
    ],

    # ── Transport / Auto ───────────────────────────────────────────────────
    "garage": [
        "garage", "auto repair", "car repair", "mechanic", "auto workshop",
        "car wash", "tyre shop", "spare parts", "auto spare parts",
        "petrol station", "fuel station",
    ],
    "car hire": [
        "car hire", "car rental", "vehicle hire", "rent a car",
        "chauffeur service", "taxi company", "ride hailing",
    ],
}

# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

def expand_keyword(keyword: str) -> list[str]:
    """
    Return the expanded list of search terms for a given keyword.
    If the keyword is not in the map, return it as a single-item list.
    """
    key = keyword.strip().lower()
    for map_key, variants in KEYWORD_MAP.items():
        if key == map_key or key in [v.lower() for v in variants]:
            return variants
    # Unknown keyword – return as-is so nothing is lost
    return [keyword.strip()]


def expand_keywords(keywords: list[str]) -> list[str]:
    """
    Expand a list of keywords.  Returns deduplicated, order-preserved results.
    """
    seen = set()
    result = []
    for kw in keywords:
        for variant in expand_keyword(kw):
            if variant.lower() not in seen:
                seen.add(variant.lower())
                result.append(variant)
    return result


# ─────────────────────────────────────────────────────────────────────────────
# Stand-alone test
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    test = ["Hotels", "Restaurants", "Bars", "Cafes"]
    expanded = expand_keywords(test)
    print(f"Input  : {test}")
    print(f"Output ({len(expanded)} terms): {expanded}")
