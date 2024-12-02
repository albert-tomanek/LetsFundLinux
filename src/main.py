#!/bin/env python3

# https://github.com/virtuald/pygi-composite-templates/blob/master/examples/from_gresource/mywidget.py
import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk
gi.require_version('giraffe', '4')
from gi.repository import giraffe

# Add block list

@Gtk.Template(resource_path='/com/github/albert-tomanek/letsfundlinux/layout/main.ui')
class MainWindow(Gtk.ApplicationWindow):
    __gtype_name__ = 'MainWindow'

    apps_chart_hole     = Gtk.Template.Child()
    websites_chart_hole = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super(Gtk.ApplicationWindow, self).__init__(**kwargs)
        self.init_template()

        self.fill_holes()

    def fill_holes(self):
        self.apps_chart = giraffe.AbsolutePie.new()
        self.apps_chart.add_segment('MyTitle', 30)
        self.apps_chart_hole.append(self.apps_chart)

app = Gtk.Application(application_id='com.github.albert-tomanek.letsfundlinux')

def on_activate(app):
    win = MainWindow(application=app)
    win.present()
app.connect('activate', on_activate)
app.run(None)