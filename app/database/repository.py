from datetime import date, timedelta
import json
import sqlite3

from app.config import MEALS, MEASUREMENTS
from app.database.connection import connect, dump
from app.services.dates import calendar_days
from app.services.nutrition_service import portion
from app.services.recommendation_engine import recommend
from app.services.validation import number
from app.services.workout_engine import baseline


class Repository:
    def __init__(self, path):
        self.db = connect(path)

    def rows(self, sql, params=()):
        return [dict(row) for row in self.db.execute(sql, params)]

    def one(self, sql, params=()):
        row = self.db.execute(sql, params).fetchone()
        return dict(row) if row else None

    def setting(self, key, default=None):
        row = self.one('SELECT value FROM app_settings WHERE key=?', (key,))
        return json.loads(row['value']) if row else default

    def set_setting(self, key, value):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO app_settings VALUES(?,?)', (key, dump(value)))

    def profile(self):
        row = self.one('SELECT data FROM user_profile WHERE id=1')
        return json.loads(row['data']) if row else None

    def start(self):
        row = self.one('SELECT start_date FROM challenge WHERE id=1')
        return date.fromisoformat(row['start_date']) if row else None

    def save_profile(self, profile, start):
        day_rows = []
        for index, day in enumerate(calendar_days(start), 1):
            phase, _, _ = baseline(start, day)
            day_rows.extend((day.isoformat(), slot, index, offset + day.weekday(), phase.first)
                            for slot, offset in (('morning', 1), ('evening', 8)))
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO user_profile VALUES(1,?)', (dump(profile),))
            self.db.execute('INSERT OR REPLACE INTO challenge VALUES(1,?,60)', (start.isoformat(),))
            self.db.executemany('''INSERT INTO daily_workouts VALUES(?,?,?,?,?)
                ON CONFLICT(day,slot) DO UPDATE SET challenge_day=excluded.challenge_day,
                phase_id=excluded.phase_id, template_id=excluded.template_id''', day_rows)
            self.db.execute('''DELETE FROM daily_workouts WHERE day NOT BETWEEN ? AND ?
                AND NOT EXISTS(SELECT 1 FROM workout_sessions s WHERE s.day=daily_workouts.day AND s.slot=daily_workouts.slot)''',
                            (start.isoformat(), calendar_days(start)[-1].isoformat()))
            for kind in ('morning', 'evening'):
                if profile.get(f'{kind}_time'):
                    self.db.execute('UPDATE reminders SET time=? WHERE kind=?', (profile[f'{kind}_time'], kind))

    def session(self, *, key=None, day=None, slot=None):
        if key is not None:
            row = self.one('SELECT * FROM workout_sessions WHERE id=?', (key,))
        elif day is not None:
            row = self.one('SELECT * FROM workout_sessions WHERE day=? AND slot=?', (day.isoformat(), slot))
        else:
            row = self.one("SELECT * FROM workout_sessions WHERE status='active'")
        if row:
            row['state'] = json.loads(row['state'])
            row['plan'] = json.loads(row['plan'])
        return row

    def save_check(self, day, values):
        state = recommend(values, *self.recent_load(day)).level
        with self.db:
            self.db.execute('''INSERT INTO sleep_logs VALUES(?,?,?) ON CONFLICT(day) DO UPDATE SET
                            hours=excluded.hours, quality=excluded.quality''',
                            (day.isoformat(), values['hours'], values['quality']))
            self.db.execute('INSERT OR REPLACE INTO recovery_logs VALUES(?,?,?)', (day.isoformat(), dump(values), state))
        return state

    def recent_load(self, day):
        beginning = (day - timedelta(days=3)).isoformat()
        end = day.isoformat()
        trained = {row['day'] for row in self.rows(
            """SELECT DISTINCT day FROM workout_sessions WHERE day>=? AND day<?
            AND status IN ('complete','partial') AND elapsed>=900""", (beginning, end))}
        effort = self.one('''SELECT MAX(difficulty) AS rating FROM set_logs l JOIN workout_sessions s ON s.id=l.session_id
            WHERE s.day>=? AND s.day<? AND s.status IN ('complete','partial')''', (beginning, end))
        return [(day - timedelta(days=i)).isoformat() in trained for i in (1, 2, 3)], effort['rating'] or 0

    def check(self, day):
        row = self.one('SELECT data FROM recovery_logs WHERE day=?', (day.isoformat(),))
        return json.loads(row['data']) if row else None

    def history(self, exercise, day):
        latest = self.one("""SELECT l.session_id, l.item, s.day FROM set_logs l
            JOIN workout_sessions s ON s.id=l.session_id
            JOIN exercise_logs e ON e.session_id=l.session_id AND e.item=l.item AND e.status='done'
            WHERE s.status='complete' AND s.day<? AND l.exercise=?
            ORDER BY s.day DESC,l.completed DESC LIMIT 1""", (day.isoformat(), exercise))
        if latest is None:
            return [], False
        rows = self.rows('''SELECT weight,reps,rir,difficulty,form FROM set_logs WHERE session_id=? AND item=?
                            ORDER BY set_no''', (latest['session_id'], latest['item']))
        fresh = (day - date.fromisoformat(latest['day'])).days <= 10
        return rows, fresh

    def measurements(self, through=None):
        sql = 'SELECT * FROM body_measurements'
        rows = self.rows(sql + ' WHERE day<=? ORDER BY day', (through.isoformat(),)) if through else self.rows(sql + ' ORDER BY day')
        return [{'day': row['day']} | json.loads(row['data']) for row in rows]

    def save_measurement(self, day, values):
        for field, value in values.items():
            if field not in MEASUREMENTS:
                raise ValueError('Unknown measurement.')
            number(value, MEASUREMENTS[field], 1, 650)
        with self.db:
            # Serialize the read-modify-write for independently logged measurements.
            self.db.execute('INSERT OR IGNORE INTO body_measurements VALUES(?,?)', (day.isoformat(), '{}'))
            existing = self.one('SELECT data FROM body_measurements WHERE day=?', (day.isoformat(),))
            self.db.execute('UPDATE body_measurements SET data=? WHERE day=?',
                            (dump(json.loads(existing['data']) | values), day.isoformat()))

    def log_steps(self, day, steps):
        steps = number(steps, 'Steps', 0, 150000, integer=True)
        with self.db:
            self.db.execute('''INSERT INTO daily_target_logs(day,steps) VALUES(?,?)
                ON CONFLICT(day) DO UPDATE SET steps=excluded.steps''', (day.isoformat(), steps))

    def log_recovery(self, day):
        with self.db:
            self.db.execute('''INSERT INTO daily_target_logs(day,recovery_done) VALUES(?,1)
                ON CONFLICT(day) DO UPDATE SET recovery_done=1''', (day.isoformat(),))

    def daily_log(self, day):
        return self.one('SELECT steps,recovery_done FROM daily_target_logs WHERE day=?', (day.isoformat(),)) or {}

    def save_targets(self, day, targets):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO daily_targets VALUES(?,?)', (day.isoformat(), dump(targets)))

    def meals(self, day):
        return self.rows('SELECT * FROM nutrition_logs WHERE day=? ORDER BY id', (day.isoformat(),))

    def add_food(self, name, description, calories, protein, carbs, fat):
        if not name.strip() or not description.strip():
            raise ValueError('Enter a name and description for the food.')
        with self.db:
            try:
                row = self.db.execute('''INSERT INTO food_database(name,description,calories,protein,carbs,fat,custom)
                    VALUES(?,?,?,?,?,?,1)''', (name.strip(), description.strip(), calories, protein, carbs, fat))
            except sqlite3.IntegrityError:
                raise ValueError('A food with this name and description already exists.') from None
            return row.lastrowid

    def log_food(self, day, meal, food_id, grams):
        if meal not in MEALS:
            raise ValueError('Select a meal.')
        grams = number(grams, 'Portion weight', 1, 2000)
        food = self.one('SELECT * FROM food_database WHERE id=?', (food_id,))
        if not food:
            raise ValueError('Choose a food.')
        values = portion(food, grams)
        with self.db:
            self.db.execute('''INSERT INTO nutrition_logs(day,meal,name,description,grams,calories,protein,carbs,fat)
                VALUES(?,?,?,?,?,?,?,?,?)''', (day.isoformat(), meal, food['name'], food['description'], grams, *values.values()))

    def remove_meal(self, key):
        with self.db:
            self.db.execute('DELETE FROM nutrition_logs WHERE id=?', (key,))

    def add_water(self, day, ml):
        ml = number(ml, 'Water in mL', 1, 2500, integer=True)
        with self.db:
            self.db.execute('INSERT INTO water_logs(day,ml) VALUES(?,?)', (day.isoformat(), ml))

    def water(self, day):
        return self.one('SELECT COALESCE(SUM(ml),0) AS total FROM water_logs WHERE day=?', (day.isoformat(),))['total']

    def log_run(self, day, minutes, distance):
        distance = number(distance, 'Distance in km', .01, 200)
        minutes = number(minutes, 'Duration in minutes', 1, 1440)
        with self.db:
            self.db.execute('INSERT INTO cardio_logs(day,exercise,seconds,distance) VALUES(?,?,?,?)',
                            (day.isoformat(), 'Running log', round(minutes * 60), distance))

    def set_reminders(self, reminders):
        with self.db:
            self.db.executemany('UPDATE reminders SET time=?, enabled=? WHERE kind=?', reminders)
            for time, _, kind in reminders:
                if kind in ('morning', 'evening') and self.profile():
                    profile = self.profile()
                    profile[f'{kind}_time'] = time
                    self.db.execute('UPDATE user_profile SET data=? WHERE id=1', (dump(profile),))
