import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "leads.db")

def get_db_connection():
    """Returns a connection to the SQLite database with dict factory and thread safety."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes the database schema if the tables do not exist."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Create leads table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_name TEXT,
            address TEXT,
            phone TEXT,
            email TEXT,
            website TEXT,
            facebook TEXT,
            tiktok TEXT,
            instagram TEXT,
            twitter TEXT,
            scraped_url TEXT UNIQUE,
            city TEXT,
            keyword TEXT,
            administrative_unit TEXT,
            synced INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # 2. Create search_tasks table for progress tracking
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS search_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT,
            keyword TEXT,
            administrative_unit TEXT,
            status TEXT, -- 'PENDING', 'COMPLETED_WHOLLY', 'HIT_CAP_PARTIAL'
            results_count INTEGER DEFAULT 0,
            last_scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(city, keyword, administrative_unit)
        )
    """)
    
    conn.commit()
    conn.close()
    print(f"[db] Database initialized at: {DB_PATH}")

# Initialize immediately when this module is loaded
init_db()
