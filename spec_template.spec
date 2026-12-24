# PyInstaller spec template
# Variables: {{APP_NAME}}, {{APP_VERSION}}, {{DATAS}}, {{ICON_FILE}}, {{SEP}}, {{STRIP_OPTION}}

# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis([
    '{{ENTRY_SCRIPT}}',
],
    pathex=[],
    binaries=[],
    datas={{DATAS}},
    hiddenimports={{HIDDEN_IMPORTS}},
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes={{EXCLUDES}},
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    exclude_binaries=True,
    name='{{APP_NAME}}',
    debug=False,
    bootloader_ignore_signals=False,
    strip={{STRIP_OPTION}},
    upx=True,
    console=False,
    icon='{{ICON_FILE}}'
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip={{STRIP_OPTION}},
    upx=True,
    name='{{APP_NAME}}'
)
