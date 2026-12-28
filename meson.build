project('semita',
  version: '0.3.1',
  meson_version: '>= 1.0',
  license: 'AGPL-3.0-or-later',
)

base_id = 'de.nexumia.Semita'
# Nightly app next to the stable one.
nightly = get_option('profile') == 'development'
app_id = nightly ? base_id + '.Devel' : base_id

python = import('python').find_installation('python3')
pythondir = python.get_install_dir()

# The whole package folder, so that a new module needs no line here.
install_subdir('semita',
  install_dir: pythondir,
  exclude_files: ['config.py', 'config.py.in'],
  exclude_directories: ['__pycache__'],
)

conf = configuration_data()
conf.set('PYTHON', python.full_path())
conf.set('PYTHONDIR', get_option('prefix') / pythondir)
configure_file(
  input: 'data/semita.in',
  output: 'semita',
  configuration: conf,
  install: true,
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x',
)

config = configuration_data()
config.set('APP_ID', app_id)
config.set('BUILD_LABEL', get_option('build_label'))
configure_file(
  input: 'semita/config.py.in',
  output: 'config.py',
  configuration: config,
  install: true,
  install_dir: pythondir / 'semita',
)

if nightly
  variant = [python, files('build-aux/nightly.py'), '@INPUT@', '@OUTPUT@', app_id]
  desktop = configure_file(input: 'data' / base_id + '.desktop',
    output: app_id + '.desktop', command: variant)
  metainfo = configure_file(input: 'data' / base_id + '.metainfo.xml',
    output: app_id + '.metainfo.xml', command: variant)
else
  desktop = files('data' / base_id + '.desktop')
  metainfo = files('data' / base_id + '.metainfo.xml')
endif
install_data(desktop, install_dir: get_option('datadir') / 'applications')
install_data(metainfo, install_dir: get_option('datadir') / 'metainfo')
icons = get_option('datadir') / 'icons/hicolor'
install_data('data/icons/hicolor/scalable/apps' / base_id + '.svg',
  install_dir: icons / 'scalable/apps', rename: app_id + '.svg')
install_data('data/icons/hicolor/symbolic/apps' / base_id + '-symbolic.svg',
  install_dir: icons / 'symbolic/apps', rename: app_id + '-symbolic.svg')
# Icons only the app itself uses; Flatpak does not export them.
foreach name : ['ahead', 'categories', 'elevator', 'first-aid', 'locate-follow', 'locate-none',
    'locate-off', 'locate-on', 'locate-search', 'route', 'schedule', 'stairs', 'swap',
    'toilets']
  install_data('data/icons/hicolor/symbolic/apps/semita-' + name + '-symbolic.svg',
    install_dir: icons / 'symbolic/apps')
endforeach
