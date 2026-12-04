import unittest
from seneca_desktop.update_core import latest_update,version,download_url_allowed,REPOSITORY


def release(v='99.0.0'):
    name=f'Seneca-{v}-Windows-x64-Setup.exe'
    return {'tag_name':'v'+v,'draft':False,'prerelease':False,'assets':[{'name':name,'browser_download_url':f'https://github.com/{REPOSITORY}/releases/download/v{v}/{name}','size':100,'digest':'sha256:'+'a'*64}]}


class UpdateCoreTests(unittest.TestCase):
    def test_newer_stable_only_and_no_downgrades(self):
        self.assertIsNotNone(latest_update(release('0.7.3'),'0.7.2'))
        self.assertIsNone(latest_update(release('0.7.2'),'0.7.2'))
        self.assertIsNone(latest_update(release('0.7.1'),'0.7.2'))
        for value in ['v1.2.3-beta','1.2',None,'1.2.3;cmd']:
            with self.assertRaises(ValueError):version(value)
        for field in ['draft','prerelease']:
            data=release();data[field]=True
            with self.assertRaises(ValueError):latest_update(data,'0.7.2')
    def test_installer_requires_exact_channel_size_and_digest(self):
        for changes in [{'browser_download_url':'https://other.invalid/app.exe'},{'digest':None},{'digest':'sha256:bad'},{'size':True},{'size':10**12}]:
            data=release();data['assets'][0].update(changes)
            with self.assertRaises(ValueError):latest_update(data,'0.7.2')
        data=release();data['assets']*=2
        with self.assertRaises(ValueError):latest_update(data,'0.7.2')
    def test_updates_accept_prototype_assets_only(self):
        data = release()
        asset = data['assets'][0]
        self.assertIn('/sebasnyc/project-seneca-prototype/', latest_update(data, '0.16.5').url)
        asset['browser_download_url'] = asset['browser_download_url'].replace(
            'project-seneca-prototype', 'project-seneca-downloads')
        with self.assertRaisesRegex(ValueError, 'could not be verified'):
            latest_update(data, '0.16.5')

    def test_redirect_hosts_are_https_only_without_embedded_credentials(self):
        self.assertTrue(download_url_allowed('https://release-assets.githubusercontent.com/fixture?signature=fixture'))
        for url in ['http://github.com/a','https://github.com.evil.invalid/a','https://user:pass@github.com/a','https://github.com:444/a','file:///tmp/test','https://example.org/a']:
            self.assertFalse(download_url_allowed(url))
