from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from .. import config


def hash_sandi(sandi: str) -> str:
    return bcrypt.hashpw(sandi.encode()[:72], bcrypt.gensalt(config.BCRYPT_ROUNDS)).decode()


def cek_sandi(sandi: str, hash_: str) -> bool:
    try:
        return bcrypt.checkpw(sandi.encode()[:72], hash_.encode())
    except ValueError:
        return False


def buat_token(pengguna_id: int) -> str:
    kini = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(pengguna_id), "iat": kini, "exp": kini + timedelta(hours=config.TOKEN_JAM)},
        config.SECRET_KEY, algorithm="HS256",
    )


def baca_token(token: str) -> int | None:
    try:
        return int(jwt.decode(token, config.SECRET_KEY, algorithms=["HS256"])["sub"])
    except Exception:
        return None
