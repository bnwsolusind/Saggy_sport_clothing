"""Buat akun admin/owner pertama secara interaktif tanpa menyimpan sandi di shell."""

import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.auth import create_user


def main() -> None:
    username = input("Nama pengguna: ").strip()
    role = input("Peran (admin/owner): ").strip().lower()
    password = getpass.getpass("Kata sandi (min. 10 karakter): ")
    confirmation = getpass.getpass("Ulangi kata sandi: ")
    if password != confirmation:
        raise SystemExit("Kedua kata sandi tidak sama.")
    user_id = create_user(username, password, role)
    print(f"Akun {role} berhasil dibuat (ID {user_id}).")


if __name__ == "__main__":
    main()
