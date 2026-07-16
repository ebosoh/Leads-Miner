import sys
import os

# Append current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from progress_manager import ProgressManager
from db_manager import get_db_connection

def test_integration():
    print("--- Starting SQLite & Progress Integration Test ---")
    pm = ProgressManager()

    # 1. Clear previous test data (safely for testing)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM search_tasks WHERE city='test_city'")
    cursor.execute("DELETE FROM leads WHERE city='test_city'")
    conn.commit()
    conn.close()

    # 2. Test Task Progress
    print("Testing Task Progress...")
    assert not pm.is_completed("test_city", "test_kw", "test_unit"), "Task should not be completed yet"
    pm.save_progress("test_city", "test_kw", "test_unit")
    assert pm.is_completed("test_city", "test_kw", "test_unit"), "Task should be completed now"
    print("OK - Task Progress works!")

    # 3. Test Lead Deduplication
    print("Testing Lead Deduplication...")
    test_url = "https://www.google.com/maps/place/test_lead_place_id"
    assert not pm.is_url_scraped(test_url), "URL should not be marked scraped yet"
    
    mock_lead = {
        "Business_Name": "Test Lead Business",
        "Address": "123 Test Street",
        "Phone": "+1234567890",
        "Email": "info@testlead.com",
        "Website": "https://testlead.com",
        "Facebook": "",
        "TikTok": "",
        "Instagram": "",
        "X (Twitter)": "",
        "Scraped_URL": test_url
    }
    
    pm.save_lead(mock_lead, "test_city", "test_kw", "test_unit")
    assert pm.is_url_scraped(test_url), "URL should be marked scraped now"
    print("OK - Lead Deduplication works!")

    # 4. Test Sync Retrieval
    print("Testing Sync Retrieval...")
    unsynced = pm.get_unsynced_leads()
    test_unsynced = [l for l in unsynced if l["scraped_url"] == test_url]
    assert len(test_unsynced) == 1, "Should find 1 unsynced test lead"
    assert test_unsynced[0]["synced"] == 0, "Lead should have synced=0"
    
    lead_id = test_unsynced[0]["id"]
    pm.mark_leads_as_synced([lead_id])
    
    unsynced_after = pm.get_unsynced_leads()
    test_unsynced_after = [l for l in unsynced_after if l["scraped_url"] == test_url]
    assert len(test_unsynced_after) == 0, "Lead should be marked synced now"
    print("OK - Sync Retrieval works!")

    print("\nSUCCESS: ALL TESTS PASSED SUCCESSFULLY! Integration behaves perfectly.")

if __name__ == "__main__":
    test_integration()
