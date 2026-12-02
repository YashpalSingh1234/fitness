SCHEMA = """
CREATE TABLE user_profile (
  id INTEGER PRIMARY KEY CHECK(id=1), data TEXT NOT NULL
);
CREATE TABLE challenge (
  id INTEGER PRIMARY KEY CHECK(id=1), start_date TEXT NOT NULL, length INTEGER NOT NULL CHECK(length=60)
);
CREATE TABLE training_phases (
  id INTEGER PRIMARY KEY, last_day INTEGER NOT NULL, name TEXT NOT NULL, data TEXT NOT NULL
);
CREATE TABLE exercises (
  name TEXT PRIMARY KEY, category TEXT NOT NULL, data TEXT NOT NULL
);
CREATE TABLE workout_templates (
  id INTEGER PRIMARY KEY, weekday INTEGER NOT NULL, slot TEXT NOT NULL,
  title TEXT NOT NULL, UNIQUE(weekday, slot)
);
CREATE TABLE workout_template_exercises (
  template_id INTEGER NOT NULL REFERENCES workout_templates(id), position INTEGER NOT NULL,
  exercise TEXT NOT NULL REFERENCES exercises(name), seconds INTEGER,
  PRIMARY KEY(template_id, position)
);
CREATE TABLE daily_workouts (
  day TEXT NOT NULL, slot TEXT NOT NULL CHECK(slot IN ('morning','evening')),
  challenge_day INTEGER NOT NULL, template_id INTEGER NOT NULL REFERENCES workout_templates(id),
  phase_id INTEGER NOT NULL REFERENCES training_phases(id), PRIMARY KEY(day, slot)
);
CREATE TABLE workout_sessions (
  id INTEGER PRIMARY KEY, day TEXT NOT NULL, slot TEXT NOT NULL, status TEXT NOT NULL
    CHECK(status IN ('active','complete','partial','recovery')),
  plan TEXT NOT NULL, state TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0,
  started REAL NOT NULL, ended REAL, elapsed REAL NOT NULL DEFAULT 0,
  FOREIGN KEY(day,slot) REFERENCES daily_workouts(day,slot), UNIQUE(day,slot)
);
CREATE UNIQUE INDEX one_active_session ON workout_sessions(status) WHERE status='active';
CREATE TABLE exercise_logs (
  session_id INTEGER NOT NULL REFERENCES workout_sessions(id) ON DELETE CASCADE,
  item INTEGER NOT NULL, exercise TEXT NOT NULL REFERENCES exercises(name),
  status TEXT NOT NULL CHECK(status IN ('done','skipped')), PRIMARY KEY(session_id,item)
);
CREATE TABLE set_logs (
  session_id INTEGER NOT NULL REFERENCES workout_sessions(id) ON DELETE CASCADE, item INTEGER NOT NULL,
  set_no INTEGER NOT NULL, exercise TEXT NOT NULL REFERENCES exercises(name),
  weight REAL NOT NULL CHECK(weight>=0), reps INTEGER NOT NULL CHECK(reps>=0),
  rir INTEGER NOT NULL CHECK(rir BETWEEN 0 AND 10), difficulty INTEGER NOT NULL CHECK(difficulty BETWEEN 1 AND 5),
  form INTEGER NOT NULL CHECK(form IN (0,1)), completed REAL NOT NULL, PRIMARY KEY(session_id,item,set_no)
);
CREATE INDEX sets_by_exercise ON set_logs(exercise,completed);
CREATE TABLE cardio_logs (
  id INTEGER PRIMARY KEY, day TEXT NOT NULL, session_id INTEGER REFERENCES workout_sessions(id) ON DELETE CASCADE,
  item INTEGER, exercise TEXT NOT NULL, seconds INTEGER NOT NULL CHECK(seconds>0),
  distance REAL CHECK(distance>=0), UNIQUE(session_id,item)
);
CREATE INDEX cardio_by_day ON cardio_logs(day);
CREATE TABLE body_measurements (
  day TEXT PRIMARY KEY, data TEXT NOT NULL
);
CREATE TABLE daily_targets (
  day TEXT PRIMARY KEY, data TEXT NOT NULL
);
CREATE TABLE daily_target_logs (
  day TEXT PRIMARY KEY, steps INTEGER CHECK(steps>=0), recovery_done INTEGER NOT NULL DEFAULT 0 CHECK(recovery_done IN (0,1))
);
CREATE TABLE nutrition_logs (
  id INTEGER PRIMARY KEY, day TEXT NOT NULL, meal TEXT NOT NULL, name TEXT NOT NULL, description TEXT NOT NULL,
  grams REAL NOT NULL CHECK(grams>0), calories REAL NOT NULL, protein REAL NOT NULL, carbs REAL NOT NULL, fat REAL NOT NULL
);
CREATE INDEX nutrition_by_day ON nutrition_logs(day);
CREATE TABLE food_database (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL,
  calories REAL NOT NULL, protein REAL NOT NULL, carbs REAL NOT NULL, fat REAL NOT NULL,
  custom INTEGER NOT NULL DEFAULT 0, UNIQUE(name,description)
);
CREATE TABLE water_logs (
  id INTEGER PRIMARY KEY, day TEXT NOT NULL, ml INTEGER NOT NULL CHECK(ml>0)
);
CREATE INDEX water_by_day ON water_logs(day);
CREATE TABLE sleep_logs (
  day TEXT PRIMARY KEY, hours REAL NOT NULL CHECK(hours BETWEEN 0 AND 24),
  quality INTEGER NOT NULL CHECK(quality BETWEEN 1 AND 5)
);
CREATE TABLE recovery_logs (
  day TEXT PRIMARY KEY REFERENCES sleep_logs(day), data TEXT NOT NULL, level TEXT NOT NULL
);
CREATE TABLE progress_photos (
  id INTEGER PRIMARY KEY, day TEXT NOT NULL, milestone INTEGER NOT NULL CHECK(milestone IN (1,15,30,45,60)),
  pose TEXT NOT NULL CHECK(pose IN ('Front','Side','Back')), image BLOB NOT NULL, UNIQUE(milestone,pose)
);
CREATE TABLE personal_records (
  exercise TEXT PRIMARY KEY REFERENCES exercises(name), session_id INTEGER NOT NULL REFERENCES workout_sessions(id) ON DELETE CASCADE,
  day TEXT NOT NULL, weight REAL NOT NULL, reps INTEGER NOT NULL
);
CREATE TABLE reminders (
  kind TEXT PRIMARY KEY, time TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE app_settings (
  key TEXT PRIMARY KEY, value TEXT NOT NULL
);
"""

# Dependency order also defines the backup restore order.
USER_TABLES = (
    'user_profile', 'challenge', 'daily_workouts', 'workout_sessions', 'exercise_logs', 'set_logs',
    'cardio_logs', 'body_measurements', 'daily_targets', 'daily_target_logs', 'nutrition_logs',
    'food_database', 'water_logs', 'sleep_logs', 'recovery_logs', 'progress_photos', 'personal_records',
    'reminders', 'app_settings',
)
