import requests
import json
import math

# ─────────────────────────────────────────────────────────────────────────────
# Nominatim helpers
# ─────────────────────────────────────────────────────────────────────────────

def _get_city_metadata(city_name: str, country: str = "") -> dict:
    """Return bbox and country code via Nominatim."""
    try:
        url = "https://nominatim.openstreetmap.org/search"
        # Always prioritize country if provided to avoid identically named foreign cities
        q = f"{city_name}, {country}" if country else city_name
        params = {
            "q": q,
            "format": "json",
            "limit": 1,
            "addressdetails": 1,
        }
        headers = {"User-Agent": "DataMinerScraper/1.0"}
        resp = requests.get(url, params=params, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        if data:
            bb = data[0].get("boundingbox")  # [south, north, west, east]
            addr = data[0].get("address", {})
            cc = addr.get("country_code", "")
            if bb and len(bb) == 4:
                return {
                    "south": float(bb[0]),
                    "north": float(bb[1]),
                    "west": float(bb[2]),
                    "east": float(bb[3]),
                    "country_code": cc,
                }
    except Exception as e:
        print(f"Nominatim bbox lookup failed for {city_name}, {country}: {e}")
    return {}


# ─────────────────────────────────────────────────────────────────────────────
# OSM Overpass – neighborhoods / suburbs
# ─────────────────────────────────────────────────────────────────────────────

def get_administrative_units(city_name: str, bbox: dict = None, country_code: str = "") -> list[str]:
    """
    Fetches administrative units (neighborhoods, boroughs, etc.) for a city
    using the Overpass API. Returns a sorted deduplicated list of names.
    If bbox is provided, strictly limits results to that bounding box to 
    prevent extracting neighborhoods from identically named foreign cities.
    """
    overpass_url = "http://overpass-api.de/api/interpreter"
    
    # Optional bounding box constraint for Overpass: (south, west, north, east)
    bbox_filter = ""
    if bbox:
        bbox_filter = f"({bbox['south']},{bbox['west']},{bbox['north']},{bbox['east']})"
    
    query = f"""
    [out:json][timeout:30];
    area["name"="{city_name}"]["admin_level"~"4|5|6|7|8"]->.searchArea;
    (
      node["place"~"suburb|neighbourhood|borough|quarter|village|town"](area.searchArea){bbox_filter};
      way["place"~"suburb|neighbourhood|borough|quarter|village|town"](area.searchArea){bbox_filter};
      rel["place"~"suburb|neighbourhood|borough|quarter|village|town"](area.searchArea){bbox_filter};
    );
    out tags;
    """
    try:
        resp = requests.get(overpass_url, params={"data": query}, timeout=35)
        resp.raise_for_status()
        data = resp.json()
        names = set()
        for element in data.get("elements", []):
            name = element.get("tags", {}).get("name")
            if name:
                names.add(name)
        return sorted(names)
    except Exception as e:
        print(f"Error fetching administrative units for {city_name}: {e}")
        return []


# ─────────────────────────────────────────────────────────────────────────────
# Grid-based subdivision
# ─────────────────────────────────────────────────────────────────────────────

def _bbox_to_grid_labels(south, north, west, east, grid_n=6) -> list[str]:
    """
    Divide the bounding box into an grid_n × grid_n grid and return
    human-readable centre-point labels like ''-1.29,36.82'' that Google Maps
    will understand when appended to a search query.
    We return labels of the form  'area near -1.29,36.82'
    which Google Maps reliably resolves to that coordinate area.
    """
    labels = []
    lat_step = (north - south) / grid_n
    lon_step = (east - west) / grid_n
    for i in range(grid_n):
        for j in range(grid_n):
            lat_c = south + (i + 0.5) * lat_step
            lon_c = west + (j + 0.5) * lon_step
            labels.append(f"{lat_c:.4f},{lon_c:.4f}")
    return labels


def get_grid_search_units(city_name: str, grid_n: int = 8, bbox: dict = None) -> list[str]:
    """
    Returns a list of lat/lon coordinate strings covering the city in a
    grid_n × grid_n grid so that Google Maps searches can be spread across
    the entire city area, not just the city centre.
    """
    if not bbox:
        return []
    south, north, west, east = bbox["south"], bbox["north"], bbox["west"], bbox["east"]
    return _bbox_to_grid_labels(south, north, west, east, grid_n)


# ─────────────────────────────────────────────────────────────────────────────
# Unified entry point used by the app
# ─────────────────────────────────────────────────────────────────────────────

def get_all_search_units(city_name: str, grid_n: int = 8, country: str = "") -> dict:
    """
    Returns a dict with two lists:
      'neighborhoods' – OSM-sourced named areas  (used as '<kw> in <name>, <city>')
      'grid_coords'   – lat/lon grid points       (used as '<kw> near <coord>')

    Together these ensure exhaustive geographic coverage.  For a typical large
    city this gives 50-150 neighborhoods + 64 grid cells = 100-200+ queries
    per keyword, compared to just the city name previously.
    """
    meta = _get_city_metadata(city_name, country)
    print(f"[geo] Using context: {city_name}, {country} (Found country_code: {meta.get('country_code')})")

    print(f"[geo] Fetching OSM neighborhoods for {city_name}...")
    neighborhoods = get_administrative_units(city_name, bbox=meta)
    print(f"[geo]   -> {len(neighborhoods)} neighborhoods found")

    print(f"[geo] Building {grid_n}x{grid_n} grid for {city_name}...")
    grid_coords = get_grid_search_units(city_name, grid_n, bbox=meta)
    print(f"[geo]   -> {len(grid_coords)} grid cells generated")

    return {
        "neighborhoods": neighborhoods,
        "grid_coords": grid_coords,
        "country_code": meta.get("country_code", ""),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Stand-alone test
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    city = sys.argv[1] if len(sys.argv) > 1 else "London"
    country_name = sys.argv[2] if len(sys.argv) > 2 else "UK"
    print(f"\n=== Search units for: {city}, {country_name} ===")
    result = get_all_search_units(city, 8, country_name)
    print(f"\nNeighborhoods ({len(result['neighborhoods'])}):")
    for n in result["neighborhoods"][:10]:
        print(f"  - {n}")
    print(f"\nGrid coords ({len(result['grid_coords'])}):")
    for c in result["grid_coords"][:10]:
        print(f"  - {c}")
    total = len(result["neighborhoods"]) + len(result["grid_coords"])
    print(f"\nTotal search units: {total}")
