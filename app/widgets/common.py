"""Small native Kivy widgets styled for touch and portrait layouts."""
from math import isfinite

from kivy.animation import Animation
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import ListProperty, NumericProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.checkbox import CheckBox
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivymd.uix.label import MDIcon


def rgba(value):
    return tuple(int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (1,)


def theme(light=False):
    hexes = ('F4F5F8', 'FFFFFF', 'E9EBF0', '171923', '555C6C', 'C03C12', '08743C', '1263A5', 'AF2839') if light else (
        '0F1117', '1C2028', '282E39', 'FFFFFF', '9CA3AF', 'FF6B35', '22C55E', '73B7F9', 'FF8191')
    return dict(zip(('background', 'card', 'field', 'text', 'muted', 'accent', 'success', 'blue', 'red'), map(rgba, hexes)))


class Panel(BoxLayout):
    background = ListProperty([0, 0, 0, 0])

    def __init__(self, color, radius=18, **kwargs):
        super().__init__(**kwargs)
        self.background = color
        with self.canvas.before:
            self.ink = Color(*color)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(radius)])
        self.bind(pos=self._draw, size=self._draw, background=self._draw)

    def _draw(self, *_):
        self.ink.rgba = self.background
        self.rect.pos, self.rect.size = self.pos, self.size


def column(spacing=10, **kwargs):
    layout = BoxLayout(orientation='vertical', spacing=dp(spacing), size_hint_y=None, **kwargs)
    layout.bind(minimum_height=layout.setter('height'))
    return layout


def card(colors, color='card', padding=16):
    layout = Panel(colors[color], orientation='vertical', spacing=dp(9), padding=dp(padding), size_hint_y=None)
    layout.bind(minimum_height=layout.setter('height'))
    return layout


def row(*items, height=None, spacing=8):
    kwargs = {'height': dp(height)} if height is not None else {}
    layout = BoxLayout(orientation='horizontal', spacing=dp(spacing), size_hint_y=None, **kwargs)
    if height is None:
        for item in items:
            item.bind(height=lambda *_: setattr(layout, 'height', max((c.height for c in layout.children), default=0)))
    for item in items:
        layout.add_widget(item)
    if height is None:
        layout.height = max((item.height for item in items), default=0)
    return layout


def label(value, color, size=15, *, bold=False, align='left', fixed=None, markup=False):
    widget = Label(text=str(value), color=color, font_size=sp(size), bold=bold, halign=align, valign='middle', markup=markup,
                   size_hint_y=None, height=dp(fixed or max(22, size + 8)))
    widget.bind(width=lambda obj, width: setattr(obj, 'text_size', (width, None)))
    if fixed is None:
        widget.bind(texture_size=lambda obj, tex: setattr(obj, 'height', max(dp(size + 6), tex[1] + dp(3))))
    return widget


def icon(name, color, size=22):
    return MDIcon(icon=name, theme_text_color='Custom', text_color=color, font_size=sp(size), halign='center', valign='middle')


class Tap(ButtonBehavior, Panel):
    def __init__(self, text, colors, callback, style='secondary', symbol=None, height=48, **kwargs):
        tone = {'primary': 'accent', 'secondary': 'field', 'quiet': 'card', 'danger': 'field'}[style]
        super().__init__(color=colors[tone], orientation='horizontal', padding=(dp(10), 0), spacing=dp(7),
                         radius=13, size_hint_y=None, height=dp(height), **kwargs)
        foreground = rgba('160D09') if style == 'primary' and colors['background'][0] < .5 else (
            rgba('FFFFFF') if style == 'primary' else colors['red' if style == 'danger' else 'text'])
        if symbol:
            glyph = icon(symbol, foreground, 18)
            glyph.size_hint = (None, 1)
            glyph.width = dp(24)
            self.add_widget(glyph)
        title = label(text, foreground, 13, bold=True, align='center', fixed=height - 4)
        self.add_widget(title)
        self.bind(on_release=lambda *_: callback())
        self.bind(state=lambda _, state: setattr(self, 'opacity', .72 if state == 'down' else 1))


