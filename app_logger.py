#!/bin/env python3

from subprocess import check_output;
run = lambda cmd: check_output(shlex.split(cmd)).decode('utf8')

import shlex;
import json, time, os;
import time

import gi
from gi.repository import Gio, GLib, GObject
import dbus
from dbus.mainloop.glib import DBusGMainLoop

DBusGMainLoop(set_as_default=True)

class BackgroundHelper(GObject.Object):
    __gtype_name__ = 'BackgroundHelper'

    reminder_time = GObject.Property(type=int, default=-1)
    interval = GObject.Property(type=int, default=-1)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.props.reminder_time, self.props.interval = -1, -1

        settings = Gio.Settings.new("com.github.albert-tomanek.letsfundlinux")
        settings.bind('snapshot-interval', self, 'interval', Gio.SettingsBindFlags.DEFAULT)
        # self.props.interval = 10
        settings.bind('reminder-time', self, 'reminder_time', Gio.SettingsBindFlags.DEFAULT)

    def snapshot_running_apps(self):
        running = []
        for line in run('flatpak-spawn --host flatpak ps -v --columns=application,active,background').splitlines():
            if line.split('\t')[0] != "com.github.alberttomanek.letsfundlinux":
                running.append(line.split('\t')[0])

        data = {
            "time": int(time.time()),
            "running": list(set(running)),
        }

        with open(os.getenv('HOME') + '/.var/app/com.github.alberttomanek.letsfundlinux/data/app_log.txt', 'a+') as f:
            f.write(json.dumps(data) + '\n')

        print('snapshotted running apps', time.time())

        # Also check if notif should be launched
        if self.props.reminder_time != -1:
            if int(time.time()) > self.props.reminder_time:
                self.send_notification()
                self.reminder_time = -1

        return True

    def run(self):

        # Register notification button callback
        bus = dbus.SessionBus()
        bus.add_signal_receiver(
            handler_function=self.on_notif_button,
            dbus_interface="org.freedesktop.portal.Notification",
            signal_name="ActionInvoked"
        )

        # Trigger snapshot periodically
        GLib.timeout_add(1000 * self.props.interval, self.snapshot_running_apps)

        loop = GLib.MainLoop()
        loop.run()

    def send_notification(self):
        # https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Notification.html
        bus = dbus.SessionBus()
        proxy = bus.get_object("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop")
        interface = dbus.Interface(proxy, dbus_interface="org.freedesktop.portal.Notification")

        interface.AddNotification('1', {
            "title": dbus.String("abc"),
            "body": dbus.String("123"),
            "icon": dbus.String("x-office-document-template"),
            "default-action": 'open-app',
            "buttons": dbus.Array(
                [
                    {
                        "label": dbus.String("Donate now"),
                        "action": dbus.String("open-app")
                    },
                    {
                        "label": dbus.String("Tomorrow"),
                        "action": dbus.String("snooze")
                    }
                ],
                signature="a{sv}"
            )
        })

    def on_notif_button(self, notification_id, action_name):
        print(f"Notification {notification_id} action triggered: {action_name}")

bh = BackgroundHelper()
bh.run()
