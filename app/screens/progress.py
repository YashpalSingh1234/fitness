from datetime import timedelta
from io import BytesIO

from kivy.core.image import Image as CoreImage
from kivy.metrics import dp
from kivy.uix.image import Image

from app.config import MEASUREMENTS
from app.screens.base import Page
from app.services.dates import challenge_day
from app.services.progress_service import MILESTONES, adherence, calendar, changes, milestone, series
from app.services.validation import iso_day, number
from app.widgets.common import Trend, row

PHOTO_DAYS = (1, 15, 30, 45, 60)
POSES = ('Front', 'Side', 'Back')


def trend(p, title, groups, unit='', description=None):
    pane = p.card(title)
    populated = [(tone, name, data) for tone, name, data in groups if data]
    if not populated:
        p.text(pane, 'Log an entry to start this chart.', 14, 'muted')
        return
    pane.add_widget(Trend(p.colors, [(tone, data) for tone, _, data in populated]))
    times = [day for _, _, group in populated for day, _ in group]
    p.text(pane, f'{min(times):%d %b} – {max(times):%d %b}', 12, 'muted')
    for tone, name, data in populated:
        p.text(pane, f'{name} · {data[-1][1]:.1f}{unit}', 13, tone, True)
    if description:
        p.text(pane, description, 13, 'muted')


def progress_page(app, exercise=None):
    today = app.today()
    p = Page(app, 'Progress', 'Measure weekly under similar conditions.')
    part = p.card('Log your progress')
    p.button(part, 'Body measurements', lambda: app.show('measure', 'progress'), 'primary', 'tape-measure')
    part.add_widget(row(p.button(None, 'Log a run', lambda: app.show('run_log'), icon='run'),
                        p.button(None, 'Photos', lambda: app.show('photos'), icon='image-outline'), height=48))
    reports = p.card('Transformation reports')
    index = challenge_day(app.repo.start(), today)
    rows = calendar(app.repo, today)
    done, total = adherence(rows, today - timedelta(days=1))
    first = any(r['completed_sessions'] for r in rows)
    first_week = any(all(r['followed'] for r in week if not r['rest']) and
                     any(r['completed_sessions'] for r in week) and week[-1]['date'] <= today
                     for week in (rows[i:i + 7] for i in range(0, 56, 7)))
    earned = (['First workout'] if first else []) + (['First successful week'] if first_week else [])
    for day in MILESTONES:
        if day <= index:
            p.button(reports, f'Day {day} report', lambda day=day: app.show('report', day), icon='chart-timeline-variant')
        else:
            p.text(reports, f'Day {day} report · {(app.repo.start() + timedelta(days=day - 1)):%d %b}', 14, 'muted')
    if earned:
        p.text(reports, 'Milestones · ' + ' · '.join(earned), 14, 'success')
    if total:
        p.text(reports, f'Plan adherence · {done}/{total} days', 14, 'muted')
    strength_names = [r['exercise'] for r in app.repo.rows("""SELECT DISTINCT l.exercise FROM set_logs l
        JOIN workout_sessions s ON s.id=l.session_id WHERE l.weight>0 AND l.form=1
        AND s.status IN ('complete','partial') ORDER BY l.exercise""") if 'assisted' not in r['exercise'].lower()]
    selected = exercise if exercise in strength_names else (strength_names[0] if strength_names else None)
    data = series(app.repo, today, selected)
    trend(p, 'Body weight', [('accent', 'Weight', data['weight']), ('blue', '7-day average', data['average'])], ' kg')
    trend(p, 'Waist', [('accent', 'Waist', data['waist'])], ' cm')
    trend(p, 'Thighs', [('accent', 'Left', data['left_thigh']), ('blue', 'Right', data['right_thigh'])], ' cm')
    for key in ('chest', 'hip', 'arm'):
        if data[key]:
            trend(p, MEASUREMENTS[key], [('accent', MEASUREMENTS[key], data[key])], ' cm')
    trend(p, 'Running distance', [('accent', 'Distance', data['run'])], ' km')
    trend(p, 'Running duration', [('accent', 'Duration', data['run_time'])], ' min')
    trend(p, 'Workout duration', [('accent', 'Duration', data['duration'])], ' min')
    trend(p, 'Workout consistency', [('success', 'Plan adherence', data['adherence'])], '%')
    trend(p, 'Sleep', [('blue', 'Sleep duration', data['sleep'])], ' h')
    trend(p, 'Recovery trend', [('success', 'Readiness score', data['recovery'])],
          description='1 = Red · 2 = Yellow · 3 = Green')
    if strength_names:
        select = p.card('Choose a lift')
        option = p.choice(select, 'Lift', strength_names, selected)
        def update(*_):
            app.show('progress', option.text, animate=False, preserve=True)
        option.bind(text=update)
    trend(p, 'Strength progression', [('accent', selected or 'Load', data['strength'])], ' kg')
    records = p.card('Strength personal records')
    prs = app.repo.rows('SELECT * FROM personal_records ORDER BY day DESC,exercise')
    if not prs:
        p.text(records, 'Log a controlled weighted set to establish a record.', 14, 'muted')
    for entry in prs:
        p.text(records, f"{entry['exercise']} · {entry['weight']:g} kg × {entry['reps']} · {entry['day']}", 14)
    return p


