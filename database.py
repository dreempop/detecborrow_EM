import sqlite3

conn = sqlite3.connect("faces.db")
c = conn.cursor()

c.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    face_embedding BLOB
)
""")

conn.commit()
conn.close()
print("Database created successfully!")
