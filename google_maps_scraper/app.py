import streamlit as st
import pandas as pd
import asyncio
import os
import sys
import time

sys.path.append(os.path.dirname(__file__))

from scraper_maps import MapsScraper
from scraper_site import SiteScraper
from sheet_manager import SheetManager
from progress_manager import ProgressManager
from geo_utils import get_all_search_units
from keyword_expander import expand_keywords

# ─────────────────────────────────────────────────────────────────────────────
# Page config
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(page_title="Data Miner — Google Maps Scraper", layout="wide")
st.title("📍 Data Miner — Google Maps Lead Generator")

# ─────────────────────────────────────────────────────────────────────────────
# Sidebar – configuration
# ─────────────────────────────────────────────────────────────────────────────
st.sidebar.header("⚙️ Configuration")
creds_file = st.sidebar.file_uploader("Upload service_account.json", type=["json"])

st.sidebar.markdown("---")
st.sidebar.header("🔬 Scraping Options")
max_results = st.sidebar.slider(
    "Max results per query",
    min_value=50, max_value=2000, value=500, step=50,
    help="Higher = more leads per query but slower. Google Maps naturally caps at ~120-180 per query.",
)
expand_kw = st.sidebar.checkbox(
    "Keyword expansion",
    value=True,
    help="Auto-expand each keyword into 10-20 synonyms (e.g. 'Hotels' → 'lodge, guesthouse, hostel…'). Massively increases lead volume.",
)
use_grid = st.sidebar.checkbox(
    "Grid-based geo coverage",
    value=True,
    help="Split each city into an 8×8 coordinate grid in addition to OSM neighborhoods, ensuring no area is missed.",
)
use_serp = st.sidebar.checkbox(
    "Google SERP enrichment",
    value=True,
    help="Use Google search as a last-resort fallback to find emails and social profiles.",
)
grid_size = st.sidebar.select_slider(
    "Grid resolution (N×N)",
    options=[4, 6, 8, 10],
    value=8,
    help="Larger grid = more search queries but more thorough coverage.",
) if use_grid else 8

st.sidebar.markdown("---")
st.sidebar.header("📂 Resume & Progress")
resume_enabled = st.sidebar.checkbox("Resume from last session", value=True)
pm = ProgressManager()
completed_count = pm.get_completed_count()
if completed_count > 0:
    st.sidebar.info(f"📊 {completed_count} tasks completed previously.")
    if st.sidebar.button("🗑️ Clear Progress"):
        pm.clear_progress()
        st.sidebar.success("Progress cleared!")
        st.rerun()
else:
    st.sidebar.info("No saved progress.")

# ─────────────────────────────────────────────────────────────────────────────
# Credentials check
# ─────────────────────────────────────────────────────────────────────────────
has_creds = False
if creds_file:
    with open("service_account.json", "wb") as f:
        f.write(creds_file.getbuffer())
    has_creds = True
    st.sidebar.success("✅ Credentials uploaded!")
elif os.path.exists("service_account.json"):
    if os.path.getsize("service_account.json") > 0:
        has_creds = True
        st.sidebar.info("Using existing service_account.json")
    else:
        try:
            os.remove("service_account.json")
        except:
            pass
        st.sidebar.warning("⚠️ service_account.json is empty! Please upload a valid one.")
else:
    st.sidebar.warning("⚠️ No service_account.json found!")

if has_creds:
    try:
        import json
        with open("service_account.json", "r") as f:
            sa_data = json.load(f)
            sa_email = sa_data.get("client_email", "")
            if sa_email:
                st.sidebar.caption("🔑 **Service Account Email (Share Sheet with Editor access):**")
                st.sidebar.code(sa_email, language=None)
    except Exception:
        pass

