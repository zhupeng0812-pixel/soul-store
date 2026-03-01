"""AES-256 加密/解密，用于 ECS SSH 凭证存储。"""
import base64
import os

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


def _get_fernet() -> Fernet:
    from app.config import settings
    key_b64 = settings.ecs_credential_encryption_key
    if key_b64:
        return Fernet(key_b64.encode() if isinstance(key_b64, str) else key_b64)
    # 开发环境：使用固定派生密钥（仅用于本地开发，生产必须设置 SOULSTORE_ECS_CREDENTIAL_ENCRYPTION_KEY）
    salt = b"soulstore-ecs-credential-salt"
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(b"dev-secret-change-in-production"))
    return Fernet(key)


def encrypt_credential(plain: str) -> str:
    if not plain:
        return ""
    f = _get_fernet()
    return f.encrypt(plain.encode()).decode()


def decrypt_credential(cipher: str) -> str:
    if not cipher:
        return ""
    f = _get_fernet()
    return f.decrypt(cipher.encode()).decode()


def generate_encryption_key() -> str:
    """生成新的 Fernet 密钥，用于配置 SOULSTORE_ECS_CREDENTIAL_ENCRYPTION_KEY。"""
    return Fernet.generate_key().decode()
