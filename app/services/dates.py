from datetime import date, datetime, timedelta

from app.config import LENGTH


def local_day(instant=None, zone=None):
    if instant is None:
        return datetime.now(zone).date()
    if instant.tzinfo is None:
        raise ValueError('A timestamp must include its time zone.')
    return instant.astimezone(zone).date()


def challenge_day(start, day):
    return (day - start).days + 1


def calendar_days(start):
    return [start + timedelta(days=offset) for offset in range(LENGTH)]


def as_date(value):
    return value if isinstance(value, date) else date.fromisoformat(value)
