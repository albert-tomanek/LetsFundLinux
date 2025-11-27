# letsfundlinux.desktop

desktop_file = meson.project_name() + '.desktop'

install_data(
    desktop_file,
    install_dir: get_option('datadir') / 'applications'
)

desktop_utils = find_program('desktop-file-validate', required: false)
if desktop_utils.found()
	test('Validate desktop file', desktop_utils, args: [desktop_file])
endif

# letsfundlinux.gschema.xml

install_data(meson.project_name() + '.gschema.xml', install_dir : get_option('datadir') / 'glib-2.0' / 'schemas')
gnome.post_install(
	glib_compile_schemas: true
)

# letsfundlinux.gresource.xml

gnome.compile_resources(meson.project_name(),
	meson.project_name() + '.gresource.xml',
	gresource_bundle: true,
	install: true,
	install_dir: pkgdatadir,
)

# Icon

install_data('letsfundlinux.svg', install_dir: join_paths(get_option('datadir'), 'icons/hicolor/scalable/apps'))
