"""Serializable elapsed-time primitives. UI clock callbacks only refresh the display."""
from math import ceil


def new(now):
    return {'since': now, 'accumulated': 0.0}


def elapsed(timer, now):
    since = timer['since']
    return timer['accumulated'] + (max(0, now - since) if since is not None else 0)


def pause(timer, now):
    timer.update(accumulated=elapsed(timer, now), since=None)


def resume(timer, now):
    if timer['since'] is None:
        timer['since'] = now


def remaining(timer, duration, now):
    return max(0, ceil(duration - elapsed(timer, now)))


def clock(seconds):
    minutes, seconds = divmod(max(0, int(seconds)), 60)
    return f'{minutes:02d}:{seconds:02d}'