def measurement_page(app, parent='progress'):
    p = Page(app, 'Body measurements', 'Enter only the values you measured today.',
             back=('Back', lambda: app.show(parent)))
    day = app.today()
    last = next((r for r in reversed(app.repo.measurements(day)) if r['day'] == day.isoformat()), {})
    part = p.card(f'{day:%d %B %Y}')
    fields = {name: p.field(part, f"{title} · {'kg' if name == 'weight' else 'cm'}", last.get(name), numeric=True)
              for name, title in MEASUREMENTS.items()}
    def save():
        values = {}
        for name, field in fields.items():
            value = number(field.text, MEASUREMENTS[name], 25 if name == 'weight' else 1, 500 if name == 'weight' else 350, optional=True)
            if value is not None:
                values[name] = value
        if not values:
            raise ValueError('Enter at least one measurement.')
        app.repo.save_measurement(day, values)
        app.show(parent)
        app.message('Measurements saved.')
    p.button(part, 'Save measurements', save, 'primary', 'check')
    return p


def running_page(app):
    p = Page(app, 'Log a run', 'Add a run recorded outside the guided workout timer.',
             back=('Back to Progress', lambda: app.show('progress')))
    part = p.card()
    duration = p.field(part, 'Running time · minutes', numeric=True)
    distance = p.field(part, 'Distance · kilometers', numeric=True)
    def save():
        app.repo.log_run(app.today(), duration.text, distance.text)
        app.show('progress')
        app.message('Run logged.')
    p.button(part, 'Save run', save, 'primary', 'check')
    return p


def report_page(app, day):
    data = milestone(app.repo, day, app.today())
    if not data:
        return Page(app, 'Report locked', back=('Back to Progress', lambda: app.show('progress')))
    p = Page(app, f'Day {day} report', f"{data['end']:%d %B %Y}", back=('Back to Progress', lambda: app.show('progress')))
    pane = p.card('Body measurements')
    for key, name in MEASUREMENTS.items():
        value, change = data['changes'][key]
        unit = 'kg' if key == 'weight' else 'cm'
        if value:
            p.text(pane, f'{name} · {value:g} {unit} ({change:+.1f} {unit})', 15)
    if data['weekly_weight'] is not None:
        p.text(pane, f"Latest 7-day average · {data['weekly_weight']:.1f} kg", 14, 'muted')
    if data['reference']:
        p.text(pane, f"Approximate reference loss · {data['reference']}. Your trend can vary.", 14, 'muted')
    p.text(pane, 'When the scale moves slowly, review weekly trends, measurements, sleep, and training consistency together.', 14, 'muted')
    part = p.card('Training and recovery')
    completed, total = data['adherence']
    p.text(part, f'Plan adherence · {completed} of {total} tracked days', 15)
    p.text(part, 'Average sleep · ' + (f"{data['sleep']:.1f} h" if data['sleep'] is not None else 'No logs yet'), 15)
    green, yellow, red = data['recovery']
    p.text(part, f'Recovery check-ins · {green} Green / {yellow} Yellow / {red} Red', 14, 'muted')
    strength = p.card('Strength improvements')
    if not data['strength']:
        p.text(strength, 'Compare logged loads across multiple sessions to see gains.', 14, 'muted')
    for name, change in data['strength']:
        p.text(strength, f'{name} · +{change:g} kg', 15)
    return p


