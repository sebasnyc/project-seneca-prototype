"""Portable password encryption using scrypt and authenticated AES-256-GCM."""
import base64,json,os
from .profile import MAX_BYTES

FORMAT='seneca-encrypted-study-backup'
MAX_ENCRYPTED=24*1024*1024
AAD=b'Seneca study backup v1; scrypt n32768 r8 p1; AES-256-GCM'


def password_bytes(password):
    if not isinstance(password,str) or not 10<=len(password)<=256:raise ValueError('Use a password between 10 and 256 characters.')
    return password.encode('utf-8')


def encrypt(raw,password):
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if not isinstance(raw,bytes) or len(raw)>MAX_BYTES:raise ValueError('Backup exceeds 16 MiB.')
    secret=password_bytes(password);salt=os.urandom(16);nonce=os.urandom(12)
    key=Scrypt(salt=salt,length=32,n=32768,r=8,p=1).derive(secret)
    b64=lambda b:base64.b64encode(b).decode('ascii')
    return json.dumps({'format':FORMAT,'schema':1,'kdf':'scrypt-n32768-r8-p1','salt':b64(salt),'nonce':b64(nonce),'ciphertext':b64(AESGCM(key).encrypt(nonce,raw,AAD))}).encode('utf-8')


def is_encrypted(raw):
    try:return isinstance(raw,bytes) and len(raw)<=MAX_ENCRYPTED and json.loads(raw).get('format')==FORMAT
    except (ValueError,AttributeError,UnicodeError,RecursionError):return False


def decrypt(raw,password):
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.exceptions import InvalidTag
    if not isinstance(raw,bytes) or len(raw)>MAX_ENCRYPTED:raise ValueError('Encrypted backup exceeds 24 MiB.')
    secret=password_bytes(password)
    try:
        d=json.loads(raw)
        if d.get('format')!=FORMAT or type(d.get('schema')) is not int or d['schema']!=1 or d.get('kdf')!='scrypt-n32768-r8-p1':raise ValueError()
        salt=base64.b64decode(d['salt'],validate=True);nonce=base64.b64decode(d['nonce'],validate=True);cipher=base64.b64decode(d['ciphertext'],validate=True)
        if len(salt)!=16 or len(nonce)!=12 or not 16<=len(cipher)<=MAX_BYTES+16:raise ValueError()
        key=Scrypt(salt=salt,length=32,n=32768,r=8,p=1).derive(secret)
        return AESGCM(key).decrypt(nonce,cipher,AAD)
    except (ValueError,KeyError,TypeError,AttributeError,UnicodeError,RecursionError,InvalidTag):raise ValueError('The password is incorrect or this encrypted backup was damaged. Nothing was restored.') from None
