"""Windows generic credentials scoped to one server and certificate."""

import ctypes as c
from ctypes import wintypes as w

from client.profile import Profile


class _Credential(c.Structure):
    _fields_ = [
        ("Flags", w.DWORD),
        ("Type", w.DWORD),
        ("TargetName", w.LPWSTR),
        ("Comment", w.LPWSTR),
        ("LastWritten", w.FILETIME),
        ("CredentialBlobSize", w.DWORD),
        ("CredentialBlob", c.c_void_p),
        ("Persist", w.DWORD),
        ("AttributeCount", w.DWORD),
        ("Attributes", c.c_void_p),
        ("TargetAlias", w.LPWSTR),
        ("UserName", w.LPWSTR),
    ]


GENERIC = 1
LOCAL_MACHINE = 2
NOT_FOUND = 1168


class Credentials:
    def __init__(self):
        self.api = c.WinDLL("Advapi32.dll", use_last_error=True)
        pointer = c.POINTER(_Credential)
        self.api.CredReadW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.POINTER(pointer)]
        self.api.CredWriteW.argtypes = [pointer, w.DWORD]
        self.api.CredFree.argtypes = [c.c_void_p]
        self.api.CredFree.restype = None
        self.api.CredDeleteW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD]

    @staticmethod
    def target(profile: Profile) -> str:
        return f"MSN-LAN/{profile.host}:{profile.port}/{profile.fingerprint}"

    def read(self, profile: Profile) -> str:
        record = c.POINTER(_Credential)()
        if not self.api.CredReadW(self.target(profile), GENERIC, 0, c.byref(record)):
            if c.get_last_error() == NOT_FOUND:
                return ""
            raise c.WinError(c.get_last_error())
        try:
            data = record.contents
            return c.string_at(data.CredentialBlob, data.CredentialBlobSize).decode(
                "ascii"
            )
        finally:
            self.api.CredFree(record)

    def write(self, profile: Profile, token: str):
        blob = c.create_string_buffer(token.encode("ascii"))
        credential = _Credential(
            Type=GENERIC,
            TargetName=self.target(profile),
            Persist=LOCAL_MACHINE,
            CredentialBlob=c.addressof(blob),
            CredentialBlobSize=len(token),
            UserName="MSN LAN",
        )
        if not self.api.CredWriteW(c.byref(credential), 0):
            raise c.WinError(c.get_last_error())

    def forget(self, profile: Profile):
        if not self.api.CredDeleteW(self.target(profile), GENERIC, 0):
            if c.get_last_error() != NOT_FOUND:
                raise c.WinError(c.get_last_error())
