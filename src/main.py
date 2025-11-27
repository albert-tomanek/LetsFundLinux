# Warning: you MUST NOT create GObjects, emit signals, or call any methods that would emit signals
#          from worker threads (this is a GLib restriction). Such operations must be scheduled to be
#          executed back on the main thread using invoke_on_main. For clarity, functions run outside the
#          main thread have been prefixed with `_threadfn`.

import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, Gdk, Gio, Pango
from gi.repository import GObject, GLib
gi.require_version('giraffe', '4')
from gi.repository import giraffe
import dbus

import json, time, os, time, random
from urllib import request
from urllib.parse import urlparse
import threading

from .misc import *
from .donation_sites import PaymentLink, donate_link_types

# https://gist.github.com/diosmosis/1132418

class ContribData(GObject.Object):
    '''
    The reason these were put into an Object is so that
    1) all AppRecords can hold a reference to it, and
    2) all AppRecords can listen to updates in a single spot.
    '''

    __gtype_name__ = 'ContribData'

    apps: {}
    apps_scraped: {}
    websites: []

    @GObject.Signal(name='updated')
    def _updated(self):
        pass

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._base_url = 'https://raw.githubusercontent.com/albert-tomanek/LetsFundLinux-data/refs/heads/master/'

        self.apps = {}
        self.apps_scraped = {}
        self.websites = []
        
        self.begin_fetch_data()

    def begin_fetch_data(self):
        thread = threading.Thread(target=self._threadfn_fetch_data)
        thread.daemon = True
        thread.start()

    def _threadfn_fetch_data(self):
        print('Downloading contrib data...')

        try:
            # We use the ID as the key for quicker lookup. The reason we don't have this in the JSON is for forwards compatibility, in case we introduce things other than flatpaks in the future.
            apps         = dict((ent['id'], ent['funding']) for ent in json.loads(request.urlopen(self._base_url + 'apps.json').read().decode('utf-8')))
            apps_scraped = dict((ent['id'], ent['funding']) for ent in json.loads(request.urlopen(self._base_url + 'apps.scraped.json').read().decode('utf-8')))
            websites     =                                             json.loads(request.urlopen(self._base_url + 'websites.json').read().decode('utf-8'))

            invoke_on_main(self._apply_data, (apps, apps_scraped, websites))

        except Exception as err:
            print(f'Error fetching contributed metadata:', err)

    def _apply_data(self, apps, apps_scraped, websites):
        self.apps, self.apps_scraped, self.websites = apps, apps_scraped, websites
        self.emit('updated')
        print('Loaded contrib data.')

