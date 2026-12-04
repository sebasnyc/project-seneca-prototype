"""Generate the platform-specific quick-start guide for a packaged build."""
import argparse
from pathlib import Path

from seneca_desktop import __version__


def write_readme(destination, platform, *, arch='', minimum=''):
    if platform == 'windows':
        title = 'Windows x64'
        setup = (
            'Extract the entire ZIP and open Seneca.exe. Keep the _internal folder alongside it.\n'
            'No separate Python or Node.js installation is needed. Quit any other copy first.\n'
            'Installed copies can install verified updates. Portable copies update manually.\n'
            'Your Windows-protected profile is stored under %LOCALAPPDATA%\\Seneca.\n'
            'This build targets Windows 11 and has no publisher signature.'
        )
    elif platform == 'macos':
        title = f'macOS {arch}'
        setup = (
            f'Move Seneca.app to Applications. Requires macOS {minimum} or newer.\n'
            'Choose arm64 for Apple Silicon or x86_64 for Intel.\n'
            'This build uses ad-hoc signing. If macOS blocks it, review System Settings →\n'
            'Privacy & Security → Open Anyway.\n'
            'After downloading an update, quit Seneca and replace only Seneca.app.\n'
            'Your encrypted profile stays in ~/Library/Application Support/Seneca and\n'
            'its key stays in Keychain. A new build may ask for Keychain access again.\n'
            'Grant microphone access if you want to use the held microphone.'
        )
    else:
        raise ValueError(f'Unknown package platform: {platform}')
    root = Path(__file__).resolve().parents[1]
    notes = (root / 'docs/packaging/PACKAGED_RELEASE_NOTES.md').read_text(encoding='utf-8')
    contents = notes.removeprefix('# Using this Seneca release\n\n')
    shared = ('Open Settings → Updates to check for a newer release.\n'
              'Use Settings → Privacy & backup to create a password-protected study backup.')
    destination.write_text(f'Seneca {__version__} for {title}\n\n{setup}\n\n{shared}\n\n{contents}', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('platform', choices=['windows'])
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    write_readme(args.destination, args.platform)


if __name__ == '__main__':
    main()
