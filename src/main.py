import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, Gdk, Gio, Pango
from gi.repository import GObject, GLib
gi.require_version('giraffe', '4')
from gi.repository import giraffe
import dbus

import json, time, os
from urllib import request
import threading

from .misc import *

SNAPSHOT_INTERVAL = 5 * 60

class AppRecord(giraffe.NamedPieSegment):
    __gtype_name__ = 'AppRecord'

    disabled = GObject.Property(type=bool, default=False)
    app_id   = GObject.Property(type=str)
    running_time = GObject.Property(type=int)

    # Priority (higher overrides):
    # 0. flathub donate link
    # 1. apps.scraped.json (scraped from the above)
    # 2. apps.json
    donate_link = GObject.Property(type=str, default="")
    has_donate_link = GObject.Property(type=bool, default=False)
    appstream_info: {}

    def __init__(self, id, hours, **kwargs):
        super().__init__(**kwargs)

        self.props.app_id = self.props.title = id
        self.bind_property("running-time", self, "segmt-val", GObject.BindingFlags.SYNC_CREATE)
        self.bind_property("donate-link", self, "has-donate-link", GObject.BindingFlags.DEFAULT, lambda b, link: bool(link))
        self.running_time = hours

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
            self.appstream_info = json.loads(request.urlopen("https://flathub.org/api/v2/appstream/" + self.props.app_id).read().decode('utf-8'))
            
            self.props.title = self.appstream_info["name"]
            self.props.donate_link = self.appstream_info['urls'].get('donation')    # else None
        except Exception as err:
            # raise err
            print(f'Error fetching information for {self.props.title}:', err)

