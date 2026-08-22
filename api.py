import json
import mimetypes
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from database import connection, initialize

ROOT = Path(__file__).parent
PORT = int(os.environ.get('PORT', '3000'))


def rows(query, params=()):
    db = connection()
    result = [dict(row) for row in db.execute(query, params).fetchall()]
    db.close()
    return result


class Handler(BaseHTTPRequestHandler):
    def headers_json(self, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PATCH, DELETE, OPTIONS')
        self.end_headers()

    def send_json(self, payload, status=200):
        body = json.dumps(payload).encode()
        self.headers_json(status)
        self.wfile.write(body)

    def body(self):
        length = int(self.headers.get('Content-Length', 0))
        return json.loads(self.rfile.read(length) or '{}')

    def do_OPTIONS(self):
        self.headers_json(204)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == '/api/health':
            return self.send_json({'ok': True, 'service': 'gatherly-sqlite-api', 'database': 'sqlite'})
        if path == '/api/events':
            return self.send_json(rows('SELECT * FROM events ORDER BY date'))
        if path == '/api/tasks':
            return self.send_json(rows('SELECT * FROM tasks ORDER BY completed, id'))
        if path == '/api/guests':
            return self.send_json(rows('SELECT * FROM guests ORDER BY registered_at DESC'))
        if path == '/api/analytics':
            return self.send_json(rows('SELECT month, registrations, revenue FROM monthly_metrics ORDER BY id'))
        if path == '/api/users':
            return self.send_json(rows('SELECT id, name, email, role FROM users ORDER BY name'))
        if path == '/api/categories':
            return self.send_json(rows('SELECT * FROM categories ORDER BY name'))
        if path == '/api/bookings':
            return self.send_json(rows('SELECT bookings.*, events.name AS event_name, users.name AS user_name, users.email FROM bookings JOIN events ON events.id = bookings.event_id JOIN users ON users.id = bookings.user_id ORDER BY booked_at DESC'))
        return self.static_file(path)

    def do_POST(self):
        path = urlparse(self.path).path
        payload = self.body()
        if path == '/api/login':
            user = rows('SELECT id, name, email, role FROM users WHERE email = ? AND password = ?', (payload.get('email'), payload.get('password', 'demo')))
            return self.send_json(user[0] if user else {'error': 'Invalid credentials'}, 200 if user else 401)
        if path == '/api/categories':
            if not payload.get('name'):
                return self.send_json({'error': 'Category name is required'}, 400)
            db = connection()
            cursor = db.execute('INSERT INTO categories (name,color) VALUES (?,?)', (payload['name'], payload.get('color', '#d8ee55')))
            db.commit()
            category = dict(db.execute('SELECT * FROM categories WHERE id = ?', (cursor.lastrowid,)).fetchone())
            db.close()
            return self.send_json(category, 201)
        if path == '/api/bookings':
            if not payload.get('event_id') or not payload.get('user_id'):
                return self.send_json({'error': 'event_id and user_id are required'}, 400)
            db = connection()
            try:
                cursor = db.execute('INSERT INTO bookings (event_id,user_id,status) VALUES (?,?,?)', (payload['event_id'], payload['user_id'], 'Pending'))
                db.execute('UPDATE events SET registered = registered + 1 WHERE id = ?', (payload['event_id'],))
                db.commit()
            except sqlite3.IntegrityError:
                db.close()
                return self.send_json({'error': 'You are already registered for this event'}, 409)
            booking = dict(db.execute('SELECT * FROM bookings WHERE id = ?', (cursor.lastrowid,)).fetchone())
            db.close()
            return self.send_json(booking, 201)
        if path != '/api/events':
            return self.send_json({'error': 'Not found'}, 404)
        required = ('name', 'date', 'location')
        if any(not payload.get(field) for field in required):
            return self.send_json({'error': 'name, date, and location are required'}, 400)
        db = connection()
        cursor = db.execute('INSERT INTO events (name,type,date,location,capacity,image) VALUES (?,?,?,?,?,?)', (payload['name'], payload.get('type', 'Community'), payload['date'], payload['location'], int(payload.get('capacity', 100)), payload.get('image', 'https://images.unsplash.com/photo-1511578314322-379afb476865?w=300&q=80')))
        db.commit()
        event = dict(db.execute('SELECT * FROM events WHERE id = ?', (cursor.lastrowid,)).fetchone())
        db.close()
        return self.send_json(event, 201)

    def do_PATCH(self):
        path = urlparse(self.path).path
        if path.startswith('/api/events/'):
            event_id = path.rsplit('/', 1)[-1]
            payload = self.body()
            allowed = {key: payload[key] for key in ('name', 'type', 'date', 'location', 'capacity') if key in payload}
            if not allowed:
                return self.send_json({'error': 'No event fields supplied'}, 400)
            db = connection()
            assignments = ', '.join(f'{key} = ?' for key in allowed)
            db.execute(f'UPDATE events SET {assignments} WHERE id = ?', (*allowed.values(), event_id))
            db.commit()
            event = db.execute('SELECT * FROM events WHERE id = ?', (event_id,)).fetchone()
            db.close()
            return self.send_json(dict(event) if event else {'error': 'Event not found'}, 200 if event else 404)
        if path.startswith('/api/bookings/'):
            booking_id = path.rsplit('/', 1)[-1]
            payload = self.body()
            db = connection()
            db.execute('UPDATE bookings SET status = ? WHERE id = ?', (payload.get('status', 'Pending'), booking_id))
            db.commit()
            booking = db.execute('SELECT * FROM bookings WHERE id = ?', (booking_id,)).fetchone()
            db.close()
            return self.send_json(dict(booking) if booking else {'error': 'Booking not found'}, 200 if booking else 404)
        if not path.startswith('/api/tasks/'):
            return self.send_json({'error': 'Not found'}, 404)
        task_id = path.rsplit('/', 1)[-1]
        payload = self.body()
        db = connection()
        db.execute('UPDATE tasks SET completed = ? WHERE id = ?', (int(bool(payload.get('completed'))), task_id))
        db.commit()
        task = db.execute('SELECT * FROM tasks WHERE id = ?', (task_id,)).fetchone()
        db.close()
        if not task:
            return self.send_json({'error': 'Task not found'}, 404)
        return self.send_json(dict(task))

    def do_DELETE(self):
        path = urlparse(self.path).path
        if path.startswith('/api/events/'):
            event_id = path.rsplit('/', 1)[-1]
            db = connection()
            db.execute('DELETE FROM bookings WHERE event_id = ?', (event_id,))
            db.execute('DELETE FROM events WHERE id = ?', (event_id,))
            db.commit()
            db.close()
            return self.send_json({'deleted': True})
        return self.send_json({'error': 'Not found'}, 404)

    def static_file(self, request_path):
        requested = 'INDEX.HTML' if request_path in ('/', '') else request_path.lstrip('/')
        file_path = (ROOT / requested).resolve()
        if ROOT not in file_path.parents and file_path != ROOT:
            return self.send_json({'error': 'Forbidden'}, 403)
        if not file_path.is_file():
            return self.send_json({'error': 'Not found'}, 404)
        content_type = mimetypes.guess_type(file_path.name)[0] or 'application/octet-stream'
        data = file_path.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):
        print(f'{self.address_string()} - {format % args}')


if __name__ == '__main__':
    initialize()
    print(f'Gatherly SQLite API running at http://localhost:{PORT}')
    ThreadingHTTPServer(('localhost', PORT), Handler).serve_forever()
