import sqlite3
import os
from db_manager import get_db_connection

class ProgressManager:
    def __init__(self, file_path=None):
        # Keep the file_path argument for backward compatibility, but we use SQLite
        pass

    def is_completed(self, city, keyword, unit):
        """Checks if a search task (by city, keyword, and unit) has been completed."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT 1 FROM search_tasks WHERE city = ? AND keyword = ? AND administrative_unit = ? AND status = 'COMPLETED_WHOLLY'",
            (city.strip().lower(), keyword.strip().lower(), unit.strip().lower())
        )
        row = cursor.fetchone()
        conn.close()
        return row is not None

    def save_progress(self, city, keyword, unit, status='COMPLETED_WHOLLY', results_count=0):
        """Saves search task completion status to the database."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO search_tasks (city, keyword, administrative_unit, status, results_count, last_scraped_at)
               VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(city, keyword, administrative_unit) 
               DO UPDATE SET status = excluded.status, results_count = excluded.results_count, last_scraped_at = CURRENT_TIMESTAMP""",
            (city.strip().lower(), keyword.strip().lower(), unit.strip().lower(), status, results_count)
        )
        conn.commit()
        conn.close()

    def get_completed_count(self):
        """Returns the number of completed tasks."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM search_tasks WHERE status = 'COMPLETED_WHOLLY'")
        count = cursor.fetchone()[0]
        conn.close()
        return count

    def clear_progress(self):
        """Deletes all tasks and cached leads to start fresh."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM search_tasks")
        cursor.execute("DELETE FROM leads")
        conn.commit()
        conn.close()

    # ── Lead-level deduplication and syncing additions ─────────────────────

    def is_url_scraped(self, scraped_url):
        """Checks if a business lead (by canonical URL) has already been scraped."""
        if not scraped_url:
            return False
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM leads WHERE scraped_url = ?", (scraped_url,))
        row = cursor.fetchone()
        conn.close()
        return row is not None

    def save_lead(self, lead_data, city, keyword, unit):
        """Saves an enriched business lead to the SQLite database."""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Normalize fields
        url = lead_data.get("Scraped_URL") or lead_data.get("Scraped url") or lead_data.get("scraped_url") or ""
        # If url is empty or 'N/A', store as None (SQL NULL) so SQLite's UNIQUE constraint allows multiple entries
        db_url = url.strip() if url and url.strip() != "N/A" else None
        
        try:
            cursor.execute(
                """INSERT INTO leads (
                       business_name, address, phone, email, website, 
                       facebook, tiktok, instagram, twitter, scraped_url, 
                       city, keyword, administrative_unit, synced
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                (
                    lead_data.get("Business_Name") or lead_data.get("business_name") or "",
                    lead_data.get("Address") or lead_data.get("address") or "",
                    lead_data.get("Phone") or lead_data.get("phone") or "",
                    lead_data.get("Email") or lead_data.get("email") or "",
                    lead_data.get("Website") or lead_data.get("website") or "",
                    lead_data.get("Facebook") or lead_data.get("facebook") or "",
                    lead_data.get("TikTok") or lead_data.get("tiktok") or "",
                    lead_data.get("Instagram") or lead_data.get("instagram") or "",
                    lead_data.get("X (Twitter)") or lead_data.get("Twitter") or lead_data.get("twitter") or "",
                    db_url,
                    city,
                    keyword,
                    unit
                )
            )
            conn.commit()
            success = True
        except sqlite3.IntegrityError:
            # If the specific URL already exists in DB
            success = False
        finally:
            conn.close()
        return success

    def get_unsynced_leads(self):
        """Retrieves all leads that have not yet been successfully synced to Google Sheets."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM leads WHERE synced = 0")
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def mark_leads_as_synced(self, lead_ids):
        """Marks a batch of leads as synced in the database."""
        if not lead_ids:
            return
        conn = get_db_connection()
        cursor = conn.cursor()
        placeholders = ",".join("?" for _ in lead_ids)
        cursor.execute(f"UPDATE leads SET synced = 1 WHERE id IN ({placeholders})", tuple(lead_ids))
        conn.commit()
        conn.close()
