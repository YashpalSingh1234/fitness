from dataclasses import asdict
import json
import sqlite3
from pathlib import Path

from app.catalog import EXERCISES, PHASES, MORNING, EVENING
from app.config import REMINDERS, ROOT
from app.database.schema import SCHEMA


VERSION = 1


def dump(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def connect(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA busy_timeout=10000')
    db.execute('PRAGMA journal_mode=WAL')
    migrate(db)
    return db


def migrate(db):
    version = db.execute('PRAGMA user_version').fetchone()[0]
    if version > VERSION:
        raise ValueError('This database needs a newer FIT60 version.')
    if version == 0:
        db.execute('BEGIN IMMEDIATE')
        try:
            # Recheck after acquiring the write lock in case another process initialized the database.
            if db.execute('PRAGMA user_version').fetchone()[0] == 0:
                for statement in SCHEMA.split(';'):
                    if statement.strip():
                        db.execute(statement)
                seed(db)
                db.execute(f'PRAGMA user_version={VERSION}')
            db.commit()
        except Exception:
            db.rollback()
            raise


def seed(db):
    db.executemany('INSERT INTO exercises VALUES(?,?,?)', [
        (x.name, x.category, dump(asdict(x) | {'breathing': x.breathing, 'safety': x.safety})) for x in EXERCISES.values()
    ])
    db.executemany('INSERT INTO training_phases VALUES(?,?,?,?)', [
        (p.first, p.last, p.name, dump(asdict(p))) for p in PHASES
    ])
    for slot, week, offset in (('morning', MORNING, 1), ('evening', EVENING, 8)):
        for weekday, (title, entries) in enumerate(week):
            key = weekday + offset
            db.execute('INSERT INTO workout_templates VALUES(?,?,?,?)', (key, weekday, slot, title))
            db.executemany('INSERT INTO workout_template_exercises VALUES(?,?,?,?)', [
                (key, i, entry[0], entry[1]) if slot == 'morning' else (key, i, entry, None)
                for i, entry in enumerate(entries)
            ])
    with (ROOT / 'data' / 'foods.json').open(encoding='utf-8-sig') as source:
        db.executemany('INSERT INTO food_database(name,description,calories,protein,carbs,fat) VALUES(?,?,?,?,?,?)',
                       json.load(source))
    db.executemany('INSERT INTO reminders(kind,time) VALUES(?,?)', [(kind, time) for kind, (_, time) in REMINDERS.items()])
