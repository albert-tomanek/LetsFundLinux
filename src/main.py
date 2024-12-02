# https://github.com/virtuald/pygi-composite-templates/blob/master/examples/from_gresource/mywidget.py
import gi
from gi.repository import Gio

resource = Gio.resource_load('app.gresource')
Gio.Resource._register(resource)

gi.require_version('Gtk', '4.0')
from gi.repository import Gtk
# from gi_composites import GtkTemplate

@Gtk.Template(resource_path='/com/github/albert-tomanek/letsfundlinux/data/layout/main.ui')
class MainWindow(Gtk.ApplicationWindow):
    __gtype_name__ = 'MainWindow'

    def __init__(self, **kwargs):
        super(Gtk.ApplicationWindow, self).__init__(**kwargs)
        self.init_template()

if __name__ == '__main__':
    app = Gtk.Application(application_id='com.github.albert-tomanek.letsfundlinux')

    def on_activate(app):
        win = MainWindow(application=app)
        win.present()
    app.connect('activate', on_activate)
    app.run(None)