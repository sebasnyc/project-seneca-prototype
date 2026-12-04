"""Fixed public release channel and strict Windows installer validation."""
from dataclasses import dataclass
import re
from urllib.parse import urlsplit

REPOSITORY = 'sebasnyc/project-seneca-prototype'
RELEASES_URL = f'https://github.com/{REPOSITORY}/releases/latest'
API_URL = f'https://api.github.com/repos/{REPOSITORY}/releases/latest'
MAX_INSTALLER = 512 * 1024 * 1024


def version(value):
    match = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:-beta\.(\d+))?', value) if isinstance(value, str) else None
    if not match:
        raise ValueError('Unsupported release version.')
    major, minor, patch, beta = match.groups()
    return int(major), int(minor), int(patch), beta is None, int(beta or 0)


@dataclass(frozen=True)
class Update:
    version: str
    url: str
    size: int
    sha256: str


def latest_update(data, current, platform_name='win32', machine='x86_64'):
    if not isinstance(data, dict) or data.get('draft') is not False or data.get('prerelease') is not False:
        raise ValueError('Release metadata is not a stable published release.')
    tag = data.get('tag_name')
    newer = version(tag)
    if not newer[3]: raise ValueError('Expected a stable release tag.')
    if newer <= version(current): return None
    if platform_name=='win32':
        name = f'Seneca-{tag.removeprefix("v")}-Windows-x64-Setup.exe'
    elif platform_name=='darwin' and machine in {'arm64','aarch64','x86_64','AMD64'}:
        arch='arm64' if machine in {'arm64','aarch64'} else 'x86_64'
        name=f'Seneca-{tag.removeprefix("v")}-macOS-{arch}.zip'
    else:raise ValueError('Updates are unavailable for this platform or processor.')
    expected = f'https://github.com/{REPOSITORY}/releases/download/{tag}/{name}'
    assets = data.get('assets')
    if not isinstance(assets, list): raise ValueError('Release installer is unavailable.')
    matches = [a for a in assets if isinstance(a, dict) and a.get('name') == name]
    if len(matches) != 1: raise ValueError('Release installer is unavailable.')
    asset = matches[0]
    digest = asset.get('digest', '')
    if asset.get('browser_download_url') != expected or not isinstance(digest, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', digest):
        raise ValueError('Release installer could not be verified.')
    size = asset.get('size')
    if type(size) is not int or not 0 < size <= MAX_INSTALLER:
        raise ValueError('Release installer size is invalid.')
    return Update(tag.removeprefix('v'), expected, size, digest[7:])


def download_url_allowed(value):
    try:
        url = urlsplit(value)
        return (url.scheme == 'https' and url.hostname in {'github.com', 'release-assets.githubusercontent.com'}
                and url.port in (None, 443) and url.username is None and url.password is None and not url.fragment)
    except ValueError:
        return False
