import asyncio
import sys
import os

# Mocking SiteScraper logic to test improvements
async def test_social_extraction():
    # Test cases: links found on websites
    test_links = [
        "https://www.facebook.com/BusinessName",
        "https://www.facebook.com/profile.php?id=12345",
        "https://twitter.com/HandleName",
        "https://x.com/HandleName?s=20",
        "https://www.instagram.com/account_name/",
        "https://www.tiktok.com/@tiktok_user",
        "https://www.facebook.com/sharer/sharer.php?u=...", # Junk
        "https://twitter.com/intent/tweet?text=...", # Junk
        "//www.instagram.com/another_one", # Absolute protocol check
    ]
    
    def clean_link(link):
        if not link: return ""
        link = link.split('?')[0].split('#')[0]
        if link.startswith('//'):
            link = 'https:' + link
        return link.strip('/')

    def is_junk_social(link):
        junk_patterns = ['sharer', 'share', 'intent', 'tweet', 'plugins', 'dialog']
        link_lower = link.lower()
        return any(p in link_lower for p in junk_patterns)

    print("New Logic Results:")
    social_data = {"Facebook": [], "X (Twitter)": [], "Instagram": [], "TikTok": []}
    
    for link in test_links:
        cleaned = clean_link(link)
        if not cleaned or is_junk_social(cleaned):
            print(f"Link: {link} -> JUNK/SKIPPED")
            continue
            
        if "facebook.com" in cleaned:
            social_data["Facebook"].append(cleaned)
        elif "twitter.com" in cleaned or "x.com" in cleaned:
            social_data["X (Twitter)"].append(cleaned)
        elif "instagram.com" in cleaned:
            social_data["Instagram"].append(cleaned)
        elif "tiktok.com" in cleaned:
            social_data["TikTok"].append(cleaned)
        
        print(f"Link: {link} -> Cleaned: {cleaned}")

    print("\nFinal Concatenated Results:")
    for platform, links in social_data.items():
        print(f"{platform}: {', '.join(links)}")

if __name__ == "__main__":
    asyncio.run(test_social_extraction())