unsynced_leads_list = pm.get_unsynced_leads()
if unsynced_leads_list:
    st.sidebar.markdown("---")
    st.sidebar.warning(f"📥 **{len(unsynced_leads_list)}** lead(s) in SQLite waiting to sync to Google Sheets.")
    if st.sidebar.button("📊 Sync Pending Leads to Google Sheets"):
        target_sheet_id = SheetManager.extract_sheet_id(st.session_state.get("sheet_id", ""))
        if not target_sheet_id:
            st.sidebar.error("Please enter a Google Sheet ID in the input box first.")
        elif not has_creds:
            st.sidebar.error("Please upload service_account.json first.")
        else:
            with st.sidebar.spinner("Syncing leads to Google Sheets..."):
                try:
                    sm = SheetManager(target_sheet_id, "service_account.json")
                    leads_to_write = []
                    for lead in unsynced_leads_list:
                        mapped_lead = {
                            "Business_Name": lead.get("business_name") or "",
                            "Address": lead.get("address") or "",
                            "Phone": lead.get("phone") or "",
                            "Email": lead.get("email") or "",
                            "Website": lead.get("website") or "",
                            "Facebook": lead.get("facebook") or "",
                            "TikTok": lead.get("tiktok") or "",
                            "Instagram": lead.get("instagram") or "",
                            "X (Twitter)": lead.get("twitter") or "",
                            "Scraped url": lead.get("scraped_url") or ""
                        }
                        leads_to_write.append((lead["id"], mapped_lead))
                    
                    raw_leads = [item[1] for item in leads_to_write]
                    res = sm.write_data(raw_leads)
                    if res.get("success"):
                        synced_ids = [item[0] for item in leads_to_write]
                        pm.mark_leads_as_synced(synced_ids)
                        app_cnt = res.get("appended", 0)
                        dup_cnt = res.get("duplicates", 0)
                        st.sidebar.success(f"✅ Synced **{app_cnt}** lead(s) ({dup_cnt} duplicates skipped).")
                        st.rerun()
                    else:
                        st.sidebar.error(f"❌ Sync failed: {res.get('message')}")
                except Exception as e_manual:
                    st.sidebar.error(f"❌ Sync error: {e_manual}")

