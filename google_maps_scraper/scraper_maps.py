"""
scraper_maps.py
~~~~~~~~~~~~~~~
High-volume Google Maps scraper using Playwright.

Key improvements vs v1:
- Aggressive multi-strategy scrolling (mouse wheel + KB End + JS) with up to
  15 retries and progressive back-off
- Deduplication within a query by canonical Place URL
- max_results configurable up to 5 000
- Extracts rating, review count, category, and hours alongside the basics
"""

from playwright.async_api import async_playwright
import asyncio
import re
from location_filter import is_valid_for_country
from progress_manager import ProgressManager


class MapsScraper:
    def __init__(self, headless=True):
        self.headless = headless
        self.browser = None
        self.page = None
        self.playwright = None
        self.pm = ProgressManager()

    async def start(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=self.headless,
            args=["--lang=en-US", "--disable-blink-features=AutomationControlled"],
        )
        context = await self.browser.new_context(
            locale="en-US",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        )
        self.page = await context.new_page()

    async def stop(self):
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()

    # ─────────────────────────────────────────────────────────────────────
    # Internal helpers
    # ─────────────────────────────────────────────────────────────────────

    async def _accept_cookies(self):
        for text in ["Accept all", "Accept All", "Reject all", "I agree"]:
            try:
                await self.page.get_by_text(text).click(timeout=2000)
                return
            except:
                pass

    async def _safe_scroll(self, feed, iterations: int = 3):
        """Try all three scroll strategies in sequence."""
        try:
            await feed.hover()
            await self.page.mouse.wheel(0, 8000)
        except:
            pass
        try:
            await self.page.keyboard.press("End")
        except:
            pass
        try:
            await self.page.evaluate(
                "el => el.scrollTop += 8000",
                await feed.element_handle()
            )
        except:
            pass
        await asyncio.sleep(1.5)

    def _canonical_url(self, url: str) -> str:
        """Strip query params that differ per session but keep the place ID."""
        # Extract the /place/NAME/PLACE_ID part
        m = re.search(r'/place/[^/]+/([^/!@?]+)', url)
        if m:
            return m.group(0)
        return url.split('?')[0]

    # ─────────────────────────────────────────────────────────────────────
    # Main scrape
    # ─────────────────────────────────────────────────────────────────────

    async def scrape(self, query: str, max_results: int = 500, expected_phone_prefix: str = "", expected_country: str = "", country_code: str = "") -> list[dict]:
        """
        Scrape Google Maps for *query* and return up to *max_results* records.
        """
        results = []
        seen_urls: set[str] = set()

        try:
            print(f"[maps] Query: {query}")
            base_url = "https://www.google.com/maps?hl=en"
            if country_code:
                base_url += f"&gl={country_code.upper()}"
            await self.page.goto(base_url, timeout=60000)
            await self._accept_cookies()

            # ── Search ────────────────────────────────────────────────────
            try:
                await self.page.locator("id=searchboxinput").fill(query)
            except:
                await self.page.locator("input").first.fill(query)
            await self.page.keyboard.press("Enter")

            # ── Wait for results feed ─────────────────────────────────────
            try:
                await self.page.wait_for_selector('div[role="feed"]', timeout=30000)
            except:
                print(f"[maps] No results feed for: {query}")
                return []

            feed = self.page.locator('div[role="feed"]')

            # ── Scroll to load all results ────────────────────────────────
            previous_count = 0
            same_count_retries = 0
            max_retries = 15

            print(f"[maps] Scrolling to load up to {max_results} results...")
            while True:
                items = await feed.locator('div[role="article"]').all()
                if not items:
                    items = await feed.locator('div.Nv2PK').all()

                count = len(items)
                print(f"[maps]   {count} items loaded so far...")

                if count >= max_results:
                    print("[maps] Hit max_results cap, stopping scroll.")
                    break

                # Check for end-of-results indicator
                try:
                    end_text = await self.page.locator(
                        "text=You've reached the end of the list"
                    ).count()
                    if end_text > 0:
                        print("[maps] End-of-list reached.")
                        break
                except:
                    pass

                if count == previous_count:
                    same_count_retries += 1
                    if same_count_retries >= max_retries:
                        print("[maps] No new items after max retries.")
                        break
                    await self._safe_scroll(feed)
                    # Progressive back-off
                    await asyncio.sleep(min(1.5 * same_count_retries, 8))
                else:
                    same_count_retries = 0
                    await self._safe_scroll(feed)

                previous_count = count

            # ── Re-read final item list ───────────────────────────────────
            items = await feed.locator('div[role="article"]').all()
            if not items:
                items = await feed.locator('div.Nv2PK').all()
            if not items:
                items = await feed.locator('a[href*="/maps/place/"]').all()

            print(f"[maps] Processing {min(len(items), max_results)} items...")

            for i, item in enumerate(items[:max_results]):
                try:
                    item_text = await item.inner_text()
                    if any(w in item_text for w in ["Sponsored", "Ad ·", "Paid ·"]):
                        continue

                    # Pre-click deduplication check
                    canon = None
                    try:
                        anchor = item.locator('a[href*="/maps/place/"]').first
                        if await anchor.count() > 0:
                            href = await anchor.get_attribute("href")
                            if href:
                                canon = self._canonical_url(href)
                    except Exception as e_url:
                        print(f"[maps]   Could not resolve pre-click URL: {e_url}")

                    if canon:
                        if canon in seen_urls:
                            print(f"[maps]   Duplicate in session, skipping (pre-click): {canon}")
                            continue
                        if self.pm.is_url_scraped(canon):
                            print(f"[maps]   Already scraped in DB, skipping (pre-click): {canon}")
                            continue

                    await item.scroll_into_view_if_needed()
                    await item.click()
                    await asyncio.sleep(1.8)

                    # Fallback deduplication by canonical URL after clicking (in case pre-click check missed it)
                    current_url = self.page.url
                    post_canon = self._canonical_url(current_url)
                    resolved_canon = canon if canon else post_canon

                    if resolved_canon in seen_urls:
                        print(f"[maps]   Duplicate in session, skipping: {resolved_canon}")
                        continue
                    if self.pm.is_url_scraped(resolved_canon):
                        print(f"[maps]   Already scraped in DB, skipping: {resolved_canon}")
                        continue

                    seen_urls.add(resolved_canon)

                    data = await self.extract_details()
                    if not data.get("Business_Name"):
                        continue
                    
                    data["Scraped_URL"] = resolved_canon
                        
                    # --- STRICT GEO FILTERING ---
                    is_valid, reason = is_valid_for_country(data, expected_country, expected_phone_prefix)
                    if not is_valid:
                        print(f"[maps]   Rejected {data['Business_Name']} (GEO): {reason}")
                        continue

                    results.append(data)
                    print(f"[maps]   [{i+1}] {data['Business_Name']}")

                except Exception as e:
                    print(f"[maps] Error processing item {i}: {e}")
                    continue

        except Exception as e:
            print(f"[maps] Scraping error: {e}")

        print(f"[maps] Done. {len(results)} unique businesses found.")
        return results

    # ─────────────────────────────────────────────────────────────────────
    # Detail extraction from side panel
    # ─────────────────────────────────────────────────────────────────────

    async def extract_details(self) -> dict:
        data = {
            "Business_Name": "",
            "Category":      "",
            "Address":       "",
            "Phone":         "",
            "Website":       "",
            "Rating":        "",
            "Reviews":       "",
            "Scraped_URL":   self.page.url,
        }

        # ── Business Name ─────────────────────────────────────────────────
        try:
            for candidate in await self.page.locator("h1").all():
                text = (await candidate.inner_text()).strip()
                low = text.lower()
                is_ad = any(x in low for x in ["sponsored", "promoted", "paid result"])
                is_ad = is_ad or low.startswith("ad ") or " ad ·" in low
                if text and text != "Results" and not is_ad:
                    data["Business_Name"] = text
                    break
        except:
            pass

        # ── Category ──────────────────────────────────────────────────────
        try:
            cat_el = self.page.locator(
                "button.DkEaL, [jsaction*='category'], "
                "span.mgr77e, .YhemCb"
            ).first
            if await cat_el.count() > 0:
                data["Category"] = (await cat_el.inner_text()).strip()
        except:
            pass

        # ── Address ───────────────────────────────────────────────────────
        try:
            btns = await self.page.locator("button[data-item-id^='address']").all()
            if btns:
                raw = await btns[0].get_attribute("aria-label") or await btns[0].inner_text()
                data["Address"] = raw.replace("Address: ", "").strip()
        except:
            pass

        # ── Phone ─────────────────────────────────────────────────────────
        try:
            btns = await self.page.locator("button[data-item-id^='phone']").all()
            if btns:
                raw = await btns[0].get_attribute("aria-label") or await btns[0].inner_text()
                data["Phone"] = raw.replace("Phone: ", "").strip()
        except:
            pass

        # ── Website ───────────────────────────────────────────────────────
        try:
            sel = "a[data-item-id='authority'], a[aria-label*='Website']"
            el = self.page.locator(sel).first
            if await el.count() > 0:
                data["Website"] = await el.get_attribute("href")
        except:
            pass

        # ── Rating & Reviews ──────────────────────────────────────────────
        try:
            # Rating is usually in an aria-label like "4.3 stars"
            rating_el = self.page.locator("span[aria-label*='stars'], div[aria-label*='stars']").first
            if await rating_el.count() > 0:
                aria = await rating_el.get_attribute("aria-label") or ""
                m = re.search(r'([\d.]+)', aria)
                if m:
                    data["Rating"] = m.group(1)
        except:
            pass

        try:
            # Review count is often like "(1,234)"
            rev_el = self.page.locator("span[aria-label*='review'], button[aria-label*='review']").first
            if await rev_el.count() > 0:
                aria = await rev_el.get_attribute("aria-label") or ""
                m = re.search(r'([\d,]+)', aria)
                if m:
                    data["Reviews"] = m.group(1).replace(",", "")
        except:
            pass

        # ── Social links in Maps panel ────────────────────────────────────
        try:
            socials = self.page.locator(
                "a[href*='facebook.com'], a[href*='instagram.com'], "
                "a[href*='twitter.com'], a[href*='x.com'], "
                "a[href*='linkedin.com'], a[href*='tiktok.com'], "
                "a[href*='youtube.com']"
            )
            for j in range(await socials.count()):
                href = await socials.nth(j).get_attribute("href")
                if not href:
                    continue
                if "facebook.com"  in href: data.setdefault("Facebook",    href)
                if "instagram.com" in href: data.setdefault("Instagram",   href)
                if "tiktok.com"    in href: data.setdefault("TikTok",      href)
                if "twitter.com"   in href or "x.com" in href:
                    data.setdefault("X (Twitter)", href)
                if "linkedin.com"  in href: data.setdefault("LinkedIn",    href)
                if "youtube.com"   in href: data.setdefault("YouTube",     href)
        except:
            pass

        return data
