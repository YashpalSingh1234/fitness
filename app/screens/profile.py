from datetime import timedelta

from app.config import EQUIPMENT, REMINDERS
from app.screens.base import Page
from app.services.nutrition_service import ACTIVITY
from app.services.validation import clock_time, iso_day, number
from app.widgets.common import checkline, row

EXPERIENCE = ('Beginner', 'Returning', 'Experienced')
CAPACITY = ('Walking only', 'Run/walk under 15 min', '15–30 min running', 'Over 30 min running')
FORMULA = ('Skip calorie estimates', 'Female coefficient', 'Male coefficient')


def edit_profile(app, initial=False):
    title = 'Start your comeback' if initial else 'Edit profile'
    subtitle = 'Set your baseline for 60 days of training and recovery.' if initial else 'Update your preferences and challenge dates.'
    p = Page(app, title, subtitle, back=None if initial else ('Back to Profile', lambda: app.show('profile')))
    profile = app.repo.profile() or {}
    identity = p.card('Your baseline')
    name = p.field(identity, 'Name (optional)', profile.get('name'))
    age = p.field(identity, 'Age', profile.get('age'), numeric=True)
    height = p.field(identity, 'Height · cm', profile.get('height'), numeric=True)
    weight = p.field(identity, 'Starting weight · kg', profile.get('weight'), numeric=True)
    goal = p.field(identity, 'Target weight · kg (optional)', profile.get('target_weight'), numeric=True)
    measures = p.card('Measurements · cm (optional)')
    fields = {key: p.field(measures, text, profile.get(key), numeric=True) for key, text in
              (('waist', 'Waist'), ('left_thigh', 'Left thigh'), ('right_thigh', 'Right thigh'))}

    training = p.card('Training preferences')
    experience = p.choice(training, 'Fitness experience', EXPERIENCE, profile.get('experience'))
    capacity = p.choice(training, 'Current running capacity', CAPACITY, profile.get('capacity'))
    gap = p.field(training, 'Recent gym break · weeks', profile.get('break_weeks'), numeric=True)
    sleep = p.field(training, 'Average sleep · hours (optional)', profile.get('avg_sleep'), numeric=True)
    start = p.field(training, 'Challenge start · YYYY-MM-DD', str(app.repo.start() or app.today()))
    am = p.field(training, 'Morning workout time · HH:MM', profile.get('morning_time', '07:00'))
    pm = p.field(training, 'Evening workout time · HH:MM', profile.get('evening_time', '18:00'))
    increment = p.field(training, 'Smallest available weight increment · kg (optional)', profile.get('weight_increment'), numeric=True)
    inventory = p.card('Available equipment')
    p.text(inventory, 'Select what you can use. The workout adapts to the equipment you select.', 14, 'muted')
    equipment = {}
    for option in EQUIPMENT:
        component, equipment[option] = checkline(option, p.colors, option in profile.get('equipment', []))
        inventory.add_widget(component)

    recovery = p.card('Exercise limitations')
    limitations = p.field(recovery, 'Injuries or movements to avoid (optional)', profile.get('limitations'), multiline=True)
    check, reviewed = checkline('I’ve reviewed these limitations and can choose suitable exercises.', p.colors,
                                profile.get('limitations_reviewed'))
    recovery.add_widget(check)

    energy = p.card('Nutrition estimates (optional)')
    p.text(energy, 'The Mifflin–St Jeor equation needs a coefficient and activity level. You can log meals even with estimates off.', 14, 'muted')
    check, opt = checkline('Enable estimates for a healthy adult', p.colors, profile.get('nutrition_opt_in'))
    energy.add_widget(check)
    formula = p.choice(energy, 'Formula coefficient', FORMULA, profile.get('formula'))
    activity = p.choice(energy, 'Usual activity level', ('Choose activity', *ACTIVITY), profile.get('activity'))
    deficit = p.choice(energy, 'Calorie deficit when appropriate', ('0', '300', '350', '400', '450', '500'), profile.get('deficit', 0))
    water = p.field(energy, 'Personal water goal · mL (optional)', profile.get('water_target'), numeric=True)
    p.text(energy, 'Fat loss happens across the body. Strength work builds muscle in the areas you train.', 14, 'muted')

    def save():
        values = {'name': name.text.strip()[:80], 'age': number(age.text, 'Age', 13, 120, integer=True),
                  'height': number(height.text, 'Height', 100, 250), 'weight': number(weight.text, 'Weight', 25, 500),
                  'target_weight': number(goal.text, 'Target weight', 25, 500, optional=True),
                  'experience': experience.text, 'capacity': capacity.text,
                  'break_weeks': number(gap.text, 'Gym break', 0, 1000, optional=True, integer=True),
                  'avg_sleep': number(sleep.text, 'Average sleep', 1, 24, optional=True),
                  'equipment': [key for key, box in equipment.items() if box.active],
                  'morning_time': clock_time(am.text), 'evening_time': clock_time(pm.text),
                  'limitations': limitations.text.strip(), 'limitations_reviewed': reviewed.active,
                  'nutrition_opt_in': opt.active, 'formula': formula.text, 'activity': activity.text,
                  'deficit': int(deficit.text), 'water_target': number(water.text, 'Water goal', 250, 6000, optional=True, integer=True),
                  'weight_increment': number(increment.text, 'Weight increment', .1, 25, optional=True)}
        values.update({key: number(widget.text, key.replace('_', ' ').capitalize(), 1, 350, optional=True)
                       for key, widget in fields.items()})
        selected = iso_day(start.text)
        if not 1900 <= selected.year <= 9998:
            raise ValueError('Select a challenge start from 1900 through 9998.')
        if app.repo.start() and selected != app.repo.start():
            app.confirm('Change challenge start?', 'The 60-day calendar will use the new dates. Logged entries keep their original dates.',
                        lambda: save_values(values, selected))
        else:
            save_values(values, selected)

    def save_values(values, selected):
        app.repo.save_profile(values, selected)
        app.schedule_reminders()
        app.show('today' if initial else 'profile')
        app.message('Profile saved.')

    p.button(p.body, 'Save and start' if initial else 'Save profile', save, 'primary', 'check')
    return p


