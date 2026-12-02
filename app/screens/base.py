from kivy.metrics import dp

from app.widgets.common import Choice, Field, Tap, card, column, label, labeled, scroll


class Page:
    def __init__(self, app, title, subtitle=None, *, back=None):
        self.app, self.colors = app, app.colors
        self.body = column(padding=tuple(dp(n) for n in (16, 12, 16, 24)), spacing=12)
        self.view = scroll(self.body, self.colors)
        self.status = None
        if back:
            self.body.add_widget(Tap(back[0], self.colors, back[1], 'quiet', 'arrow-left', height=42))
        if title:
            self.text(self.body, title, 29, bold=True)
        if subtitle:
            self.text(self.body, subtitle, 14, 'muted')

    def text(self, container, value, size=15, color='text', bold=False, **kwargs):
        widget = label(value, self.colors[color], size, bold=bold, **kwargs)
        container.add_widget(widget)
        return widget

    def card(self, title=None, *, color='card'):
        panel = card(self.colors, color)
        self.body.add_widget(panel)
        if title:
            self.text(panel, title, 18, bold=True)
        return panel

    def button(self, container, title, callback, style='secondary', icon=None, **kwargs):
        button = Tap(title, self.colors, lambda: self.guard(callback), style, icon, **kwargs)
        if container is not None:
            container.add_widget(button)
        return button

    def field(self, container, title, value='', **kwargs):
        return labeled(container, title, Field(self.colors, value, **kwargs), self.colors)

    def choice(self, container, title, values, default=None):
        return labeled(container, title, Choice(self.colors, values, default), self.colors)

    def guard(self, callback):
        return self.app.guard(callback)
