import re

def is_valid_for_country(business_data: dict, expected_country: str, expected_phone_prefix: str = "") -> tuple[bool, str]:
    """
    Validates if a business record matches the target geographic constraints.
    Returns (True, "OK") or (False, reason_string).
    """
    if not expected_country:
        return True, "No country constraint provided"

    # 1. Normalize country synonyms
    country_low = expected_country.lower().strip()
    synonyms = [country_low]
    if country_low in ["uk", "united kingdom", "gb", "great britain", "england"]:
        synonyms = ["uk", "united kingdom", "gb", "great britain", "england", "scotland", "wales", "london"] # London is a strong signal for UK
    elif country_low in ["usa", "us", "united states", "america"]:
        synonyms = ["usa", "us", "united states", "america"]
    elif country_low in ["uae", "united arab emirates", "dubai", "abu dhabi"]:
        synonyms = ["uae", "united arab emirates", "dubai", "abu dhabi"]
    elif country_low in ["canada", "ca"]:
        synonyms = ["canada", "ca"]

    address = (business_data.get("Address") or "").lower()
    name = (business_data.get("Business_Name") or "").lower()
    phone = (business_data.get("Phone") or "").strip()

    # 2. Check Address for country/city matches
    match_found = any(s in address for s in synonyms)
    
    # 2b. High-confidence foreign markers (Leakage prevention)
    foreign_markers = {
        "uk": ["kenya", "nairobi", "mombasa", "kisumu", "westlands", "lower kabete", "waiyaki wy", "ngong rd"],
        "usa": ["kenya", "nairobi", "uk", "london", "manchester"],
    }
    
    if country_low in foreign_markers:
        for marker in foreign_markers[country_low]:
            if marker in address or marker in name:
                return False, f"Flagged as foreign ({marker}) despite {expected_country} search"

    # 3. Check Phone Prefix (if provided)
    if expected_phone_prefix:
        if phone:
            # Normalize phone (remove spaces, dots, dashes)
            norm_phone = re.sub(r'[\s\.\-\(\)]', '', phone)
            norm_prefix = re.sub(r'[\s\.\-\(\)]', '', expected_phone_prefix)
            
            if norm_phone.startswith("+"):
                if not norm_phone.startswith(norm_prefix):
                    return False, f"Phone code mismatch: {phone} vs expected {expected_phone_prefix}"
            
            # UK specific: if looking for UK (+44) and phone starts with 07 and is exactly 11 digits, 
            # it might be a valid UK mobile OR a Kenyan mobile started with 07. 
            # If we are SURE we want UK, and we see 07... and NO UK address marks, it's risky.
            # But for now, let's stick to explicit mismatches.

    # 4. Strict Enforcement: If address is provided but has NO mention of target country/city
    # AND is significantly different from expected patterns, reject.
    if address and not match_found:
        # If it's a very short address or a coordinate, we might let it pass.
        # But if it's a full address without our keywords, it's suspicious.
        # For UK, if it doesn't have a UK postcode pattern or UK city, it's likely wrong.
        if country_low in ["uk", "united kingdom"]:
            uk_postcode = re.search(r'[A-Z]{1,2}\d[A-Z\d]? \d[A-Z]{2}', address.upper())
            if not uk_postcode:
                return False, f"Address lacks {expected_country} markers or valid postcode"

    return True, "OK"

    return True, "OK"
