#!/bin/env python3

from subprocess import check_output;
run = lambda cmd: check_output(shlex.split(cmd)).decode('utf8')

import shlex;
import json, time, os;
import time

import gi
from gi.repository import Gio, GLib, GObject
import dbus

class BackgroundHelper(GObject.Object):
    __gtype_name__ = 'BackgroundHelper'

    reminder_time = GObject.Property(type=int, default=-1)
    interval = GObject.Property(type=int, default=-1)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.props.reminder_time, self.props.interval = -1, -1

        settings = Gio.Settings.new("com.github.albert-tomanek.letsfundlinux")
        settings.bind('snapshot-interval', self, 'interval', Gio.SettingsBindFlags.DEFAULT)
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

    def run(self):
        while True:
            self.snapshot_running_apps()
            print('snapshotted running apps', time.time())

            if self.props.reminder_time != -1:
                if int(time.time()) > self.props.reminder_time:
                    self.send_notification()
                    self.reminder_time = -1

            time.sleep(self.props.interval)

    def send_notification(self):
        pass
        # Doesn't work within flatpak for some reson
        # # https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Notification.html
        #
        # bus = dbus.SessionBus()
        # proxy = bus.get_object("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop")
        # interface = dbus.Interface(proxy, dbus_interface="org.freedesktop.portal.Notification")
        #
        # interface.AddNotification('1', {'title': 'abc', 'body': '123'})

bh = BackgroundHelper()
bh.run()