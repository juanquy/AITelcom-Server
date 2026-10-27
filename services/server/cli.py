"""Administrative command line entry points.

Usage:
    python -m server.cli set-password <username> [new-password]
    python -m server.cli create-user <username> <role> [new-password]
    python -m server.cli list-users

If a password is omitted it is read with an interactive prompt, or generated
when stdin is not a TTY. Generated passwords are written to a 0600 file rather
than printed to stdout, because stdout of this service has been redirected into
files that ended up committed.
"""

from __future__ import annotations

import argparse
import getpass
import os
import secrets
import sys

from .db import create_user, get_user_by_username, list_users, update_user


def _password_from_args(explicit: str | None, username: str) -> tuple[str, str | None]:
    """Return (password, file_path). file_path is set when the password was written out."""
    if explicit:
        return explicit, None
    if sys.stdin.isatty():
        first = getpass.getpass(f"New password for {username}: ")
        if not first:
            raise SystemExit("refusing to set an empty password")
        if first != getpass.getpass("Repeat it: "):
            raise SystemExit("passwords do not match")
        return first, None

    password = secrets.token_urlsafe(24)
    path = os.path.join(os.getcwd(), "data", f"generated-password-{username}.txt")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(f"{username}\n{password}\n")
    return password, path


def cmd_set_password(args: argparse.Namespace) -> int:
    user = get_user_by_username(args.username)
    if not user:
        print(f"no local user named {args.username!r}", file=sys.stderr)
        return 1
    password, path = _password_from_args(args.password, args.username)
    update_user(user.id, password=password)
    print(f"password updated for {args.username!r} (id={user.id}, role={user.role})")
    if path:
        print(f"written to {path} (mode 0600) - move it somewhere safe and delete it")
    return 0


def cmd_create_user(args: argparse.Namespace) -> int:
    if get_user_by_username(args.username):
        print(f"user {args.username!r} already exists", file=sys.stderr)
        return 1
    if args.role not in ("admin", "user"):
        print("role must be 'admin' or 'user'", file=sys.stderr)
        return 1
    password, path = _password_from_args(args.password, args.username)
    user = create_user(username=args.username, password=password, role=args.role)
    print(f"created {args.username!r} (id={user.id}, role={args.role})")
    if path:
        print(f"written to {path} (mode 0600) - move it somewhere safe and delete it")
    return 0


def cmd_list_users(_args: argparse.Namespace) -> int:
    users = list_users(limit=1000)
    if not users:
        print("no users")
        return 0
    for u in users:
        print(
            f"id={u.id:<4} username={str(u.username):<20} provider={u.provider:<6} "
            f"role={u.role:<6} active={bool(u.is_active)} "
            f"password={'set' if u.password_hash else 'NONE'}"
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m server.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("set-password", help="rotate a local user's password")
    p.add_argument("username")
    p.add_argument("password", nargs="?", default=None, help="omit to prompt")
    p.set_defaults(func=cmd_set_password)

    p = sub.add_parser("create-user", help="create a local user with a password")
    p.add_argument("username")
    p.add_argument("role", nargs="?", default="user")
    p.add_argument("password", nargs="?", default=None)
    p.set_defaults(func=cmd_create_user)

    p = sub.add_parser("list-users", help="show accounts and whether they can log in")
    p.set_defaults(func=cmd_list_users)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
