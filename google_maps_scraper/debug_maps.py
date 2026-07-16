import asyncio
from playwright.async_api import async_playwright

async def debug():
    async with async_playwright() as p:
        # Launch headless=True first with coerced locale
        browser = await p.chromium.launch(headless=True, args=["--lang=en-US"])
        context = await browser.new_context(locale="en-US")
        page = await context.new_page()
        
        print("Navigating...")
        await page.goto("https://www.google.com/maps", timeout=60000)
        await asyncio.sleep(5)
        
        # Snapshot immediately to find search box
        with open("debug_page.html", "w", encoding="utf-8") as f:
            f.write(await page.content())
        print("Saved HTML (pre-search)")

        try:
            await page.get_by_text("Accept all").click(timeout=5000)
            print("Clicked Accept all")
        except:
            print("No cookie banner or click failed")

        print("Searching...")
        try:
             await page.locator("id=searchboxinput").fill("Restaurants in Alna, Oslo")
             await page.keyboard.press("Enter")
        except Exception as e:
             print(f"Search box failed: {e}")
             # try generic input
             inputs = await page.locator("input").all()
             print(f"Found {len(inputs)} inputs on page.")
             for i, inp in enumerate(inputs):
                 try:
                     safe_id = await inp.get_attribute("id")
                     safe_placeholder = await inp.get_attribute("placeholder")
                     print(f"Input {i}: id='{safe_id}', placeholder='{safe_placeholder}'")
                 except: 
                     pass
             return # Stop here if search fails
        
        print("Waiting for results...")
        await asyncio.sleep(5) # Wait for load
        
        # Snapshot
        await page.screenshot(path="debug_screenshot.png")
        print("Saved screenshot")
        
        with open("debug_page.html", "w", encoding="utf-8") as f:
            f.write(await page.content())
        print("Saved HTML")
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(debug())