# ─────────────────────────────────────────────────────────────────────────────
# Main Inputs
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
### How to use
1. Upload your **Service Account JSON** in the sidebar (or place it in the folder).
2. Enter **Cities**, **Google Sheet ID**, and **Keywords** below.
3. Click **Fetch Coverage** to preview the total search queries to be run.
4. Click **🚀 Start Scraping** to begin mining leads.
""")

if "cities_list" not in st.session_state:
    st.session_state["cities_list"] = ""
if "keywords_list" not in st.session_state:
    st.session_state["keywords_list"] = ""
if "sheet_id" not in st.session_state:
    st.session_state["sheet_id"] = ""
if "country_input" not in st.session_state:
    st.session_state["country_input"] = ""
if "phone_input" not in st.session_state:
    st.session_state["phone_input"] = ""

col1, col2 = st.columns(2)
with col1:
    country_input = st.text_input("Country (Optional)", key="country_input", placeholder="e.g. UK, Canada, USA", help="Prevents mining identically named cities from the wrong country.")
    phone_prefix_input = st.text_input("Phone Dial Code (Optional)", key="phone_input", placeholder="e.g. +44", help="Strictly discards any leads that don't match this phone prefix.")
    city_input = st.text_area(
        "Cities (comma-separated)",
        key="cities_list",
        placeholder="e.g. London, Manchester, Birmingham",
        help="Enter cities separated by commas. Warning: Do not leave unwanted default text here.",
    )
    sheet_id_input = st.text_input("Google Sheet ID or URL", key="sheet_id", placeholder="Your Google Sheet ID or URL", help="Enter your raw Sheet ID or full Google Sheets link.")
with col2:
    keywords_input = st.text_area(
        "Keywords (comma-separated)",
        key="keywords_list",
        placeholder="e.g. Hotels, Restaurants, Bars, Cafes",
    )

# ─────────────────────────────────────────────────────────────────────────────
# Fetch Coverage (preview)
# ─────────────────────────────────────────────────────────────────────────────
if st.button("🔍 Fetch Coverage"):
    if not city_input or not keywords_input:
        st.error("Enter at least one city and one keyword.")
    else:
        cities = [c.strip() for c in city_input.split(",") if c.strip()]
        kw_list = [k.strip() for k in keywords_input.split(",") if k.strip()]
        if expand_kw:
            expanded = expand_keywords(kw_list)
        else:
            expanded = kw_list

        all_units: dict[str, dict] = {}
        total_queries = 0

        with st.spinner("Fetching geographic coverage…"):
            for city in cities:
                units = get_all_search_units(city, grid_n=grid_size if use_grid else 0, country=country_input)
                if not use_grid:
                    units["grid_coords"] = []
                if not units["neighborhoods"] and not units["grid_coords"]:
                    units["neighborhoods"] = [city]

                n_areas = len(units["neighborhoods"]) + len(units["grid_coords"])
                q_count = n_areas * len(expanded)
                total_queries += q_count
                all_units[city] = units

                st.info(
                    f"**{city}**: {len(units['neighborhoods'])} neighborhoods + "
                    f"{len(units['grid_coords'])} grid cells = {n_areas} areas × "
                    f"{len(expanded)} keywords = **{q_count:,} queries**"
                )

        st.session_state["units_dict"]  = all_units
        st.session_state["expanded_kw"] = expanded
        st.success(
            f"✅ **Total queries across all cities: {total_queries:,}** "
            f"(est. {total_queries * 60 // 60:,}–{total_queries * 3:,} min at 1–3 min/query)"
        )
        st.write(f"**Expanded keywords ({len(expanded)}):** {', '.join(expanded[:30])}{'…' if len(expanded) > 30 else ''}")

# ─────────────────────────────────────────────────────────────────────────────
# Scraping pipeline (async)
# ─────────────────────────────────────────────────────────────────────────────
async def run_scraper(city_input_raw, country_input_raw, phone_prefix_input, sheet_id, keywords_raw, status_container,
                      resume_enabled=True, max_results=500,
                      expand_kw=True, use_grid=True, grid_size=8, use_serp=True):

    maps_scraper = MapsScraper(headless=True)
    site_scraper = SiteScraper()
    pm = ProgressManager()

    await maps_scraper.start()

    cities    = [c.strip() for c in city_input_raw.split(",") if c.strip()]
    kw_raw    = [k.strip() for k in keywords_raw.split(",") if k.strip()]
    kw_list   = expand_keywords(kw_raw) if expand_kw else kw_raw

    # resolve units
    units_dict: dict[str, dict] = st.session_state.get("units_dict", {})
    for city in cities:
        if city not in units_dict:
            units_dict[city] = get_all_search_units(city, grid_n=grid_size if use_grid else 0, country=country_input_raw)
            if not use_grid:
                units_dict[city]["grid_coords"] = []
            if not units_dict[city]["neighborhoods"] and not units_dict[city]["grid_coords"]:
                units_dict[city]["neighborhoods"] = [city]

    # count total
    total_combinations = 0
    for city in cities:
        u = units_dict[city]
        total_combinations += (len(u["neighborhoods"]) + len(u["grid_coords"])) * len(kw_list)

    progress_bar = status_container.progress(0)
    current_step = 0
    loop_counter = 0

    # Live stats
    stats = {"total": 0, "with_email": 0, "with_social": 0, "with_website": 0}
    stats_box = status_container.empty()

    def update_stats_box():
        t = stats["total"] or 1
        stats_box.info(
            f"📊 **Live stats** — "
            f"Total leads: **{stats['total']}** | "
            f"With email: **{stats['with_email']}** ({stats['with_email']*100//t}%) | "
            f"With any social: **{stats['with_social']}** ({stats['with_social']*100//t}%) | "
            f"With website: **{stats['with_website']}** ({stats['with_website']*100//t}%)"
        )

    with status_container.expander("📋 Detailed Logs", expanded=True):
        try:
            for city in cities:
                u = units_dict[city]
                country_suffix = f", {country_input_raw.strip()}" if country_input_raw.strip() else ""
                
                # Ordered unique administrative units (neighborhoods followed by grid cells)
                admin_units = u["neighborhoods"] + u["grid_coords"]

                for area_key in admin_units:
                    st.write(f"### 📍 Processing Administrative Unit: `{area_key}`")
                    unit_start_time = time.time()
                    leads_mined_this_unit = 0

                    if area_key in u["neighborhoods"]:
                        query_tpl = f"{{kw}} in {area_key}, {city}{country_suffix}"
                    else:
                        query_tpl = f"{{kw}} near {area_key}, {city}{country_suffix}"

                    for kw_idx, kw in enumerate(kw_list):
                        # 1. Check elapsed time
                        elapsed = time.time() - unit_start_time
                        if elapsed >= 3600:
                            st.warning(f"⏰ Time limit of 1 hour reached for administrative unit `{area_key}`. Proceeding to the next unit.")
                            # Save progress for skipped keywords so they are not repeated on resume
                            for skip_kw in kw_list[kw_idx:]:
                                pm.save_progress(city, skip_kw, area_key)
                            skipped_kws = len(kw_list) - kw_idx
                            current_step += skipped_kws
                            progress_bar.progress(min(current_step / max(total_combinations, 1), 1.0))
                            break

                        # 2. Check leads limit
                        if leads_mined_this_unit >= 500:
                            st.success(f"🎯 Successfully mined {leads_mined_this_unit} leads for administrative unit `{area_key}`. Moving to next unit.")
                            # Save progress for skipped keywords so they are not repeated on resume
                            for skip_kw in kw_list[kw_idx:]:
                                pm.save_progress(city, skip_kw, area_key)
                            skipped_kws = len(kw_list) - kw_idx
                            current_step += skipped_kws
                            progress_bar.progress(min(current_step / max(total_combinations, 1), 1.0))
                            break

                        query = query_tpl.replace("{kw}", kw)
                        current_step += 1

                        if resume_enabled and pm.is_completed(city, kw, area_key):
                            progress_bar.progress(min(current_step / max(total_combinations, 1), 1.0))
                            continue

                        # Recycle browser every 20 queries to prevent memory leaks
                        loop_counter += 1
                        if loop_counter % 20 == 0:
                            st.write("🔄 Recycling Playwright browser context to prevent memory leaks...")
                            await maps_scraper.stop()
                            await maps_scraper.start()

                        st.write(f"**[{current_step}/{total_combinations}]** `{query}`")

                        businesses = await maps_scraper.scrape(
                            query, 
                            max_results=max_results, 
                            expected_phone_prefix=phone_prefix_input.strip(),
                            expected_country=country_input_raw.strip(),
                            country_code=u.get("country_code", "")
                        )

                        if not businesses:
                            pm.save_progress(city, kw, area_key)
                            progress_bar.progress(min(current_step / max(total_combinations, 1), 1.0))
                            continue

                        st.success(f"✅ {len(businesses)} businesses found — enriching…")

                        enrich_bar = st.empty()
                        for i, business in enumerate(businesses):
                            if i % 5 == 0:
                                enrich_bar.text(f"Enriching {i+1}/{len(businesses)}…")

                            business = await site_scraper.enrich(
                                business, city=city, use_serp=use_serp
                            )

                            # Ensure all columns exist
                            for col in ["Email", "Facebook", "Instagram", "TikTok",
                                        "X (Twitter)", "LinkedIn", "YouTube"]:
                                business.setdefault(col, "")

                            # Update stats
                            stats["total"] += 1
                            if business.get("Email"):       stats["with_email"]   += 1
                            if business.get("Website"):     stats["with_website"] += 1
                            if any(business.get(p) for p in ["Facebook","Instagram","TikTok","X (Twitter)","LinkedIn"]):
                                stats["with_social"] += 1

                        enrich_bar.empty()
                        update_stats_box()

                        # Export to SQLite local buffer first
                        st.write(f"💾 Processing {len(businesses)} lead(s) for SQLite database...")
                        saved_db_count = 0
                        dup_db_count = 0
                        for business in businesses:
                            if not business.get("Scraped_URL"):
                                business["Scraped_URL"] = business.get("Scraped url", "")
                            is_new = pm.save_lead(business, city, kw, area_key)
                            if is_new:
                                saved_db_count += 1
                            else:
                                dup_db_count += 1

                        if saved_db_count > 0:
                            st.success(f"💾 Saved **{saved_db_count}** new lead(s) to SQLite database ({dup_db_count} duplicates skipped).")
                        else:
                            st.info(f"ℹ️ **0** new leads added to SQLite database ({dup_db_count} duplicates skipped — already saved).")

                        # Sync unsynced leads from SQLite to Google Sheets (Self-healing sync)
                        raw_sheet_id = SheetManager.extract_sheet_id(sheet_id)
                        if raw_sheet_id and os.path.exists("service_account.json"):
                            st.write(f"📊 Syncing unsynced leads from SQLite to Google Sheets...")
                            try:
                                sm = SheetManager(raw_sheet_id, "service_account.json")
                                unsynced_leads = pm.get_unsynced_leads()
                                if unsynced_leads:
                                    st.write(f"Found **{len(unsynced_leads)}** unsynced lead(s) in SQLite. Writing to Google Sheets...")
                                    leads_to_write = []
                                    for lead in unsynced_leads:
                                        mapped_lead = {
                                            "Business_Name": lead.get("business_name") or "",
                                            "Address": lead.get("address") or "",
                                            "Phone": lead.get("phone") or "",
                                            "Email": lead.get("email") or "",
                                            "Website": lead.get("website") or "",
                                            "Facebook": lead.get("facebook") or "",
                                            "TikTok": lead.get("tiktok") or "",
                                            "Instagram": lead.get("instagram") or "",
                                            "X (Twitter)": lead.get("twitter") or "",
                                            "Scraped url": lead.get("scraped_url") or ""
                                        }
                                        leads_to_write.append((lead["id"], mapped_lead))
                                    
                                    raw_leads = [item[1] for item in leads_to_write]
                                    res = sm.write_data(raw_leads)
                                    if res.get("success"):
                                        synced_ids = [item[0] for item in leads_to_write]
                                        pm.mark_leads_as_synced(synced_ids)
                                        
                                        appended_count = res.get("appended", 0)
                                        dups_count = res.get("duplicates", 0)
                                        if appended_count > 0:
                                            st.success(f"✅ Synced **{appended_count}** new row(s) to Google Sheets ({dups_count} duplicates skipped in Google Sheets).")
                                            leads_mined_this_unit += appended_count
                                        else:
                                            st.info(f"ℹ️ All {dups_count} lead(s) in this batch were already present in Google Sheets.")
                                        pm.save_progress(city, kw, area_key)
                                    else:
                                        msg = res.get("message", "Unknown error")
                                        st.warning(f"⚠️ Google Sheets sync failed: {msg}. Leads remain safe in SQLite.")
                                        pm.save_progress(city, kw, area_key)
                                else:
                                    st.info("ℹ️ All local leads in SQLite are already synced to Google Sheets.")
                                    pm.save_progress(city, kw, area_key)
                            except Exception as e_sheet:
                                st.warning(f"⚠️ Google Sheets sync error: {e_sheet}. Leads are safe in SQLite.")
                                pm.save_progress(city, kw, area_key)
                        else:
                            if not raw_sheet_id:
                                st.info("ℹ️ Google Sheets sync skipped (Google Sheet ID was not provided).")
                            elif not os.path.exists("service_account.json"):
                                st.warning("⚠️ Google Sheets sync skipped (service_account.json missing). Upload credentials to enable sync.")
                            pm.save_progress(city, kw, area_key)

                        progress_bar.progress(min(current_step / max(total_combinations, 1), 1.0))

            status_container.success(f"🎉 Scraping for '{cities[0]}' completed successfully!")
            update_stats_box()
            return True

        except Exception as e:
            st.error(f"An error occurred: {e}")
            return False
        finally:
            await maps_scraper.stop()
            if site_scraper.browser:
                await site_scraper.stop()

# ─────────────────────────────────────────────────────────────────────────────
# Start button / Orchestration
# ─────────────────────────────────────────────────────────────────────────────
if "scraping_active" not in st.session_state:
    st.session_state["scraping_active"] = False

parsed_sheet_id = SheetManager.extract_sheet_id(sheet_id_input)
sheets_sync_enabled = bool(parsed_sheet_id and has_creds)
can_start = bool(city_input.strip() and keywords_input.strip())

if not st.session_state["scraping_active"]:
    missing_requirements = []
    if not city_input.strip():
        missing_requirements.append("Cities")
    if not keywords_input.strip():
        missing_requirements.append("Keywords")

    if missing_requirements:
        st.warning(f"⚠️ To enable **Start Scraping**, please enter: **{', '.join(missing_requirements)}**.")
    else:
        if sheets_sync_enabled:
            st.success("✅ **Ready to scrape!** Google Sheets sync is enabled.")
        elif parsed_sheet_id and not has_creds:
            st.warning("⚠️ **Ready to scrape (Local SQLite only)!** Google Sheet ID is detected, but `service_account.json` is missing. Upload credentials in the sidebar to enable live Google Sheets sync.")
        else:
            st.info("ℹ️ **Ready to scrape!** Leads will be saved locally in SQLite. *(Optional: Enter Sheet ID and upload service account credentials to enable live Google Sheets sync)*.")

    if st.button("🚀 Start Scraping", disabled=not can_start, type="primary"):
        st.session_state["scraping_active"] = True
        st.rerun()
else:
    cities = [c.strip() for c in city_input.split(",") if c.strip()]
    if not cities:
        st.session_state["scraping_active"] = False
        st.success("🎉 All cities/units have been successfully processed!")
        st.rerun()
    else:
        current_city = cities[0]
        
        # UI controls
        col_stop, col_status = st.columns([1, 4])
        with col_stop:
            if st.button("⏹️ Stop Scraping"):
                st.session_state["scraping_active"] = False
                st.warning("Scraping will stop after current operations or page reload.")
                st.rerun()
        with col_status:
            st.info(f"🔄 Currently scraping: **{current_city}** ({len(cities)} remaining in queue)")
            
        status_container = st.container()
        
        if sys.platform == "win32":
            asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
            
        with st.spinner(f"Scraping {current_city}..."):
            success = asyncio.run(run_scraper(
                city_input_raw  = current_city,
                country_input_raw = country_input,
                phone_prefix_input = phone_prefix_input,
                sheet_id        = parsed_sheet_id,
                keywords_raw    = keywords_input,
                status_container= status_container,
                resume_enabled  = resume_enabled,
                max_results     = max_results,
                expand_kw       = expand_kw,
                use_grid        = use_grid,
                grid_size       = grid_size,
                use_serp        = use_serp,
            ))
            
        if success:
            remaining_cities = cities[1:]
            st.session_state["cities_list"] = ", ".join(remaining_cities)
            if not remaining_cities:
                st.session_state["scraping_active"] = False
                st.success("🎉 All cities/units have been successfully processed!")
            st.rerun()
        else:
            st.session_state["scraping_active"] = False
            st.error(f"❌ Scraping stopped due to a critical error while processing '{current_city}'. The city remains in the queue.")
