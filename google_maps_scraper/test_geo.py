from geo_utils import get_administrative_units
import sys

def test_geo():
    city = "Nairobi"
    print(f"Testing geo_utils with city: {city}")
    units = get_administrative_units(city)
    if units:
        print(f"SUCCESS: Found {len(units)} units.")
        print(f"Sample units: {units[:5]}")
    else:
        print("FAILURE: No units found.")

if __name__ == "__main__":
    test_geo()
