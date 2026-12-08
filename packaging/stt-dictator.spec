# Build from the repository root: pyinstaller packaging/stt-dictator.spec
# The contributed sounddevice hook bundles PortAudio automatically.
a = Analysis(
    ["../run.pyw"],
    pathex=["../src"],
    binaries=[],
    datas=[("../config.example.toml", "."), ("../.env.example", ".")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "ruff"],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="STT Dictator",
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
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="STT Dictator",
)
