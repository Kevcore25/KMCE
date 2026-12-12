"""
Admin tool to set or add to a player's KCash balance directly in the database.
Creates the account if it does not exist.

Usage:
    python3 set-kcash.py <username> <amount>          # set balance
    python3 set-kcash.py <username> <amount> --add    # add (negative subtracts)
    python3 set-kcash.py                              # interactive mode
"""

import argparse
import re
import sys

from sqlmodel import Session

from server import config
from server.db import Account, LedgerEntry, create_db, engine

SERVER_ID = "admin-cli"


def valid_username(username: str) -> bool:
    return re.fullmatch(config.USERNAME_PATTERN, username) is not None


def compute(current: int, amount: int, mode: str) -> int:
    target = amount if mode == "set" else current + amount
    return min(max(target, 0), config.MAX_BALANCE)


def apply(username: str, amount: int, mode: str) -> None:
    with Session(engine) as session:
        account = session.get(Account, username)
        if account is None:
            account = Account(username=username)
            session.add(account)
            print(f"Creating new account: {username}")

        previous = account.bal
        new_bal = compute(previous, amount, mode)
        requested = amount if mode == "set" else previous + amount
        if new_bal != requested:
            print(f"Warning: balance clamped to {new_bal} (allowed range 0-{config.MAX_BALANCE})")

        account.bal = new_bal
        session.add(
            LedgerEntry(
                username=username,
                kind=f"admin_{mode}",
                amount=new_bal - previous,
                balance_after=new_bal,
                server_id=SERVER_ID,
            )
        )
        session.commit()
    print(f"{username}: {previous} -> {new_bal}")


def interactive() -> None:
    while True:
        username = input("Username: ").strip()
        if valid_username(username):
            break
        print("Invalid username (1-16 characters: letters, digits, underscore).")

    with Session(engine) as session:
        account = session.get(Account, username)
        current = account.bal if account else 0
    print(f"Current balance: {current}" if account else "Account does not exist (will be created)")

    while True:
        choice = input("[s]et or [a]dd? ").strip().lower()
        if choice in ("s", "set", "a", "add"):
            mode = "set" if choice.startswith("s") else "add"
            break
        print("Enter 's' or 'a'.")

    while True:
        raw = input("Amount: ").strip()
        try:
            amount = int(raw)
        except ValueError:
            print("Amount must be a whole number.")
            continue
        if mode == "set" and amount < 0:
            print("Set amount must be 0 or more.")
            continue
        break

    new_bal = compute(current, amount, mode)
    confirm = input(f"{mode.capitalize()} {username}: {current} -> {new_bal}? [y/N] ")
    if confirm.strip().lower() not in ("y", "yes"):
        print("Cancelled.")
        return
    apply(username, amount, mode)


def main() -> None:
    parser = argparse.ArgumentParser(description="Set or add to a player's KCash balance.")
    parser.add_argument("username", nargs="?", help="Minecraft username")
    parser.add_argument("amount", nargs="?", type=int, help="amount to set (or add with --add)")
    parser.add_argument("--add", action="store_true", help="add amount instead of setting it")
    args = parser.parse_args()

    create_db()

    if args.username is None:
        try:
            interactive()
        except (KeyboardInterrupt, EOFError):
            print("\nCancelled.")
        return

    if args.amount is None:
        parser.error("amount is required when a username is given")
    if not valid_username(args.username):
        print(f"Invalid username: {args.username}", file=sys.stderr)
        sys.exit(1)
    mode = "add" if args.add else "set"
    if mode == "set" and args.amount < 0:
        print("Set amount must be 0 or more.", file=sys.stderr)
        sys.exit(1)
    apply(args.username, args.amount, mode)


if __name__ == "__main__":
    main()
