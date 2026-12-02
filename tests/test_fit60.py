from datetime import date, timedelta, timezone, datetime
from io import BytesIO
from pathlib import Path
import json

from PIL import Image
import pytest

from app.catalog import EVENING, EXERCISES, MORNING
from app.config import EQUIPMENT
from app.database.repository import Repository
from app.services.backup_service import backup, restore, measurements_csv, workouts_csv
from app.services.dates import calendar_days, challenge_day, local_day
from app.services.notification_service import reminder_rules
from app.services.nutrition_service import portion, targets
from app.services.photo_service import save_photo
from app.services.progress_service import adherence, calendar, changes, daily, milestone, plans, series
from app.services.progressive_overload import next_target
from app.services.recommendation_engine import recommend
from app.services.timer_service import elapsed, new, pause, remaining, resume
from app.services.validation import clock_time, iso_day, number
from app.services.workout_engine import baseline, build_plan, phase_for, step_target
from app.services.workout_session import Workout


START = date(2026, 12, 2)
GREEN = {'hours': 8, 'quality': 5, 'energy': 4, 'soreness': 1, 'fatigue': 1, 'stress': 1}
PROFILE = {'age': 32, 'height': 175, 'weight': 81, 'target_weight': 77,
           'waist': 91, 'left_thigh': 56, 'right_thigh': 57, 'equipment': list(EQUIPMENT),
           'experience': 'Returning', 'capacity': 'Over 30 min running', 'water_target': 2250,
           'nutrition_opt_in': True, 'formula': 'Male coefficient', 'activity': 'Lightly active', 'deficit': 400}
SET = {'weight': 30, 'reps': 9, 'rir': 3, 'difficulty': 3, 'form': True}


@pytest.fixture
def repo(tmp_path):
    r = Repository(tmp_path / 'fit60.sqlite3')
    r.save_profile(PROFILE, START)
    yield r
    r.db.close()


def test_local_date_and_start_midweek():
    assert challenge_day(START, START - timedelta(days=1)) == 0
    assert challenge_day(START, START) == 1
    assert challenge_day(START, START + timedelta(days=59)) == 60
    assert challenge_day(START, START + timedelta(days=60)) == 61
    moment = datetime(2026, 12, 1, 20, 5, tzinfo=timezone.utc)
    assert local_day(moment, timezone(timedelta(hours=5, minutes=30))) == START
    assert local_day(moment, timezone(timedelta(hours=-8))) == START - timedelta(days=1)
    with pytest.raises(ValueError):
        local_day(datetime(2026, 12, 1, 20, 5))
    assert baseline(START, START)[1:] == ('Brisk walking', 'Legs A')
    assert baseline(START, START + timedelta(days=4))[1:] == ('Recovery', 'Complete rest')


@pytest.mark.parametrize('day,phase', [(1, 'Comeback'), (8, 'Adaptation'), (15, 'Full Routine'),
    (22, 'Progressive Overload'), (29, 'Deload'), (36, 'Strength Comeback'), (43, 'Peak Training'),
    (50, 'Strong Finish'), (57, 'Final Recovery'), (60, 'Final Recovery'), (61, None)])
def test_phase_boundaries(day, phase):
    value = phase_for(day)
    assert (value.name if value else None) == phase


