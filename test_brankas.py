import tempfile
import unittest
import time
import hashlib
from pathlib import Path
from brankas import Vault, VaultError, encrypt_document, decrypt_document, HEADER

PASSWORD = 'Demo-Kelompok5!2026'
DATA = b'REKAM MEDIS FIKTIF\n' * 100
NAME = 'Pasien Contoh.txt'

class CryptoTests(unittest.TestCase):
    def setUp(self):
        self.blob = encrypt_document(NAME, DATA, PASSWORD)

    def test_01_round_trip(self):
        name, data = decrypt_document(self.blob, PASSWORD)
        self.assertEqual((name,data),(NAME,DATA))
        self.assertEqual(hashlib.sha256(data).digest(), hashlib.sha256(DATA).digest())

    def test_02_wrong_password(self):
        with self.assertRaisesRegex(VaultError, 'Dokumen gagal dibuka'):
            decrypt_document(self.blob, 'Password-salah-123')

    def test_03_ciphertext_tamper(self):
        b = bytearray(self.blob); b[HEADER.size+5] ^= 1
        with self.assertRaises(VaultError): decrypt_document(bytes(b), PASSWORD)

    def test_04_tag_tamper(self):
        b = bytearray(self.blob); b[-1] ^= 1
        with self.assertRaises(VaultError): decrypt_document(bytes(b), PASSWORD)

    def test_05_header_tamper(self):
        b = bytearray(self.blob); b[HEADER.size-1] ^= 1
        with self.assertRaises(VaultError): decrypt_document(bytes(b), PASSWORD)
        b = bytearray(self.blob); b[8] ^= 1
        with self.assertRaises(VaultError): decrypt_document(bytes(b), PASSWORD)

    def test_06_fresh_salt_nonce(self):
        b2 = encrypt_document(NAME, DATA, PASSWORD)
        self.assertNotEqual(HEADER.unpack(self.blob[:HEADER.size])[-2], HEADER.unpack(b2[:HEADER.size])[-2])
        self.assertNotEqual(HEADER.unpack(self.blob[:HEADER.size])[-1], HEADER.unpack(b2[:HEADER.size])[-1])
        self.assertNotEqual(self.blob,b2)

    def test_07_no_plaintext(self):
        self.assertNotIn(NAME.encode(), self.blob)
        self.assertNotIn(DATA[:30], self.blob)
        self.assertNotIn(PASSWORD.encode(), self.blob)

    def test_08_truncated_file(self):
        with self.assertRaises(VaultError): decrypt_document(self.blob[:-5], PASSWORD)

    def test_09_empty_and_binary(self):
        for data in (b'', bytes(range(256))):
            self.assertEqual(decrypt_document(encrypt_document('uji.bin',data,PASSWORD),PASSWORD),('uji.bin',data))

    def test_10_vault_persistence_and_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp); src = p / NAME; src.write_bytes(DATA)
            v = Vault(p/'vault'); v.setup(PASSWORD); dest = v.add(src)
            self.assertNotIn('Pasien',dest.name)
            self.assertEqual(v.read(dest),(NAME,DATA)); v.lock()
            with self.assertRaises(VaultError): v.read(dest)
            other = Vault(p/'vault')
            with self.assertRaises(VaultError): other.unlock('Password-salah-123')
            self.assertFalse(other.unlocked)
            other.unlock(PASSWORD)
            self.assertEqual(other.read(dest),(NAME,DATA))
            self.assertEqual(src.read_bytes(),DATA)

    def test_11_file_tamper_in_vault(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp); src = p/NAME; src.write_bytes(DATA)
            v = Vault(p/'vault'); v.setup(PASSWORD); dest = v.add(src)
            blob = bytearray(dest.read_bytes()); blob[-1] ^= 1; dest.write_bytes(blob)
            with self.assertRaises(VaultError): v.read(dest)

    def test_12_benchmark(self):
        for n in (1024, 1024*1024):
            data = b'x'*n; t = time.perf_counter(); b = encrypt_document('uji.bin',data,PASSWORD); enc=(time.perf_counter()-t)*1000
            t=time.perf_counter(); result=decrypt_document(b,PASSWORD); dec=(time.perf_counter()-t)*1000
            self.assertEqual(result[1],data)
            print(f'\nBENCHMARK {n} byte: enkripsi {enc:.1f} ms; dekripsi {dec:.1f} ms (termasuk KDF)',flush=True)

if __name__ == '__main__': unittest.main(verbosity=2)
