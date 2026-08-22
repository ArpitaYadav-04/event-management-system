import sqlite3
from pathlib import Path

ROOT = Path(__file__).parent
DB_PATH = ROOT / 'gatherly.sqlite3'

SCHEMA = '''
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  type TEXT NOT NULL DEFAULT 'Community',
  date TEXT NOT NULL,
  location TEXT NOT NULL,
  registered INTEGER NOT NULL DEFAULT 0,
  capacity INTEGER NOT NULL DEFAULT 100,
  image TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  event TEXT NOT NULL,
  completed INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS guests (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  event TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'Confirmed',
  registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS monthly_metrics (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  month TEXT NOT NULL UNIQUE,
  registrations INTEGER NOT NULL,
  revenue INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE,
  role TEXT NOT NULL DEFAULT 'user',
  password TEXT NOT NULL DEFAULT 'demo'
);
CREATE TABLE IF NOT EXISTS categories (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  color TEXT NOT NULL DEFAULT '#d8ee55'
);
CREATE TABLE IF NOT EXISTS bookings (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  event_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'Pending',
  booked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(event_id, user_id),
  FOREIGN KEY(event_id) REFERENCES events(id),
  FOREIGN KEY(user_id) REFERENCES users(id)
);
'''

SEED_EVENTS = [
    ('Rooftop Records', 'Music', '2026-08-24T19:30', 'The Skylark', 126, 180, 'https://images.unsplash.com/photo-1492684223066-81342ee5ff30?w=300&q=80'),
    ('The Long Lunch', 'Food & drink', '2026-08-26T12:00', 'Lilia Garden', 48, 60, 'https://images.unsplash.com/photo-1515003197210-e0cd71810b5f?w=300&q=80'),
    ("Designer's Table", 'Community', '2026-09-02T18:00', 'Studio 14', 72, 100, 'https://images.unsplash.com/photo-1517457373958-b7bdd4587205?w=300&q=80'),
]
SEED_METRICS = [('Mar', 620, 4200), ('Apr', 780, 5600), ('May', 910, 6800), ('Jun', 1040, 7900), ('Jul', 1086, 8780), ('Aug', 1284, 8420)]


def connection():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db


def initialize():
    db = connection()
    db.executescript(SCHEMA)
    if db.execute('SELECT COUNT(*) FROM events').fetchone()[0] == 0:
        db.executemany('INSERT INTO events (name,type,date,location,registered,capacity,image) VALUES (?,?,?,?,?,?,?)', SEED_EVENTS)
    if db.execute('SELECT COUNT(*) FROM tasks').fetchone()[0] == 0:
        db.executemany('INSERT INTO tasks (title,event,completed) VALUES (?,?,?)', [('Confirm sound check', 'Rooftop Records', 1), ('Approve menu cards', 'The Long Lunch', 1), ('Print welcome signage', "Designer's Table", 0)])
    if db.execute('SELECT COUNT(*) FROM guests').fetchone()[0] == 0:
        db.executemany('INSERT INTO guests (name,event,status) VALUES (?,?,?)', [('Jordan Lee', 'Rooftop Records', 'Confirmed'), ('Sam Rivera', "Designer's Table", 'Confirmed'), ('Ari Patel', 'The Long Lunch', 'Payment pending')])
    if db.execute('SELECT COUNT(*) FROM monthly_metrics').fetchone()[0] == 0:
        db.executemany('INSERT INTO monthly_metrics (month,registrations,revenue) VALUES (?,?,?)', SEED_METRICS)
    if db.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 0:
      db.executemany('INSERT INTO users (name,email,role,password) VALUES (?,?,?,?)', [('ARPITA YADAV', 'maya@gatherly.test', 'admin', 'demo'), ('Jordan Lee', 'jordan@gatherly.test', 'user', 'demo'), ('Sam Rivera', 'sam@gatherly.test', 'user', 'demo')])
    if db.execute('SELECT COUNT(*) FROM categories').fetchone()[0] == 0:
      db.executemany('INSERT INTO categories (name,color) VALUES (?,?)', [('Music', '#d8ee55'), ('Food & drink', '#f4d37d'), ('Community', '#dcebf3'), ('Wellness', '#dcefe1')])
    if db.execute('SELECT COUNT(*) FROM bookings').fetchone()[0] == 0:
      db.executemany('INSERT INTO bookings (event_id,user_id,status) VALUES (?,?,?)', [(1, 2, 'Approved'), (2, 3, 'Pending')])
    db.commit()
    db.close()


if __name__ == '__main__':
    initialize()
    print(f'Initialized SQLite database at {DB_PATH}')
