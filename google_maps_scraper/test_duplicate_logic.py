import unittest
from unittest.mock import MagicMock, patch
from sheet_manager import SheetManager

class TestSheetManagerDuplicates(unittest.TestCase):
    def setUp(self):
        self.creds_file = 'service_account.json'
        # Mock ServiceAccountCredentials and gspread.authorize
        with patch('sheet_manager.ServiceAccountCredentials') as mock_creds:
            with patch('sheet_manager.gspread.authorize') as mock_authorize:
                self.sm = SheetManager('mock_id', self.creds_file)
                self.mock_client = mock_authorize.return_value

    @patch('sheet_manager.SheetManager._get_sheet_with_retry')
    @patch('sheet_manager.SheetManager._get_all_values_with_retry')
    @patch('sheet_manager.SheetManager._append_rows_with_retry')
    @patch('sheet_manager.SheetManager._append_row_with_retry')
    def test_duplicate_detection_logic(self, mock_append_row, mock_append_rows, mock_get_values, mock_get_sheet):
        # Existing data in the sheet
        headers = ["Business_Name", "Address", "Phone", "Email", "Website", "Facebook", "TikTok", "Instagram", "X (Twitter)", "Scraped url"]
        mock_get_values.return_value = [
            headers,
            ["Starbucks", "123 Main St, Nairobi", "123456", "nairobi@starbucks.com", "starbucks.com", "", "", "", "", ""],
            ["Java House", "456 Park Rd, Nairobi", "654321", "java@java.com", "javahouse.com", "", "", "", "", ""]
        ]
        
        # New data to append
        new_data = [
            # 1. Exact duplicate (should be skipped)
            {"Business_Name": "Starbucks", "Address": "123 Main St, Nairobi"},
            # 2. Same name, different address (should NOT be skipped)
            {"Business_Name": "Starbucks", "Address": "789 City Sq, Mombasa"},
            # 3. New name (should NOT be skipped)
            {"Business_Name": "Artcaffe", "Address": "101 Westlands, Nairobi"},
            # 4. Same name, slightly different formatting (should be skipped if normalization works)
            {"Business_Name": "  Java House  ", "Address": "456 Park Rd, Nairobi  "}
        ]
        
        res = self.sm.write_data(new_data)
        
        self.assertTrue(res["success"])
        self.assertEqual(res["duplicates"], 2) # Starbucks (Nairobi) and Java House (Nairobi)
        self.assertEqual(res["appended"], 2)   # Starbucks (Mombasa) and Artcaffe (Nairobi)
        
        # Verify the actual rows that would be appended
        appended_rows = mock_append_rows.call_args[0][1]
        self.assertEqual(len(appended_rows), 2)
        self.assertEqual(appended_rows[0][0], "Starbucks")
        self.assertEqual(appended_rows[0][1], "789 City Sq, Mombasa")
        self.assertEqual(appended_rows[1][0], "Artcaffe")

    @patch('sheet_manager.SheetManager._get_sheet_with_retry')
    @patch('sheet_manager.SheetManager._get_all_values_with_retry')
    @patch('sheet_manager.SheetManager._append_rows_with_retry')
    @patch('sheet_manager.SheetManager._append_row_with_retry')
    def test_none_values_handling(self, mock_append_row, mock_append_rows, mock_get_values, mock_get_sheet):
        headers = ["Business_Name", "Address", "Phone", "Email", "Website", "Facebook", "TikTok", "Instagram", "X (Twitter)", "Scraped url"]
        mock_get_values.return_value = [headers]
        
        # Data containing None values (as returned by SQLite NULL columns)
        data_with_nones = [
            {
                "Business_Name": "Hotel Test",
                "Address": None,
                "Phone": None,
                "Email": "info@test.com",
                "Website": None,
                "Facebook": None,
                "TikTok": None,
                "Instagram": None,
                "X (Twitter)": None,
                "Scraped url": None
            }
        ]
        
        res = self.sm.write_data(data_with_nones)
        self.assertTrue(res["success"])
        self.assertEqual(res["appended"], 1)
        
        appended_rows = mock_append_rows.call_args[0][1]
        self.assertEqual(appended_rows[0][0], "Hotel Test")
        self.assertEqual(appended_rows[0][1], "") # None converted to ""

if __name__ == '__main__':
    unittest.main()
