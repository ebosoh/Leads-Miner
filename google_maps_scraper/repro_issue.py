import gspread
from oauth2client.service_account import ServiceAccountCredentials
import sys
import re

def extract_sheet_id(url_or_id):
    # Pattern to match the ID in a Google Sheets URL
    pattern = r'/spreadsheets/d/([a-zA-Z0-9-_]+)'
    match = re.search(pattern, url_or_id)
    if match:
        return match.group(1)
    
    # If it's just the ID, it usually doesn't have slashes
    if '/' not in url_or_id:
        return url_or_id
    
    # Fallback: if it's something like "spreadsheets/d/ID", handle it
    if 'spreadsheets/d/' in url_or_id:
        parts = url_or_id.split('spreadsheets/d/')
        if len(parts) > 1:
            return parts[1].split('/')[0]
            
    return url_or_id

def test_connection(sheet_id):
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_name('service_account.json', scope)
    client = gspread.authorize(creds)
    
    extracted_id = extract_sheet_id(sheet_id)
    print(f"Original ID input: {sheet_id}")
    print(f"Extracted ID: {extracted_id}")
    
    try:
        sheet = client.open_by_key(extracted_id)
        print("✅ Success! Spreadsheet found.")
        print(f"Title: {sheet.title}")
    except gspread.exceptions.SpreadsheetNotFound:
        print("❌ Error: Spreadsheet NOT FOUND (404).")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_id = 'spreadsheets/d/1gVECmLG7JzESnzVWOanc7j7Nyvn95wkdZ0DJ696DSz0'
    test_connection(test_id)
