"""Opt-in aggregate activity. Payloads are limited to fixed names and counters."""
from collections import Counter
from datetime import datetime
import json
import os
from pathlib import Path
import sys
import tempfile
from urllib.parse import urlsplit
from . import __version__


try:
    TELEMETRY_URL = json.loads(Path(__file__).with_name('release_config.json').read_text(encoding='utf-8'))['telemetry_url']
except (OSError, ValueError, KeyError):
    TELEMETRY_URL = ''


def allowed_endpoint(value):
    try:
        url = urlsplit(value)
        return (value if url.scheme == 'https' and url.hostname and not url.username and not url.password
                and url.port in (None, 443) and not url.query and not url.fragment else '')
    except (ValueError, TypeError):
        return ''


ENDPOINT = allowed_endpoint(TELEMETRY_URL)
COUNTS = frozenset({'blocks_manual', 'blocks_from_nudge', 'captures', 'reviews', 'crashes'})
KINDS = frozenset({'morning', 'before_class', 'after_class', 'study_gap', 'deadline', 'review', 'weekly'})
NUDGE_COUNTS = frozenset(f'{kind}_{action}' for kind in KINDS
                         for action in ('shown', 'accepted', 'dismissed'))


class Usage:
    def __init__(self, owner):
        self.owner = owner
        self.network = None
        self.timer = None

    @property
    def enabled(self):
        return self.owner.profile is not None and self.owner.profile.data.get('usage_opt_in') is True

    def path(self):
        return self.owner.profile.file.root / 'usage-counts.json'

    def saved(self):
        if not self.enabled:
            return {}
        try:
            path = self.path()
            if not path.is_symlink() and path.stat().st_size <= 4096:
                saved = json.loads(path.read_text(encoding='utf-8'))
                if isinstance(saved, dict):
                    return saved
        except (OSError, ValueError):
            pass
        return {}

    def last(self):
        saved = self.saved()
        return self.payload(saved.get('day', ''), saved) if saved else {}

    def payload(self, day, counts):
        result = {'day': day if isinstance(day, str) and len(day) == 10 else '',
                  'days_active': 1, 'app_version': __version__, 'os': sys.platform}
        for field in COUNTS | NUDGE_COUNTS:
            value = counts.get(field)
            if type(value) is int and 0 < value <= 100000:
                result[field] = value
        return result

    def record(self, field=None, amount=1):
        if not self.enabled:
            return
        now = datetime.now().astimezone().date().isoformat()
        saved = self.saved()
        current = saved.get('day') == now
        if saved and not current:
            self.flush()
        counts = Counter(self.payload(now, saved) if current else {})
        if field in COUNTS | NUDGE_COUNTS and type(amount) is int and 0 < amount <= 1000:
            counts[field] = min(100000, counts[field]+amount)
        payload = self.payload(now, counts)
        if current and isinstance(saved.get('sent'), dict):
            payload['sent'] = saved['sent']
        if self.write(payload) and ENDPOINT and not self.network:
            from PySide6.QtCore import QTimer
            if self.timer is None:
                self.timer = QTimer(self.owner)
                self.timer.setSingleShot(True)
                self.timer.timeout.connect(self.flush)
            if not self.timer.isActive():
                self.timer.start(30_000)

    def write(self, payload):
        path = self.path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.is_symlink():
                return False
            handle, temporary = tempfile.mkstemp(prefix='.usage-', dir=path.parent)
            try:
                with os.fdopen(handle, 'w', encoding='utf-8') as stream:
                    json.dump(payload, stream, sort_keys=True)
                os.replace(temporary, path)
            finally:
                Path(temporary).unlink(missing_ok=True)
        except OSError:
            return False
        return True

    def flush(self, on_finished=None):
        if not self.enabled or not ENDPOINT or self.network:
            return False
        saved = self.saved()
        if not saved:
            return False
        payload = self.payload(saved.get('day'), saved)
        if not payload['day']:
            return False
        sent = saved.get('sent', {})
        sent = sent if isinstance(sent, dict) else {}
        delta = {}
        for field in {'days_active'} | COUNTS | NUDGE_COUNTS:
            value = sent.get(field, 0)
            already_sent = value if type(value) is int and 0 <= value <= 100000 else 0
            if payload.get(field, 0) > already_sent:
                delta[field] = payload[field] - already_sent
        if not delta:
            return False
        from PySide6.QtCore import QUrl, QByteArray
        from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
        manager = QNetworkAccessManager(self.owner)
        request = QNetworkRequest(QUrl(ENDPOINT))
        request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, 'application/json')
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setRawHeader(b'X-Seneca-Counts', b'aggregate-v1')
        request.setTransferTimeout(1800 if on_finished else 10000)
        report = {**delta, 'app_version': payload['app_version'], 'os': payload['os']}
        reply = manager.post(request, QByteArray(json.dumps(report, separators=(',', ':')).encode()))
        self.network = (manager, reply)

        def finished():
            self.network = None
            status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            success = reply.error() == QNetworkReply.NetworkError.NoError and status is not None and 200 <= status < 300
            reply.deleteLater()
            manager.deleteLater()
            if success and self.enabled:
                current = self.saved()
                if current.get('day') == payload['day']:
                    current['sent'] = {**sent, **{field: payload[field] for field in delta}}
                    self.write(current)
            if on_finished:
                on_finished()

        reply.finished.connect(finished)
        return True

    def record_crashes(self):
        recorder = self.owner.crash_recorder
        if not recorder or not self.enabled:
            return
        try:
            reports = [row for row in recorder.store.load() if row.get('kind') in {'python_main', 'python_worker', 'renderer', 'previous_session_ended'}]
        except (ValueError, OSError):
            return
        seen = set(self.owner.profile.data.get('counted_crash_reports', []))
        identities = [row['id'] for row in reports][:30]
        count = sum(identity not in seen for identity in identities)
        self.owner.profile.put('counted_crash_reports', identities)
        if count:
            self.record('crashes', count)

    def delete(self):
        if not self.owner.profile:
            return
        self.owner.profile.put('usage_opt_in', False)
        self.owner.profile.data.pop('counted_crash_reports', None)
        saved = self.owner.profile.flush()
        if self.timer:
            self.timer.stop()
        if self.network:
            self.network[1].abort()
        try:
            self.path().unlink(missing_ok=True)
        except OSError:
            return False
        return saved