class DonationRow(Gtk.Box):
    __gtype_name__ = 'DonationRow'

    app = GObject.Property(type=AppRecord)

    contribution = GObject.Property(type=int, default=0)

    def __init__(self, mw, **kwargs):
        super().__init__(**kwargs)

        self.props.orientation = Gtk.Orientation.HORIZONTAL
        self.props.spacing = 12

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

        # Button
        b = Gtk.LinkButton()
        def update_donate_button(*args):
            url = self.props.app.props.donate_link
            if url:
                b.props.visible = True
                b.props.uri = url
                b.props.label = GLib.Uri.parse(url, GLib.UriFlags.NONE).get_host()
            else:
                b.props.visible = False
        exp = Gtk.PropertyExpression.new(
            AppRecord,
            Gtk.PropertyExpression.new(DonationRow, None, "app"),
            "donate-link"
        )
        exp.watch(self, update_donate_button)     # FIXME: Gotta unbind this when the `.app` changes.
        self.append(b)

        # Contribution
        l = Gtk.Label()
        def update_label(*args):
            l.props.label = f'${self.props.contribution}'
        self.connect('notify::contribution', update_label)
        self.append(l)

        exp = Gtk.ClosureExpression.new(
            int,
            lambda _, amount, tot_t, this_t: int(amount * (this_t / tot_t)) if tot_t else 0,
            [   # The results of these expressions are passed to the lambda. They are also watched for updates.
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

    settings: Gio.Settings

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

    reminder_button   = Gtk.Template.Child()
    reminder_unit_box = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super(Gtk.ApplicationWindow, self).__init__(**kwargs)
        self.init_template()

        def lmda(a, link):
            # print(a.props.app_id, a.props.running_time, bool(a.props.donate_link), a.props.donate_link)
            def pr(*args):
                print(bool(a.props.donate_link), a.props.donate_link)
                # self.props.applications.items_changed(0, self.props.applications.get_n_items(), self.props.applications.get_n_items())
            a.connect('notify::donate-link', pr)
            return (a.props.running_time > 300)

        self.props.applications = Gio.ListStore(item_type=AppRecord)

        def filter_func(app_record):
            def invoke_update(*args):       # The reason we have to do this so inelegantly is because there is a bug in GTK and either the FilterListModel or the GtkFilter does not respond to changes in properties of objects in the list. https://discourse.gnome.org/t/refresh-filterlistmodel-after-liststore-changed/9291
                print('update')
                filt.changed(Gtk.FilterChange.DIFFERENT)    # Tell anything displaying the filter to reevaluate it
            
            if not 'did_register_update_listener' in dir(app_record):
                app_record.did_register_update_listener = True
                app_record.connect('notify::donate-link', invoke_update)
            
            return bool(app_record.props.donate_link)
        
        self.donatable = Gtk.FilterListModel.new(
            self.props.applications,
            Gtk.CustomFilter.new(filter_func)
        )
        
        sum = ListSum(self.donatable, "running-time", _item_type=AppRecord)
        sum.bind_property("sum", self, "total-app-time")

        self.init_ui()
        self.init_gsettings()
        self.first_launch_tasks()

        self.begin_load_app_usage()

    def init_ui(self):
        # Chart page
        self.apps_chart = giraffe.AbsolutePie.new(self.props.applications)
        self.apps_chart_hole.append(self.apps_chart)
        self.apps_chart.props.frame_instead_of_popover = True
        self.apps_chart.connect('need-popover-contents', lambda _, s: self.label_app_segmt(s))
        
        # Donate page
        def on_donation_changed(*args):
            try:
                self.props.donation_total = int(self.donate_amount.props.text)

                self.donate_button.set_sensitive(self.props.donation_total > 0)
            except ValueError:
                self.donate_button.set_sensitive(False)
        self.donate_amount.connect("notify::text", on_donation_changed)

        no_selection = Gtk.NoSelection(model=self.donatable)
        self.donations_list.props.model = no_selection
        def setup_row(fac, li):
            li.props.child = DonationRow(self)
        def bind_item(fac, li):
            li.props.child.props.app = li.props.item
        self.donations_list.props.factory = new_signal_list_item_factory(setup=setup_row, bind=bind_item)

    def init_gsettings(self):
        self.settings = Gio.Settings.new("com.github.albert-tomanek.letsfundlinux")

    def first_launch_tasks(self):
        if not self.settings.get_value('did-register-autostart'):
            try:
                # https://github.com/telegramdesktop/tdesktop/pull/7077/files
                # https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Background.html
                # gdbus introspect --session --dest org.freedesktop.portal.Desktop --object-path /org/freedesktop/portal/desktop

                bus = dbus.SessionBus()

                # Access the Background interface on the xdg-desktop-portal
                proxy = bus.get_object("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop")
                interface = dbus.Interface(proxy, dbus_interface="org.freedesktop.portal.Background")

                # Make the RequestBackground call
                response = interface.RequestBackground('', {
                    'reason': "Keep track of apps you use to know how much of your donation each deserves.",
                    'autostart': True,
                    'commandline': ["/app/bin/app_logger.py"],
                    'dbus-activatable': False
                })

                print("Autostart response:", response)
                print("Autostart enabled successfully.")
                
                self.settings.set_boolean('did-register-autostart', True)
            except dbus.DBusException as e:
                print(f"Could not register background script: {e}")


    def save_blocklists(self, *args):
        encountered_apps = [app.props.app_id for app in LMIter(self.props.applications)]
        blocked_apps     = [app.props.app_id for app in LMIter(self.props.applications) if app.props.disabled]
        blocked_apps    += [id for id in self.settings.get_value('app-blocklist') if id not in encountered_apps]    # The list might include apps for which we can not check if they are `.disabled`

        self.settings.set_strv('app-blocklist', blocked_apps)
        print('blocked apps:', blocked_apps)

    def label_app_segmt(self, segmt):
        # This creates the UI in the box next to the pie chart every time a new segment is hovered over.

        assert isinstance(segmt, AppRecord)

        b = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            margin_top=8, margin_bottom=8, margin_start=8, margin_end=8,
            spacing=8
        )

        l = Gtk.Label()
        segmt.bind_property("title", l, "label", GObject.BindingFlags.SYNC_CREATE)
        b.append(l)

        b.append(Gtk.Label(label=f"{int(segmt.props.running_time // 3600)}h {int((segmt.props.running_time % 3600) // 60)}m"))

        sw = Gtk.Switch(halign=Gtk.Align.CENTER)
        segmt.bind_property('disabled', sw, 'active', GObject.BindingFlags.SYNC_CREATE|GObject.BindingFlags.BIDIRECTIONAL|GObject.BindingFlags.INVERT_BOOLEAN)
        sw.connect('notify::state', self.save_blocklists)
        sw.connect('notify::state', lambda *args: self.apps_chart.force_update())
        b.append(sw)

        return b

    def begin_load_app_usage(self):
        thread = threading.Thread(target=self.load_app_usage)
        thread.daemon = True
        thread.start()

    def load_app_usage(self):
        with open(os.getenv('HOME') + '/.var/app/com.github.alberttomanek.letsfundlinux/data/app_log.txt') as f:
            log = [json.loads(line) for line in f.readlines()]
        
        if len(log) < 2:
            return

        for p, q in zip(log[:-1], log[1:]):
            time.sleep(0.01)
            timediff = q['time'] - p['time']

            if timediff < 3 * SNAPSHOT_INTERVAL:   # Suspiciously long intervals mean that the computer was probably off between them.
                self.props.total_running_time += timediff

                # Add the time difference to each of the apps that were running in both snapshots
                for app_id in q['running']:
                    # time.sleep(0.1)
                    if app_id == 'com.github.alberttomanek.letsfundlinux':
                        continue    # Our script will be running in the background -- don't display it.

                    if app_id in p['running']:
                        extant_record, idx = list_model_find(self.props.applications, lambda record: record.props.app_id == app_id)

                        if extant_record:
                            extant_record.props.running_time += timediff   # Increase the running time of an app already in our list
                        else:
                            self.props.applications.append(AppRecord(app_id, timediff, disabled=(app_id in self.settings.get_value('app-blocklist'))))

        # self.linux = AppRecord('GNU/Linux project', self.props.total_running_time)
        # self.props.applications.append(self.linux)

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
            self.linux.running_time = self.props.total_running_time
        else:
            self.linux.running_time = 0
        
        self.segment_data_updated()


app = Gtk.Application(application_id='com.github.albert-tomanek.letsfundlinux')

def on_activate(app):
    win = MainWindow(application=app)
    win.present()
app.connect('activate', on_activate)
app.run(None)