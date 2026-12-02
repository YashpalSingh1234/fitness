"""Run the Windows UI against disposable data and exercise the primary flows."""
from datetime import timedelta
import os
from tempfile import TemporaryDirectory

from app.config import ROOT

SCRATCH = ROOT / '.fit60-smoke'
SCRATCH.mkdir(exist_ok=True)
os.environ.setdefault('KIVY_HOME', str(SCRATCH / 'kivy'))

from kivy.clock import Clock

from main import FIT60App, Window
from app.widgets.common import Choice, Field, Tap


def controls(app, klass):
    return [node for node in app.page.body.walk() if isinstance(node, klass)]


def press(app, title):
    button = next((candidate for candidate in controls(app, Tap)
                   if any(getattr(widget, 'text', None) == title for widget in candidate.children)), None)
    assert button, f'Missing {title!r} on {app.route!r}'
    button.dispatch('on_release')


def smoke(app, screenshot_dir):
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    def onboard():
        assert app.route == 'onboard'
        fields = controls(app, Field)
        for index, value in ((0, 'Taylor'), (1, '32'), (2, '175'), (3, '82'), (4, '78'), (5, '91')):
            fields[index].text = value
        press(app, 'Save and start')
        assert app.route == 'today'

    def view_dashboard():
        assert app.page.view.width >= 350
        assert app.page.body.height > app.page.view.height
        assert app.page.body.children[-1].width > 300
        Window.screenshot(name=str(screenshot_dir / 'dashboard.png'))
        press(app, 'Recovery Check-In')
        assert app.route == 'recovery'
        controls(app, Field)[0].text = '8'
        for spinner, value in zip(controls(app, Choice), ('5', '4', '1', '1', '1')):
            spinner.text = value
        press(app, 'Save check-in')
        assert app.repo.check(app.today())['hours'] == 8

    def check_workout():
        if app.today().weekday() == 6:
            start = app.today() - timedelta(days=1)
            app.repo.save_profile(app.repo.profile(), start)
            press(app, 'Mark recovery complete')
        else:
            press(app, 'Start Evening Workout')
            press(app, 'Complete Set')
            assert app.repo.session()['state']['stage'] == 'rest'
            press(app, 'Skip rest')
            press(app, 'Pause Workout')
            assert app.repo.session()['state']['paused']
            app.show('today', animate=False)
            press(app, 'Resume workout')
            press(app, 'Resume Workout')
            assert not app.repo.session()['state']['paused']

    def meal_and_water():
        if app.route == 'active':
            assert app.page.view.width >= 350
            Window.screenshot(name=str(screenshot_dir / 'workout.png'))
            app.workout_action('finish')
        press(app, 'Log Meals')
        press(app, 'Chana')
        press(app, 'Log portion')
        assert app.repo.meals(app.today())[0]['name'] == 'Chana'
        press(app, 'Log water')
        press(app, '+500 mL')
        assert app.repo.water(app.today()) == 500

    def review_pages():
        app.show('plan', animate=False)
        press(app, 'View day')
        assert app.route == 'day_plan'
        app.show('progress', animate=False)
        press(app, 'Body measurements')
        controls(app, Field)[0].text = '81.5'
        press(app, 'Save measurements')
        assert app.repo.measurements()[-1]['weight'] == 81.5
        press(app, 'Photos')
        press(app, 'Compare before and after')
        app.show('profile', animate=False)
        press(app, 'Use light theme')
        assert app.repo.setting('light') is True
        press(app, 'Local reminders')
        assert len(controls(app, Field)) == 6
        app.show('edit_profile', animate=False)
        assert controls(app, Field)[0].text == 'Taylor'

    failed = []
    activities = iter((onboard, view_dashboard, check_workout, meal_and_water, review_pages))
    def advance(_):
        try:
            next(activities)()
        except StopIteration:
            app.stop()
            return
        except Exception as exc:
            failed.append(exc)
            app.stop()
            return
        Clock.schedule_once(advance, .65)
    Clock.schedule_once(advance, .45)
    app.run()
    if failed:
        raise failed[0]
    print('Windows desktop smoke passed.')


if __name__ == '__main__':
    with TemporaryDirectory(dir=SCRATCH) as data:
        app = FIT60App(data_directory=data)
        try:
            smoke(app, SCRATCH)
        finally:
            if hasattr(app, 'repo'):
                app.repo.db.close()
