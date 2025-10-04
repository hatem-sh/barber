# db.py
import aiosqlite
from datetime import datetime

DB_PATH = "bookings.db"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(
            """
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                customer_name TEXT,
                phone TEXT,
                date TEXT,
                start_time TEXT,
                end_time TEXT,
                comment TEXT,
                status TEXT, -- pending / confirmed / cancelled
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            """
        )
        await db.commit()

async def add_booking(booking):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO bookings (user_id, customer_name, phone, date, start_time, end_time, comment, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                booking['user_id'],
                booking['customer_name'],
                booking['phone'],
                booking['date'],
                booking['start_time'],
                booking['end_time'],
                booking.get('comment',''),
                booking.get('status','pending'),
                datetime.utcnow().isoformat()
            )
        )
        await db.commit()

async def get_bookings_for_date(date):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT * FROM bookings WHERE date = ? AND status != 'cancelled'", (date,))
        rows = await cur.fetchall()
        return rows

async def get_booking_by_id(booking_id):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,))
        row = await cur.fetchone()
        return row

async def list_all_bookings():
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT * FROM bookings ORDER BY date, start_time")
        rows = await cur.fetchall()
        return rows

async def update_booking_status(booking_id, status):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE bookings SET status = ? WHERE id = ?", (status, booking_id))
        await db.commit()

async def update_booking_times(booking_id, date, start_time, end_time):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE bookings SET date = ?, start_time = ?, end_time = ? WHERE id = ?", (date, start_time, end_time, booking_id))
        await db.commit()

async def delete_booking(booking_id):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
        await db.commit()
