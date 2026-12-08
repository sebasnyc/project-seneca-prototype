# Seneca

![Seneca Home showing Today, the next study action, and deadlines](images/home.jpg)

- See what to study next alongside your classes, deadlines, and review queue.
- Ask a question from the desktop companion or continue in Home.
- Save class notes and captures, and bring difficult material back for review.

## Download Seneca

[Open the prototype repository’s releases](https://github.com/sebasnyc/project-seneca-prototype/releases)

Choose the file for your device under **Assets**.

| Platform | File |
| --- | --- |
| Windows x64 | `Windows-x64-Setup.exe` or `Windows-x64-Portable.zip` |
| Mac with Apple Silicon | `macOS-arm64.zip` |
| Mac with Intel | `macOS-x86_64.zip` |

Install 0.16.6 or newer once from the prototype repository to switch an older installation to the new release feed. After that, installed copies can check for the latest stable release in Settings → Updates. Windows installed copies can install the update there. On Mac, Seneca downloads and verifies the update for your processor, then you replace the app in Applications.

**Desktop & mobile releases:** [Seneca 0.18.0](release-notes/0.18.0.md) adds **offline textbook packs**: 59 free OpenStax packs installable from **Settings → Textbooks** and cited in tutor answers. [Seneca 0.17.0](release-notes/0.17.0.md) upgrades math, chemistry (`\ce`, `\pu`, reactions, ions), and physics (`\ket`, `\hbar`, derivatives, vectors) rendering across desktop, mobile, and web, fixes **Start study block**, wires **Quizzes**, **BibTeX/RIS import**, and **E2EE Phone Sync** into the desktop UI, and includes `Seneca-0.17.0-Android.apk`. [Seneca 0.16.9](release-notes/0.16.9.md) adds the **Quiz Engine & FSRS** workflow, offline sync, and desktop E2EE `phone_sync` bridge. [Seneca 0.16.5](https://github.com/sebasnyc/project-seneca-prototype/releases/tag/desktop-preview-0.16.5) includes Opportunities, Cloud Study and local tutor training in one app ([Release notes](release-notes/0.16.5.md)). [Seneca 0.16.7](release-notes/0.16.7.md) adds **Engineering Assistant** (`Projects` in Home, 13 starter guides, and the connected LLM **AI Project Builder**). Starting with 0.16.6, the in-app updater checks the prototype repository for stable releases. [Desktop releases](https://github.com/sebasnyc/project-seneca-prototype/releases)

[Legacy releases](https://github.com/sebasnyc/project-seneca-downloads/releases) · [0.15.0 prerelease](https://github.com/sebasnyc/project-seneca-downloads/releases/tag/v0.15.0)

**Windows 11 x64.** Choose Setup.exe to install or the complete Portable.zip to run without installing.

**macOS 14 or newer.** Choose arm64 for Apple Silicon or x86_64 for Intel. Expand the ZIP and move Seneca.app to Applications.

Seneca saves study data on your device. You review the text before sending a cloud tutor request.

[Challenge source and demo guide](https://github.com/sebasnyc/project-seneca-prototype) · [Release history](CHANGELOG.md) · [License](LICENSE.md) · [Artwork and credit](NOTICE.txt)

## Publish a desktop release

Run **Seneca desktop packages** on `main`. When it finishes, run **Stage desktop release** with its run ID, the package version, and the desired channel. The stable channel requires successful Windows x64, Apple Silicon, and Intel Mac jobs. Review the draft and publish the stable release as **Latest** in this repository. Desktop updates and the website use the latest stable release. Previews are available as manual downloads.
