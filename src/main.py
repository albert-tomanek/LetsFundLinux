import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, Gdk, Gio, Pango
from gi.repository import GObject, GLib
gi.require_version('giraffe', '4')
from gi.repository import giraffe

import json, time
from urllib import request
import threading

from .misc import *

SNAPSHOT_INTERVAL = 5 * 60

# https://docs.gtk.org/glib/struct.VariantType.html#gvariant-type-strings

class AppRecord(giraffe.NamedPieSegment):
    __gtype_name__ = 'AppRecord'

    disabled = GObject.Property(type=bool, default=False)
    app_id   = GObject.Property(type=str)
    running_time = GObject.Property(type=int)
    appstream_info: {}

    def __init__(self, id, hours, **kwargs):
        super().__init__(**kwargs)

        self.props.app_id = self.props.title = id
        self.running_time = hours
        self.bind_property("segmt-val", self, "running-time", GObject.BindingFlags.SYNC_CREATE)

        self.appstream_info = None
        self.begin_load_appstream()

    def do_get_segmt_color(self, color: Gdk.RGBA, idx_in_gradient: int):    # `do_*` is how you do overrides in PyGObject
        if self.props.disabled:
            avg = (color.red + color.green + color.blue) / 3
            out = Gdk.RGBA()
            out.red = out.green = out.blue = avg
            return out
        else:
            return color

    def begin_load_appstream(self):
        thread = threading.Thread(target=self.load_appstream)
        thread.daemon = True
        thread.start()

    def load_appstream(self):
        try:
            self.appstream_info = json.loads(request.urlopen("https://flathub.org/api/v2/appstream/" + self.props.title).read().decode('utf-8'))
            self.set_title(self.appstream_info["name"])
        except Exception:
            print(f'Error fetching information for {self.props.title}')

class DonationRow(Gtk.Box):
    __gtype_name__ = 'DonationRow'

    app = GObject.Property(type=AppRecord)

    contribution = GObject.Property(type=int, default=0)

    def __init__(self, mw, **kwargs):
        super().__init__(**kwargs)

        self.props.orientation = Gtk.Orientation.HORIZONTAL

        # Name
        l = Gtk.Label(
            hexpand=True,
            halign=Gtk.Align.START,
            ellipsize=Pango.EllipsizeMode.END)
        self.append(l)
        exp = Gtk.PropertyExpression.new(
            AppRecord,
            Gtk.PropertyExpression.new(DonationRow, None, "app"),
            "title"
        )
        exp.bind(l, "label", self)

        # Contribution
        l = Gtk.Label()
        def update_label(*args):
            l.props.label = f'${self.props.contribution}'
        self.connect('notify::contribution', update_label)
        self.append(l)

        def fun(*args):
            print(args)
            return 0

        exp = Gtk.ClosureExpression.new(
            int,
            lambda _, amount, tot_t, this_t: int(amount * (this_t / tot_t)) if tot_t else 0,
            [
                Gtk.PropertyExpression.new(MainWindow,
                    Gtk.ObjectExpression.new(mw),
                "donation-total"),
                Gtk.PropertyExpression.new(MainWindow,
                    Gtk.ObjectExpression.new(mw),
                "total-app-time"),
                Gtk.PropertyExpression.new(AppRecord,
                    Gtk.PropertyExpression.new(DonationRow,
                        Gtk.ObjectExpression.new(self),
                    "app"),
                "running-time"),
            ]
        )
        exp.bind(self, "contribution", None)

