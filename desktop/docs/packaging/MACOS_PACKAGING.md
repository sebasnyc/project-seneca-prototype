# Seneca for macOS

Seneca 0.11.1 uses the same original private source and second-brain/school-day features as Windows. The `macOS package` workflow builds and tests separate native **arm64** (Apple Silicon) and **x86_64** (Intel) bundles. Both 0.11.1 downloads require **macOS 14 or newer**. The build audits every bundled native library and declares its actual minimum macOS in the bundle, README and build-info file. Each architecture must pass its own frozen-app checks before distribution. Source checks on Linux do not establish Mac acceptance.

Download the matching ZIP from the public downloads repo, expand it and move **Seneca.app** to **Applications**. Python and Node are unnecessary. The source repo also retains the private Actions build artifacts. Never download a Windows Setup.exe for Mac.

These prototypes are **ad-hoc signed, without Developer ID signing or notarization**. macOS may block the app. After checking its source and checksum, review **System Settings → Privacy & Security → Open Anyway** and follow the macOS confirmation. Do not disable Gatekeeper. A new unsigned build may ask for Keychain access again. No screen-recording or Accessibility permission is required.

Data is encrypted under `~/Library/Application Support/Seneca`, with a random encryption key in the current user's Keychain. Replacing the app leaves both intact. Do not delete the Keychain item or data folder. Denied/missing keys preserve saved files and prevent overwriting them. Seneca does not silently import Windows DPAPI profiles; use a reviewed password backup to transfer study data, then configure connections on the Mac.

**Help & About → Updates** checks the fixed public channel for the exact Mac/processor ZIP, downloads it and verifies the declared size and GitHub SHA-256. Save the verified ZIP, quit Seneca, expand it and replace the old app in Applications. Automatic app replacement is not included. Windows retains its separately verified idle installer flow.

Login startup uses only Seneca's per-user LaunchAgent after the app is in `/Applications` or `~/Applications`. Disable it in Settings before removing the app, or remove only `~/Library/LaunchAgents/org.senecaproject.Seneca.login.plist`. No administrator rights or background service are installed. Windows window/taskbar perching, Windows global quick-help and Defender/connection commands are unavailable; local file hashes remain available.

To run source: install Python 3.12, open `scripts/macos/setup-macos.command`, then `scripts/macos/launch-macos.command`. Intel source builds also need Rust and Homebrew OpenSSL 3 for cryptography; binary app downloads need neither. Source launch is intended for development; `.app` downloads have the correct bundle identity and microphone permission description.

## Manual acceptance still required

- Physical Apple Silicon/Intel Mac: first launch/Gatekeeper, Dock/menu-bar icon, transparent avatar, clicking/dragging, Retina/multiple displays, sleep/wake and long sessions.
- First Keychain grant, rejected grant, app upgrade access prompts, preserved notes/connections and backups on a real account.
- Login startup/disable and app removal in Applications; no background restart loop.
- Actual held microphone, privacy prompt, system speech/device selection and optional configured providers.
- Download/verify/save/quit/manual replacement, interrupted downloads and offline/error recovery.

CI fixtures use disposable data and do not record real microphones, call AI services or establish audio/model quality. Build/test provenance is in TEST_STATUS.md and qa/.
