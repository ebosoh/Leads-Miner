import asyncio
import re

# Mocking the filter logic from MapsScraper.scrape
def test_filter(expected_country, address):
    addr = address.lower()
    search_terms = [expected_country.lower()]
    if expected_country.lower() == "uk":
         search_terms += ["united kingdom", "gb", "great britain"]
    elif expected_country.lower() in ["united kingdom", "gb"]:
         search_terms += ["uk", "united kingdom", "gb", "great britain"]
    
    match = any(t in addr for t in search_terms)
    print(f"Filter: '{expected_country}' | Address: '{address}' | Result: {'PASSED' if match else 'REJECTED'}")

if __name__ == "__main__":
    print("--- Testing Filter Logic ---")
    test_filter("UK", "10 Lower Kabete Rd, Nairobi, Kenya")
    test_filter("UK", "Westminster, London SW1A 0AA, United Kingdom")
    test_filter("UK", "Manchester M1 1AF, GB")
    test_filter("UK", "Birmingham B1 1BB") # Might fail if it doesn't have country
    test_filter("UK", "Piccadilly Circus, London") # Might fail if it doesn't have 'UK' or 'United Kingdom'
    
    print("\n--- Testing with 'United Kingdom' ---")
    test_filter("United Kingdom", "10 Lower Kabete Rd, Nairobi")
    test_filter("United Kingdom", "London, UK")