@Gtk.Template(resource_path='/com/github/albert-tomanek/letsfundlinux/layout/main.ui')
class MainWindow(Gtk.ApplicationWindow):
    __gtype_name__ = 'MainWindow'

    # Properties
    app_blocklist = GObject.Property(type=str)

    applications  = GObject.Property(type=Gio.ListStore)
    linux: AppRecord

    total_running_time = GObject.Property(type=int, default=0, blurb="overlap of all apps")
    total_app_time     = GObject.Property(type=int, default=0, blurb="time of all apps summed together")
    donation_total     = GObject.Property(type=int, default=0)

    # Widgets
    apps_chart_hole     = Gtk.Template.Child()
    websites_chart_hole = Gtk.Template.Child()

    donate_button     = Gtk.Template.Child()
    donate_amount     = Gtk.Template.Child()
    donations_list    = Gtk.Template.Child()

    reminder_unit_box = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super(Gtk.ApplicationWindow, self).__init__(**kwargs)
        self.init_template()

        self.props.applications = Gio.ListStore(item_type=AppRecord)
        sum = ListSum(self.props.applications, "running-time")
        sum.bind_property("sum", self, "total-app-time")

        self.init_ui()
        self.init_gsettings()

        self.begin_load_app_usage()

    def init_ui(self):
        # Chart page
        self.apps_chart = giraffe.AbsolutePie.new(self.props.applications)
        self.apps_chart.props.frame_instead_of_popover = True
        self.apps_chart.connect('need-popover-contents', lambda _, s: self.label_app_segmt(s))
        self.apps_chart_hole.append(self.apps_chart)

        # Donate page
        def on_donation_changed(*args):
            try:
                self.props.donation_total = int(self.donate_amount.props.text)

                self.donate_button.set_sensitive(self.props.donation_total > 0)
            except ValueError:
                self.donate_button.set_sensitive(False)
        self.donate_amount.connect("notify::text", on_donation_changed)

        no_selection = Gtk.NoSelection(model=self.applications)
        self.donations_list.props.model = no_selection
        def setup_row(fac, li):
            li.props.child = DonationRow(self)
        def bind_item(fac, li):
            li.props.child.props.app = li.props.item
        self.donations_list.props.factory = new_signal_list_item_factory(setup=setup_row, bind=bind_item)

    def init_gsettings(self):
        settings = Gio.Settings.new("com.github.albert-tomanek.letsfundlinux")
        settings.bind("app-blocklist", self, "app-blocklist", Gio.SettingsBindFlags.DEFAULT)
        self.connect("notify::app-blocklist", self.on_app_blocklist_notify)

    def label_app_segmt(self, segmt):
        assert isinstance(segmt, AppRecord)

        b = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            margin_top=8, margin_bottom=8, margin_start=8, margin_end=8,
            spacing=8
        )

        l = Gtk.Label()
        segmt.bind_property("title", l, "label", GObject.BindingFlags.SYNC_CREATE)
        b.append(l)

        b.append(Gtk.Label(label=f"{int(segmt.props.segmt_val // 3600)}h {int((segmt.props.segmt_val % 3600) // 60)}m"))

        sw = Gtk.Switch(halign=Gtk.Align.CENTER)
        segmt.bind_property('disabled', sw, 'state', GObject.BindingFlags.SYNC_CREATE|GObject.BindingFlags.BIDIRECTIONAL|GObject.BindingFlags.INVERT_BOOLEAN)
        b.append(sw)
        return b

    def begin_load_app_usage(self):
        thread = threading.Thread(target=self.load_app_usage)
        thread.daemon = True
        thread.start()

    def load_app_usage(self):
        with open('/home/albert/Projects/LetsFundLinux/app_log.txt') as f:
            log = [json.loads(line) for line in f.readlines()]
        
        if len(log) < 2:
            return

        for p, q in zip(log[:-1], log[1:]):
            # time.sleep(0.01)
            timediff = q['time'] - p['time']

            if timediff < SNAPSHOT_INTERVAL:   # Suspiciously long intervals mean that the computer was probabl off between them.
                self.props.total_running_time += timediff

                # Add the time difference to each of the apps that were running in both snapshots
                for app_id in q['running']:
                    # time.sleep(0.1)
                    if app_id in p['running']:
                        extant_record, idx = list_model_find(self.props.applications, lambda record: record.props.app_id == app_id)

                        if extant_record:
                            extant_record.props.segmt_val += timediff   # Increase the running time of an app already in our list
                            # self.segment_data_updated()
                        else:
                            self.props.applications.append(AppRecord(app_id, timediff, disabled=(app in self.props.app_blocklist.split(','))))     # An append operation on a ListStore calls the `items-changed` signal automatically. An update to one of the items' props does not.

        # self.linux = AppRecord('GNU/Linux project', self.props.total_running_time)
        # self.props.applications.append(self.linux)
        # self.props.applications.append(AppRecord('org.kde.audiotube', 100))

    def on_app_blocklist_notify(self, *args):
        for app in LMIter(self.props.applications):
            app.disabled = (app.props.title in self.props.app_blocklist.split(','))
        
        # self.segment_data_updated()

        # def update_blocklist(*args):
        #     if segmt.props.disabled:    # freshly disabled
        #         self.props.app_blocklist = self.props.app_blocklist + ',' + segmt.props.title
        #     else:
        #         blocked = self.props.app_blocklist.split(',')
        #         blocked.remove(segmt.props.title)
        #         self.props.app_blocklist = ','.join(blocked)
        # sw.connect('notify::state', update_blocklist)

    def segment_data_updated(self):
        self.applications.items_changed(0, self.applications.get_n_items(), 0)
        self.applications.items_changed(0, 0, self.applications.get_n_items())

    @Gtk.Template.Callback()
    def open_settings(self, *args):
        pass

    @Gtk.Template.Callback()
    def on_include_os_button_checked(self, checkbutton):
        pass
        if checkbutton.get_active():
            self.linux.segmt_val = self.props.total_running_time
        else:
            self.linux.segmt_val = 0
        
        self.segment_data_updated()


app = Gtk.Application(application_id='com.github.albert-tomanek.letsfundlinux')

def on_activate(app):
    win = MainWindow(application=app)
    win.present()
app.connect('activate', on_activate)
app.run(None)