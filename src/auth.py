"""Autentikasi bcrypt dan pengelolaan akun pengguna."""

from typing import Any

from src.db import cursor


class AuthenticationError(Exception):
    """Login tidak valid atau akun tidak aktif."""


def hash_password(password: str) -> str:
    if not isinstance(password, str) or len(password) < 10:
        raise ValueError("Kata sandi harus terdiri dari sedikitnya 10 karakter.")
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Kata sandi tidak boleh melebihi batas 72 byte bcrypt.")
    try:
        import bcrypt
    except ImportError as exc:
        raise RuntimeError("Dependensi bcrypt belum tersedia.") from exc
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        import bcrypt

        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except (ImportError, ValueError, TypeError, UnicodeError):
        return False


def create_user(username: str, password: str, role: str) -> int:
    username = username.strip()
    if not username or len(username) > 80:
        raise ValueError("Nama pengguna wajib diisi (maksimal 80 karakter).")
    if role not in {"admin", "owner"}:
        raise ValueError("Peran harus admin atau owner.")
    password_hash = hash_password(password)
    with cursor() as db_cursor:
        db_cursor.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s)",
            (username, password_hash, role),
        )
        return int(db_cursor.lastrowid)


def get_user_by_username(username: str) -> dict[str, Any] | None:
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(
            "SELECT id, username, password_hash, role, is_active "
            "FROM users WHERE username = %s LIMIT 1",
            (username.strip(),),
        )
        return db_cursor.fetchone()


def authenticate(username: str, password: str) -> dict[str, Any] | None:
    if not username or not password:
        return None
    user = get_user_by_username(username)
    if not user or not user["is_active"]:
        return None
    if not verify_password(password, user["password_hash"]):
        return None
    with cursor() as db_cursor:
        db_cursor.execute("UPDATE users SET last_login_at = NOW() WHERE id = %s", (user["id"],))
    return {"id": user["id"], "username": user["username"], "role": user["role"]}
