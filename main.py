from pathlib import Path

from kivy.config import Config
from kivy.utils import platform

if platform != 'android':
    Config.set('graphics', 'width', '432')
    Config.set('graphics', 'height', '820')
    Config.set('graphics', 'minimum_width', '350')
    Config.set('graphics', 'minimum_height', '550')

from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.window import Window
from kivy.logger import Logger
from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import NoTransition, SlideTransition, Screen, ScreenManager
from kivymd.app import MDApp

from app.config import ROOT
from app.database.connection import dump
from app.database.repository import Repository
from app.screens import active_workout, dashboard, nutrition, profile, progress, recovery, workout_plan
from app.services.backup_service import backup, measurements_csv, restore, workouts_csv
from app.services.dates import local_day
from app.services.local_files import LocalFiles
from app.services.notification_service import reminder_rules
from app.services.photo_service import save_photo
from app.services.progress_service import plans
from app.services.recommendation_engine import recommend
from app.services.workout_session import Workout
from app.widgets.common import NavButton, Panel, Tap, label, row, theme

__version__ = '1.0.0'

TABS = (
    ('today', 'Today', 'home-variant-outline'),
    ('plan', 'Workout Plan', 'calendar-check-outline'),
    ('nutrition', 'Nutrition', 'silverware-fork-knife'),
    ('progress', 'Progress', 'chart-line'),
    ('profile', 'Profile', 'account-circle-outline'),
)
SUB_PARENTS = {
    'steps': 'today', 'recovery': 'today', 'active': 'today', 'replace': 'active',
    'day_plan': 'plan', 'library': 'plan', 'exercise': 'library', 'log_meal': 'nutrition',
    'portion': 'log_meal', 'custom_food': 'log_meal', 'water': 'nutrition',
    'measure': 'progress', 'run_log': 'progress', 'report': 'progress',
    'photos': 'progress', 'compare': 'photos', 'edit_profile': 'profile', 'reminders': 'profile',
}


