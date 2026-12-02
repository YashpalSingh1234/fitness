from app.screens.base import Page
from app.services.recommendation_engine import recommend
from app.services.validation import number
from app.widgets.common import checkline


def recovery_page(app):
    today = app.today()
    data = app.repo.check(today) or {}
    profile = app.repo.profile()
    p = Page(app, 'Recovery check-in', 'Log how you feel and FIT60 will adjust today’s plan.',
             back=('Back to Today', lambda: app.show('today')))
    panel = p.card('Sleep and readiness')
    usual = profile.get('avg_sleep')
    hours = p.field(panel, 'Hours slept last night', None if data.get('sleep_unreported') else data.get('hours'),
                    placeholder=f'Your usual sleep · {usual:g} h' if usual else '', numeric=True)
    fields = {}
    for name, title, help_text in (
        ('quality', 'Sleep quality', '1 = poor · 5 = excellent'), ('energy', 'Energy', '1 = very low · 5 = high'),
        ('soreness', 'Muscle soreness', '1 = none · 5 = severe'), ('fatigue', 'Fatigue', '1 = none · 5 = severe'),
        ('stress', 'Stress', '1 = low · 5 = very high'),
    ):
        fields[name] = p.choice(panel, title, ('Select', '1', '2', '3', '4', '5'), data.get(name))
        p.text(panel, help_text, 12, 'muted')
    safety = p.card('Symptoms')
    flags = {}
    for key, label in (('pain', 'I have new or significant joint pain'), ('ill', 'I feel ill'),
                       ('warning', 'Chest pain, fainting, severe dizziness, or unusual shortness of breath')):
        widget, flags[key] = checkline(label, p.colors, data.get(key))
        safety.add_widget(widget)
    message = p.text(safety, recommend({'warning': True}).reason, 14, 'red', True)
    def update_warning(*_):
        if flags['warning'].active and message.parent is None:
            safety.add_widget(message)
        elif not flags['warning'].active and message.parent is safety:
            safety.remove_widget(message)
    flags['warning'].bind(active=update_warning)
    update_warning()
    def save():
        checked = {key: widget.active for key, widget in flags.items()}
        if checked['warning']:
            values = {key: int(widget.text) if widget.text != 'Select' else 1 for key, widget in fields.items()}
            # Preserve urgent safety advice even when other fields were skipped or invalid.
            try:
                duration = number(hours.text, 'Hours slept', 0, 24, optional=True)
            except ValueError:
                duration = None
            values.update(hours=duration or 0, sleep_unreported=duration is None)
        else:
            values = {key: number(widget.text, key.capitalize(), 1, 5, integer=True) for key, widget in fields.items()}
            values['hours'] = number(hours.text, 'Hours slept', 0, 24)
        app.repo.save_check(today, values | checked)
        if recommend(values | checked).level == 'Red':
            app.stop_for_warning()
        app.show('today')
        app.schedule_reminders()
    p.button(p.body, 'Save check-in', save, 'primary', 'check')
    return p
