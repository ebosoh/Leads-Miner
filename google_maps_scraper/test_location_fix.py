import asyncio
from scraper_maps import MapsScraper

async def test_scraper():
    maps_scraper = MapsScraper(headless=True)
    await maps_scraper.start()
    try:
        # We test with a grid coordinate in London and the gl=GB country code
        query = "Hotels near 51.5,-0.12, London, UK"
        results = await maps_scraper.scrape(
            query=query,
            max_results=5,
            expected_phone_prefix="+44",
            expected_country="UK",
            country_code="gb"  # This is what gets passed from Nominatim
        )
        print("\n=== RESULTS ===")
        for r in results:
            print(f"- {r.get('Business_Name')} | {r.get('Address')}")
            if "kenya" in r.get('Address', '').lower() or "nairobi" in r.get('Address', '').lower():
                print("  [ERROR] Kenyan lead leaked!")
    finally:
        await maps_scraper.stop()

if __name__ == "__main__":
    import sys
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(test_scraper())
