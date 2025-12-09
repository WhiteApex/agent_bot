import sqlite3
from app.paths import DB_PATH

DDL = """
CREATE TABLE IF NOT EXISTS event_registrations (
    user_id       INTEGER PRIMARY KEY,
    registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status        INTEGER NOT NULL DEFAULT 0,  -- 0=не оплатил; 1=оплатил; 2=промокод
    promo_code    TEXT
);

CREATE INDEX IF NOT EXISTS idx_event_reg_status
    ON event_registrations(status);
"""

def main():
    print(f"Using DB_PATH = {DB_PATH}")
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(DDL)
    conn.commit()
    conn.close()
    print("event_registrations created (or already exists).")

if __name__ == "__main__":
    main()
