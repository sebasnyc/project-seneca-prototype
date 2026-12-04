"""Opt-in, ephemeral LAN study rooms using pinned TLS and individual invites."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
from ipaddress import ip_address
import json
from pathlib import Path
import re
import secrets
import socket
import ssl
from tempfile import TemporaryDirectory
import threading
import time

from .workspace_core import text, validate_practice

MAX_PAYLOAD = 384 * 1024
TOKEN = re.compile(r'[a-f0-9]{48}')
FINGERPRINT = re.compile(r'[a-f0-9]{64}')
LAN = re.compile(r'(?:10\.|192\.168\.|172\.(?:1[6-9]|2[0-9]|3[01])\.|127\.)')


def address(value):
    host = ip_address(value)
    if host.version != 4 or not LAN.match(str(host)):
        raise ValueError('Choose a local IPv4 address on the same network.')
    return str(host)


@dataclass(frozen=True)
class Invite:
    host: str
    port: int
    fingerprint: str
    token: str

    def encode(self):
        return f'SENECA1/{self.host}/{self.port}/{self.fingerprint}/{self.token}'

    @classmethod
    def parse(cls, value):
        if not isinstance(value,str) or len(value)>180:
            raise ValueError('Enter a valid Seneca room invite.')
        pieces = value.strip().split('/')
        if len(pieces)!=5 or pieces[0]!='SENECA1':
            raise ValueError('Enter a valid Seneca room invite.')
        _,host,port,pin,token = pieces
        if not port.isascii() or not port.isdigit() or not 1024 <= int(port) <= 65535 or not FINGERPRINT.fullmatch(pin) or not TOKEN.fullmatch(token):
            raise ValueError('This invite is malformed.')
        return cls(address(host),int(port),pin,token)


def certificate():
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    now = datetime.now(timezone.utc)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'Seneca local study room')])
    cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=2))
            .not_valid_after(now+timedelta(hours=8)).sign(key,hashes.SHA256()))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    with TemporaryDirectory(prefix='seneca-room-') as temp:
        certificate_file = Path(temp)/'certificate.pem'
        key_file = Path(temp)/'private.pem'
        certificate_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        key_file.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,
                                               serialization.NoEncryption()))
        context.load_cert_chain(certificate_file,key_file)
    return context, cert.fingerprint(hashes.SHA256()).hex()


def encode(value):
    raw = json.dumps(value,ensure_ascii=True,separators=(',',':')).encode()
    if len(raw)>MAX_PAYLOAD:
        raise ValueError('Room data is too large. Share fewer or shorter items.')
    return raw


def material(value):
    if not isinstance(value,dict):
        raise ValueError('Choose a valid note or practice set.')
    title = text(value.get('title'),120)
    if value.get('type')=='note':
        return {'type':'note','title':title,'body':text(value.get('body'),6000)}
    if value.get('type')=='practice':
        kind = value.get('kind')
        items = validate_practice(kind,value.get('items'))[:10]
        return {'type':'practice','title':title,'kind':kind,'items':items,'key_reviewed':value.get('key_reviewed') is True}
    raise ValueError('Unknown room material.')


class Room:
    def __init__(self, host, title, alias):
        ip = address(host)
        self.title = text(title,80)
        self.alias = text(alias,40)
        self.lock = threading.RLock()
        self.invites = {}
        self.messages = []
        self.shared = []
        self.serial = 0
        self.closed = False
        self.ends = time.monotonic()+4*3600
        tls,pin = certificate()
        self.server = RoomServer((ip,0),tls,self)
        self.host = ip
        self.port = self.server.server_port
        self.pin = pin
        self.thread = threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval': .2},daemon=True)
        self.thread.start()
        self.expiry = threading.Timer(4*3600,self.close)
        self.expiry.daemon = True
        self.expiry.start()

    def close(self):
        with self.lock:
            if self.closed:
                return
            self.closed = True
            self.invites.clear()
            self.shared.clear()
            self.messages.clear()
        self.expiry.cancel()
        self.server.shutdown()
        self.server.server_close()

    def issue(self):
        with self.lock:
            token = secrets.token_hex(24)
            identity = secrets.token_hex(6)
            self.prune()
            if self.closed or len(self.invites)>=12:
                raise ValueError('Room is closed or full. Remove a guest or unused invite.')
            self.invites[token] = {'id':identity,'alias':None,'join_until':time.monotonic()+900}
            return Invite(self.host,self.port,self.pin,token)

    def prune(self):
        now = time.monotonic()
        for token, invite in list(self.invites.items()):
            if invite['alias'] is None and invite['join_until']<now:
                del self.invites[token]

    def remove(self, identity):
        with self.lock:
            for token,invite in list(self.invites.items()):
                if invite['id']==identity:
                    del self.invites[token]
                    return

    def state(self):
        with self.lock:
            self.prune()
            return {'title':self.title,'host':self.alias,'members':[{'id':r['id'],'alias':r['alias']} for r in self.invites.values()],
                    'messages':list(self.messages),'materials':list(self.shared)}

    def act(self, token, op, value):
        with self.lock:
            self.prune()
            if self.closed or time.monotonic()>=self.ends:
                raise PermissionError('Room ended.')
            guest = self.invites.get(token) if token is not None else None
            if token is not None and not guest:
                raise PermissionError('Invite expired or access was removed.')
            if op=='join' and guest is not None:
                if guest['alias'] is not None:
                    raise PermissionError('This invitation was already used.')
                wanted = text(value.get('alias'),40)
                if wanted.casefold() in {p.casefold() for p in [self.alias]+[g['alias'] for g in self.invites.values() if g['alias']]}:
                    raise ValueError('That display name is already used.')
                guest['alias'] = wanted
                # Consume the original join URL. A separate session token can only be received over pinned TLS.
                del self.invites[token]
                session = secrets.token_hex(24)
                self.invites[session] = guest
                return {'session':session, **self.state()}
            if guest is not None and guest['alias'] is None:
                raise PermissionError('Join the room first.')
            alias = guest['alias'] if guest else self.alias
            if op == 'leave' and guest:
                self.remove(guest['id'])
            elif op == 'message':
                entry = {'alias':alias,'body':text(value.get('body'),1000)}
                self.messages = (self.messages+[entry])[-40:]
            elif op == 'share':
                if len(self.shared)>=12:
                    raise ValueError('The room holds up to 12 shared items.')
                share = material(value.get('material'))
                self.serial += 1
                proposed = self.shared + [{'id':self.serial,'alias':alias,**share}]
                if len(encode({'materials':proposed})) > 200*1024:
                    raise ValueError('The room’s shared materials are full. Use smaller excerpts.')
                self.shared = proposed
            elif op == 'unshare':
                if guest:
                    raise PermissionError('Only the host can remove a shared item.')
                self.shared = [item for item in self.shared if item['id']!=value.get('id')]
            elif op != 'state':
                raise ValueError('Unknown room action.')
            return self.state()


class RoomServer(HTTPServer):
    request_queue_size = 8

    def __init__(self, connection, tls, room):
        self.tls = tls
        self.room = room
        super().__init__(connection, RoomHandler)

    def get_request(self):
        raw, remote = super().get_request()
        raw.settimeout(1.5)
        try:
            address(remote[0])
            return self.tls.wrap_socket(raw,server_side=True), remote
        except (OSError,ValueError):
            raw.close()
            raise OSError('Connection rejected.') from None

    def handle_error(self, request, client_address):
        # No URLs, tokens, content or client addresses in diagnostics.
        pass


class RoomHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_POST(self):
        self.close_connection = True
        token = self.headers.get('Authorization','').removeprefix('Bearer ')
        if self.path!='/room' or not TOKEN.fullmatch(token):
            self.send_error(403)
            return
        try:
            length = int(self.headers.get('Content-Length',0))
            if not 0 < length <= MAX_PAYLOAD:
                raise ValueError('Invalid room request size.')
            value = json.loads(self.rfile.read(length))
            if not isinstance(value,dict):
                raise ValueError('Invalid room request.')
            raw = encode(self.server.room.act(token,value.get('op'),value))
            code = 200
        except PermissionError as error:
            code,raw = 403,encode({'error':str(error)})
        except (ValueError,TypeError,RecursionError) as error:
            code,raw = 400,encode({'error':str(error)[:250]})
        self.send_response(code)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def request(invite, op, **fields):
    # Connect to the literal LAN IP only. Check the fingerprint before transmitting the token or a message.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    conn = http.client.HTTPSConnection(address(invite.host),invite.port,context=context,timeout=3)
    try:
        conn.connect()
        seen = hashlib.sha256(conn.sock.getpeercert(binary_form=True)).hexdigest()
        if not hmac.compare_digest(seen,invite.fingerprint):
            raise PermissionError('This server does not match the invitation.')
        conn.request('POST','/room',encode({'op':op,**fields}),{'Authorization':'Bearer '+invite.token,'Content-Type':'application/json'})
        response = conn.getresponse()
        raw = response.read(MAX_PAYLOAD+1)
        if len(raw)>MAX_PAYLOAD:
            raise ValueError('Room reply is too large.')
        value = json.loads(raw)
        if not isinstance(value,dict):
            raise ValueError('Invalid room reply.')
        if response.status!=200:
            message = value.get('error') or 'Room request failed.'
            if response.status==403:
                raise PermissionError(message)
            raise ValueError(message)
        return value
    except (OSError, socket.timeout, http.client.HTTPException) as error:
        if isinstance(error,PermissionError):
            raise
        raise ValueError('Could not connect to the room. Check the network and ask the host to verify the invite.') from None
    finally:
        conn.close()
