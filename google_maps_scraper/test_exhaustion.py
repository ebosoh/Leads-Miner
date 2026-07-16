import unittest
from unittest.mock import MagicMock, patch, AsyncMock
import asyncio
import sys
import os
import time

# Ensure we can import from current directory
sys.path.append(os.path.dirname(__file__))

# Mock streamlit BEFORE importing app to prevent initialization errors
mock_st = MagicMock()
mock_st.sidebar.file_uploader.return_value = None
mock_st.button.return_value = False
mock_st.columns.return_value = (MagicMock(), MagicMock())
mock_st.session_state = {"scraping_active": False}
sys.modules['streamlit'] = mock_st

from app import run_scraper

class TestScraperExhaustion(unittest.IsolatedAsyncioTestCase):
    @patch('app.MapsScraper')
    @patch('app.SiteScraper')
    @patch('app.ProgressManager')
    @patch('app.SheetManager')
    @patch('app.get_all_search_units')
    @patch('app.expand_keywords')
    async def test_no_early_exit_on_duplicates(self, mock_expand_kw, mock_get_units, mock_sheet_mgr, mock_prog_mgr, mock_site_scraper, mock_maps_scraper):
        # Setup mocks
        mock_maps_instance = mock_maps_scraper.return_value
        mock_maps_instance.start = AsyncMock()
        mock_maps_instance.stop = AsyncMock()
        mock_maps_instance.scrape = AsyncMock(return_value=[
            {"Business_Name": "Starbucks", "Address": "123 Main St", "Phone": "123", "Website": "starbucks.com"}
        ])

        mock_site_instance = mock_site_scraper.return_value
        mock_site_instance.enrich = AsyncMock(side_effect=lambda b, **kw: b)
        mock_site_instance.browser = True
        mock_site_instance.stop = AsyncMock()

        mock_prog_instance = mock_prog_mgr.return_value
        mock_prog_instance.is_completed.return_value = False

        mock_sheet_instance = mock_sheet_mgr.return_value
        # Return 100% duplicates
        mock_sheet_instance.write_data.return_value = {
            "success": True,
            "appended": 0,
            "duplicates": 1,
            "message": "All already in sheet."
        }

        # 2 areas, 1 keyword -> total 2 queries
        mock_get_units.return_value = {
            "neighborhoods": ["Downtown", "Uptown"],
            "grid_coords": []
        }
        mock_expand_kw.return_value = ["Coffee"]

        mock_status = MagicMock()

        success = await run_scraper(
            city_input_raw="Nairobi",
            country_input_raw="Kenya",
            phone_prefix_input="+254",
            sheet_id="mock_sheet_id",
            keywords_raw="Coffee",
            status_container=mock_status,
            resume_enabled=True,
            max_results=50,
            expand_kw=False,
            use_grid=False,
            grid_size=8,
            use_serp=False
        )

        self.assertTrue(success)
        # Should NOT exit early on duplicate; should call scrape for both Downtown and Uptown
        self.assertEqual(mock_maps_instance.scrape.call_count, 2)

    @patch('app.MapsScraper')
    @patch('app.SiteScraper')
    @patch('app.ProgressManager')
    @patch('app.SheetManager')
    @patch('app.get_all_search_units')
    @patch('app.expand_keywords')
    async def test_500_leads_limit(self, mock_expand_kw, mock_get_units, mock_sheet_mgr, mock_prog_mgr, mock_site_scraper, mock_maps_scraper):
        # Setup mocks
        mock_maps_instance = mock_maps_scraper.return_value
        mock_maps_instance.start = AsyncMock()
        mock_maps_instance.stop = AsyncMock()
        mock_maps_instance.scrape = AsyncMock(return_value=[
            {"Business_Name": "Coffee Shop", "Address": "Address", "Phone": "123", "Website": "coffe.com"}
        ])

        mock_site_instance = mock_site_scraper.return_value
        mock_site_instance.enrich = AsyncMock(side_effect=lambda b, **kw: b)
        mock_site_instance.browser = True
        mock_site_instance.stop = AsyncMock()

        mock_prog_instance = mock_prog_mgr.return_value
        mock_prog_instance.is_completed.return_value = False

        mock_sheet_instance = mock_sheet_mgr.return_value
        # First write returns 500 leads appended
        mock_sheet_instance.write_data.return_value = {
            "success": True,
            "appended": 500,
            "duplicates": 0,
            "message": "Success"
        }

        # 1 area, 2 keywords -> should query first keyword, get 500 leads, then skip second keyword
        mock_get_units.return_value = {
            "neighborhoods": ["Downtown"],
            "grid_coords": []
        }
        mock_expand_kw.return_value = ["Coffee", "Tea"]

        mock_status = MagicMock()

        success = await run_scraper(
            city_input_raw="Nairobi",
            country_input_raw="Kenya",
            phone_prefix_input="+254",
            sheet_id="mock_sheet_id",
            keywords_raw="Coffee, Tea",
            status_container=mock_status,
            resume_enabled=True,
            max_results=500,
            expand_kw=False,
            use_grid=False,
            grid_size=8,
            use_serp=False
        )

        self.assertTrue(success)
        # Should stop after the first keyword because we hit the 500 limit
        self.assertEqual(mock_maps_instance.scrape.call_count, 1)
        # Check that progress is saved for the skipped keyword (Tea) as well
        mock_prog_instance.save_progress.assert_any_call("Nairobi", "Tea", "Downtown")

    @patch('time.time')
    @patch('app.MapsScraper')
    @patch('app.SiteScraper')
    @patch('app.ProgressManager')
    @patch('app.SheetManager')
    @patch('app.get_all_search_units')
    @patch('app.expand_keywords')
    async def test_one_hour_timeout(self, mock_expand_kw, mock_get_units, mock_sheet_mgr, mock_prog_mgr, mock_site_scraper, mock_maps_scraper, mock_time):
        # Setup time mock to simulate 1 hour passing on the second loop iteration
        # time.time() is called once at loop start, then inside loop, etc.
        # Let's return start time, then 10s later, then 3605s later (more than 1 hour)
        mock_time.side_effect = [1000.0, 1010.0, 4610.0, 4620.0, 4630.0]

        mock_maps_instance = mock_maps_scraper.return_value
        mock_maps_instance.start = AsyncMock()
        mock_maps_instance.stop = AsyncMock()
        mock_maps_instance.scrape = AsyncMock(return_value=[
            {"Business_Name": "Coffee Shop", "Address": "Address", "Phone": "123", "Website": "coffe.com"}
        ])

        mock_site_instance = mock_site_scraper.return_value
        mock_site_instance.enrich = AsyncMock(side_effect=lambda b, **kw: b)
        mock_site_instance.browser = True
        mock_site_instance.stop = AsyncMock()

        mock_prog_instance = mock_prog_mgr.return_value
        mock_prog_instance.is_completed.return_value = False

        mock_sheet_instance = mock_sheet_mgr.return_value
        mock_sheet_instance.write_data.return_value = {
            "success": True,
            "appended": 10,
            "duplicates": 0,
            "message": "Success"
        }

        # 1 area, 2 keywords
        mock_get_units.return_value = {
            "neighborhoods": ["Downtown"],
            "grid_coords": []
        }
        mock_expand_kw.return_value = ["Coffee", "Tea"]

        mock_status = MagicMock()

        success = await run_scraper(
            city_input_raw="Nairobi",
            country_input_raw="Kenya",
            phone_prefix_input="+254",
            sheet_id="mock_sheet_id",
            keywords_raw="Coffee, Tea",
            status_container=mock_status,
            resume_enabled=True,
            max_results=50,
            expand_kw=False,
            use_grid=False,
            grid_size=8,
            use_serp=False
        )

        self.assertTrue(success)
        # Should stop after the first keyword because 1 hour passed
        self.assertEqual(mock_maps_instance.scrape.call_count, 1)
        # Check that progress is saved for the skipped keyword (Tea) as well
        mock_prog_instance.save_progress.assert_any_call("Nairobi", "Tea", "Downtown")

if __name__ == '__main__':
    unittest.main()
