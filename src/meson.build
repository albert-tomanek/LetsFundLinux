python3 = import('python3')

conf = configuration_data()
conf.set('PYTHON', python3.find_python().path())
conf.set('VERSION', meson.project_version())
conf.set('APP_ID', APP_ID)
conf.set('localedir', join_paths(get_option('prefix'), get_option('localedir')))
conf.set('pkgdatadir', pkgdatadir)

binary_name = meson.project_name()

configure_file(
	input: meson.project_name() + '.in',
	output: binary_name,
	configuration: conf,
	install: true,
	install_dir: get_option('bindir')
)

#

drawing_sources = [
	'__init__.py',
	'main.py',
	'misc.py',
]

install_data(drawing_sources, install_dir: moduledir)