class NavButton(ButtonBehavior, Panel):
    def __init__(self, text, symbol, colors, selected, callback):
        super().__init__(color=colors['field'] if selected else colors['card'], orientation='vertical', spacing=dp(2),
                         padding=(0, dp(7)), radius=12)
        tint = colors['accent' if selected else 'muted']
        graphic = icon(symbol, tint, 21)
        centered = AnchorLayout()
        centered.add_widget(graphic)
        self.add_widget(centered)
        self.add_widget(label(text, tint, 10, bold=selected, align='center', fixed=16))
        self.bind(on_release=lambda *_: callback())


class Field(TextInput):
    def __init__(self, colors, text='', placeholder='', *, multiline=False, numeric=False):
        super().__init__(text=str(text) if text is not None else '', hint_text=placeholder, multiline=multiline,
                         size_hint_y=None, height=dp(90 if multiline else 47), padding=(dp(13), dp(12)),
                         foreground_color=colors['text'], hint_text_color=colors['muted'], cursor_color=colors['accent'],
                         background_normal='', background_active='', background_color=(0, 0, 0, 0),
                         font_size=sp(15), input_type='number' if numeric else 'text', write_tab=False)
        with self.canvas.before:
            Color(*colors['field'])
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(11)])
        self.bind(pos=self.redraw, size=self.redraw)

    def redraw(self, *_):
        self.rect.pos, self.rect.size = self.pos, self.size


class Choice(Spinner):
    def __init__(self, colors, values, default=None):
        class Option(SpinnerOption):
            def __init__(self, **kwargs):
                super().__init__(background_normal='', background_down='', background_color=colors['field'],
                                 color=colors['text'], font_size=sp(14), height=dp(43), **kwargs)

        super().__init__(values=list(values), text=str(default if default is not None else values[0]),
                         size_hint_y=None, height=dp(47), font_size=sp(14), background_normal='',
                         background_down='', background_color=colors['field'], color=colors['text'], option_cls=Option)


def checkline(text, colors, value=False):
    box = CheckBox(active=bool(value), size_hint_x=None, width=dp(48), color=colors['accent'])
    title = label(text, colors['text'], 14)
    layout = row(box, title, height=44)
    title.bind(height=lambda _, height: setattr(layout, 'height', max(dp(44), height)))
    title.size_hint_y = 1
    return layout, box


def labeled(container, title, field, colors):
    container.add_widget(label(title, colors['muted'], 13, bold=True))
    container.add_widget(field)
    return field


def scroll(content, colors):
    view = ScrollView(do_scroll_x=False, bar_width=dp(2), bar_color=colors['muted'][:3] + (.45,))
    view.add_widget(content)
    return view


class Meter(Widget):
    progress = NumericProperty(0)

    def __init__(self, value, colors, tint='accent', **kwargs):
        super().__init__(size_hint_y=None, height=dp(6), **kwargs)
        self.colors, self.tint = colors, tint
        self.bind(pos=self.draw, size=self.draw, progress=self.draw)
        Animation(progress=max(0, min(1, value)), duration=.32, t='out_quad').start(self)

    def draw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*self.colors['field'])
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(3)])
            Color(*self.colors[self.tint])
            RoundedRectangle(pos=self.pos, size=(self.width * self.progress, self.height), radius=[dp(3)])


class Ring(Widget):
    progress = NumericProperty(0)

    def __init__(self, fraction, colors, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(92), dp(92)), **kwargs)
        self.colors = colors
        self.center_label = label(f'{round(fraction * 100)}%', colors['text'], 19, bold=True, align='center', fixed=30)
        self.add_widget(self.center_label)
        self.bind(pos=self.draw, size=self.draw, progress=self.draw)
        Animation(progress=fraction, duration=.48, t='out_quad').start(self)
        self.draw()

    def draw(self, *_):
        self.center_label.size = (self.width, dp(30))
        self.center_label.center = self.center
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*self.colors['field'])
            Line(circle=(*self.center, dp(36)), width=dp(4))
            if self.progress > 0:
                Color(*self.colors['accent'])
                Line(circle=(*self.center, dp(36), 0, 360 * min(1, self.progress)), width=dp(4), cap='round')


