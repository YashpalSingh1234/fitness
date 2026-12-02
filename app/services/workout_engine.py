"""Calendar projection and recovery-aware workout construction."""
from dataclasses import asdict, replace
from math import ceil

from app.catalog import EVENING, EXERCISES, MORNING, PHASES
from app.services.dates import challenge_day
from app.services.progressive_overload import next_target
from app.services.recommendation_engine import Recovery


def phase_for(day):
    return next((phase for phase in PHASES if phase.first <= day <= phase.last), None)


def baseline(start, day):
    phase = phase_for(challenge_day(start, day))
    if phase is None:
        return None
    i = day.weekday()
    return phase, MORNING[i][0], EVENING[i][0]


def available(exercise, equipment):
    if exercise.name == 'Pull-ups or assisted pull-ups' and 'Assisted station' in equipment:
        return True
    return set(exercise.equipment).issubset(equipment)


def substitute(name, equipment, beginner=False):
    original = EXERCISES[name]
    first = EXERCISES.get(original.beginner, original) if beginner else original
    if available(first, equipment):
        return first
    current, seen = first, set()
    while current.name not in seen:
        seen.add(current.name)
        next_exercise = EXERCISES.get(current.alternative)
        if next_exercise is None:
            break
        if available(next_exercise, equipment):
            return next_exercise
        current = next_exercise
    return EXERCISES['Brisk walking' if original.category == 'cardio' else (
        'Dead bug' if original.category == 'core' else 'Prone W raise'
    )]


