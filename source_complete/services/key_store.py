"""
Agent X - Encrypted Key Store
Uses AES-128-GCM with a machine-derived key to protect built-in API keys.
Never loads plaintext keys from .env if an encrypted version exists.

Priority:
  1. Encrypted store (.keys.enc) — production, user keys
  2. Plaintext .env — development fallback, warns if keys found
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Optional


# ── Machine fingerprint (deterministic per device, not reversible to hardware) ──

def _machine_fingerprint() -> bytes:
    """Derive a stable machine fingerprint. Not secret — just scoped to this device."""
    parts = [
        platform.node() or "unknown-host",
        platform.machine() or "unknown-arch",
        str(Path.home()),
    ]
    # On Windows, add MachineGuid as additional entropy
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Cryptography",
            ) as key:
                guid, _ = winreg.QueryValueEx(key, "MachineGuid")
                parts.append(guid or "")
        except Exception:
            pass
    return hashlib.sha256("|".join(parts).encode()).digest()[:16]


# ── Simple AES-GCM encrypt/decrypt (no external deps) ──

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    _HAS_CRYPTO = True
except ImportError:
    _HAS_CRYPTO = False


def _get_cipher() -> Optional[AESGCM]:
    if not _HAS_CRYPTO:
        return None
    key = _machine_fingerprint()
    return AESGCM(key)


def encrypt_value(plaintext: str) -> str:
    """Encrypt a value. Returns base64-encoded ciphertext (with nonce prepended)."""
    cipher = _get_cipher()
    if cipher is None:
        # Fallback: base64 obfuscation (NOT secure, but better than plaintext)
        return "b64:" + base64.b64encode(plaintext.encode()).decode()

    nonce = os.urandom(12)
    ciphertext = cipher.encrypt(nonce, plaintext.encode(), None)
    return base64.b64encode(nonce + ciphertext).decode()


def decrypt_value(encoded: str) -> Optional[str]:
    """Decrypt a value. Returns None on failure."""
    cipher = _get_cipher()
    if cipher is None:
        if encoded.startswith("b64:"):
            try:
                return base64.b64decode(encoded[4:]).decode()
            except Exception:
                return None
        return None

    try:
        raw = base64.b64decode(encoded)
        nonce, ciphertext = raw[:12], raw[12:]
        return cipher.decrypt(nonce, ciphertext, None).decode()
    except Exception:
        return None


# ── Key store file management ──

def _store_path() -> Path:
    """Location of the encrypted key store."""
    from config import AGENT_DIR
    store_dir = AGENT_DIR / "secure"
    store_dir.mkdir(parents=True, exist_ok=True)
    return store_dir / ".keys.enc"


def load_encrypted_keys() -> dict[str, str]:
    """Load all keys from the encrypted store."""
    path = _store_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        result = {}
        for key, enc_val in data.items():
            val = decrypt_value(enc_val)
            if val is not None:
                result[key] = val
        return result
    except Exception:
        return {}


def save_encrypted_keys(keys: dict[str, str]) -> bool:
    """Save keys to the encrypted store. Returns True on success."""
    path = _store_path()
    try:
        encrypted = {k: encrypt_value(v) for k, v in keys.items()}
        path.write_text(json.dumps(encrypted, ensure_ascii=False, indent=2), encoding="utf-8")
        path.chmod(0o600)  # Owner read/write only
        return True
    except Exception:
        return False


def migrate_from_env(env_path: Path) -> int:
    """Migrate API keys from .env to encrypted store. Returns count of migrated keys."""
    if not env_path.exists():
        return 0

    from config import load_dotenv as _load_dotenv
    # Read .env keys manually
    existing = load_encrypted_keys()
    count = 0

    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        # Only migrate keys that look like API keys
        if not key or not value:
            continue
        if not any(tag in key.upper() for tag in ("API_KEY", "APIKEY", "SECRET", "TOKEN", "TAVILY")):
            continue
        if key in existing:
            continue
        existing[key] = value
        count += 1

    if count > 0:
        save_encrypted_keys(existing)
    return count


def load_keys(into_environ: bool = True) -> dict[str, str]:
    """
    Primary entry point: load all API keys.
    1. Encrypted store first (production)
    2. .env fallback (development), with warning
    """
    keys = load_encrypted_keys()

    if not keys:
        # Fallback to .env — log a warning
        from config import AGENT_DIR
        env_path = AGENT_DIR / ".env"
        if not env_path.exists():
            env_path = Path(__file__).resolve().parent.parent / ".env"
        if env_path.exists():
            from logger import logger
            logger.warning(
                "[KeyStore] 未找到加密密钥存储，正在从 .env 加载明文 Key。"
                "运行 'python -m services.key_store --migrate' 进行加密迁移。"
            )
            for line in env_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and value and key not in keys:
                    keys[key] = value

    if into_environ:
        for k, v in keys.items():
            if k not in os.environ:
                os.environ[k] = v

    return keys


# ── CLI ──

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Agent X Key Store")
    parser.add_argument("--migrate", action="store_true", help="Migrate keys from .env to encrypted store")
    parser.add_argument("--list", action="store_true", help="List stored key names (not values)")
    parser.add_argument("--set", nargs=2, metavar=("KEY", "VALUE"), help="Store a key")
    parser.add_argument("--delete", metavar="KEY", help="Remove a key")
    args = parser.parse_args()

    if args.migrate:
        from config import AGENT_DIR
        env_path = AGENT_DIR / ".env"
        if not env_path.exists():
            env_path = Path(__file__).resolve().parent.parent / ".env"
        if not env_path.exists():
            print("No .env file found.")
            sys.exit(1)
        count = migrate_from_env(env_path)
        print(f"Migrated {count} keys to encrypted store.")
        if count > 0:
            # Backup the old .env
            bak = env_path.with_suffix(".env.bak")
            env_path.rename(bak)
            print(f"Original .env backed up to {bak}")
            print("⚠️  Please delete the backup after verifying the migration.")

    elif args.list:
        keys = load_encrypted_keys()
        for k in sorted(keys):
            masked = keys[k][:4] + "****" + keys[k][-4:] if len(keys[k]) > 8 else "****"
            print(f"  {k} = {masked}")

    elif args.set:
        key, value = args.set
        keys = load_encrypted_keys()
        keys[key] = value
        if save_encrypted_keys(keys):
            print(f"Key '{key}' stored (encrypted).")
        else:
            print("Failed to save key.")
            sys.exit(1)

    elif args.delete:
        key = args.delete
        keys = load_encrypted_keys()
        if key in keys:
            del keys[key]
            save_encrypted_keys(keys)
            print(f"Key '{key}' removed.")
        else:
            print(f"Key '{key}' not found.")

    else:
        parser.print_help()