def profile_page(app):
    profile = app.repo.profile()
    start = app.repo.start()
    p = Page(app, 'Profile', f'Challenge · {start:%d %b %Y} to {start + timedelta(days=59):%d %b %Y}')
    identity = p.card(profile.get('name') or 'Your profile')
    p.text(identity, f"{profile['experience']} · {profile['capacity']}", 14, 'muted')
    p.text(identity, f"{profile['weight']:g} kg starting weight · {profile['height']:g} cm", 14, 'muted')
    p.button(identity, 'Edit profile', lambda: app.show('edit_profile'), 'primary', 'account-edit-outline')

    preferences = p.card('Preferences')
    dark = not app.repo.setting('light', False)
    def switch_theme():
        app.repo.set_setting('light', dark)
        app.apply_theme()
        app.show('profile', animate=False)
    p.button(preferences, 'Use light theme' if dark else 'Use dark theme', switch_theme, icon='theme-light-dark')
    for key, title, default in (('sound', 'Timer sounds', True), ('vibration', 'Timer vibration', False)):
        line, box = checkline(title, p.colors, app.repo.setting(key, default))
        box.bind(active=lambda _, value, option=key: app.repo.set_setting(option, value))
        preferences.add_widget(line)
    p.button(preferences, 'Local reminders', lambda: app.show('reminders'), icon='bell-outline')

    data = p.card('Your data')
    p.text(data, 'Logs and photos stay on this device unless you export them. Backups include photos and unfinished workouts.', 14, 'muted')
    for title, kind, symbol in (('Export JSON backup', 'json', 'database-export-outline'),
                                ('Export workouts CSV', 'workouts', 'file-delimited-outline'),
                                ('Export measurements CSV', 'measurements', 'file-delimited-outline')):
        p.button(data, title, lambda kind=kind: app.export_data(kind), icon=symbol)
    p.button(data, 'Restore JSON backup', app.import_data, style='danger', icon='database-import-outline')
    return p


def reminders_page(app):
    p = Page(app, 'Local reminders', 'Use your preferred local times. Android may deliver reminders later when the device is idle.',
             back=('Back to Profile', lambda: app.show('profile')))
    fields = {}
    for saved in app.repo.rows('SELECT * FROM reminders ORDER BY rowid'):
        title, _ = REMINDERS[saved['kind']]
        section = p.card(title)
        if saved['kind'] == 'measurement':
            p.text(section, 'Repeats every seven days from your challenge start.', 13, 'muted')
        line, box = checkline('Enabled', p.colors, bool(saved['enabled']))
        section.add_widget(line)
        fields[saved['kind']] = (p.field(section, 'Local time · HH:MM', saved['time']), box)

    def save():
        app.repo.set_reminders([(clock_time(field.text), box.active, kind) for kind, (field, box) in fields.items()])
        app.schedule_reminders(request=True)
        app.show('profile')
        app.message('Reminder preferences saved.')
    p.button(p.body, 'Save reminders', save, 'primary', 'bell-check-outline')
    return p
