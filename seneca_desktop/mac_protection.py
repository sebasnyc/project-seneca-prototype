"""macOS Keychain holds only an AES key; profile contents stay encrypted on disk."""
import ctypes as c
import os
import sys
from .profile import ProfileError

HEADER = b'SENECA-MAC-1\0'
SERVICE = b'org.senecaproject.Seneca'


class MacKeychain:
    def __init__(self, account='local-profile-key-v1'):
        if sys.platform != 'darwin':
            raise ProfileError('macOS Keychain is unavailable on this platform.')
        self.account = account.encode('utf-8')
        self.api = c.CDLL('/System/Library/Frameworks/Security.framework/Security')
        self.api.SecKeychainFindGenericPassword.argtypes = [c.c_void_p,c.c_uint32,c.c_void_p,c.c_uint32,c.c_void_p,c.POINTER(c.c_uint32),c.POINTER(c.c_void_p),c.POINTER(c.c_void_p)]
        self.api.SecKeychainFindGenericPassword.restype = c.c_int32
        self.api.SecKeychainAddGenericPassword.argtypes = [c.c_void_p,c.c_uint32,c.c_void_p,c.c_uint32,c.c_void_p,c.c_uint32,c.c_void_p,c.c_void_p]
        self.api.SecKeychainAddGenericPassword.restype = c.c_int32
        self.api.SecKeychainItemFreeContent.argtypes = [c.c_void_p,c.c_void_p]
        self.api.SecKeychainItemFreeContent.restype = c.c_int32

    def read(self):
        size=c.c_uint32();data=c.c_void_p()
        status=self.api.SecKeychainFindGenericPassword(None,len(SERVICE),SERVICE,len(self.account),self.account,c.byref(size),c.byref(data),None)
        if status == -25300:return None
        if status:raise ProfileError('Keychain access was denied or locked. Existing saved files are kept.')
        try:return c.string_at(data,size.value)
        finally:self.api.SecKeychainItemFreeContent(None,data)

    def create(self, value):
        status=self.api.SecKeychainAddGenericPassword(None,len(SERVICE),SERVICE,len(self.account),self.account,len(value),value,None)
        if status not in (0,-25299):raise ProfileError('Could not store the profile key in Keychain. Nothing was saved unencrypted.')
        return self.read()

    def delete_qa(self):
        # Only disposable smoke accounts can be removed by QA, never the real key.
        if not self.account.startswith(b'SenecaProfileQA-'):raise ProfileError('Only a disposable QA key can be removed.')
        item=c.c_void_p();status=self.api.SecKeychainFindGenericPassword(None,len(SERVICE),SERVICE,len(self.account),self.account,None,None,c.byref(item))
        if status == -25300:return
        if status:raise ProfileError('Could not find the disposable Keychain item.')
        self.api.SecKeychainItemDelete.argtypes=[c.c_void_p];self.api.SecKeychainItemDelete.restype=c.c_int32
        cf=c.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation');cf.CFRelease.argtypes=[c.c_void_p]
        try:
            if self.api.SecKeychainItemDelete(item):raise ProfileError('Could not remove the disposable Keychain item.')
        finally:cf.CFRelease(item)


class MacProtection:
    def __init__(self, keychain=None):
        self.keychain=keychain if keychain is not None else MacKeychain()
        self.key=None

    def _key(self, create=False):
        if self.key is None:
            value=self.keychain.read()
            if value is None and create:value=self.keychain.create(os.urandom(32))
            if not isinstance(value,bytes) or len(value)!=32:
                raise ProfileError('The profile key is missing or invalid in Keychain. Existing files will not be overwritten.')
            self.key=value
        return self.key

    def encrypt(self,value):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        nonce=os.urandom(12)
        return HEADER+nonce+AESGCM(self._key(True)).encrypt(nonce,value,HEADER)

    def decrypt(self,value):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.exceptions import InvalidTag
        if not value.startswith(HEADER) or len(value)<len(HEADER)+28:raise ProfileError('Saved Mac profile is invalid. Existing files are kept.')
        nonce=value[len(HEADER):len(HEADER)+12]
        try:return AESGCM(self._key()).decrypt(nonce,value[len(HEADER)+12:],HEADER)
        except InvalidTag:raise ProfileError('Saved Mac profile could not be authenticated. Existing files are kept.') from None
