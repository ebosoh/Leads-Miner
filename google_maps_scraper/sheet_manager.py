import gspread
from oauth2client.service_account import ServiceAccountCredentials
import pandas as pd
import re
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type


class SheetManager:
    def __init__(self, sheet_id, creds_file):
        self.sheet_id = self._extract_sheet_id(sheet_id)
        self.scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
        self.creds = ServiceAccountCredentials.from_json_keyfile_name(creds_file, self.scope)
        self.client = gspread.authorize(self.creds)

    @staticmethod
    def extract_sheet_id(url_or_id):
        """
        Extracts the spreadsheet ID from a URL, partial path, or raw ID.
        """
        if not url_or_id:
            return ""
            
        url_str = str(url_or_id).strip()
        # Pattern to match the ID in a Google Sheets URL
        pattern = r'/spreadsheets/d/([a-zA-Z0-9-_]+)'
        match = re.search(pattern, url_str)
        if match:
            return match.group(1)
            
        # If it's something like "spreadsheets/d/ID", handle it
        if 'spreadsheets/d/' in url_str:
            parts = url_str.split('spreadsheets/d/')
            if len(parts) > 1:
                return parts[1].split('/')[0]
                
        # If it contains slashes but didn't match the above, it might be an invalid URL
        # or a different format. If no slashes, assume it's the raw ID.
        if '/' not in url_str:
            return url_str
            
        return url_str

    def _extract_sheet_id(self, url_or_id):
        return self.extract_sheet_id(url_or_id)

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(gspread.exceptions.APIError),
        reraise=True
    )
    def _get_sheet_with_retry(self):
        return self.client.open_by_key(self.sheet_id).sheet1

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(gspread.exceptions.APIError),
        reraise=True
    )
    def _get_all_values_with_retry(self, sheet):
        return sheet.get_all_values()

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(gspread.exceptions.APIError),
        reraise=True
    )
    def _append_rows_with_retry(self, sheet, rows):
        return sheet.append_rows(rows, table_range='A1')

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(gspread.exceptions.APIError),
        reraise=True
    )
    def _append_row_with_retry(self, sheet, row):
        return sheet.append_row(row, table_range='A1')

    def write_data(self, data_list):
        """
        Appends data to the google sheet.
        data_list: list of dictionaries
        Returns: dict with success status and counts
        """
        if not data_list:
            return {"success": True, "appended": 0, "duplicates": 0, "message": "No data provided"}

        try:
            sheet = self._get_sheet_with_retry()
            
            # Headers expected
            headers = [
                "Business_Name", "Address", "Phone", "Email", "Website", 
                "Facebook", "TikTok", "Instagram", "X (Twitter)", "Scraped url"
            ]
            
            # Check if headers exist, if not add them
            existing_data = self._get_all_values_with_retry(sheet)
            existing_names = set()
            
            if not existing_data:
                self._append_row_with_retry(sheet, headers)
            else:
                # Build set of existing business names (index 0)
                # Skip header row if it matches
                header_row_exists = existing_data[0] == headers
                start_idx = 1 if header_row_exists else 0
                for row in existing_data[start_idx:]:
                    if row:
                        name = (row[0] if len(row) > 0 else "").strip().lower()
                        address = (row[1] if len(row) > 1 else "").strip().lower()
                        # Remove common noise from address for better matching
                        address = re.sub(r'\s+', ' ', address).strip()
                        if name:
                            existing_names.add((name, address))

            rows_to_append = []
            duplicates_count = 0
            batch_duplicates = 0
            
            for item in data_list:
                name = (item.get("Business_Name") or item.get("business_name") or "").strip()
                address = (item.get("Address") or item.get("address") or "").strip()
                
                # 1. Skip blank names
                if not name:
                    # Try to use Scraped URL as a name if everything else fails? No, better skip.
                    continue
                
                # Filter out ads that might have slipped through scraper filtering
                # (Extra safety layer)
                if any(ad_keyword in name.lower() for ad_keyword in ["sponsored", "paid result", "booking.com"]):
                    print(f"Filtering ad from sheet export: {name}")
                    continue
                    
                # 2. Skip duplicates (Name + Address)
                name_lower = name.lower()
                # Remove extra spaces/newlines from address
                address_lower = re.sub(r'\s+', ' ', address.lower()).strip()
                key = (name_lower, address_lower)
                
                if key in existing_names:
                    print(f"Skipping duplicate: '{name}' at '{address}'")
                    duplicates_count += 1
                    continue
                
                row = [
                    name,
                    address,
                    (item.get("Phone") or item.get("phone") or "").strip(),
                    (item.get("Email") or item.get("email") or "").strip(),
                    (item.get("Website") or item.get("website") or "").strip(),
                    (item.get("Facebook") or item.get("facebook") or "").strip(),
                    (item.get("TikTok") or item.get("tiktok") or "").strip(),
                    (item.get("Instagram") or item.get("instagram") or "").strip(),
                    (item.get("X (Twitter)") or item.get("Twitter") or item.get("twitter") or "").strip(),
                    (item.get("Scraped url") or item.get("Scraped_URL") or item.get("scraped_url") or "").strip()
                ]
                rows_to_append.append(row)
                existing_names.add(key) 
            
            if not rows_to_append:
                print("No new unique data to append.")
                return {
                    "success": True, 
                    "appended": 0, 
                    "duplicates": duplicates_count, 
                    "message": "No new unique data to append."
                }

            # Print the service account email so user can verify sharing
            print(f"Service Account Email: {self.creds.service_account_email}")
            print(f"Adding {len(rows_to_append)} rows to Google Sheet {self.sheet_id}...")
            result = self._append_rows_with_retry(sheet, rows_to_append)
            print(f"Successfully appended data. Sheets API response: {result}")
            return {
                "success": True, 
                "appended": len(rows_to_append), 
                "duplicates": duplicates_count, 
                "message": "Success"
            }
            
        except (gspread.exceptions.SpreadsheetNotFound, gspread.exceptions.PermissionError, PermissionError) as e:
            email = self.creds.service_account_email
            msg = (
                f"PERMISSION DENIED OR SHEET NOT FOUND (403/404).\n"
                f"The service account cannot access Sheet ID '{self.sheet_id}'.\n"
                f"1. Open your Google Sheet in your browser.\n"
                f"2. Click the 'Share' button in the top right.\n"
                f"3. Add this service account email as 'Editor':\n"
                f"   👉 {email}"
            )
            print(msg)
            return {"success": False, "message": msg}

        except gspread.exceptions.APIError as e:
            # Check for 403 Permission Denied
            status = getattr(getattr(e, 'response', None), 'status_code', None)
            if status == 403 or "403" in str(e):
                email = self.creds.service_account_email
                msg = (
                    f"PERMISSION DENIED (403).\n"
                    f"The service account does not have access to this Sheet.\n"
                    f"1. Open your Google Sheet.\n"
                    f"2. Click 'Share' in the top right.\n"
                    f"3. Paste this email and give 'Editor' access:\n"
                    f"   👉 {email}\n"
                )
                print(msg)
                return {"success": False, "message": msg}
            elif status == 429 or "429" in str(e):
                msg = "Rate limit exceeded. Try again in a few minutes."
                print(msg)
                return {"success": False, "message": msg}
            else:
                return {"success": False, "message": f"API Error: {e}"}

        except Exception as e:
            print(f"CRITICAL ERROR writing to Google Sheet: {e}")
            import traceback
            tb = traceback.format_exc()
            print(tb)
            return {"success": False, "message": f"{repr(e)} \nDetails: {tb}"}
