import pandas as pd
import asyncio
import os
import sys
import json
from scraper_maps import MapsScraper
from scraper_site import SiteScraper
from sheet_manager import SheetManager
from progress_manager import ProgressManager

PROGRESS_FILE = 'progress.json'

async def main():
    # 1. Load Input
    input_file = 'input.csv'
    if not os.path.exists(input_file):
        print(f"Error: {input_file} not found. Please create it based on input_template.csv")
        return

    try:
        df = pd.read_csv(input_file)
    except Exception as e:
        print(f"Error reading CSV: {e}")
        return

    # 2. Setup Scrapers and Helper
    # Ensure service_account.json exists
    if not os.path.exists('service_account.json'):
        print("Error: service_account.json not found for Google Sheets access.")
        return

    maps_scraper = MapsScraper(headless=False) # Headless=False to see it working, can be changed
    site_scraper = SiteScraper()
    
    # Load progress
    pm = ProgressManager(PROGRESS_FILE)
    print(f"Loaded progress: {pm.get_completed_count()} rows already processed.")

    try:
        # Start Playwright
        await maps_scraper.start()

        for index, row in df.iterrows():
            # Check if index processed
            # We use str(index) as the progress manager expects strings for IDs if we were using it generically, 
            # but here we just need to know if it's completed.
            # I'll update ProgressManager to be more flexible or just use a specific ID.
            task_id = f"row_{index}"
            if pm.is_completed(task_id, "", ""): # city/keyword/unit not used for row-based progress
                print(f"Skipping row {index} (already processed).")
                continue

            city = row.get('City')
            admin_unit = row.get('Administrative_Unit')
            sheet_id = row.get('Google_Sheet_ID')
            keyword = row.get('Keyword')

            if not all([city, admin_unit, sheet_id, keyword]):
                print(f"Skipping row {index}: Missing data")
                continue

            search_query = f"{keyword} in {admin_unit}, {city}"
            print(f"Processing: {search_query}")

            # 3. Scrape Maps
            # Support optional geographic constraints from environment variables for CLI users
            expected_country = os.getenv("EXPECTED_COUNTRY", "")
            expected_phone_prefix = os.getenv("EXPECTED_PHONE_PREFIX", "")
            
            businesses = await maps_scraper.scrape(
                search_query, 
                expected_country=expected_country, 
                expected_phone_prefix=expected_phone_prefix
            )
            print(f"Found {len(businesses)} businesses.")

            # 4. Enrich Data (Visit websites)
            print("Enriching data from websites...")
            for business in businesses:
                if business.get('Website'):
                    print(f"Scraping site: {business['Website']}")
                    socials_emails = await site_scraper.scrape(business['Website'])
                    business.update(socials_emails)
                
                # Last Resort: Deep Search if email still missing
                if not business.get("Email"):
                    print(f"Deep Searching for email: {business['Business_Name']}")
                    # Use city from the loop
                    deep_email = await site_scraper.search_email(business['Business_Name'], city)
                    if deep_email.get("Email"):
                        business["Email"] = deep_email["Email"]

                if not business.get('Website'):
                    business['Scraped url'] = "N/A" # Default if no website

            # 5. Export to Sheets
            print(f"Exporting to Sheet: {sheet_id}")
            sheet_manager = SheetManager(sheet_id, 'service_account.json')
            sheet_manager.write_data(businesses)
            
            # Update progress
            pm.save_progress(task_id, "", "")
            print("Export complete for this row. Progress saved.")

    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        await maps_scraper.stop()
        if site_scraper.browser:
             await site_scraper.stop()

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(main())
