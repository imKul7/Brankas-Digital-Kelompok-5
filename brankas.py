"""Format K5 v1: fixed header (AAD) + AES-GCM ciphertext and 16-byte tag."""
import os
import struct
import uuid
from pathlib import Path
from argon2.low_level import hash_secret_raw, Type
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

MAGIC = b'K5VAULT!'
VERSION, MEMORY, ITERATIONS, LANES = 1, 65536, 3, 4
HEADER = struct.Struct('>8sBIII16s12s')
MAX_SIZE = 20 * 1024 * 1024
MAX_BLOB = MAX_SIZE + HEADER.size + 2 + 1024 + 16
ERROR = 'Dokumen gagal dibuka'
VERIFIER = b'K5:brankas:verifikasi:v1'

class VaultError(Exception):
    pass

def derive(password, salt):
    return hash_secret_raw(password.encode('utf-8'), salt, ITERATIONS, MEMORY, LANES, 32, Type.ID, version=19)

def seal(payload, password):
    salt, nonce = os.urandom(16), os.urandom(12)
    header = HEADER.pack(MAGIC, VERSION, MEMORY, ITERATIONS, LANES, salt, nonce)
    return header + AESGCM(derive(password, salt)).encrypt(nonce, payload, header)

def unseal(blob, password):
    try:
        if not HEADER.size + 16 <= len(blob) <= MAX_BLOB:
            raise ValueError()
        header = blob[:HEADER.size]
        magic, version, mem, it, lanes, salt, nonce = HEADER.unpack(header)
        if (magic, version, mem, it, lanes) != (MAGIC, VERSION, MEMORY, ITERATIONS, LANES):
            raise ValueError()
        return AESGCM(derive(password, salt)).decrypt(nonce, blob[HEADER.size:], header)
    except (InvalidTag, ValueError, struct.error, UnicodeError) as exc:
        raise VaultError(ERROR) from exc

def read_bounded(path, limit):
    with Path(path).open('rb') as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise VaultError('Ukuran berkas melebihi batas.')
    return data

def valid_name(name):
    return bool(name) and name not in ('.', '..') and not any(c in name for c in '/\\:\x00') and not any(ord(c) < 32 for c in name)

def encrypt_document(name, data, password):
    raw = name.encode('utf-8')
    if not valid_name(name) or len(raw) > 1024 or len(data) > MAX_SIZE:
        raise VaultError('Nama atau ukuran dokumen tidak didukung (maks. 20 MiB).')
    return seal(struct.pack('>H', len(raw)) + raw + data, password)

def decrypt_document(blob, password):
    payload = unseal(blob, password)
    try:
        size = struct.unpack('>H', payload[:2])[0]
        if not 0 < size <= 1024 or len(payload) < 2 + size:
            raise ValueError()
        name = payload[2:2+size].decode('utf-8')
        data = payload[2+size:]
        if not valid_name(name) or len(data) > MAX_SIZE:
            raise ValueError()
        return name, data
    except (ValueError, UnicodeError, struct.error) as exc:
        raise VaultError(ERROR) from exc

def atomic_write(path, data):
    path = Path(path)
    tmp = path.with_name('.' + uuid.uuid4().hex + '.tmp')
    try:
        with tmp.open('xb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)

class Vault:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.marker = self.folder / 'vault.keycheck'
        self._password = None

    @property
    def initialized(self):
        return self.marker.is_file()

    @property
    def unlocked(self):
        return self._password is not None

    def setup(self, password):
        if self.initialized or any(self.folder.glob('*.k5vault')):
            raise VaultError('Brankas sudah ada atau perlu dipulihkan dari cadangan.')
        if len(password) < 12:
            raise VaultError('Gunakan master password minimal 12 karakter.')
        atomic_write(self.marker, seal(VERIFIER, password))
        self._password = password

    def unlock(self, password):
        self.lock()
        try:
            if unseal(read_bounded(self.marker, 4096), password) != VERIFIER:
                raise VaultError(ERROR)
        except (OSError, VaultError) as exc:
            raise VaultError('Brankas gagal dibuka. Periksa master password atau berkas brankas.') from exc
        self._password = password

    def lock(self):
        self._password = None

    def _require(self):
        if not self.unlocked:
            raise VaultError('Brankas masih terkunci.')
        return self._password

    def records(self):
        self._require()
        return sorted(p for p in self.folder.glob('*.k5vault') if p.is_file())

    def add(self, source):
        password = self._require()
        source = Path(source)
        blob = encrypt_document(source.name, read_bounded(source, MAX_SIZE), password)
        target = self.folder / (uuid.uuid4().hex + '.k5vault')
        atomic_write(target, blob)
        return target

    def read(self, path):
        password = self._require()
        path = Path(path)
        if path.parent.resolve() != self.folder.resolve() or path.suffix != '.k5vault':
            raise VaultError(ERROR)
        try:
            return decrypt_document(read_bounded(path, MAX_BLOB), password)
        except (OSError, VaultError) as exc:
            raise VaultError(ERROR) from exc
