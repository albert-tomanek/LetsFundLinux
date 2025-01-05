#!/bin/env python3

from subprocess import check_output;
import shlex;
import json, time, os;
import time

run = lambda cmd: check_output(shlex.split(cmd)).decode('utf8');

def snapshot_running_apps():
    running = []
    for line in run('flatpak-spawn --host flatpak ps -v --columns=application,active,background').splitlines():
        running.append(line.split('\t')[0])

    data = {
        "time": int(time.time()),
        "running": list(set(running)),
    }

    with open(os.getenv('HOME') + '/.var/app/com.github.alberttomanek.letsfundlinux/data/app_log.txt', 'a+') as f:
        f.write(json.dumps(data) + '\n')

while True:
    snapshot_running_apps()
    print('snapshotted running apps', time.time())
    time.sleep(5 * 60)