def test_catalog_and_all_60_days(repo):
    rows = repo.rows('SELECT * FROM daily_workouts')
    assert len(rows) == 120
    assert len(calendar_days(START)) == 60
    assert [sum(n for _, n in info[1]) // 60 for info in MORNING] == [55, 45, 40, 40, 55, 40, 20]
    assert [len(info[1]) for info in EVENING] == [9, 7, 6, 9, 7, 9, 0]
    for day in calendar_days(START):
        for slot in ('morning', 'evening'):
            result = build_plan(START, day, slot, PROFILE)
            assert result['items'] or slot == 'evening' and day.weekday() == 6
            assert all((EXERCISES[item['name']].category == 'cardio') == (slot == 'morning') for item in result['items'])
    assert len(repo.rows('SELECT * FROM exercises')) == len(EXERCISES)


def test_change_start_preserves_sessions_and_removes_stale_plan(repo):
    repo.save_check(START, GREEN)
    morning = Workout(repo).start(plans(repo, START, START)[0], START)
    shifted = START + timedelta(days=10)
    repo.save_profile(PROFILE, shifted)
    assert repo.session(key=morning['id'])['day'] == START.isoformat()
    assert len(repo.rows('SELECT * FROM daily_workouts')) == 121
    assert len(calendar(repo, START)) == 60
    assert calendar(repo, START)[0]['date'] == shifted


def test_recovery_and_adjusted_training(repo):
    assert recommend(GREEN).level == 'Green'
    assert recommend(GREEN | {'soreness': 3}).level == 'Yellow'
    assert recommend(GREEN | {'pain': True}).level == 'Red'
    assert recommend({'warning': True}).urgent
    assert recommend(None).level == 'Yellow'
    assert recommend(GREEN, (True, True, True)).level == 'Yellow'
    assert recommend(GREEN, worst_effort=5).level == 'Yellow'
    thursday = START + timedelta(days=22)
    green = build_plan(START, thursday, 'morning', PROFILE, recommend(GREEN))
    assert sum(item['name'] == 'Controlled fast running' for item in green['items']) == 10
    yellow = build_plan(START, thursday, 'morning', PROFILE, recommend(GREEN | {'hours': 5}))
    assert any(i['name'] == 'Comfortable walking' for i in yellow['items'])
    assert not any(i['name'] == 'Controlled fast running' for i in yellow['items'])
    red = build_plan(START, thursday, 'morning', PROFILE, recommend({'warning': True}))
    assert red['optional'] and red['items'] == []
    am, pm = plans(repo, START, START)
    assert all(i['sets'] <= 2 for i in pm['items'])
    assert am['minutes'] <= 30


def test_sunday_and_missed_workouts(repo):
    sunday = START + timedelta(days=4)
    now = START + timedelta(days=9)
    rows = calendar(repo, now)
    assert rows[4]['status'] == 'Scheduled recovery'
    assert [rows[i]['status'] for i in (0, 1, 2)] == ['Missed'] * 3
    scheduled = plans(repo, now, now)
    assert scheduled[0]['date'] == now.isoformat()
    assert [p['scheduled_title'] for p in scheduled] == ['Running + cardio', 'Pull B']
    assert scheduled[0]['title'] == 'Comfortable walking'
    assert daily(repo, sunday, sunday)['steps'] is None
    repo.log_recovery(sunday)
    rows = calendar(repo, now)
    assert rows[4]['followed'] and rows[4]['status'] == 'Completed'
    assert adherence(rows, sunday) == (1, 5)


def test_double_progression():
    exercise = EXERCISES['Barbell bench press']
    top = [{'weight': 40, 'reps': 10, 'difficulty': 2, 'rir': 3, 'form': True}] * 3
    options = {'working_sets': 3, 'ready': True, 'allow_increase': True, 'reserve': 2, 'increment': 1}
    assert next_target(exercise, top, **options) == (41, 8)
    assert next_target(exercise, top, **(options | {'ready': False})) == (40, 8)
    assert next_target(exercise, top, **(options | {'increment': 2.5})) == (40, 10)
    unfinished = top[:2] + [top[0] | {'reps': 7}]
    assert next_target(exercise, unfinished, **options) == (40, 8)
    poor_form = top[:2] + [top[0] | {'form': False}]
    assert next_target(exercise, poor_form, **options) == (40, 10)
    assert next_target(exercise, [], **options) == (None, 8)


def test_nutrition_and_invalid_values():
    t = targets(PROFILE)
    assert t['bmr'] == 1749 and t['tdee'] == 2405
    assert t['calories'] == t['tdee'] - 400
    assert t['protein'] == (130, 162)
    assert targets(PROFILE | {'age': 17})['calories'] is None
    assert targets(PROFILE | {'target_weight': 50})['deficit'] == 0
    assert targets(PROFILE | {'weight': 50})['protein'] is None
    assert targets({})['calories'] is None
    assert targets(PROFILE | {'formula': 'Skip calorie estimates'})['calories'] is None
    assert portion({'calories': 130, 'protein': 3, 'carbs': 25, 'fat': 1}, 50)['calories'] == 65
    for bad in ('nan', 'Inf', '', 'garbage', -1, 1001, '3.2'):
        with pytest.raises(ValueError):
            number(bad, 'Example', 0, 1000, integer=True)
    with pytest.raises(ValueError):
        iso_day('2025-02-29')
    with pytest.raises(ValueError):
        clock_time('24:00')


def test_timer_arithmetic_and_pause():
    watch = new(100)
    assert elapsed(watch, 110) == 10
    pause(watch, 110)
    assert remaining(watch, 40, 200) == 30
    resume(watch, 200)
    assert remaining(watch, 40, 225.2) == 5
    assert remaining(watch, 40, 235) == 0


def test_workout_persistence_resume_atomic_write_and_record(tmp_path):
    path = tmp_path / 'resume.sqlite'
    repo = Repository(path)
    repo.save_profile(PROFILE, START)
    repo.save_check(START, GREEN)
    tick = [2000]
    w = Workout(repo, lambda: tick[0])
    s = w.start(plans(repo, START, START)[1], START)
    first = w.item(s)['name']
    w.complete_set(s, SET)
    with pytest.raises(ValueError):
        w.complete_set(s, SET)
    assert len(repo.rows('SELECT * FROM set_logs')) == 1
    repo.db.close()
    repo = Repository(path)
    w = Workout(repo, lambda: tick[0])
    s = repo.session()
    assert s['state']['stage'] == 'rest'
    assert s['state']['set'] == 1
    s = w.rest(s, add=True)
    tick[0] += 200
    s = w.tick(s)
    assert s['state']['stage'] == 'ready'
    while s['status'] == 'active':
        if s['state']['stage'] == 'rest':
            s = w.rest(s)
        else:
            s = w.complete_set(s, SET)
    assert s['status'] == 'complete'
    assert repo.session() is None
    assert repo.one('SELECT * FROM personal_records WHERE exercise=?', (first,))['weight'] == 30
    assert repo.history(first, START + timedelta(days=1))[1]
    assert not repo.history(first, START + timedelta(days=14))[1]
    assert challenge_day(repo.start(), START) == 1
    repo.db.close()


def test_cardio_timer_catch_up_and_recovery_completion(repo):
    sunday = START + timedelta(days=4)
    tick = [1000]
    session = Workout(repo, lambda: tick[0])
    plan = plans(repo, sunday, sunday)[0]
    s = session.start(plan, sunday)
    s = session.begin_timer(s)
    s = session.toggle_pause(s)
    tick[0] += 1300
    assert session.tick(s)['state']['item'] == 0
    s = session.toggle_pause(s)
    tick[0] += 1205
    s = session.tick(s)
    assert s['status'] == 'active' and s['state']['stage'] == 'confirm_cardio'
    assert not calendar(repo, sunday)[4]['followed']
    s = session.finish(s)
    assert s['status'] == 'recovery' and s['elapsed'] == 1200
    assert [r['seconds'] for r in repo.rows('SELECT seconds FROM cardio_logs ORDER BY id')] == [900, 300]
    assert calendar(repo, sunday)[4]['followed']


def test_backup_restore_exports_photos_and_rejects_failure(repo, tmp_path):
    repo.save_check(START, GREEN)
    repo.log_steps(START, 6543)
    repo.add_water(START, 300)
    repo.save_measurement(START, {'weight': 80, 'waist': 90})
    repo.save_measurement(START, {'left_thigh': 55})
    rice = repo.one("SELECT id FROM food_database WHERE name='Rice'")
    repo.log_food(START, 'Lunch', rice['id'], 125)
    custom = repo.add_food('Test food', 'homemade', 100, 10, 12, 2)
    assert custom
    repo.log_run(START, 31, 4.2)
    out = BytesIO()
    Image.new('RGB', (16, 16), 'orange').save(out, 'PNG')
    save_photo(repo, START, 1, 'Front', out.getvalue())
    w = Workout(repo, lambda: 10)
    session = w.start(plans(repo, START, START)[1], START)
    w.complete_set(session, SET)
    assert '4.2' in workouts_csv(repo).decode('utf-8-sig')
    assert '80,90,55' in measurements_csv(repo).decode('utf-8-sig')
    target = Repository(tmp_path / 'restore.sqlite')
    content = backup(repo)
    restore(target, content)
    assert target.profile() == PROFILE
    assert target.session()['state']['set'] == 1
    assert target.daily_log(START)['steps'] == 6543
    assert target.water(START) == 300
    assert target.meals(START)[0]['grams'] == 125
    assert target.one('SELECT image FROM progress_photos')['image'][:2] == b'\xff\xd8'
    malformed = json.loads(content)
    malformed['tables']['workout_sessions'][0]['day'] = '9990-12-03'
    with pytest.raises(ValueError):
        restore(target, json.dumps(malformed).encode())
    assert target.session()['day'] == START.isoformat()
    assert target.water(START) == 300
    target.db.close()


def test_day_60_reports_and_native_reminder_schedule(repo):
    end = START + timedelta(days=59)
    assert milestone(repo, 60, end - timedelta(days=1)) is None
    repo.save_measurement(end, {'weight': 78, 'waist': 88})
    result = milestone(repo, 60, end)
    assert result['changes']['weight'] == (78, -3)
    assert result['reference'] == '2–4 kg'
    assert plans(repo, end + timedelta(days=1), end + timedelta(days=1)) == (None, None)
    assert daily(repo, end + timedelta(days=1), end + timedelta(days=1))['morning'] is False
    repo.set_reminders([('18:00', True, 'evening'), ('09:00', True, 'measurement')])
    repo.save_check(START, GREEN | {'ill': True})
    rules = reminder_rules(repo)
    assert START.isoformat() not in rules['evening']['days']
    assert all(date.fromisoformat(d).weekday() != 6 for d in rules['evening']['days'])
    assert len(rules['measurement']['days']) == 9
    assert step_target(60, 'Over 30 min running') == 10000
