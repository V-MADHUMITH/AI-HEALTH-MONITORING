# db_init.py
import sqlite3
import os
import hashlib

BASE = os.path.dirname(__file__)
DB_PATH = os.path.join(BASE, "database", "smarthealth.db")

def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    return conn

def hash_password(password: str, salt: str = "smarthealth_salt"):
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE,
        password_hash TEXT,
        role TEXT CHECK(role IN ('patient','doctor','admin')) NOT NULL,
        specialty TEXT
    )""")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS doctors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        specialty TEXT,
        location TEXT,
        phone TEXT
    )""")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER,
        doctor_id INTEGER,
        datetime TEXT,
        symptoms TEXT,
        predicted_disease TEXT,
        status TEXT DEFAULT 'requested',
        notes TEXT
    )""")
    # create default admin
    cur.execute("SELECT id FROM users WHERE role='admin' LIMIT 1")
    if cur.fetchone() is None:
        cur.execute("INSERT INTO users (name,email,password_hash,role) VALUES (?,?,?,?)",
                    ("Administrator","admin@smarthealth.local", hash_password("admin123"), "admin"))
        print("Admin created: admin@smarthealth.local / admin123")
    # add sample doctors if empty
    cur.execute("SELECT COUNT(*) FROM doctors")
    if cur.fetchone()[0] == 0:
        docs = [
            ("Dr. Asha Kumar","Cardiologist","Chennai","9999000001"),
            ("Dr. Rahul Jain","General Physician","Chennai","9999000002"),
            ("Dr. Priya Singh","Endocrinologist","Chennai","9999000003"),
            ("Dr. Sunil Verma","Neurologist","Chennai","9999000004"),
        ]
        cur.executemany("INSERT INTO doctors (name,specialty,location,phone) VALUES (?,?,?,?)", docs)
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("DB initialized at:", DB_PATH)
