from datetime import date, timedelta

from app.catalog import EXERCISES
from app.screens.base import Page
from app.services.dates import challenge_day
from app.services.progress_service import calendar, plans
from app.widgets.common import Movement, row

TONES = {'Completed': 'success', 'Scheduled recovery': 'blue', 'Partially completed': 'accent',
         'Upcoming': 'muted', 'Missed': 'muted', 'Today': 'text'}


def calendar_page(app, selected=None):
    today = app.today()
    start = app.repo.start()
    index = challenge_day(start, today)
    week = min(8, max(0, (index - 1) // 7)) if selected is None else selected
    p = Page(app, 'Workout plan', 'Browse your 60-day schedule and past sessions.')
    navigation = p.card(f'Week {week + 1} of 9')
    p.text(navigation, f'{start + timedelta(days=week * 7):%d %b} – {start + timedelta(days=min(59, week * 7 + 6)):%d %b}', 15, 'muted')
    buttons = []
    if week:
        buttons.append(p.button(None, 'Previous', lambda: app.show('plan', week - 1), icon='chevron-left'))
    if week < 8:
        buttons.append(p.button(None, 'Next', lambda: app.show('plan', week + 1), icon='chevron-right'))
    navigation.add_widget(row(*buttons, height=48))
    p.button(navigation, 'Exercise library', lambda: app.show('library'), icon='book-open-variant')
    for entry in calendar(app.repo, today)[week * 7:week * 7 + 7]:
        panel = p.card()
        day = entry['date']
        p.text(panel, f"DAY {entry['day']:02d}  ·  {day:%a, %d %b}", 12, 'muted', True)
        p.text(panel, f"{entry['morning']}  /  {entry['evening']}", 18, bold=True)
        p.text(panel, f"{entry['phase']} · {entry['status']}", 14, TONES[entry['status']])
        p.text(panel, f"Recovery · {entry['recovery']}", 13, 'muted')
        p.button(panel, 'View day', lambda day=day: app.show('day_plan', day), icon='calendar-outline')
    return p


def day_plan(app, day):
    today = app.today()
    am, pm = plans(app.repo, day, today)
    week = (am['day'] - 1) // 7
    p = Page(app, f"Day {am['day']:02d} · {day:%A}", f"{day:%d %b %Y} · {am['phase']['name']}",
             back=('Back to Plan', lambda: app.show('plan', week)))
    for plan in (am, pm):
        slot = plan['slot']
        session = app.repo.session(day=day, slot=slot)
        if session:
            plan = session['plan']
        part = p.card(f"{slot.title()} · {plan['title']}")
        p.text(part, plan['phase']['objective'], 14, 'muted')
        p.text(part, plan['recovery']['reason'], 14, 'muted')
        p.text(part, f"About {plan['minutes']} min · {plan['intensity']}" + (' · Optional' if plan['optional'] else ''), 14, 'accent')
        p.text(part, f"Session · {session['status'].title()}" if session else
               ('Rest' if not plan['items'] else 'Ready to log' if day == today else 'Planned'), 14, 'muted')
        if day == today and plan['items'] and (not session or session['status'] == 'active'):
            p.button(part, 'Resume workout' if session else f'Start {slot} workout', lambda plan=plan: app.start_workout(plan),
                     'primary', 'play')
        return_to = ('day_plan', day)
        if slot == 'morning':
            items = plan['items']
            i = 0
            while i < len(items):
                item = items[i]
                if item['name'] == 'Controlled fast running':
                    rounds = 0
                    while i + 1 < len(items) and items[i]['name'] == 'Controlled fast running' and items[i + 1]['name'] == 'Slow jog or walk':
                        rounds += 1
                        i += 2
                    if rounds:
                        p.text(part, f'{rounds} rounds · 30 s controlled running / 90 s easy jog or walk', 14)
                        continue
                i += 1
                p.button(part, f"{item['seconds'] / 60:g} min · {item['name']}",
                         lambda name=item['name']: app.show('exercise', (name, return_to)), height=42)
        else:
            for item in plan['items']:
                duration = f"{item['target']} s" + (' per side' if item['sides'] == 2 else '') if item['seconds'] else f"{item['target']} {item['unit']}"
                suffix = f" · {item['suggested_weight']:g} kg" if item['suggested_weight'] is not None else ''
                p.button(part, f"{item['name']} · {item['sets']} × {duration}{suffix}",
                         lambda name=item['name']: app.show('exercise', (name, return_to)), height=46)
                if item.get('original') != item['name']:
                    p.text(part, f"Alternative for {item['original']}", 12, 'muted')
    return p


def library_page(app):
    p = Page(app, 'Exercise library', 'Search the local library for movement cues and equipment alternatives.',
             back=('Back to Plan', lambda: app.show('plan')))
    panel = p.card()
    search = p.field(panel, 'Search exercises', placeholder='Try squat, cable or cardio')
    results = p.card()
    def update(*_):
        results.clear_widgets()
        query = search.text.strip().casefold()
        items = [e for e in EXERCISES.values() if query in (e.name + ' ' + e.primary + ' ' + e.category
                                                            + ' ' + ' '.join(e.equipment)).casefold()]
        if not items:
            p.text(results, 'No matches', 15, 'muted')
        for e in sorted(items, key=lambda exercise: exercise.name):
            p.button(results, e.name, lambda name=e.name: app.show('exercise', (name, ('library', None))), height=42)
    search.bind(text=update)
    update()
    return p


def exercise_page(app, info):
    name, (route, args) = info
    e = EXERCISES[name]
    p = Page(app, e.name, f'{e.category.title()} · {e.primary}', back=('Back', lambda: app.show(route, args)))
    part = p.card()
    part.add_widget(Movement(e.motion, p.colors))
    p.text(part, 'Movement pattern', 12, 'muted')
    p.text(part, f"Equipment · {', '.join(e.equipment) if e.equipment else 'No gym equipment'}", 14)
    p.text(part, f'Secondary muscles · {e.secondary}', 14, 'muted')
    if e.sets > 1:
        reps = f'{e.low}–{e.high}' if e.high > e.low else str(e.low)
        p.text(part, f'Baseline · {e.sets} × {reps} {e.unit} · {e.rest} s rest', 14, 'accent')
    for heading, message in (('How to move', e.instructions), ('Breathing', e.breathing),
                             ('Common mistakes', e.mistakes), ('Safety', e.safety),
                             ('Beginner option', e.beginner), ('Equipment alternative', e.alternative)):
        card = p.card(heading)
        p.text(card, message, 15, 'muted')
        if heading in ('Beginner option', 'Equipment alternative') and message in EXERCISES and message != name:
            p.button(card, 'View alternative', lambda name=message: app.show('exercise', (name, (route, args))), height=42)
    return p
