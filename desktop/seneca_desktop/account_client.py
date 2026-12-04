"""Supabase public native client. Session material is persisted through an OS keychain."""
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import sys
import time
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

REDIRECT = 'seneca-study://auth/callback'


class SessionEnded(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class AccountClient:
    def __init__(self):
        config = {}
        if getattr(sys, 'frozen', False):
            path = Path(sys._MEIPASS) / 'seneca-cloud-public.json'
            if path.is_file():
                config = json.loads(path.read_text(encoding='utf-8'))
        address = os.getenv('SENECA_SUPABASE_URL', config.get('url', '')).rstrip('/')
        self.origin = address if urlsplit(address).scheme == 'https' or address == 'http://127.0.0.1:54321' else ''
        self.key = os.getenv('SENECA_SUPABASE_PUBLISHABLE_KEY', config.get('key', ''))
        self.client_id = os.getenv('SENECA_OAUTH_CLIENT_ID', config.get('client_id', ''))
        site = urlsplit(os.getenv('SENECA_SITE_URL', config.get('site', '')))
        self.site = site.geturl() if site.scheme == 'https' and site.hostname else ''
        self.vault = None
        self.session = None
        self.challenge = None

    @property
    def available(self):
        return bool(self.origin and self.key and self.client_id)

    def open_vault(self):
        if sys.platform == 'win32':
            from keyring.backends.Windows import WinVaultKeyring
            self.vault = WinVaultKeyring()
        elif sys.platform == 'darwin':
            from keyring.backends.macOS import Keyring
            self.vault = Keyring()
        else:
            from keyring.backends.SecretService import Keyring
            self.vault = Keyring()
        value = self.vault.get_password('Seneca Cloud', self.origin)
        if value:
            self.session = json.loads(value)

    def persist(self, tokens, owner):
        entry = dict(access_token=tokens['access_token'], refresh_token=tokens['refresh_token'],
                     owner=str(UUID(owner)), expires_at=time.time() + int(tokens['expires_in']))
        self.vault.set_password('Seneca Cloud', self.origin, json.dumps(entry))
        self.session = entry

    def forget(self):
        if self.session:
            self.vault.delete_password('Seneca Cloud', self.origin)
        self.session = None
        self.challenge = None

    def begin(self):
        verifier, state = secrets.token_urlsafe(48), secrets.token_urlsafe(32)
        self.challenge = (verifier, state, time.monotonic() + 600)
        digest = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        return self.origin + '/auth/v1/oauth/authorize?' + urlencode(dict(
            response_type='code', client_id=self.client_id, redirect_uri=REDIRECT, state=state,
            code_challenge=digest, code_challenge_method='S256', scope='email',
        ))

    def callback(self, url):
        parts = urlsplit(url)
        params = parse_qs(parts.query)
        if parts._replace(query='').geturl() != REDIRECT or self.challenge is None:
            return None
        verifier, state, expiry = self.challenge
        if params.get('state') != [state] or time.monotonic() >= expiry:
            return None
        self.challenge = None
        codes = params.get('code', [])
        return (codes[0], verifier) if len(codes) == 1 else None

    def exchange(self, code, verifier):
        tokens = self.request('/auth/v1/oauth/token', dict(
            grant_type='authorization_code', code=code, code_verifier=verifier,
            redirect_uri=REDIRECT, client_id=self.client_id,
        ), form=True)
        user = self.request('/auth/v1/oauth/userinfo', token=tokens['access_token'])
        self.persist(tokens, user['sub'])

    def refresh(self, force=False):
        if force or time.time() >= self.session['expires_at'] - 60:
            tokens = self.request('/auth/v1/oauth/token', dict(
                grant_type='refresh_token', refresh_token=self.session['refresh_token'], client_id=self.client_id,
            ), form=True)
            self.persist(tokens, self.session['owner'])

    def rpc(self, name, data):
        self.refresh()
        try:
            return self.request('/rest/v1/rpc/' + name, data, self.session['access_token'])
        except SessionEnded:
            self.refresh(force=True)
            return self.request('/rest/v1/rpc/' + name, data, self.session['access_token'])

    def request(self, path, data=None, token=None, form=False):
        headers = {'apikey': self.key, 'Accept': 'application/json'}
        if token:
            headers['Authorization'] = 'Bearer ' + token
        body = None
        if data is not None:
            headers['Content-Type'] = 'application/x-www-form-urlencoded' if form else 'application/json'
            body = (urlencode(data) if form else json.dumps(data)).encode()
        request = Request(self.origin + path, data=body, headers=headers)
        try:
            with build_opener(NoRedirect).open(request, timeout=8) as response:
                return json.loads(response.read(2 * 1024 * 1024))
        except HTTPError as error:
            if error.code in (401, 403) or (form and error.code == 400):
                raise SessionEnded() from None
            raise RuntimeError('Supabase request failed') from None
