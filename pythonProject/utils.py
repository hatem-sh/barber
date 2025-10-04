# utils.py
from datetime import datetime, timedelta
import os
import pytz
from dotenv import load_dotenv

load_dotenv()
TIMEZONE = os.getenv('TIMEZONE', 'UTC')
TZ = pytz.timezone(TIMEZONE)

def next_n_days(n=7):
    today = datetime.now(TZ).date()
    days = [today + timedelta(days=i) for i in range(n)]
    return days

def format_date(d):
    return d.strftime('%Y-%m-%d')

def generate_slots_for_day(start_hour=9, end_hour=17):
    # generate slots each 1 hour between start_hour and end_hour-1
    slots = []
    for h in range(start_hour, end_hour):
        start = f"{h:02d}:00"
        end = f"{h+1:02d}:00"
        slots.append((start, end))
    return slots
