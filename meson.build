# Meson code stolen from https://github.com/maoschanz/drawing/

project('letsfundlinux', version: '0.1')

APP_ID = 'com.github.albert-tomanek.letsfundlinux'

gnome = import('gnome')

meson.add_install_script('postinstall.py')

pkgdatadir = join_paths(get_option('prefix'), get_option('datadir'), meson.project_name())
moduledir = join_paths(pkgdatadir, 'app')

subdir('src')
subdir('data')
