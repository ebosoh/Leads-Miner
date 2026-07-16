import asyncio
import sys
import os

# Add current dir to path
sys.path.append(os.path.dirname(__file__))

from scraper_site import SiteScraper

async def test_extraction():
    scraper = SiteScraper()
    
    # Test cases: URLs that might have emails on subpages
    # We'll use some known public sites as examples (being careful not to spam)
    # Since I can't guarantee external sites' content, I'll mock the page content if needed, 
    # but a real test is better if possible.
    
    test_urls = [
        "https://www.google.com", # Likely no email here, but good for connectivity test
    ]
    
    for url in test_urls:
        print(f"--- Testing Site Scrape: {url} ---")
        data = await scraper.scrape(url)
        print(f"Result: {data}")
    
    # Test Deep Search
    test_businesses = [
        {"name": "Google", "city": "Mountain View"},
    ]
    
    for biz in test_businesses:
        print(f"--- Testing Deep Search: {biz['name']} in {biz['city']} ---")
        data = await scraper.search_email(biz['name'], biz['city'])
        print(f"Result: {data}")
    
    await scraper.stop()

if __name__ == "__main__":
    if sys.platform == 'win32':
        import asyncio
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(test_extraction())