class AppRecord(giraffe.NamedPieSegment):
    __gtype_name__ = 'AppRecord'

    disabled = GObject.Property(type=bool, default=False)
    app_id   = GObject.Property(type=str)
    running_time = GObject.Property(type=int)

    donate_links = GObject.Property(type=GObject.TYPE_PYOBJECT)     # Gotta .notify_property() this one when changing its value (or set it to itself).

    contribution = GObject.Property(type=int, blurb='Always in the smallest denomination of the selected currency (eg. cents)')

    def __init__(self, id, hours, mainw, contrib_data, **kwargs):
        super().__init__(**kwargs)

        self.props.running_time = hours

        # Segment stuff
        self.props.app_id = self.props.title = id
        self.bind_property("running-time", self, "segmt-val", GObject.BindingFlags.SYNC_CREATE)

        self.props.donate_links = {}

        self.appstream_info = None
        self.begin_load_appstream()

        # Overrides
        contrib_data.connect('updated', lambda *args: self.load_contrib_data(contrib_data))
        self.load_contrib_data(contrib_data)

        # Expression determining how much gets donated to this app
        exp = Gtk.ClosureExpression.new(
            int,
            lambda _, amount, tot_t, this_t: int(amount * (this_t / tot_t)) if tot_t else 0,
            [   # The results of these expressions are passed to the lambda. They are also watched for updates.
                Gtk.PropertyExpression.new(MainWindow,
                    Gtk.ObjectExpression.new(mainw),
                "donation-total"),
                Gtk.PropertyExpression.new(MainWindow,
                    Gtk.ObjectExpression.new(mainw),
                "total-app-time"),
                Gtk.PropertyExpression.new(AppRecord,
                    Gtk.ObjectExpression.new(self),
                "running-time"),
            ]
        )
        exp.bind(self, "contribution", None)

    def do_get_segmt_color(self, color: Gdk.RGBA, idx_in_gradient: int):    # `do_*` is how you do overrides in PyGObject
        if self.props.disabled:
            avg = (color.red + color.green + color.blue) / 3
            out = Gdk.RGBA()
            out.red = out.green = out.blue = avg
            return out
        else:
            return color

    def begin_load_appstream(self):
        thread = threading.Thread(target=self._threadfn_load_appstream)
        thread.daemon = True
        thread.start()

    def _threadfn_load_appstream(self):
        try:
            appstream_info = json.loads(request.urlopen("https://flathub.org/api/v2/appstream/" + self.props.app_id).read().decode('utf-8'))
            invoke_on_main(self._apply_appstream, (appstream_info,))
            
        except Exception as err:
            print(f'Error fetching information for {self.props.title}:', err)

    def _apply_appstream(self, json_data):
        self.props.title = json_data["name"]

        donate_link = json_data['urls'].get('donation')    # else None

        if donate_link:
            link_parsed = PaymentLink.parse(donate_link, else_custom=True)
            print('====================', donate_link, link_parsed)
            self.props.donate_links[link_parsed.sitename] = link_parsed
            self.notify('donate-links')

    def load_contrib_data(self, contrib_data):
        # First override with scraped data
        if self.props.app_id in contrib_data.apps_scraped:
            for site, link in contrib_data.apps_scraped[self.props.app_id].items():
                link_parsed = PaymentLink.parse(link)
                if link_parsed:
                    self.props.donate_links[site] = link_parsed

        # Then override that with the manual data
        if self.props.app_id in contrib_data.apps:
            for site, link in contrib_data.apps[self.props.app_id].items():
                link_parsed = PaymentLink.parse(link)
                if link_parsed:
                    self.props.donate_links[site] = link_parsed

        self.notify('donate-links')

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
        links_label = Gtk.Label(use_markup=True)
        def update_donate_text(*args):
            links: [(str, PaymentLink)] = list(self.props.app.props.donate_links.items())
            links.sort(key=lambda t: t[0])

            links_label.props.label = ', '.join(f'<a href="{link.url}">{urlparse(link.url).netloc}</a>' for site, link in links)
        exp = Gtk.PropertyExpression.new(
            AppRecord,
            Gtk.PropertyExpression.new(DonationRow, None, "app"),
            "donate-links"
        )
        exp.watch(self, update_donate_text)     # FIXME: Gotta unbind this when the `.app` changes.
        self.append(links_label)

        # Contribution
        l = Gtk.Label()
        def update_label(*args):
            l.props.label = f'${(self.props.contribution / 100):.2f}'
        self.connect('notify::contribution', update_label)
        self.append(l)

        exp = Gtk.PropertyExpression.new(
            AppRecord,
            Gtk.PropertyExpression.new(DonationRow, None, "app"),
            "contribution"
        )
        exp.bind(self, "contribution", self)

