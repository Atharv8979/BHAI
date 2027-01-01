"""Login password and encryption of secrets (for example the mail app password)."""

import base64
import json
import os

from argon2 import PasswordHasher
from argon2.low_level import Type, hash_secret_raw
from cryptography.fernet import Fernet

from config import BASE

FILE = BASE / "vault.json"


def _fernet(password, salt):
    key = hash_secret_raw(
        password.encode(),
        salt,
        time_cost=3,
        memory_cost=65536,
        parallelism=2,
        hash_len=32,
        type=Type.ID,
    )
    return Fernet(base64.urlsafe_b64encode(key))


def exists():
    return FILE.exists()


def create(password):
    salt = os.urandom(16)
    FILE.write_text(
        json.dumps(
            {
                "hash": PasswordHasher().hash(password),
                "salt": salt.hex(),
                "secrets": {},
            }
        )
    )


class Vault:
    def __init__(self, password):
        self.data = json.loads(FILE.read_text())
        PasswordHasher().verify(self.data["hash"], password)  # raises if wrong
        self.f = _fernet(password, bytes.fromhex(self.data["salt"]))

    def set(self, name, value):
        self.data["secrets"][name] = self.f.encrypt(value.encode()).decode()
        FILE.write_text(json.dumps(self.data))

    def get(self, name):
        token = self.data["secrets"].get(name)
        return self.f.decrypt(token.encode()).decode() if token else None
