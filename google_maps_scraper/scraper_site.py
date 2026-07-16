"""
scraper_site.py
~~~~~~~~~~~~~~~
Multi-layer website enrichment engine.

Email discovery layers (in order):
  1. mailto: links on homepage
  2. Regex scan of full page HTML
  3. JSON-LD / schema.org structured data
  4. Concurrent crawl of up to 10 contact/about subpages
  5. Inline <script> tag scan for obfuscated emails
  6. Email pattern guessing + MX record verification
  7. Google SERP deep search

Social media discovery layers:
  1. All-link scan of homepage
  2. Footer / header targeted scan
  3. Contact / About page scan
  4. Google SERP social search
"""

from playwright.async_api import async_playwright
import re
import asyncio
import json
import socket
import dns.resolver          # pip install dnspython
from urllib.parse import urlparse, urljoin


# ─────────────────────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────────────────────

SOCIAL_DOMAINS = {
    "facebook.com":  "Facebook",
    "instagram.com": "Instagram",
    "tiktok.com":    "TikTok",
    "twitter.com":   "X (Twitter)",
    "x.com":         "X (Twitter)",
    "linkedin.com":  "LinkedIn",
    "youtube.com":   "YouTube",
}

JUNK_EMAIL_DOMAINS = {
    "sentry.io", "wixpress.com", "example.com", "domain.com",
    "email.com", "sentry", "test.com", "sample.com", "yourdomain.com",
    "mysite.com", "wordpress.com", "schema.org", "w3.org",
}

JUNK_EMAIL_EXTENSIONS = (
    ".png", ".jpg", ".gif", ".css", ".js", ".svg",
    ".webp", ".woff", ".woff2", ".ttf", ".eot",
)

# Common email prefixes to guess when domain is known
EMAIL_PREFIXES = [
    "info", "contact", "hello", "enquiries", "enquiry",
    "admin", "support", "bookings", "reservations",
    "sales", "office", "mail", "reception",
    "manager", "help", "general",
]

JUNK_SOCIAL_PATTERNS = [
    "sharer", "share?", "intent/tweet", "plugins",
    "dialog", "/legal", "/terms", "/privacy", "/help",
    "login", "logout", "signup", "register",
]


# ─────────────────────────────────────────────────────────────────────────────
# Standalone DNS helper (no browser needed)
# ─────────────────────────────────────────────────────────────────────────────

def _has_mx_record(domain: str) -> bool:
    """Return True if the domain has at least one MX record (can receive mail)."""
    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=3)
        return len(answers) > 0
    except Exception:
        return False


def _domain_from_url(url: str) -> str:
    try:
        return urlparse(url).netloc.lstrip("www.")
    except:
        return ""


# ─────────────────────────────────────────────────────────────────────────────
# Main class
# ─────────────────────────────────────────────────────────────────────────────

