# Release guide

This project produces two related artifacts:

- `dist\STT Dictator\STT Dictator.exe` plus its required `_internal` folder
- `dist\STT-Dictator-Setup.exe`, the self-contained Next/Back wizard

Distribute the installer for normal users. If distributing the raw standalone app, zip the entire `STT Dictator` folder; the EXE cannot run without its adjacent runtime files.

## 1. Choose a version

Use semantic versioning: `MAJOR.MINOR.PATCH`.

Update all version locations together:

- `pyproject.toml` → `project.version`
- `src/stt_dictator/__init__.py` → `__version__`
- `packaging/installer.nsi` → `PRODUCT_VERSION`

Review user-facing changes, configuration migrations, privacy implications, and documentation before building.

## 2. Use a clean, reproducible environment

Start from a clean source checkout and create the project-local environment:

```powershell
.\scripts\install.ps1
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Do not include `.venv`, `.tools`, `.downloads`, local config, `.env`, logs, models, or previous `build`/`dist` output in source archives.

Record the Python version used for the build. Native/PyInstaller artifacts are platform-specific; build the Windows x64 installer on Windows x64.

## 3. Run automated checks

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check src tests
```

Stop on any failure. `scripts/build.ps1` and `scripts/build-installer.ps1` check native-process exit codes rather than printing success after a failed compiler/test command.

## 4. Build the application

```powershell
.\scripts\build.ps1
```

Or, after tests have already run:

```powershell
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean packaging\stt-dictator.spec
```

Inspect `build\stt-dictator\warn-stt-dictator.txt`. Many optional platform-module warnings are expected, but investigate newly missing runtime dependencies. Confirm PortAudio is present under `_internal\_sounddevice_data`.

Validate packaged config handling:

```powershell
$Process = Start-Process `
  -FilePath ".\dist\STT Dictator\STT Dictator.exe" `
  -ArgumentList '--config','".\dist\smoke-config.toml"','--validate-config' `
  -Wait -PassThru
$Process.ExitCode
Remove-Item ".\dist\smoke-config.toml" -ErrorAction SilentlyContinue
```

The expected exit code is 0.

## 5. Build the installer

```powershell
.\scripts\build-installer.ps1
```

The script downloads project-local NSIS 3.11 into `.tools` if needed. It does not install NSIS system-wide. The definition is `packaging\installer.nsi`.

The installer:

- Uses per-user `%LOCALAPPDATA%\Programs\STT Dictator` by default
- Requires no administrator elevation
- Offers desktop and optional Windows-startup shortcuts
- Creates Start Menu and installed-apps entries
- Preserves `%APPDATA%\STT Dictator` during upgrade/uninstall
- Includes the README and an uninstaller

The Whisper executable/model are external runtime assets, not silently downloaded by the installer. Follow the main README to install them, or configure a cloud provider. Do not claim the installer alone includes offline inference unless those assets have explicitly been added to the package.

## 6. Perform manual release testing

Use [Windows smoke test](WINDOWS_SMOKE_TEST.md). At minimum, verify:

- App startup and one-instance enforcement
- Hold and hands-free dictation
- Cancellation and normal Ctrl shortcuts
- Local offline transcription or the configured cloud backend
- Insertion into Notepad and a browser
- Settings GUI Apply/Save/Cancel
- Startup registration
- Install over an existing version without losing config/model files
- Uninstall preserving `%APPDATA%\STT Dictator`

Test the actual installer in a clean user account or VM when possible. A source test does not prove packaged DLL discovery or installer behavior.

## 7. Hash and sign artifacts

The build script prints the installer SHA-256. Generate it again for release notes:

```powershell
Get-FileHash ".\dist\STT-Dictator-Setup.exe" -Algorithm SHA256
```

Publish the exact hash with the exact file. Rebuilding changes the hash.

Unsigned builds can trigger SmartScreen. For public distribution, sign both the application and installer with a trusted code-signing certificate using your organization's standard process, then verify:

```powershell
Get-AuthenticodeSignature ".\dist\STT-Dictator-Setup.exe"
```

Do not store signing private keys in the repository. Signing after hashing changes the file, so sign first and hash the final artifact.

## 8. Publish a GitHub release

Recommended release assets:

- `STT-Dictator-Setup.exe`
- `STT-Dictator-Setup.exe.sha256.txt`
- Optional portable ZIP containing the entire standalone folder
- Release notes with features, fixes, known issues, backend setup, and test evidence

Do not upload `.env`, user config, recorded audio, logs, raw model downloads, or signing credentials. Source tags alone do not include the generated installer; upload it explicitly as a release asset.

## Release checklist

- [ ] Versions updated consistently
- [ ] Changelog/release notes prepared
- [ ] Tests and Ruff pass
- [ ] Standalone build validated
- [ ] Installer builds successfully
- [ ] Manual Windows smoke test passed
- [ ] Upgrade and uninstall behavior checked
- [ ] Offline/cloud claims match the packaged assets
- [ ] Final artifacts signed, if available
- [ ] Final SHA-256 recorded after signing
- [ ] Release contains no secrets or private user data
