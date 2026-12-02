from datetime import date, datetime
from math import isfinite


def number(value, label, low, high, *, optional=False, integer=False):
    if value is None or str(value).strip() == '':
        if optional:
            return None
        raise ValueError(f'Enter {label.lower()}.')
    try:
        parsed = float(value)
    except (ValueError, TypeError, OverflowError):
        raise ValueError(f'Enter a number for {label.lower()}.') from None
    if not isfinite(parsed) or not low <= parsed <= high or (integer and not parsed.is_integer()):
        raise ValueError(f'{label} must be {"a whole number " if integer else ""}between {low} and {high}.')
    return int(parsed) if integer else parsed


def iso_day(value):
    try:
        parsed = date.fromisoformat(str(value))
        if parsed.isoformat() != value:
            raise ValueError
        return parsed
    except (TypeError, ValueError):
        raise ValueError('Enter a date as YYYY-MM-DD.') from None


def clock_time(value):
    try:
        parsed = datetime.strptime(value, '%H:%M')
        return parsed.strftime('%H:%M')
    except (TypeError, ValueError):
        raise ValueError('Enter a time as HH:MM using the 24-hour clock.') from None