class Trend(Widget):
    def __init__(self, colors, groups):
        super().__init__(size_hint_y=None, height=dp(108))
        self.colors = colors
        self.groups = [(tint, [(date, v) for date, v in points if isfinite(v)]) for tint, points in groups]
        self.bind(pos=self.draw, size=self.draw)

    def draw(self, *_):
        self.canvas.clear()
        points = [point for _, group in self.groups for point in group]
        if not points:
            return
        low, high = min(v for _, v in points), max(v for _, v in points)
        left, right = min(x for x, _ in points), max(x for x, _ in points)
        lo, hi = low - max((high - low) * .15, .1), high + max((high - low) * .15, .1)
        width, height = max(1, self.width - dp(12)), self.height - dp(12)
        with self.canvas:
            Color(*self.colors['field'])
            for fraction in (.05, .5, .95):
                y = self.y + dp(6) + height * fraction
                Line(points=(self.x + dp(6), y, self.right - dp(6), y), width=1)
            for tone, group in self.groups:
                Color(*self.colors[tone])
                coords = [(self.x + dp(6) + width * ((day - left).days / (right - left).days if left != right else .5),
                           self.y + dp(6) + height * (value - lo) / (hi - lo)) for day, value in group]
                if len(coords) > 1:
                    Line(points=[n for xy in coords for n in xy], width=dp(1.4))
                for x, y in coords:
                    Ellipse(pos=(x - dp(2), y - dp(2)), size=(dp(4), dp(4)))


class Movement(Widget):
    """Original two-position diagrams of the movement pattern."""
    # Head, shoulders, elbows, hands, hips, knees, heels.
    STAND = ((32, 66), (32, 55), (38, 46), (40, 38), (32, 35), (32, 22), (34, 9))
    POSITIONS = {
        'squat': ((33, 51), (31, 41), (40, 39), (49, 40), (23, 26), (42, 24), (35, 9)),
        'hinge': ((53, 50), (45, 43), (46, 32), (48, 20), (23, 34), (30, 23), (29, 9)),
        'pull': ((48, 52), (39, 45), (26, 50), (34, 40), (23, 32), (30, 21), (28, 9)),
        'curl': ((32, 66), (32, 55), (36, 43), (46, 53), (32, 35), (32, 22), (34, 9)),
        'overhead': ((32, 66), (32, 55), (41, 66), (39, 77), (32, 35), (32, 22), (34, 9)),
        'raise': ((32, 66), (32, 55), (46, 55), (58, 55), (32, 35), (32, 22), (34, 9)),
        'lunge': ((31, 57), (31, 47), (38, 41), (42, 37), (29, 29), (47, 25), (46, 9)),
        'cardio': ((36, 65), (32, 55), (25, 44), (39, 48), (28, 36), (43, 27), (41, 12)),
        'core': ((19, 35), (25, 26), (28, 34), (20, 38), (41, 16), (48, 35), (57, 25)),
        'plank': ((14, 36), (22, 32), (23, 13), (12, 13), (40, 26), (51, 20), (59, 11)),
        'press': ((14, 31), (23, 27), (24, 45), (24, 58), (41, 25), (51, 27), (57, 9)),
    }

    def __init__(self, motion, colors):
        super().__init__(size_hint_y=None, height=dp(90))
        self.motion, self.colors = motion, colors
        self.bind(pos=self.draw, size=self.draw)

    def draw(self, *_):
        target = self.POSITIONS[self.motion]
        starting = self.STAND
        if self.motion == 'press':
            starting = target[:2] + ((34, 33), (26, 41)) + target[4:]
        if self.motion in ('core', 'plank'):
            starting = ((12, 20), (22, 18), (27, 24), (20, 26), (40, 16), (46, 32), (56, 9))
        self.canvas.clear()
        with self.canvas:
            Color(*self.colors['field'])
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
            scale = dp(.9)
            for i, (pose, tone) in enumerate(((starting, 'muted'), (target, 'accent'))):
                origin = self.x + self.width * (.32 if i == 0 else .68) - 32 * scale
                points = [(origin + x * scale, self.y + dp(8) + y * scale) for x, y in pose]
                Color(*self.colors[tone])
                x, y = points[0]
                Line(circle=(x, y, dp(4)), width=dp(1.5))
                for first, second in ((1, 2), (2, 3), (1, 4), (4, 5), (5, 6)):
                    Line(points=(*points[first], *points[second]), width=dp(1.4))
            Color(*self.colors['muted'])
            x, y = self.center
            Line(points=(x - dp(8), y, x + dp(8), y), width=dp(1))
            Line(points=(x + dp(4), y - dp(4), x + dp(8), y, x + dp(4), y + dp(4)), width=dp(1))


