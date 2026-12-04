# Windows builds, saved data and updates

Seneca’s source stays private. Team members can install from the public [downloads repo](https://github.com/sebasnyc/project-seneca-downloads/releases/latest) without GitHub access to the source. The same binary can also be shared through private release/build artifacts. It needs no Python or Node installation.

## Install

Download **Seneca-0.7.2-Windows-x64-Setup.exe**, quit older Seneca sessions and install into the existing folder. There is no need to uninstall first. Windows builds are unsigned prototype candidates; publisher/reputation warnings are possible. The app and shortcuts use a stable Windows taskbar identity.

For a portable copy, extract the complete **Seneca-0.7.2-Windows-x64-Portable.zip** and run `Seneca/Seneca.exe`, keeping `_internal` beside it. Extract newer portable copies into a separate folder and quit the old copy first. Installed and portable copies on the same Windows account share the same protected profile and single-instance namespace.

## Saved data

The installer owns the app directory, not `%LOCALAPPDATA%\Seneca`. Connections, API keys, completed chat, pending/unsent drafts, note-editor text, study/focus settings and companion preferences are protected in `profile.dat` with current-user Windows DPAPI. `profile.bak` retains a recovery save. Writes are atomic; failed saves preserve previous data and block automatic installation. Unknown newer schemas and unreadable profiles are kept rather than overwritten. Profiles are account-bound and should not be copied to another person as a configuration file. Restoring does not replay questions or enable voice; focus resumes paused.

Installer replacement and uninstall leave this data directory alone. Versions 0.7.1 and earlier had no persistent profile; their discarded session data cannot be recovered, so configure once after upgrading to 0.7.2.

## Automatic updates

Installed Windows copies check the fixed public `sebasnyc/project-seneca-downloads` latest-release endpoint ten seconds after startup and every six hours while enabled. No GitHub login/token, chat or API credentials are sent. Only newer stable versions with an exact installer URL/name, bounded size and GitHub SHA-256 digest are accepted. Installer downloads follow only allowed HTTPS GitHub release hosts. Hash/size failure or cancellation discards the download.

Automatic installation waits for two minutes of Windows input inactivity, no modal dialog, and no active tutor, focus, voice or file operation. Seneca flushes the current profile and rehashes the downloaded bytes before launching the fixed per-user installer command, quitting and restarting. Settings → Updates provides immediate check/download/install, cancellation and an automatic-update toggle. Portable/source copies use browser/manual installation.

## Build and validate

The private **Windows package** workflow runs on Windows Server 2022 x64 with Python 3.12, PyInstaller, Qt 6.8.3 and Inno Setup. It verifies source integrity, Python tests, avatar tests, JavaScript syntax and bundle freshness. Actual frozen checks cover assets/fonts/math, student protocol, synthetic voice and native animation. A separate qwindows launch inspects the real HWND tool-window exclusion bit and stable process AppUserModelID.

The installer test can take an older successful build run as `baseline_run_id`, install/check that EXE and upgrade in place. It also seeds a disposable real-DPAPI profile, restores it in a separate EXE launch, reinstalls the candidate, verifies unchanged profile bytes and restores again. Uninstall must retain both the user-note fixture and protected profile.

**Windows package** artifacts remain private for 14 days. **Seneca-Windows-x64** contains the portable ZIP, setup EXE, SHA256SUMS.txt and build-info.json with the exact source commit. **Seneca-Windows-QA** contains reports and own-window renders. Source-manifest verification is not EXE signing or publisher authentication.

Publishing a public release is a separate explicit maintainer action after build QA passes. The downloads repo’s publishing workflow accepts only the binary-only artifact archive, verifies its independent SHA-256 and both inner file hashes, uploads exactly four assets, checks uploaded GitHub digests and then publishes the completed release. No app source, chat, profile or API key is included. The private-release publishing workflow remains available for a mirror.

After publication, **Verify public updater** downloads the actual frozen EXE and runs `--update-smoke`: an explicitly older-version comparison fixture checks the real public API, downloads actual installer bytes over HTTPS and verifies their hash/size. It never installs, uses a user profile or contacts a tutor. Full interactive Windows 11 update/restart, pinning, mixed DPI, live providers and audio hardware remain separate acceptance work.

## Local Windows development

Run `scripts/windows/setup-windows.cmd`, then `scripts/windows/build-windows.cmd`; Inno Setup 6 and `scripts/windows/build-installer-windows.cmd` create the installer. Example portable QA:

```powershell
./tools/check_windows_package.ps1 -Executable dist/Seneca/Seneca.exe -Output qa/windows-portable-package.json
```

`--profile-smoke` requires an explicitly named disposable QA directory and seed/verify phase. Normal smoke modes load no saved user profile. `--update-smoke` is an explicit real public download check and never launches an installer.

## License and identity

The selected friendly ivory/gold/charcoal icon has no separate gold dot. The approved avatar and original assets are preserved. PolyForm Noncommercial 1.0.0, the exact Sebastian Canales copyright line, required Seneca project credit and owner artist/rightsholder notice are included in LICENSE.md and NOTICE.txt. Third-party notices retain their own authors and terms.

## Verified 0.8.0 candidate

Windows run [44012811804](https://github.com/sebasnyc/project-seneca/actions/runs/44012811804) builds commit `281b95f5ad8ab25fa6eb29d23a31a57131197b1f`. It passes the frozen workspace/document/quick-chat flow, native taskbar and prior app checks, then actual 0.7.2 → 0.8.0 installation/profile migration, relaunch/reinstall, uninstall preservation and startup-entry cleanup. See `qa/windows-workspace-0.8/provenance.json` and TEST_STATUS.md. The installer and portable ZIP are unsigned. Human Windows 11, live providers and physical audio acceptance are separate.

## Verified 0.9.0 candidate

[Run 44083023878](https://github.com/sebasnyc/project-seneca/actions/runs/44083023878) builds `890c7bc407fe39199f307d581a7ce1351a4e7b96` and passes frozen daily/workspace/provider/audio fixtures, native taskbar checks, 0.8.0 → 0.9.0 installer/profile restoration, reinstall/uninstall preservation and startup cleanup. The portable EXE's numeric Windows version resource is also verified as 0.9.0.0. See `qa/windows-daily-0.9/provenance.json`. Builds remain unsigned; Windows 11/hardware/live provider acceptance is separate.