class FIT60App(MDApp):
    def __init__(self, data_directory=None, **kwargs):
        super().__init__(**kwargs)
        self.data_directory = Path(data_directory) if data_directory else None
        self.route, self.arguments = None, None
        self.page = None
        self.active_session = None
        self.banner_event = None
        self.tick_event = None
        self.visible = True

    def today(self):
        return local_day()

    def apply_theme(self):
        light = self.repo.setting('light', False)
        self.colors = theme(light)
        self.theme_cls.theme_style = 'Light' if light else 'Dark'
        Window.clearcolor = self.colors['background']
        if hasattr(self, 'shell'):
            self.shell.background = self.colors['background']
        if platform == 'android':
            self._style_android_window(light)

    def _style_android_window(self, light):
        try:
            from android.runnable import run_on_ui_thread
            from jnius import autoclass

            @run_on_ui_thread
            def style():
                activity = autoclass('org.kivy.android.PythonActivity').mActivity
                color = autoclass('android.graphics.Color').parseColor('#F4F5F8' if light else '#0F1117')
                window = activity.getWindow()
                window.setStatusBarColor(color)
                window.setNavigationBarColor(color)
                window.getDecorView().setSystemUiVisibility(8208 if light else 0)
            style()
        except (ImportError, RuntimeError):
            Logger.exception('FIT60: Could not style the system bars')

    def build(self):
        self.title = 'FIT60 – The Comeback'
        self.icon = str(ROOT / 'assets' / 'icon.png')
        Window.softinput_mode = 'below_target'
        Window.bind(on_keyboard=self.handle_back)
        self.data_directory = self.data_directory or Path(self.user_data_dir)
        self.repo = Repository(self.data_directory / 'fit60.sqlite3')
        self.workout = Workout(self.repo)
        self.files = LocalFiles(self)
        self.apply_theme()
        self.active_session = self.repo.session()
        self.last_day = self.today()
        self.sound = SoundLoader.load(str(ROOT / 'assets' / 'timer.wav'))
        self.manager = ScreenManager(transition=NoTransition())
        for name in ('a', 'b'):
            self.manager.add_widget(Screen(name=name))
        self.header = BoxLayout(size_hint_y=None, height=dp(64), padding=(dp(18), dp(4)))
        self.banner = BoxLayout(size_hint_y=None, height=0)
        self.navigation = BoxLayout(size_hint_y=None, height=dp(66), padding=dp(5))
        self.shell = Panel(self.colors['background'], orientation='vertical', size_hint_x=None, radius=0)
        for child in (self.header, self.banner, self.manager, self.navigation):
            self.shell.add_widget(child)
        anchor = AnchorLayout(anchor_x='center', anchor_y='center')
        anchor.add_widget(self.shell)
        def fit(*_):
            self.shell.width = min(anchor.width, dp(560))
        anchor.bind(width=fit)
        fit()
        self.stop_for_warning()
        self.show('active' if self.active_session else 'today' if self.repo.profile() else 'onboard', animate=False)
        return anchor

    def on_start(self):
        self.tick_event = Clock.schedule_interval(self.heartbeat, .25)
        self.schedule_reminders()

    def on_pause(self):
        self.visible = False
        return True

    def on_resume(self):
        self.visible = True
        self.heartbeat()
        self.schedule_reminders()

    def on_stop(self):
        if self.tick_event:
            self.tick_event.cancel()
        self.repo.db.close()

    def show(self, route, args=None, *, animate=True, preserve=False):
        if route not in ('onboard',) and not self.repo.profile():
            route, args = 'onboard', None
        if route in ('active', 'replace'):
            self.active_session = self.repo.session()
            if not self.active_session:
                route, args = 'today', None
        if self.manager.transition.is_active:
            self.manager.transition.stop()
        position = self.page.view.scroll_y if preserve and self.page else 1
        makers = {
            'today': dashboard.dashboard, 'plan': workout_plan.calendar_page, 'nutrition': nutrition.nutrition_page,
            'progress': progress.progress_page, 'profile': profile.profile_page,
            'onboard': lambda app: profile.edit_profile(app, initial=True), 'edit_profile': profile.edit_profile,
            'reminders': profile.reminders_page, 'recovery': recovery.recovery_page,
            'steps': dashboard.steps_page, 'day_plan': workout_plan.day_plan, 'library': workout_plan.library_page,
            'exercise': workout_plan.exercise_page, 'log_meal': nutrition.meal_page, 'portion': nutrition.portion_page,
            'custom_food': nutrition.custom_food_page, 'water': nutrition.water_page,
            'measure': progress.measurement_page, 'run_log': progress.running_page,
            'report': progress.report_page, 'photos': progress.photos_page, 'compare': progress.compare_page,
            'active': active_workout.active_page, 'replace': active_workout.replace_page,
        }
        maker = makers[route]
        page = maker(self) if args is None else maker(self, args)
        name = 'b' if self.manager.current == 'a' else 'a'
        screen = self.manager.get_screen(name)
        screen.clear_widgets()
        screen.add_widget(page.view)
        self.route, self.arguments, self.page = route, args, page
        self.manager.transition = SlideTransition(direction='left', duration=.18) if animate else NoTransition()
        self.manager.current = name
        if preserve:
            Clock.schedule_once(lambda _: setattr(page.view, 'scroll_y', position), 0)
        self.draw_chrome()

    def draw_chrome(self):
        colors = self.colors
        self.header.clear_widgets()
        brand = Panel(colors['background'], orientation='horizontal')
        left = label('FIT60', colors['accent'], 26, bold=True, fixed=46)
        left.width = dp(93)
        left.size_hint_x = None
        brand.add_widget(left)
        brand.add_widget(label('THE COMEBACK', colors['muted'], 11, bold=True, fixed=46))
        self.header.add_widget(brand)
        self.navigation.clear_widgets()
        onboarding = self.route == 'onboard'
        self.navigation.height = 0 if onboarding else dp(66)
        if onboarding:
            return
        active = self.route
        while active in SUB_PARENTS:
            active = SUB_PARENTS[active]
        bar = Panel(colors['card'], orientation='horizontal', padding=dp(4), spacing=dp(4), radius=16)
        for route, text, graphic in TABS:
            bar.add_widget(NavButton(text, graphic, colors, route == active, lambda route=route: self.show(route)))
        self.navigation.add_widget(bar)

    def handle_back(self, _window, key, *_):
        if key != 27:
            return False
        if self.route == 'exercise':
            _, target = self.arguments
            self.show(*target)
            return True
        if self.route in ('measure', 'water') and self.arguments:
            self.show(self.arguments)
            return True
        if self.route in SUB_PARENTS:
            self.show(SUB_PARENTS[self.route])
            return True
        if self.route not in ('today', 'onboard'):
            self.show('today')
            return True
        return False

    def guard(self, callback):
        try:
            return callback()
        except (ValueError, OSError) as error:
            self.alert(str(error))

    def dialog(self, title, text, action=None):
        colors = self.colors
        pane = Panel(colors['card'], orientation='vertical', spacing=dp(10), padding=dp(14))
        pane.add_widget(label(text, colors['text'], 15))
        popup = Popup(title=title, title_color=colors['text'], content=pane, size_hint=(.92, None),
                      height=dp(172), auto_dismiss=False, separator_color=colors['accent'],
                      background_color=colors['card'])
        if action:
            def apply():
                popup.dismiss()
                self.guard(action)
            pane.add_widget(row(Tap('Cancel', colors, popup.dismiss), Tap('Continue', colors, apply, 'primary'), height=48))
        else:
            pane.add_widget(Tap('OK', colors, popup.dismiss, 'primary'))
        return popup

    def confirm(self, title, text, action):
        self.dialog(title, text, action).open()

    def alert(self, text):
        self.dialog('FIT60', text).open()

    def message(self, text):
        if self.banner_event:
            self.banner_event.cancel()
        self.banner.clear_widgets()
        self.banner.height = dp(36)
        self.banner.add_widget(label(text, self.colors['success'], 13, align='center', fixed=32))
        def clear(_):
            self.banner.clear_widgets()
            self.banner.height = 0
        self.banner_event = Clock.schedule_once(clear, 3.8)

    def start_workout(self, plan):
        day = self.today()
        live = self.repo.session()
        if live and (live['day'], live['slot']) == (plan['date'], plan['slot']):
            self.active_session = live
            self.stop_for_warning()
            if self.active_session:
                self.show('active')
            else:
                self.show('today')
            return
        am, pm = plans(self.repo, day, day)
        plan = am if plan['slot'] == 'morning' else pm
        self.active_session = self.workout.start(plan, day)
        self.show('active')

    def workout_action(self, action, *args, **kwargs):
        if self.stop_for_warning():
            self.show('today')
            return
        self.active_session = getattr(self.workout, action)(self.active_session, *args, **kwargs)
        self._workout_updated(preserve=action not in ('skip', 'replace'))

    def _workout_updated(self, *, preserve=False):
        if self.active_session['status'] != 'active':
            status = self.active_session['status']
            self.active_session = None
            if self.route in ('active', 'replace', 'today'):
                self.show('today', animate=False)
            self.message({'complete': 'Workout completed.', 'recovery': 'Recovery logged.', 'partial': 'Workout saved.'}[status])
        elif self.route in ('active', 'replace'):
            self.show('active', animate=False, preserve=preserve and self.route == 'active')

    def stop_for_warning(self):
        if not self.active_session:
            return False
        s = self.active_session
        check = self.repo.check(self.today()) or {}
        state = recommend(check)
        if state.urgent or state.level == 'Red' and not s['plan']['optional']:
            self.workout.interrupt(s)
            self.active_session = None
            return True
        return False

    def heartbeat(self, _dt=0):
        now = self.today()
        if self.active_session:
            if self.stop_for_warning():
                self.show('today', animate=False)
            else:
                old = self.active_session
                try:
                    self.active_session = self.workout.tick(old)
                except ValueError:
                    self.active_session = self.repo.session()
                    if self.route in ('active', 'replace'):
                        self.show('active' if self.active_session else 'today', animate=False)
                    return
                if old['revision'] != self.active_session['revision']:
                    self.signal_timer()
                    self._workout_updated(preserve=True)
                elif self.visible and self.route == 'active' and hasattr(self.page, 'refresh_timer'):
                    self.page.refresh_timer()
        if now != self.last_day:
            self.last_day = now
            if self.route in ('today', 'plan', 'nutrition', 'progress'):
                self.show(self.route, self.arguments, animate=False)

    def signal_timer(self):
        if self.sound and self.repo.setting('sound', True):
            self.sound.stop()
            self.sound.play()
        if platform == 'android' and self.repo.setting('vibration', False):
            from jnius import autoclass
            host = autoclass('org.kivy.android.PythonActivity').mActivity
            receiver = host.getSystemService('vibrator')
            if receiver and receiver.hasVibrator():
                receiver.vibrate(220)

    def schedule_reminders(self, request=False):
        if platform != 'android':
            if request:
                self.alert('Reminder preferences are saved. Background notifications run on Android.')
            return
        try:
            from android.permissions import check_permission, request_permissions
            from jnius import autoclass
            host = autoclass('org.kivy.android.PythonActivity').mActivity
            rules = reminder_rules(self.repo)
            permission = 'android.permission.POST_NOTIFICATIONS'
            version = autoclass('android.os.Build$VERSION')
            if request and rules and version.SDK_INT >= 33 and not check_permission(permission):
                request_permissions([permission])
            autoclass('org.fit60.fit60.ReminderReceiver').update(host, dump(rules))
        except (ImportError, RuntimeError):
            Logger.exception('FIT60: Android reminders could not be scheduled')
            if request:
                self.alert('Android could not schedule reminders.')

    def import_photo(self, milestone, pose):
        def received(content):
            save_photo(self.repo, self.today(), milestone, pose, content)
            self.show('photos', (milestone, pose), animate=False)
            self.message('Photo saved privately.')
        self.files.choose('photo.jpg', 'image/*', received, maximum=30 * 1024 * 1024)

    def export_data(self, kind):
        generators = {'json': ('backup.json', 'application/json', backup),
                      'workouts': ('workouts.csv', 'text/csv', workouts_csv),
                      'measurements': ('measurements.csv', 'text/csv', measurements_csv)}
        name, mime, generator = generators[kind]
        filename = 'fit60-' + str(self.today()) + '-' + name
        self.files.choose(filename, mime, lambda _: self.message('Export saved.'), content=generator(self.repo))

    def import_data(self):
        def selected(data):
            def load():
                restore(self.repo, data)
                self.active_session = self.repo.session()
                self.stop_for_warning()
                self.apply_theme()
                self.schedule_reminders()
                self.show('active' if self.active_session else 'profile')
                self.message('Backup restored.')
            self.confirm('Restore this backup?', 'Restoring replaces the data currently on this device.', load)
        self.files.choose('fit60-backup.json', '*/*', selected)


if __name__ == '__main__':
    FIT60App().run()


