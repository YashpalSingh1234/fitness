"""Daily calendar status, time series, and milestone summaries."""
from datetime import date, timedelta
import json

from app.config import LENGTH, MEASUREMENTS
from app.services.dates import calendar_days, challenge_day
from app.services.nutrition_service import targets
from app.services.recommendation_engine import recommend
from app.services.workout_engine import baseline, build_plan, step_target

MILESTONES = {15: '0.5–1 kg', 30: '1–2 kg', 45: '1.5–3 kg', 60: '2–4 kg'}


def plans(repo, day, today):
    start = repo.start()
    profile = repo.profile()
    if not start or not profile or not baseline(start, day):
        return None, None
    check = repo.check(day) if day <= today else None
    recovery = recommend(check, *repo.recent_load(day)) if day <= today else None
    return tuple(build_plan(start, day, slot, profile, recovery, check,
                            lambda name: repo.history(name, day)) for slot in ('morning', 'evening'))


def calendar(repo, today):
    start = repo.start()
    if not start:
        return []
    finish = start + timedelta(days=LENGTH - 1)
    params = (start.isoformat(), finish.isoformat())
    sessions = {}
    for row in repo.rows('SELECT day,slot,status FROM workout_sessions WHERE day BETWEEN ? AND ?', params):
        sessions.setdefault(row['day'], {})[row['slot']] = row['status']
    recoveries = {r['day']: r['level'] for r in repo.rows('SELECT day,level FROM recovery_logs WHERE day BETWEEN ? AND ?', params)}
    acknowledged = {r['day'] for r in repo.rows('SELECT day FROM daily_target_logs WHERE recovery_done=1 AND day BETWEEN ? AND ?', params)}
    rows = []
    for i, day in enumerate(calendar_days(start), 1):
        key = day.isoformat()
        phase, am, pm = baseline(start, day)
        logged = sessions.get(key, {})
        recovery = recoveries.get(key, 'Pending')
        rest = day.weekday() == 6 or recovery == 'Red' or key in acknowledged or 'recovery' in logged.values()
        completed = sum(value == 'complete' for value in logged.values())
        followed = completed == 2 or (rest and (key in acknowledged or 'recovery' in logged.values()))
        if followed:
            status = 'Completed'
        elif rest:
            status = 'Scheduled recovery'
        elif logged:
            status = 'Partially completed'
        else:
            status = 'Missed' if day < today else 'Upcoming' if day > today else 'Today'
        if recovery == 'Red':
            am, pm = 'Recovery', 'Complete rest'
        rows.append({'day': i, 'date': day, 'morning': am, 'evening': pm, 'phase': phase.name, 'status': status,
                     'recovery': recovery, 'followed': followed, 'rest': rest, 'completed_sessions': completed})
    return rows


def adherence(rows, through):
    considered = [r for r in rows if r['date'] <= through and (not r['rest'] or r['followed'])]
    return (sum(r['followed'] for r in considered), len(considered))


def daily(repo, day, today):
    start = repo.start()
    profile = repo.profile()
    index = challenge_day(start, day)
    measurements = repo.measurements(day)
    latest = next((r['weight'] for r in reversed(measurements) if r.get('weight')), profile.get('weight'))
    food = targets(profile, latest)
    result = {'steps': step_target(index, profile.get('capacity')), 'sleep': (7, 9) if profile.get('age', 0) >= 18 else None,
              'morning': True, 'evening': True, 'abs': day.weekday() in (0, 3, 5),
              'recovery_check': True, **food}
    if 1 <= index <= LENGTH:
        am, pm = plans(repo, day, today)
        result.update(morning=not am['optional'], evening=not pm['optional'], abs=result['abs'] and not pm['optional'])
        if am['optional']:
            result['steps'] = None
        repo.save_targets(day, result)
    else:
        result.update(morning=False, evening=False, abs=False)
    return result


def changes(profile, measurements):
    result = {}
    for name in MEASUREMENTS:
        baseline_value = profile.get(name)
        values = [row[name] for row in measurements if row.get(name) is not None]
        current = values[-1] if values else baseline_value
        baseline_value = baseline_value if baseline_value is not None else (values[0] if values else None)
        delta = current - baseline_value if current is not None and baseline_value is not None else None
        result[name] = current, delta
    return result


