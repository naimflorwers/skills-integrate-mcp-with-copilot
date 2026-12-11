"""Add a teacher account to the local JSON credential file."""

from __future__ import annotations

import getpass
import json
import os
import sys

from src.teacher_auth import TEACHERS_FILE, load_teacher_accounts, make_password_record


def main() -> int:
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        print("Usage: python -m src.manage_teachers <username>", file=sys.stderr)
        return 2

    username = sys.argv[1].strip()
    password = getpass.getpass("Teacher password (minimum 12 characters): ")
    if len(password) < 12:
        print("Password must be at least 12 characters.", file=sys.stderr)
        return 2
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        print("Passwords do not match.", file=sys.stderr)
        return 2

    if TEACHERS_FILE.exists():
        accounts = load_teacher_accounts()
    else:
        accounts = {}
    if username in accounts:
        print(f"Teacher account {username!r} already exists.", file=sys.stderr)
        return 2

    teachers = [
        {
            "username": account_username,
            "salt": credentials["salt"],
            "password_hash": credentials["password_hash"],
        }
        for account_username, credentials in accounts.items()
    ]
    teachers.append(
        {"username": username, **make_password_record(password)}
    )
    TEACHERS_FILE.write_text(
        json.dumps({"teachers": teachers}, indent=2) + "\n", encoding="utf-8"
    )
    os.chmod(TEACHERS_FILE, 0o600)
    print(f"Added teacher account {username!r} to {TEACHERS_FILE}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
