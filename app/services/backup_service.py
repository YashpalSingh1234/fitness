"""Portable JSON backup and spreadsheet-friendly workout and measurement export."""
import base64
import binascii
import csv
import io
import json
import sqlite3

from PIL import Image

from app.catalog import EXERCISES
from app.config import MEALS, MEASUREMENTS, REMINDERS
from app.database.connection import VERSION
from app.database.schema import USER_TABLES
from app.services.validation import clock_time, iso_day, number

MAX_BACKUP = 100 * 1024 * 1024


def backup(repo):
    tables = {}
    repo.db.execute('BEGIN')
    try:
        for table in USER_TABLES:
            rows = repo.rows(f'SELECT * FROM {table}' + (' WHERE custom=1' if table == 'food_database' else ''))
            if table == 'progress_photos':
                for row in rows:
                    row['image'] = base64.b64encode(row['image']).decode('ascii')
            tables[table] = rows
    finally:
        repo.db.rollback()
    return json.dumps({'format': 'FIT60', 'version': VERSION, 'tables': tables}, ensure_ascii=False).encode('utf-8')


def _reject_nonfinite(_value):
    raise ValueError


def _object(content):
    value = json.loads(content, parse_constant=_reject_nonfinite)
    if not isinstance(value, dict):
        raise ValueError
    return value


def _validate_session(row):
    plan, state = _object(row['plan']), _object(row['state'])
    if plan['date'] != row['day'] or plan['slot'] != row['slot']:
        raise ValueError
    if not isinstance(plan['phase'], dict) or not isinstance(plan['recovery'], dict):
        raise ValueError
    if not isinstance(plan['items'], list) or state['stage'] not in (
            'ready', 'work', 'rest', 'confirm', 'confirm_cardio', 'finished'):
        raise ValueError
    for item in plan['items']:
        if item['name'] not in EXERCISES:
            raise ValueError
        number(item['sets'], 'Sets', 1, 20, integer=True)
        number(item['seconds'], 'Seconds', 0, 7200, integer=True)
    index = number(state['item'], 'Exercise index', 0, len(plan['items']), integer=True)
    if row['status'] == 'active' and index == len(plan['items']) and state['stage'] != 'confirm_cardio':
        raise ValueError
    for watch in (state['overall'], state['countdown']):
        if watch is not None:
            number(watch['accumulated'], 'Elapsed seconds', 0, 1e10)
            number(watch['since'], 'Timer start', 0, 1e12, optional=True)


def _validate_payload(tables):
    if len(tables['challenge']) != len(tables['user_profile']):
        raise ValueError
    for row in tables['challenge']:
        if not 1900 <= iso_day(row['start_date']).year <= 9998:
            raise ValueError
    for row in tables['user_profile']:
        profile = _object(row['data'])
        number(profile['age'], 'Age', 13, 120, integer=True)
        number(profile['height'], 'Height', 100, 250)
        number(profile['weight'], 'Weight', 25, 500)
        if not isinstance(profile['equipment'], list) or not isinstance(profile['experience'], str) or not isinstance(profile['capacity'], str):
            raise ValueError
    for row in tables['workout_sessions']:
        _validate_session(row)
    for row in tables['body_measurements']:
        for field, value in _object(row['data']).items():
            number(value, MEASUREMENTS[field], 1, 650)
    for row in tables['daily_targets']:
        _object(row['data'])
    for row in tables['recovery_logs']:
        record = _object(row['data'])
        number(record['hours'], 'Sleep', 0, 24)
        for field in ('quality', 'energy', 'soreness', 'fatigue', 'stress'):
            number(record[field], field, 1, 5, integer=True)
    for row in tables['app_settings']:
        json.loads(row['value'], parse_constant=_reject_nonfinite)
    if {r['kind'] for r in tables['reminders']} != set(REMINDERS):
        raise ValueError
    for row in tables['reminders']:
        clock_time(row['time'])
    if any(row['meal'] not in MEALS for row in tables['nutrition_logs']):
        raise ValueError


def restore(repo, content):
    if not content or len(content) > MAX_BACKUP:
        raise ValueError('Select a FIT60 backup under 100 MB.')
    try:
        archive = json.loads(content, parse_constant=_reject_nonfinite)
        if archive['format'] != 'FIT60' or archive['version'] != VERSION:
            raise ValueError
        tables = archive['tables']
        if not isinstance(tables, dict) or set(tables) != set(USER_TABLES):
            raise ValueError
        for table, rows in tables.items():
            columns = {row['name'] for row in repo.rows(f'PRAGMA table_info({table})')}
            if not isinstance(rows, list) or any(not isinstance(row, dict) or set(row) != columns for row in rows):
                raise ValueError
            if 'day' in columns:
                for row in rows:
                    iso_day(row['day'])
        for row in tables['progress_photos']:
            row['image'] = base64.b64decode(row['image'], validate=True)
            with Image.open(io.BytesIO(row['image'])) as image:
                if image.format != 'JPEG' or max(image.size) > 1600:
                    raise ValueError
                image.verify()
        for row in tables['food_database']:
            if row['custom'] != 1:
                raise ValueError
        _validate_payload(tables)
        with repo.db:
            repo.db.execute('BEGIN IMMEDIATE')
            for table in reversed(USER_TABLES):
                repo.db.execute(f'DELETE FROM {table}' + (' WHERE custom=1' if table == 'food_database' else ''))
            for table in USER_TABLES:
                rows = tables[table]
                if rows:
                    columns = tuple(sorted(rows[0]))
                    marks = ','.join('?' for _ in columns)
                    repo.db.executemany(f'INSERT INTO {table}({",".join(columns)}) VALUES({marks})',
                                        (tuple(row[c] for c in columns) for row in rows))
    except (ValueError, KeyError, TypeError, UnicodeError, AttributeError, sqlite3.Error,
            binascii.Error, OSError, Image.DecompressionBombError):
        raise ValueError('This file is not a compatible FIT60 backup. Your stored data was kept.') from None


def csv_bytes(fields, rows):
    out = io.StringIO(newline='')
    writer = csv.DictWriter(out, fieldnames=fields, extrasaction='ignore')
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode('utf-8-sig')


def measurements_csv(repo):
    return csv_bytes(('day', *MEASUREMENTS), repo.measurements())


def workouts_csv(repo):
    rows = repo.rows("""SELECT s.day,s.slot,s.status,s.elapsed AS workout_seconds,
        'Set' AS entry,l.exercise,l.set_no,l.weight AS kilograms,l.reps,l.rir,l.difficulty,l.form,
        '' AS cardio_seconds,'' AS distance_km FROM set_logs l JOIN workout_sessions s ON s.id=l.session_id
        UNION ALL SELECT c.day,COALESCE(s.slot,'manual'),COALESCE(s.status,'logged'),s.elapsed,
        'Cardio',c.exercise,'','','','','','',c.seconds,c.distance
        FROM cardio_logs c LEFT JOIN workout_sessions s ON s.id=c.session_id
        UNION ALL SELECT day,slot,status,elapsed,'Session','','','','','','','','','' FROM workout_sessions
        ORDER BY day,slot,entry,exercise,set_no""")
    return csv_bytes(('day', 'slot', 'status', 'workout_seconds', 'entry', 'exercise', 'set_no', 'kilograms',
                      'reps', 'rir', 'difficulty', 'form', 'cardio_seconds', 'distance_km'), rows)
