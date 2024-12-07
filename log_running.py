#!/bin/env python3

from subprocess import check_output;
import shlex;
import json, time, os;

run = lambda cmd: check_output(shlex.split(cmd)).decode('utf8');

running = []
for line in run('flatpak ps -v --columns=application,active,background').splitlines():
    running.append(line.split('\t')[0])

data = {
    "time": int(time.time()),
    "running": list(set(running)),
}

with open(os.path.dirname(__file__) + '/app_log.txt', 'a+') as f:
    f.write(json.dumps(data) + '\n')
