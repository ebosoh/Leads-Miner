from sheet_manager import SheetManager
import os

def test_sheet_manager_parsing():
    creds_file = 'service_account.json'
    if not os.path.exists(creds_file):
        print(f"Error: {creds_file} not found.")
        return

    test_cases = [
        # Full URL
        "https://docs.google.com/spreadsheets/d/1gVECmLG7JzESnzVWOanc7j7Nyvn95wkdZ0DJ696DSz0/edit#gid=0",
        # Partial path
        "spreadsheets/d/1gVECmLG7JzESnzVWOanc7j7Nyvn95wkdZ0DJ696DSz0",
        # Raw ID
        "1gVECmLG7JzESnzVWOanc7j7Nyvn95wkdZ0DJ696DSz0"
    ]

    for i, test_input in enumerate(test_cases):
        print(f"\nTest Case {i+1}: {test_input}")
        sm = SheetManager(test_input, creds_file)
        print(f"Extracted ID in SheetManager: {sm.sheet_id}")
        
        if sm.sheet_id == "1gVECmLG7JzESnzVWOanc7j7Nyvn95wkdZ0DJ696DSz0":
            print("✅ Extracted ID matches expected value.")
            try:
                # Connection check
                sheet = sm._get_sheet_with_retry()
                print(f"✅ Connection successful! Spreadsheet ID: {sm.sheet_id}")
            except Exception as e:
                print(f"❌ Connection failed: {e}")
        else:
            print(f"❌ Extraction failed. Got: {sm.sheet_id}")

if __name__ == "__main__":
    test_sheet_manager_parsing()
