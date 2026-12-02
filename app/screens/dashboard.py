from datetime import timedelta

from app.config import QUOTES
from app.screens.base import Page
from app.services.dates import challenge_day
from app.services.progress_service import adherence, calendar, changes, daily, plans
from app.services.recommendation_engine import recommend
from app.services.validation import number
from app.widgets.common import Meter, Ring, icon, row, label, column

RECOVERY_TONES = {'Green': 'success', 'Yellow': 'accent', 'Red': 'red'}


def session_card(page, plan, session, symbol, time):
    if session:
        plan = session['plan']
    color = page.colors
    slot = plan['slot']
    panel = page.card()
    graphic = icon(symbol, color['accent'], 23)
    graphic.size_hint = (None, 1)
    graphic.width = 32
    title = label(('MORNING CARDIO' if slot == 'morning' else 'EVENING GYM') + f'  ·  {time}',
                  color['muted'], 12, bold=True, fixed=26)
    panel.add_widget(row(graphic, title, height=28, spacing=3))
    page.text(panel, plan['title'], 21, bold=True)
    status = session['status'] if session else None
    if status in ('complete', 'recovery', 'partial'):
        page.text(panel, {'complete': 'Session complete', 'recovery': 'Recovery logged', 'partial': 'Partial session logged'}[status],
                  14, 'success' if status != 'partial' else 'accent')
        panel.add_widget(Meter(1 if status != 'partial' else page.app.workout.progress(session),
                               color, 'success' if status != 'partial' else 'accent'))
    elif plan['items']:
        note = f"About {plan['minutes']} min · {plan['intensity']}"
        if plan['optional']:
            note += ' · Optional'
        page.text(panel, note, 14, 'muted')
        value = page.app.workout.progress(session) if status == 'active' else 0
        panel.add_widget(Meter(value, color))
        title = ('Resume workout' if status == 'active' else 'Start optional recovery' if plan['optional']
                 else 'Start Morning Workout' if slot == 'morning' else 'Start Evening Workout')
        page.button(panel, title, lambda: page.app.start_workout(plan), 'primary' if slot == 'morning' else 'secondary', 'play')
    else:
        page.text(panel, 'Rest is part of the plan today.', 14, 'blue')