def cardio_blocks(weekday, phase, recovery, capacity, check=None):
    if weekday == 6 or recovery.level == 'Red':
        return [] if recovery.urgent else MORNING[6][1]
    title, blocks = MORNING[weekday]
    minutes = min(sum(seconds for _, seconds in blocks) // 60, phase.cardio_cap)
    easy = recovery.level != 'Green' or capacity == 'Walking only'
    if recovery.level == 'Yellow':
        minutes = min(minutes, 30)
    if weekday == 3:
        rounds = phase.intervals
        if capacity == 'Run/walk under 15 min':
            rounds = min(rounds, 4)
        if (check or {}).get('soreness', 0) >= 2:
            rounds = min(rounds, 3)
        if rounds and not easy:
            return [('Warm-up walking', 600), *blocks[1:1 + rounds * 2], ('Cool-down walking', 600)]
        easy = True
    if easy or phase.intervals == 0 or weekday in (0, 4) and capacity == 'Run/walk under 15 min':
        name = 'Comfortable walking' if easy else 'Easy run/walk'
        if weekday in (1, 2, 5):
            name = 'Comfortable walking' if recovery.level == 'Yellow' else blocks[1][0]
            if capacity == 'Walking only' and weekday == 1:
                name = 'Brisk walking'
        return [('Warm-up walking', 300), (name, max(5, minutes - 10) * 60), ('Cool-down walking', 300)]
    if weekday in (0, 4):
        if minutes < 55:
            return [('Warm-up walking', 300), ('Moderate running', (minutes - 15) * 60),
                    ('Brisk walking', 300), ('Cool-down walking', 300)]
        middle = [('Jumping jacks', 60), ('Skipping', 100), ('High knees', 40)] * 3
        return [*blocks[:2], *middle, *blocks[-2:]]
    return [blocks[0], (blocks[1][0], (minutes - 10) * 60), blocks[-1]]


def strength_item(exercise, phase, recovery, profile, history=(), *, fresh=False):
    factor = phase.volume * (.75 if recovery.level == 'Yellow' else 1)
    sets = max(1, int(exercise.sets * factor + .5))
    if phase.first == 1:
        sets = min(2, sets)
    if phase.first >= 57:
        sets = min(2, sets)
    reserve = max(phase.reserve, 4 if recovery.level != 'Green' else 0)
    weight, reps = next_target(exercise, history, working_sets=sets, ready=recovery.level == 'Green',
                               allow_increase=phase.overload and fresh,
                               reserve=reserve, increment=profile.get('weight_increment') or 0)
    if weight and (phase.first in (1, 29, 57) or not fresh):
        weight = None
    timed = exercise.unit == 'seconds'
    if timed and phase.volume < 1:
        reps = max(10, round(reps * phase.volume))
    return {'name': exercise.name, 'sets': sets, 'target': reps, 'suggested_weight': weight,
            'seconds': reps if timed else 0, 'rest': exercise.rest + (30 if recovery.level == 'Yellow' else 0),
            'reserve': reserve, 'previous': list(history), 'unit': exercise.unit,
            'sides': 2 if exercise.name == 'Side plank' else 1}


def build_plan(start, day, slot, profile, recovery=None, check=None, history=None):
    base = baseline(start, day)
    if base is None or slot not in ('morning', 'evening'):
        return None
    phase, am, pm = base
    weekday = day.weekday()
    recovery = recovery or Recovery('Green', 'Calendar preview. Check in on the day for adjustments.')
    limited = profile.get('limitations') and not profile.get('limitations_reviewed')
    if limited and recovery.level != 'Red':
        recovery = Recovery('Red', 'Review your exercise limitations in Profile before starting training.')
    equipment = set(profile.get('equipment') or [])
    returning_after_break = (profile.get('break_weeks') or 0) >= 8
    beginner = profile.get('experience') == 'Beginner' and phase.first <= 8
    if phase.first == 1 and returning_after_break:
        phase = replace(phase, cardio_cap=25, volume=.50, reserve=4)
    items = []
    scheduled_title = am if slot == 'morning' else pm
    title = scheduled_title
    if slot == 'morning':
        for name, seconds in cardio_blocks(weekday, phase, recovery, profile.get('capacity', 'Walking only'), check):
            exercise = substitute(name, equipment)
            items.append({'name': exercise.name, 'sets': 1, 'target': seconds, 'seconds': seconds,
                          'rest': 30 if name in ('Jumping jacks', 'Skipping', 'High knees') else 0,
                          'unit': 'seconds', 'sides': 1})
        if weekday != 6 and len(items) == 3 and recovery.level != 'Red':
            title = items[1]['name'].replace('Incline treadmill walking', 'Incline walking')
    else:
        if recovery.level != 'Red':
            for name in EVENING[weekday][1]:
                exercise = substitute(name, equipment, beginner)
                previous, fresh = (history(exercise.name) if history else ((), False))
                item = strength_item(exercise, phase, recovery, profile, previous, fresh=fresh)
                item['original'] = name
                items.append(item)
    optional = weekday == 6 or recovery.level == 'Red'
    if recovery.level == 'Red':
        title = 'Recovery' if slot == 'morning' else 'Complete rest'
    seconds = sum(item['sets'] * ((item['seconds'] or (35 if slot == 'evening' else 0)) * item['sides']
                                  + item['rest'] + (15 if slot == 'evening' else 0)) for item in items)
    if slot == 'evening' and items:
        seconds += 300
    intensity = ('Recovery' if optional else 'Easy' if recovery.level == 'Yellow' or phase.intervals == 0
                 else 'Controlled intervals' if any(i['name'] == 'Controlled fast running' for i in items)
                 else 'Moderate') if slot == 'morning' else ('Rest' if optional else f'{phase.reserve if recovery.level == "Green" else 4} reps in reserve')
    return {'slot': slot, 'title': title, 'scheduled_title': scheduled_title, 'date': day.isoformat(), 'day': challenge_day(start, day),
            'phase': asdict(phase), 'recovery': asdict(recovery), 'items': items, 'optional': optional,
            'minutes': ceil(seconds / 60), 'intensity': intensity}


def step_target(day, capacity):
    start = {'Walking only': 5500, 'Run/walk under 15 min': 6500, '15–30 min running': 7500,
             'Over 30 min running': 8000}.get(capacity, 5500)
    return min(10000, start + 350 * ((max(1, min(day, 60)) - 1) // 7))
