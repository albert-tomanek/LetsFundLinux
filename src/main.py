import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, Gdk, Gio
from gi.repository import GObject, GLib
gi.require_version('giraffe', '4')
from gi.repository import giraffe

import json

# Add block list

SNAPSHOT_INTERVAL = 5 * 60

class AppRecord(giraffe.NamedPieSegment):
    __gtype_name__ = 'AppRecord'

    disabled = GObject.Property(type=bool, default=False)

    def __init__(self, name, hours):
        super().__init__()

        self.props.title = name
        self.props.segmt_val = hours

    def do_get_segmt_color(self, color: Gdk.RGBA, idx_in_gradient: int):
        if self.props.disabled:
            avg = (color.red + color.green + color.blue) / 3
            out = Gdk.RGBA()
            out.red = out.green = out.blue = avg
            return out
        else:
            return color

@Gtk.Template(resource_path='/com/github/albert-tomanek/letsfundlinux/layout/main.ui')
class MainWindow(Gtk.ApplicationWindow):
    __gtype_name__ = 'MainWindow'

    # Properties
    app_blocklist = GObject.Property(type=str)

    # Widgets
    apps_chart_hole     = Gtk.Template.Child()
    websites_chart_hole = Gtk.Template.Child()

    reminder_unit_box = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super(Gtk.ApplicationWindow, self).__init__(**kwargs)
        self.init_template()

        self.init_ui()
        self.init_gsettings()
        self.load_app_usage()

    def init_ui(self):
        self.apps_chart = giraffe.AbsolutePie.new()
        self.apps_chart.set_frame_instead_of_popover(True)
        self.apps_chart.connect('need-popover-contents', lambda _, s: self.label_app_segmt(s))
        self.apps_chart_hole.append(self.apps_chart)

    def init_gsettings(self):
        settings = Gio.Settings.new("com.github.albert-tomanek.letsfundlinux")
        settings.bind("app-blocklist", self, "app-blocklist", Gio.SettingsBindFlags.DEFAULT)

    def label_app_segmt(self, segmt):
        assert isinstance(segmt, AppRecord)

        b = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            margin_top=8, margin_bottom=8, margin_start=8, margin_end=8,
            spacing=8
        )

        b.append(Gtk.Label(label=segmt.props.title))
        b.append(Gtk.Label(label=f"{int(segmt.props.segmt_val // 3600)}h {int((segmt.props.segmt_val % 3600) // 60)}m"))

        sw = Gtk.Switch(halign=Gtk.Align.CENTER)
        segmt.bind_property('disabled', sw, 'state', GObject.BindingFlags.SYNC_CREATE|GObject.BindingFlags.BIDIRECTIONAL|GObject.BindingFlags.INVERT_BOOLEAN)
        def update_blocklist(*args):
            if segmt.props.disabled:    # freshly disabled
                self.props.app_blocklist = self.props.app_blocklist + ',' + segmt.props.title
            else:
                blocked = self.props.app_blocklist.split(',')
                blocked.remove(segmt.props.title)
                self.props.app_blocklist = ','.join(blocked)
        sw.connect('notify::state', update_blocklist)
        b.append(sw)
        return b

    def load_app_usage(self):
        with open('/home/albert/Projects/LetsFundLinux/app_log.txt') as f:
            log = [json.loads(line) for line in f.readlines()]
        
        if len(log) < 2:
            return

        apps = {}

        for p, q in zip(log[:-1], log[1:]):
            timediff = q['time'] - p['time']

            if timediff < SNAPSHOT_INTERVAL:   # Suspiciously long intervals mean that the computer was probabl off between them.
                # Add the time difference to each of the apps that were running in both snapshots
                for app in q['running']:
                    if app in p['running']:
                        apps[app] = timediff + apps.get(app, 0)

        # Make a pie chart
        for app, time in apps.items():
            rec = AppRecord(app, time)
            rec.props.disabled = (app in self.props.app_blocklist.split(','))
            self.apps_chart.add_segment(rec)

    @Gtk.Template.Callback()
    def open_settings(self, *args):
        pass


app = Gtk.Application(application_id='com.github.albert-tomanek.letsfundlinux')

def on_activate(app):
    win = MainWindow(application=app)
    win.present()
app.connect('activate', on_activate)
app.run(None)