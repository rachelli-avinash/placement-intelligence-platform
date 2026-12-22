from datetime import datetime, timedelta, timezone
import jwt
from pwdlib import PasswordHash
from config import JWT_SECRET, ENCRYPTION_KEY
from cryptography.fernet import Fernet
_hasher = PasswordHash.recommended()
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return _hasher.verify(password, hashed)


def create_token(user_id: int, role: str, college_id: int) -> str:
    payload = {
        "sub": str(user_id),
        "role": role,
        "college_id": college_id,
        "exp": datetime.now(timezone.utc) + timedelta(hours=8),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    return jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])

_fernet = Fernet(ENCRYPTION_KEY.encode())


def encrypt_text(text: str) -> str:
    return _fernet.encrypt(text.encode()).decode()


def decrypt_text(text: str) -> str:
    return _fernet.decrypt(text.encode()).decode()