@Gtk.Template(resource_path='/com/github/albert-tomanek/letsfundlinux/layout/main.ui')
class MainWindow(Gtk.ApplicationWindow):
    __gtype_name__ = 'MainWindow'

    settings: Gio.Settings

    # Properties
    applications = GObject.Property(type=Gio.ListStore)
    donatable    = GObject.Property(type=Gtk.FilterListModel)
    linux: AppRecord

    total_running_time = GObject.Property(type=int, default=0, blurb="overlap of all apps")
    total_app_time     = GObject.Property(type=int, default=0, blurb="time of all apps summed together")
    donation_total     = GObject.Property(type=int, default=0)

    next_reminder_time = GObject.Property(type=int, default=-1)

    # Widgets
    apps_chart_hole     = Gtk.Template.Child()
    websites_chart_hole = Gtk.Template.Child()

    donate_button     = Gtk.Template.Child()
    donate_amount     = Gtk.Template.Child()
    donate_method     = Gtk.Template.Child()
    donations_list    = Gtk.Template.Child()

    reminder_button   = Gtk.Template.Child()
    reminder_delay    = Gtk.Template.Child()
    reminder_unit_box = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super(Gtk.ApplicationWindow, self).__init__(**kwargs)
        self.init_template()

        self.init_props()

        self.init_ui()
        self.init_gsettings()
        self.do_first_launch_tasks()

        self.contrib_data = ContribData()

        self.begin_load_app_usage()

    def init_props(self):
        self.props.applications = Gio.ListStore(item_type=AppRecord)

        def filter_func(app_record):
            def invoke_update(*args):       # The reason we have to do this so inelegantly is because there is a bug in GTK and either the FilterListModel or the GtkFilter does not respond to changes in properties of objects in the list. https://discourse.gnome.org/t/refresh-filterlistmodel-after-liststore-changed/9291
                filt.changed(Gtk.FilterChange.DIFFERENT)    # Tell anything displaying the filter to reevaluate it
            
            if not 'did_register_update_listener' in dir(app_record):
                app_record.did_register_update_listener = True
                app_record.connect('notify::donate-links', invoke_update)
                app_record.connect('notify::disabled', invoke_update)
            
            return not app_record.props.disabled and (
                any(self.donate_method.props.selected_item.method.sitename == sitename for sitename in list(app_record.props.donate_links.keys())) or
                (self.donate_method.props.selected_item.method.sitename == 'custom' and any(app_record.props.donate_links))
            )
        
        filt = Gtk.CustomFilter.new(filter_func)
        self.props.donatable = Gtk.FilterListModel.new(
            self.props.applications,
            filt
        )

        self.donate_method.connect('notify::selected-item', lambda *args: filt.changed(Gtk.FilterChange.DIFFERENT))
        
        sum = ListSum(self.props.donatable, "running-time", _item_type=AppRecord)
        sum.bind_property("sum", self, "total-app-time")

    def init_ui(self):
        # Chart page
        self.apps_chart = giraffe.AbsolutePie.new(self.props.applications)
        self.apps_chart_hole.append(self.apps_chart)
        self.apps_chart.props.frame_instead_of_popover = True
        self.apps_chart.connect('need-popover-contents', lambda _, s: self.label_app_segmt(s))
        
        # Donate page
        def donate_button_refresh_sensitive():
            self.donate_button.props.sensitive = self.props.donation_total > 0 and self.donate_method.props.selected_item.method.sitename != 'custom'

        # Donate amount
        def on_donation_changed(*args):
            try:
                self.props.donation_total = (float(self.donate_amount.props.text) * 100) // 1
            except ValueError:
                self.props.donation_total = 0
            donate_button_refresh_sensitive()
        self.donate_amount.connect("notify::text", on_donation_changed)

        # Donate method
        methods = Gio.ListStore(item_type=Gtk.StringObject)
        for method in donate_link_types:
            if method.__dict__.get('launch_donation'):      # If the function has actually been implemented
                item = Gtk.StringObject.new(method.text)
                item.method = method
                methods.append(item)
        
        self.donate_method.set_model(methods)

        def on_donate_method_changed(*args):
            donate_button_refresh_sensitive()

        self.donate_method.connect("notify::selected-item", on_donate_method_changed)

        # List
        no_selection = Gtk.NoSelection(model=self.props.donatable)
        self.donations_list.props.model = no_selection
        def setup_row(fac, li):
            li.props.child = DonationRow(self)
        def bind_item(fac, li):
            li.props.child.props.app = li.props.item
        self.donations_list.props.factory = new_signal_list_item_factory(setup=setup_row, bind=bind_item)

        # Reminder page
        self.bind_property('next-reminder-time', self.reminder_button, 'sensitive', GObject.BindingFlags.SYNC_CREATE, lambda _, inp: (inp == -1))
        self.reminder_button.bind_property('sensitive', self.reminder_button, 'label', GObject.BindingFlags.SYNC_CREATE, lambda _, sensitive: 'Ok' if sensitive else 'Reminder set')
        
        def set_reminder(*args):
            WEEK_LENGTH = (60 * 60 * 24 * 7)
            weeks = int(self.reminder_delay.props.text)
            if 0 < weeks <= 30:
                self.next_reminder_time = int(time.time()) + (weeks * WEEK_LENGTH)
        self.reminder_button.connect('clicked', set_reminder)

    def init_gsettings(self):
        self.settings = Gio.Settings.new("com.github.albert-tomanek.letsfundlinux")
        self.settings.bind('reminder-time', self, 'next-reminder-time', Gio.SettingsBindFlags.DEFAULT)
        self.settings.bind('last-donation-amount', self.donate_amount, 'text', Gio.SettingsBindFlags.DEFAULT)

    def do_first_launch_tasks(self):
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
        for app in LMIter(self.props.applications):
            print(app.props.app_id, app.props.disabled)

        encountered_apps: [str] = [app.props.app_id for app in LMIter(self.props.applications)]
        blocked_apps: [str]     = [app.props.app_id for app in LMIter(self.props.applications) if app.props.disabled]
        blocked_apps           += [id for id in self.settings.get_value('app-blocklist') if id not in encountered_apps]    # The list might include apps for which we can not check if they are `.disabled`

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

        l = Gtk.Label(ellipsize=Pango.EllipsizeMode.END, max_width_chars=20)
        segmt.bind_property("title", l, "label", GObject.BindingFlags.SYNC_CREATE)
        b.append(l)

        b.append(Gtk.Label(label=f"{int(segmt.props.running_time // 3600)}h {int((segmt.props.running_time % 3600) // 60)}m"))

        sw = Gtk.Switch(halign=Gtk.Align.CENTER)
        segmt.bind_property('disabled', sw, 'active', GObject.BindingFlags.SYNC_CREATE|GObject.BindingFlags.BIDIRECTIONAL|GObject.BindingFlags.INVERT_BOOLEAN)
        segmt.connect('notify::disabled', self.save_blocklists)
        sw.connect('notify::state', lambda *args: self.apps_chart.force_update())
        b.append(sw)

        return b

    def begin_load_app_usage(self):
        self._update_app_time_handle = GLib.timeout_add(1000/30, self._update_app_time)

        thread = threading.Thread(target=self._threadfn_load_app_usage)
        thread.daemon = True
        thread.start()

    _app_time: {}    # Just used while summing, later copied into ListModel objects. A dict is quicker for incrementing 000s of times than a ListModel

    def _threadfn_load_app_usage(self):
        with open(os.getenv('HOME') + '/.var/app/com.github.alberttomanek.letsfundlinux/data/app_log.txt') as f:
            log = [json.loads(line) for line in f.readlines()]
        
        if len(log) < 2:
            return

        self._app_time = {}
        snapshot_interval = self.settings.get_int('snapshot-interval')
        
        for p, q in zip(log[:-1], log[1:]):
            time.sleep(5 / len(log))    # Make the loading animation last 5s
            timediff = q['time'] - p['time']

            if timediff < 3 * snapshot_interval:   # Suspiciously long intervals mean that the computer was probably off between them.
                self.props.total_running_time += timediff

                # Add the time difference to each of the apps that were running in both snapshots
                for app_id in q['running']:
                    if app_id in p['running']:
                        self._app_time[app_id] = self._app_time.get(app_id, 0) + timediff
        
        GLib.Source.remove(self._update_app_time_handle)

    def _update_app_time(self):
        not_updated_apps = list(self._app_time.keys())

        for app in LMIter(self.props.applications):
            app.props.running_time = self._app_time[app.props.app_id]
            not_updated_apps.remove(app.props.app_id)

        # Create objects for apps not encountered yet
        for app_id in not_updated_apps:
            self.props.applications.append(AppRecord(app_id, self._app_time[app_id], self, self.contrib_data, disabled=(app_id in self.settings.get_value('app-blocklist'))))

        return True     # Keep firing

    # def increment_apps_time(self, app_ids, timediff):
    #     for app_id in app_ids:
    #         print('A', time.time())
    #         extant_record, idx = list_model_find(self.props.applications, lambda record: record.props.app_id == app_id)
            
    #         if extant_record:
    #             extant_record.props.running_time += timediff   # Increase the running time of an app already in our list
    #         else:
    #             self.props.applications.append(AppRecord(app_id, timediff, self.contrib_data, disabled=(app_id in self.settings.get_value('app-blocklist'))))
    #         print('B', time.time())

    def on_app_blocklist_notify(self, *args):
        for app in LMIter(self.props.applications):
            app.disabled = (app.props.title in self.props.app_blocklist.split(','))
        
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

    @Gtk.Template.Callback()
    def begin_donate(self, *args):
        self.donate_method.props.selected_item.method.launch_donation(self.donatable)



app = Gtk.Application(application_id='com.github.albert-tomanek.letsfundlinux')

def on_activate(app):
    win = MainWindow(application=app)
    win.present()
app.connect('activate', on_activate)
app.run(None)