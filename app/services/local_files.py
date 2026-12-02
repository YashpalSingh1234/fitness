"""Local document pickers for Android and Windows."""
from pathlib import Path
from tempfile import NamedTemporaryFile

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.popup import Popup
from kivy.utils import platform

from app.widgets.common import Field, Tap, row


class LocalFiles:
    def __init__(self, app):
        self.app = app
        self.pending = None

    def choose(self, filename, mime, callback, *, maximum=100 * 1024 * 1024, content=None):
        if platform == 'android':
            self.android_picker(filename, mime, callback, maximum, content)
        else:
            self.desktop_picker(filename, callback, maximum, content)

    def desktop_picker(self, filename, callback, maximum, content):
        colors = self.app.colors
        saving = content is not None
        box = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(8))
        chooser = FileChooserListView(path=str(Path.home()))
        path = Field(colors, str(Path.home() / filename) if saving else '', 'Select or type a full file path')
        chooser.bind(selection=lambda _, names: setattr(path, 'text', names[0]) if names else None)
        if saving:
            chooser.bind(path=lambda _, value: setattr(path, 'text', str(Path(value) / filename)))
        popup = Popup(title='Export FIT60 data' if saving else 'Choose a local file', content=box, size_hint=(.94, .85))
        box.add_widget(chooser)
        box.add_widget(path)
        def action():
            if not path.text.strip():
                raise ValueError('Choose a file.')
            target = Path(path.text.strip()).expanduser()
            def write():
                temporary = None
                try:
                    with NamedTemporaryFile(dir=target.parent, delete=False) as output:
                        temporary = Path(output.name)
                        output.write(content)
                    temporary.replace(target)
                finally:
                    if temporary is not None:
                        temporary.unlink(missing_ok=True)
                popup.dismiss()
                callback(str(target))
            if saving:
                if target.exists():
                    popup.dismiss()
                    self.app.confirm('Replace this file?', str(target), write)
                else:
                    write()
                return
            if not target.is_file() or target.stat().st_size > maximum:
                raise ValueError('Choose a file within the size limit.')
            data = target.read_bytes()
            popup.dismiss()
            callback(data)
        controls = row(Tap('Cancel', colors, popup.dismiss),
                       Tap('Save' if saving else 'Open', colors, lambda: self.app.guard(action), 'primary'), height=48)
        box.add_widget(controls)
        popup.open()

    def android_picker(self, filename, mime, callback, maximum, content):
        from android import activity
        from android.runnable import run_on_ui_thread
        from jnius import autoclass

        if self.pending:
            raise ValueError('Close the open file picker first.')
        saving = content is not None
        Intent = autoclass('android.content.Intent')
        host = autoclass('org.kivy.android.PythonActivity').mActivity
        request = 6122 if saving else 6121
        intent = Intent(Intent.ACTION_CREATE_DOCUMENT if saving else Intent.ACTION_OPEN_DOCUMENT)
        intent.addCategory(Intent.CATEGORY_OPENABLE)
        intent.setType(mime)
        if saving:
            intent.putExtra(Intent.EXTRA_TITLE, filename)
        self.pending = request

        def handle(result_request, result, data):
            if result_request != request:
                return
            selected = data.getData() if result == -1 and data else None
            activity.unbind(on_activity_result=handle)
            self.pending = None
            if selected is None:
                return

            def process(_):
                def transfer():
                    bridge = autoclass('org.fit60.fit60.FileBridge')
                    with NamedTemporaryFile(dir=self.app.data_directory, delete=False) as staging:
                        target = Path(staging.name)
                        if saving:
                            staging.write(content)
                    try:
                        if saving:
                            if not bridge.write(host, selected, str(target)):
                                raise ValueError('Android could not write to the selected document.')
                            callback(None)
                        else:
                            if not bridge.read(host, selected, str(target), maximum):
                                raise ValueError('Android could not read the selected file within the size limit.')
                            callback(target.read_bytes())
                    finally:
                        target.unlink(missing_ok=True)
                self.app.guard(transfer)
            Clock.schedule_once(process)

        @run_on_ui_thread
        def launch():
            try:
                host.startActivityForResult(intent, request)
            except Exception:
                activity.unbind(on_activity_result=handle)
                self.pending = None
                Clock.schedule_once(lambda _: self.app.message('Android did not open a document picker.'))

        activity.bind(on_activity_result=handle)
        launch()
