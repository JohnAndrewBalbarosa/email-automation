"""Windows Credential Manager. Long tokens are split over several entries behind a small manifest."""
import ctypes
import hashlib
import json

from adapters.credentials.base import CHUNK_MARKER, CredentialStore

NOT_FOUND = 1168
MOST_PER_ENTRY = 2560


class Windows(CredentialStore):
    name = "windows-credential-manager"

    def __init__(self) -> None:
        from ctypes import wintypes

        class Entry(ctypes.Structure):
            _fields_ = [
                ("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
                ("Comment", wintypes.LPWSTR), ("LastWritten", wintypes.FILETIME),
                ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
                ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR)]

        self.entry = Entry
        self.api = ctypes.WinDLL("advapi32", use_last_error=True)
        self.api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                       ctypes.POINTER(ctypes.POINTER(Entry))]
        self.api.CredReadW.restype = wintypes.BOOL
        self.api.CredWriteW.argtypes = [ctypes.POINTER(Entry), wintypes.DWORD]
        self.api.CredWriteW.restype = wintypes.BOOL
        self.api.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        self.api.CredDeleteW.restype = wintypes.BOOL
        self.api.CredFree.argtypes = [ctypes.c_void_p]
        self.api.CredFree.restype = None

    def read(self, target: str) -> bytes:
        blob = self._entry(target)
        manifest = self._manifest(blob)
        if not manifest:
            return blob
        payload = b"".join(self._entry(f"{target}:part{index}") for index in range(int(manifest[CHUNK_MARKER])))
        if hashlib.sha256(payload).hexdigest() != manifest.get("sha256"):
            raise ValueError("Chunked credential is incomplete or inconsistent.")
        return payload

    @staticmethod
    def _manifest(blob: bytes) -> dict:
        try:
            found = json.loads(blob)
        except ValueError:
            return {}
        return found if isinstance(found, dict) and CHUNK_MARKER in found else {}

    def _parts(self, target: str) -> int:
        try:
            return int(self._manifest(self._entry(target)).get(CHUNK_MARKER, 0))
        except (OSError, ValueError):
            return 0

    def write(self, target: str, payload: bytes) -> None:
        before, parts = self._parts(target), []
        if len(payload) > MOST_PER_ENTRY:
            parts = [payload[at:at + MOST_PER_ENTRY] for at in range(0, len(payload), MOST_PER_ENTRY)]
            payload = json.dumps({CHUNK_MARKER: len(parts), "sha256": hashlib.sha256(payload).hexdigest()}).encode()
        for index, part in enumerate(parts):  # The manifest goes last, so it never names a missing part.
            self._store(f"{target}:part{index}", part)
        self._store(target, payload)
        for index in range(len(parts), before):
            self._remove(f"{target}:part{index}")

    def delete(self, target: str) -> None:
        before = self._parts(target)
        self._remove(target)
        for index in range(before):
            self._remove(f"{target}:part{index}")

    def _store(self, target: str, content: bytes) -> None:
        blob = (ctypes.c_ubyte * len(content)).from_buffer_copy(content)
        entry = self.entry(Type=1, TargetName=target, CredentialBlobSize=len(content), CredentialBlob=blob, Persist=2,
                           UserName="codex-mail")
        if not self.api.CredWriteW(ctypes.byref(entry), 0):
            raise ctypes.WinError(ctypes.get_last_error())

    def _remove(self, target: str) -> None:
        if not self.api.CredDeleteW(target, 1, 0) and ctypes.get_last_error() != NOT_FOUND:
            raise ctypes.WinError(ctypes.get_last_error())

    def _entry(self, target: str) -> bytes:
        pointer = ctypes.POINTER(self.entry)()
        if not self.api.CredReadW(target, 1, 0, ctypes.byref(pointer)):
            code = ctypes.get_last_error()
            if code == NOT_FOUND:
                raise FileNotFoundError("Credential not found.")
            raise ctypes.WinError(code)
        try:
            return ctypes.string_at(pointer.contents.CredentialBlob, pointer.contents.CredentialBlobSize)
        finally:
            self.api.CredFree(pointer)