def dashboard(app):
    today = app.today()
    profile, start = app.repo.profile(), app.repo.start()
    index = challenge_day(start, today)
    dated = f'{today:%A, %d %B}'
    p = Page(app, None)
    hero = p.card()
    intro = column(spacing=6)
    p.text(intro, dated.upper(), 12, 'muted', True)
    headline = (f'Day {index:02d} / 60' if 1 <= index <= 60 else 'Challenge complete' if index > 60 else 'Ready to start')
    p.text(intro, headline, 27, bold=True)
    if profile.get('name'):
        p.text(intro, f"Hi, {profile['name']}", 14, 'muted')
    fraction = max(0, min(60, index)) / 60
    hero.add_widget(row(intro, Ring(fraction, p.colors), height=114, spacing=6))
    am, pm = plans(app.repo, today, today)
    if index == 60:
        p.button(hero, 'View Day 60 report', lambda: app.show('report', 60), 'primary', 'chart-timeline-variant')
    if am:
        p.text(hero, f"{am['phase']['name']} · {60 - index} days remaining after today", 14, 'accent', True)
    elif index < 1:
        p.text(hero, f'Your challenge starts {start:%d %b %Y}.', 14, 'accent', True)
    else:
        p.button(hero, 'View Day 60 report', lambda: app.show('report', 60), 'primary', 'chart-timeline-variant')
    motivation = QUOTES[(max(index, 1) - 1) % len(QUOTES)]
    p.text(hero, motivation, 14, 'muted')

    active = app.repo.session()
    if active and active['day'] != today.isoformat():
        saved = p.card('Unfinished workout')
        p.text(saved, f"{active['plan']['title']} · {active['day']}", 14, 'muted')
        p.button(saved, 'Open saved workout', lambda: app.show('active'), 'primary', 'play')
    if am:
        current = app.repo.check(today)
        state = recommend(current, *app.repo.recent_load(today))
        if am['recovery']['level'] == 'Red' and state.level != 'Red':
            state = type(state)(**am['recovery'])
        if state.urgent:
            safety = p.card('Stop exercising')
            p.text(safety, state.reason, 15, 'red', True)
        session_card(p, am, app.repo.session(day=today, slot='morning'), 'run', profile.get('morning_time', '07:00'))
        session_card(p, pm, app.repo.session(day=today, slot='evening'), 'dumbbell', profile.get('evening_time', '18:00'))
        recovery = p.card('Recovery')
        p.text(recovery, f'{state.level} · ' + {'Green': 'Ready', 'Yellow': 'Reduced workload', 'Red': 'Rest'}[state.level],
               16, RECOVERY_TONES[state.level], True)
        p.text(recovery, state.reason, 14, 'muted')
        p.button(recovery, 'Recovery Check-In', lambda: app.show('recovery'), icon='heart-pulse')
        if am['optional'] and not app.repo.daily_log(today).get('recovery_done'):
            def record():
                app.repo.log_recovery(today)
                app.show('today', animate=False)
                app.message('Recovery logged as plan adherence.')
            p.button(recovery, 'Mark recovery complete', record, icon='check-circle-outline')

    target = daily(app.repo, today, today)
    day_log = app.repo.daily_log(today)
    values = p.card('Daily targets')
    if am:
        am_status = app.repo.session(day=today, slot='morning')
        pm_status = app.repo.session(day=today, slot='evening')
        done = sum(bool(s and s['status'] == 'complete') for s in (am_status, pm_status))
        count = int(target['morning']) + int(target['evening'])
        if count:
            p.text(values, f'{min(done, count)}/{count} scheduled sessions' + (' · Abs scheduled' if target['abs'] else ''), 14, 'muted')
            values.add_widget(Meter(done / count, p.colors, 'success'))
        else:
            p.text(values, 'Recovery day · No required workouts', 14, 'blue')
    steps = day_log.get('steps') or 0
    p.text(values, f'Steps  ·  {steps:,}' + (f" / {target['steps']:,}" if target['steps'] else ' · Optional today'), 15, bold=True)
    if target['steps']:
        values.add_widget(Meter(steps / target['steps'], p.colors))
    p.button(values, 'Log steps', lambda: app.show('steps'), icon='shoe-print')
    p.text(values, 'Sleep · 7–9 h' if target['sleep'] else 'Sleep · Log your rest', 15)
    p.text(values, f"Calories · {target['calories']:,} kcal estimated" if target['calories'] else 'Calories · Log meals to track intake', 14, 'muted')
    if target['protein']:
        p.text(values, f"Protein · {target['protein'][0]}–{target['protein'][1]} g", 14, 'muted')
    water = app.repo.water(today)
    p.text(values, f"Water · {water:,}" + (f" / {target['water']:,} mL" if target['water'] else ' mL logged'), 14, 'muted')
    if target['water']:
        values.add_widget(Meter(water / target['water'], p.colors, 'blue'))
    values.add_widget(row(p.button(None, 'Log Meals', lambda: app.show('log_meal'), icon='silverware-fork-knife'),
                          p.button(None, 'Log Water', lambda: app.show('water', 'today'), icon='water-outline'), height=48))

    measures = p.card('Your progress')
    tracked = [r for r in app.repo.measurements(today) if r['day'] >= start.isoformat()]
    diffs = changes(profile, tracked)
    def fmt(key, title, unit):
        value, change = diffs[key]
        return f'{title} · ' + (f'{value:g} {unit}  ({change:+.1f} {unit})' if value is not None else 'Add a measurement')
    p.text(measures, fmt('weight', 'Current weight', 'kg'), 16, bold=True)
    for key, name in (('waist', 'Waist'), ('left_thigh', 'Left thigh'), ('right_thigh', 'Right thigh')):
        p.text(measures, fmt(key, name, 'cm'), 14, 'muted')
    history = calendar(app.repo, today)
    through = today if any(r['date'] == today and r['followed'] for r in history) else today - timedelta(days=1)
    wins, total = adherence(history, through)
    p.text(measures, f'Workout consistency · {wins}/{total} plan days' if total else 'Workout consistency · Starts with your first logged day', 14, 'muted')
    p.button(measures, 'Log Body Measurements', lambda: app.show('measure', 'today'), icon='tape-measure')
    return p


def steps_page(app):
    p = Page(app, 'Log steps', back=('Back to Today', lambda: app.show('today')))
    log = p.card()
    value = p.field(log, 'Total steps today', app.repo.daily_log(app.today()).get('steps'), numeric=True)
    def save():
        app.repo.log_steps(app.today(), value.text)
        app.show('today')
    p.button(log, 'Save steps', save, 'primary', 'check')
    return p