def series(repo, through, exercise=None):
    start = repo.start()
    measurements = [r for r in repo.measurements(through) if r['day'] >= start.isoformat()]
    values = {}
    for field in MEASUREMENTS:
        points = [(date.fromisoformat(row['day']), row[field]) for row in measurements if row.get(field) is not None]
        initial = repo.profile().get(field)
        if initial and start <= through and (not points or points[0][0] > start):
            points.insert(0, (start, initial))
        values[field] = points
    values['average'] = [(day, sum(window) / len(window)) for day, _ in values['weight']
                         if (window := [v for x, v in values['weight'] if day - timedelta(days=6) <= x <= day])]
    params = (start.isoformat(), through.isoformat())
    for field, query in (
        ('sleep', "SELECT day, hours AS value FROM sleep_logs WHERE day BETWEEN ? AND ? ORDER BY day"),
        ('recovery', """SELECT day, CASE level WHEN 'Green' THEN 3 WHEN 'Yellow' THEN 2 ELSE 1 END AS value
                        FROM recovery_logs WHERE day BETWEEN ? AND ? ORDER BY day"""),
        ('run', 'SELECT day, SUM(distance) AS value FROM cardio_logs WHERE day BETWEEN ? AND ? AND distance IS NOT NULL GROUP BY day ORDER BY day'),
        ('run_time', """SELECT day, SUM(seconds)/60.0 AS value FROM cardio_logs WHERE day BETWEEN ? AND ?
                    AND (distance IS NOT NULL OR exercise IN ('Moderate running','Controlled fast running','Easy run/walk','Slow jog or walk'))
                    GROUP BY day ORDER BY day"""),
        ('duration', """SELECT day, SUM(elapsed)/60.0 AS value FROM workout_sessions WHERE day BETWEEN ? AND ?
                    AND status<>'active' GROUP BY day ORDER BY day"""),
    ):
        points = repo.rows(query, params)
        if field == 'sleep':
            unreported = {r['day'] for r in repo.rows('SELECT day,data FROM recovery_logs WHERE day BETWEEN ? AND ?', params)
                          if json.loads(r['data']).get('sleep_unreported')}
            points = [r for r in points if r['day'] not in unreported]
        values[field] = [(date.fromisoformat(r['day']), r['value']) for r in points]
    rows = calendar(repo, through)
    values['adherence'] = []
    for r in rows:
        if r['date'] > through:
            break
        done, total = adherence(rows, r['date'])
        if total:
            values['adherence'].append((r['date'], 100 * done / total))
    values['strength'] = [(date.fromisoformat(r['day']), r['value']) for r in repo.rows(
        """SELECT s.day, MAX(l.weight) AS value FROM set_logs l JOIN workout_sessions s ON s.id=l.session_id
            WHERE s.day BETWEEN ? AND ? AND l.exercise=? AND l.form=1 AND l.weight>0
            AND s.status IN ('complete','partial') GROUP BY s.day ORDER BY s.day""", (*params, exercise))]
    return values


def milestone(repo, day, today):
    start = repo.start()
    end = start + timedelta(days=day - 1)
    if day not in MILESTONES or today < end:
        return None
    profile = repo.profile()
    measurements = [r for r in repo.measurements(end) if r['day'] >= start.isoformat()]
    data = series(repo, end)
    rows = calendar(repo, today)
    strength = repo.rows('''SELECT l.exercise, s.day, MAX(l.weight) AS weight
        FROM set_logs l JOIN workout_sessions s ON s.id=l.session_id
        WHERE s.day BETWEEN ? AND ? AND s.status IN ('complete','partial') AND l.form=1 AND l.weight>0
        GROUP BY l.exercise,s.day ORDER BY s.day''', (start.isoformat(), end.isoformat()))
    lift_history = {}
    for row in strength:
        if 'assisted' not in row['exercise'].lower():
            lift_history.setdefault(row['exercise'], []).append(row['weight'])
    improved = sorted(((name, max(weights) - weights[0]) for name, weights in lift_history.items()
                       if max(weights) > weights[0]), key=lambda item: item[1], reverse=True)
    reference = MILESTONES[day] if targets(profile)['eligible'] else None
    return {'day': day, 'end': end, 'reference': reference, 'changes': changes(profile, measurements),
            'adherence': adherence(rows, end), 'strength': improved,
            'weekly_weight': data['average'][-1][1] if data['average'] else None,
            'sleep': sum(v for _, v in data['sleep']) / len(data['sleep']) if data['sleep'] else None,
            'recovery': tuple(sum(1 for _, value in data['recovery'] if value == level) for level in (3, 2, 1))}
