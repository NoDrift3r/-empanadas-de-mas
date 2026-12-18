import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "empanadas-de-mas.db"



print("Database path:", DB_PATH)


print("Database exists:", DB_PATH.is_file())


conn = sqlite3.connect(DB_PATH.as_uri() + "?mode=rw", uri=True)
conn.execute("PRAGMA foreign_keys = ON")


cursor = conn.cursor()

cursor = cursor.execute("SELECT * FROM empanadas")





for row in cursor.fetchall():
    print(row)

conn.close()