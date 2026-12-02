"""Platform-independent reminder schedule handed off to the Android AlarmManager."""
from app.config import REMINDERS
from app.services.dates import calendar_days


def reminder_rules(repo):
    start = repo.start()
    if not start:
        return {}
    red_days = {r['day'] for r in repo.rows("SELECT day FROM recovery_logs WHERE level='Red'")}
    profile = repo.profile()
    limited = profile.get('limitations') and not profile.get('limitations_reviewed')
    rules = {}
    for row in repo.rows('SELECT * FROM reminders WHERE enabled=1'):
        kind = row['kind']
        days = []
        for i, day in enumerate(calendar_days(start)):
            key = day.isoformat()
            if kind in ('morning', 'evening') and (day.weekday() == 6 or key in red_days or limited):
                continue
            if kind == 'measurement' and i % 7:
                continue
            days.append(key)
        rules[kind] = {'title': REMINDERS[kind][0], 'time': row['time'], 'days': days}
    return rules
