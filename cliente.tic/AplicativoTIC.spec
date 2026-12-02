# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('app.html', '.'), ('globo.html', '.'), ('logo.png', '.'), ('dashboard.html', '.'), ('icono.ico', '.'), ('base_tic.json', '.')]
binaries = []
hiddenimports = ['servidor_tic', 'flask', 'flask_cors', 'waitress', 'psycopg2']
tmp_ret = collect_all('customtkinter')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('webview')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['main.py'],
    pathex=['..'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'webview.platforms.android',
        'webview.platforms.cocoa',
        'webview.platforms.gtk',
        'webview.platforms.qt',
        'webview.platforms.cef',
    ],
    noarchive=False,
    optimize=0,
)
# El salón solo abre un PNG. Estos códecs no se usan y pesan varios megas.
fuera = ('_avif', '_webp', '_imagingcms')
a.binaries = [b for b in a.binaries if not any(x in b[0].lower() for x in fuera)]
a.datas = [d for d in a.datas if not any(x in d[0].lower() for x in fuera)]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AplicativoTIC',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['icono.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='AplicativoTIC',
)