def _photo_widget(entry, height=228):
    texture = CoreImage(BytesIO(entry['image']), ext='jpg').texture
    return Image(texture=texture, size_hint_y=None, height=dp(height), fit_mode='contain')


def photos_page(app, chosen=None):
    day, pose = chosen or (1, 'Front')
    p = Page(app, 'Progress photos', 'These photos are stored privately on this device.',
             back=('Back to Progress', lambda: app.show('progress')))
    select = p.card('Milestone and pose')
    photo_day = p.choice(select, 'Milestone', [str(d) for d in PHOTO_DAYS], day)
    selected_pose = p.choice(select, 'Pose', POSES, pose)
    def update(*_):
        app.show('photos', (int(photo_day.text), selected_pose.text), animate=False)
    photo_day.bind(text=update)
    selected_pose.bind(text=update)
    photo = app.repo.one('SELECT * FROM progress_photos WHERE milestone=? AND pose=?', (day, pose))
    pane = p.card(f'Day {day} · {pose}')
    if photo:
        pane.add_widget(_photo_widget(photo))
        p.text(pane, f"Imported {photo['day']}", 13, 'muted')
        def delete():
            with app.repo.db:
                app.repo.db.execute('DELETE FROM progress_photos WHERE id=?', (photo['id'],))
            app.show('photos', (day, pose), animate=False)
        p.button(pane, 'Remove photo', lambda: app.confirm('Remove photo?', 'This removes the private copy from the gallery.', delete),
                 'danger', 'trash-can-outline')
    else:
        p.text(pane, 'No photo for this milestone and pose.', 14, 'muted')
    p.button(pane, 'Replace photo' if photo else 'Import photo', lambda: app.import_photo(day, pose), 'primary', 'image-plus')
    p.button(pane, 'Compare before and after', lambda: app.show('compare', (1, day if day != 1 else 60, pose)), icon='compare')
    return p


def compare_page(app, args):
    first, last, pose = args
    p = Page(app, 'Photo comparison', back=('Back to Photos', lambda: app.show('photos', (last, pose))))
    selector = p.card()
    before = p.choice(selector, 'Before', [str(d) for d in PHOTO_DAYS], first)
    after = p.choice(selector, 'After', [str(d) for d in PHOTO_DAYS], last)
    angle = p.choice(selector, 'Pose', POSES, pose)
    def update(*_):
        app.show('compare', (int(before.text), int(after.text), angle.text), animate=False)
    for control in (before, after, angle):
        control.bind(text=update)
    pictures = []
    for day in (first, last):
        from app.widgets.common import card
        section = card(p.colors, padding=8)
        p.text(section, f'Day {day}', 16, bold=True, align='center')
        entry = app.repo.one('SELECT image FROM progress_photos WHERE milestone=? AND pose=?', (day, pose))
        if entry:
            section.add_widget(_photo_widget(entry, 240))
        else:
            p.text(section, 'No photo', 14, 'muted', align='center')
        pictures.append(section)
    p.body.add_widget(row(*pictures, height=278))
    return p