class SiteScraper:
    def __init__(self):
        self.browser = None
        self.context = None
        self._playwright = None

    async def _ensure_browser(self):
        if not self.browser:
            self._playwright = await async_playwright().start()
            self.browser = await self._playwright.chromium.launch(headless=True)
            self.context = await self.browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                ignore_https_errors=True,
            )

    async def stop(self):
        if self.browser:
            await self.browser.close()
        if self._playwright:
            await self._playwright.stop()

    # ─────────────────────────────────────────────────────────────────────
    # Email validation
    # ─────────────────────────────────────────────────────────────────────

    def is_valid_email(self, e: str) -> bool:
        if not e or len(e) < 5:
            return False
        e_lower = e.lower()
        if not re.match(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$', e):
            return False
        if e_lower.endswith(JUNK_EMAIL_EXTENSIONS):
            return False
        domain_part = e_lower.split("@")[-1]
        if any(junk in domain_part for junk in JUNK_EMAIL_DOMAINS):
            return False
        if re.search(r'[a-f0-9]{8}-[a-f0-9]{4}', e_lower):  # UUID fragments
            return False
        if "noreply" in e_lower or "no-reply" in e_lower:
            return False
        if re.search(r'[a-f0-9]{20,}', e_lower):  # long hex strings
            return False
        return True

    # ─────────────────────────────────────────────────────────────────────
    # Social link helpers
    # ─────────────────────────────────────────────────────────────────────

    def _clean_link(self, link: str) -> str:
        if not link:
            return ""
        link = link.split("?")[0].split("#")[0]
        if link.startswith("//"):
            link = "https:" + link
        return link.rstrip("/")

    def _is_junk_social(self, link: str) -> bool:
        ll = link.lower()
        return any(p in ll for p in JUNK_SOCIAL_PATTERNS)

    def _classify_social(self, link: str) -> tuple[str, str] | None:
        """Return (platform_name, cleaned_link) or None if not a social URL."""
        cleaned = self._clean_link(link)
        if not cleaned or self._is_junk_social(cleaned):
            return None
        for domain, platform in SOCIAL_DOMAINS.items():
            if domain in cleaned:
                return platform, cleaned
        return None

    def _extract_socials_from_links(self, links: list[str]) -> dict[str, str]:
        """Given a flat list of href strings, return {platform: url} dict."""
        found: dict[str, str] = {}
        for link in links:
            r = self._classify_social(link)
            if r:
                platform, url = r
                if platform not in found:
                    found[platform] = url
        return found

    # ─────────────────────────────────────────────────────────────────────
    # Email extraction helpers
    # ─────────────────────────────────────────────────────────────────────

    async def _extract_emails_from_page(self, page) -> set[str]:
        """Extract all emails from a loaded page using multiple techniques."""
        emails: set[str] = set()

        # 1. mailto: links
        try:
            mailto_list = await page.evaluate("""() => {
                const out = [];
                document.querySelectorAll('a[href^="mailto:"]').forEach(a => {
                    const e = a.href.replace('mailto:', '').split('?')[0].trim();
                    if (e) out.push(e);
                });
                return out;
            }""")
            emails.update(mailto_list)
        except:
            pass

        # 2. Regex scan of visible HTML
        try:
            content = await page.content()
            found = re.findall(r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}', content)
            emails.update(found)
        except:
            pass

        # 3. JSON-LD / schema.org
        try:
            ld_emails = await page.evaluate("""() => {
                const out = [];
                document.querySelectorAll('script[type="application/ld+json"]').forEach(s => {
                    try {
                        const d = JSON.parse(s.textContent);
                        const recurse = obj => {
                            if (!obj) return;
                            if (typeof obj === 'string' && obj.includes('@')) out.push(obj);
                            else if (Array.isArray(obj)) obj.forEach(recurse);
                            else if (typeof obj === 'object') Object.values(obj).forEach(recurse);
                        };
                        recurse(d);
                    } catch(e) {}
                });
                return out;
            }""")
            emails.update(ld_emails)
        except:
            pass

        # 4. Inline <script> tag scan (catches obfuscated emails encoded in JS vars)
        try:
            scripts = await page.evaluate("""() => {
                return Array.from(document.querySelectorAll('script:not([src])')).map(s => s.textContent);
            }""")
            for script in scripts:
                found = re.findall(r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}', script)
                emails.update(found)
        except:
            pass

        return {e for e in emails if self.is_valid_email(e)}

    async def _extract_links_from_page(self, page) -> list[str]:
        """Return all href values from a page (body + footer prioritized)."""
        try:
            all_links = await page.evaluate("""() => Array.from(document.querySelectorAll('a')).map(a => a.href)""")
        except:
            all_links = []
        try:
            footer_links = await page.evaluate("""() => {
                const f = document.querySelector('footer') ||
                          document.querySelector('[class*="footer"]') ||
                          document.querySelector('[id*="footer"]');
                return f ? Array.from(f.querySelectorAll('a')).map(a => a.href) : [];
            }""")
        except:
            footer_links = []
        # footer duplicated to boost priority
        return all_links + footer_links + footer_links

    async def _find_subpages(self, page, base_url: str) -> list[str]:
        """Find up to 10 internal contact/about pages."""
        patterns = [
            r'contact', r'about', r'reach', r'get-in-touch',
            r'impressum', r'legal', r'team', r'staff', r'support',
            r'info', r'help',
        ]
        try:
            links = await page.evaluate("""(patterns) => {
                const regexes = patterns.map(p => new RegExp(p, 'i'));
                const results = [];
                document.querySelectorAll('a').forEach(a => {
                    const text = a.innerText || '';
                    const href = a.href || '';
                    if (regexes.some(r => r.test(text) || r.test(href))) {
                        results.push(href);
                    }
                });
                return [...new Set(results)];
            }""", patterns)
            parsed_base = urlparse(base_url).netloc
            internal = [l for l in links if parsed_base in l and l != base_url]
            return internal[:10]
        except:
            return []

    # ─────────────────────────────────────────────────────────────────────
    # Email pattern guessing
    # ─────────────────────────────────────────────────────────────────────

    def _guess_emails(self, domain: str) -> list[str]:
        """
        Generate candidate email addresses for a domain.  Only return guesses
        if the domain has a valid MX record (otherwise it cannot receive mail).
        """
        if not domain or not _has_mx_record(domain):
            return []
        return [f"{prefix}@{domain}" for prefix in EMAIL_PREFIXES]

    # ─────────────────────────────────────────────────────────────────────
    # Google SERP searches (email + socials)
    # ─────────────────────────────────────────────────────────────────────

    async def _serp_search(self, query: str) -> str:
        """Return raw HTML of a Google search results page."""
        try:
            await self._ensure_browser()
            page = await self.context.new_page()
            safe_q = query.replace(" ", "+")
            await page.goto(
                f"https://www.google.com/search?q={safe_q}&hl=en",
                timeout=15000, wait_until="domcontentloaded"
            )
            await asyncio.sleep(1.5)
            content = await page.content()
            await page.close()
            return content
        except Exception as e:
            print(f"[site] SERP search failed for '{query}': {e}")
            return ""

    async def _serp_email_search(self, business_name: str, city: str) -> set[str]:
        """Search Google for a business's email using multiple query templates."""
        emails: set[str] = set()
        queries = [
            f'"{business_name}" {city} email',
            f'"{business_name}" {city} contact email',
            f'site:{business_name.lower().replace(" ", "")}.com email',
        ]
        for q in queries[:2]:  # limit to 2 to avoid rate limiting
            content = await self._serp_search(q)
            if content:
                found = re.findall(r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}', content)
                emails.update(e for e in found if self.is_valid_email(e))
            if emails:
                break
        return emails

    async def _serp_social_search(self, business_name: str) -> dict[str, str]:
        """Search Google for the business's social profiles."""
        found: dict[str, str] = {}
        site_filters = " OR ".join(f"site:{d}" for d in SOCIAL_DOMAINS if "youtube" not in d)
        query = f'"{business_name}" ({site_filters})'
        content = await self._serp_search(query)
        if not content:
            return found

        # Extract all social URLs from the SERP HTML
        all_hrefs = re.findall(r'href="(https?://[^"]+)"', content)
        for href in all_hrefs:
            r = self._classify_social(href)
            if r:
                platform, url = r
                if platform not in found:
                    found[platform] = url
        return found

    # ─────────────────────────────────────────────────────────────────────
    # Public scrape method
    # ─────────────────────────────────────────────────────────────────────

    async def scrape(self, url: str) -> dict:
        """
        Visit *url* and extract emails + social media links using all
        available enrichment layers.
        """
        data = {
            "Email":      "",
            "Facebook":   "",
            "TikTok":     "",
            "Instagram":  "",
            "X (Twitter)": "",
            "LinkedIn":   "",
            "YouTube":    "",
        }

        if not url:
            return data

        await self._ensure_browser()

        try:
            page = await self.context.new_page()

            # ── Load homepage ─────────────────────────────────────────────
            try:
                await page.goto(url, timeout=20000, wait_until="domcontentloaded")
            except Exception as e_goto:
                print(f"[site] Timeout/error loading {url}: {e_goto}")

            domain = _domain_from_url(url)

            # ── Layer 1-4: Email from homepage ────────────────────────────
            valid_emails = await self._extract_emails_from_page(page)

            # ── Layer: Collect socials from homepage ──────────────────────
            all_links = await self._extract_links_from_page(page)
            socials = self._extract_socials_from_links(all_links)

            # ── Layer: Subpage crawl (email + socials) ────────────────────
            if not valid_emails or len(socials) < 2:
                subpages = await self._find_subpages(page, url)
                print(f"[site] Found {len(subpages)} subpages to check for {url}")

                async def check_subpage(link):
                    try:
                        sp = await self.context.new_page()
                        await sp.goto(link, timeout=12000, wait_until="domcontentloaded")
                        sub_emails = await self._extract_emails_from_page(sp)
                        sub_links  = await self._extract_links_from_page(sp)
                        await sp.close()
                        return sub_emails, sub_links
                    except:
                        return set(), []

                # Run subpage checks concurrently (up to 4 at a time)
                sem = asyncio.Semaphore(4)
                async def guarded(link):
                    async with sem:
                        return await check_subpage(link)

                tasks = [guarded(sp) for sp in subpages]
                results = await asyncio.gather(*tasks, return_exceptions=True)
                for res in results:
                    if isinstance(res, Exception):
                        continue
                    sub_emails, sub_links = res
                    valid_emails.update(sub_emails)
                    sub_socials = self._extract_socials_from_links(sub_links)
                    for p, u in sub_socials.items():
                        if p not in socials:
                            socials[p] = u

            await page.close()

            # ── Layer 5: Email pattern guessing ───────────────────────────
            if not valid_emails and domain:
                print(f"[site] Trying email pattern guessing for {domain}...")
                guessed = self._guess_emails(domain)
                if guessed:
                    print(f"[site]   MX verified. Adding {len(guessed)} guessed addresses.")
                    valid_emails.update(guessed)

            # ── Populate output ───────────────────────────────────────────
            if valid_emails:
                # Prefer non-guessed (real found) emails; guessed are fine fallback
                # Sort: shorter emails first (less likely to be obfuscated)
                sorted_emails = sorted(valid_emails, key=len)
                data["Email"] = ", ".join(sorted_emails[:3])

            for platform, url_val in socials.items():
                if platform in data:
                    data[platform] = url_val

        except Exception as e:
            print(f"[site] Error scraping {url}: {e}")

        return data

    # ─────────────────────────────────────────────────────────────────────
    # Public enrichment method (called from app.py for each business)
    # ─────────────────────────────────────────────────────────────────────

    async def enrich(
        self,
        business: dict,
        city: str = "",
        use_serp: bool = True,
    ) -> dict:
        """
        Full enrichment pipeline for a single business dict.
        Mutates and returns the dict.

        Layers attempted in order:
          1. Scrape website (if available) → email + socials
          2. Email pattern guessing (included in scrape())
          3. Google SERP email search (if still no email)
          4. Google SERP social search (if still missing socials)
        """
        website = business.get("Website", "")

        # Layer 1+2: website + pattern guessing
        if website:
            site_data = await self.scrape(website)
            business.update({k: v for k, v in site_data.items() if v})

        # Layer 3: SERP email search
        if not business.get("Email") and use_serp:
            name = business.get("Business_Name", "")
            print(f"[site] SERP email search for: {name}")
            serp_emails = await self._serp_email_search(name, city)
            if serp_emails:
                business["Email"] = ", ".join(sorted(serp_emails, key=len)[:2])

        # Layer 4: SERP social search (only if at least 2 platforms missing)
        missing_socials = [
            p for p in ["Facebook", "Instagram", "TikTok", "X (Twitter)"]
            if not business.get(p)
        ]
        if len(missing_socials) >= 2 and use_serp:
            name = business.get("Business_Name", "")
            print(f"[site] SERP social search for: {name}")
            serp_socials = await self._serp_social_search(name)
            for p, u in serp_socials.items():
                if not business.get(p):
                    business[p] = u

        return business

    # Legacy compatibility
    async def search_email(self, business_name: str, city: str) -> dict:
        emails = await self._serp_email_search(business_name, city)
        return {"Email": ", ".join(sorted(emails, key=len)[:2]) if emails else ""}
