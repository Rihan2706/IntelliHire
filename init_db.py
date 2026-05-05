import sqlite3

conn = sqlite3.connect("database.db")

conn.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    email TEXT,
    password TEXT,
    role TEXT
)
""")

conn.execute("""
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY,
    title TEXT,
    description TEXT,
    experience_years INTEGER,
    education TEXT,
    job_type TEXT,
    salary TEXT,
    note TEXT,
    employer_id INTEGER
)
""")

conn.execute("""
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY,
    job_id INTEGER,
    applicant_email TEXT,
    resume TEXT,
    score REAL,
    status TEXT
)
""")

conn.commit()
conn.close()

print("Database created successfully")