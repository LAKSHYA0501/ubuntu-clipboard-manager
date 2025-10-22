import sqlite3

conn = sqlite3.connect("clipboard.db")
c = conn.cursor()

# Drop old table (if it exists)
c.execute("DROP TABLE IF EXISTS clipboard_history")

# Create correct table with 'type', 'content', 'timestamp'
c.execute("""
CREATE TABLE clipboard_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT,
    content TEXT,
    timestamp TEXT
)
""")

conn.commit()
conn.close()

print("Database initialized correctly.")
