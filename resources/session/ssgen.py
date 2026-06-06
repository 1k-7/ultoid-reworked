#!/usr/bin/python3
# Ultroid - UserBot
# Copyright (C) 2021-2026 TeamUltroid

import os
import sys
from time import sleep

ULTROID = r"""
  _    _ _ _             _     _
 | |  | | | |           (_)   | |
 | |  | | | |_ _ __ ___  _  __| |
 | |  | | | __| '__/ _ \| |/ _  |
 | |__| | | |_| | | (_) | | (_| |
  \____/|_|\__|_|  \___/|_|\__,_|
"""


def spinner():
    print("Checking if PyroBlack/Pyrogram is installed...")
    for _ in range(3):
        for frame in r"-\|/-\|/":
            print("\b", frame, sep="", end="", flush=True)
            sleep(0.1)
    print()


def clear_screen():
    os.system("clear" if os.name == "posix" else "cls")


def get_api_id_and_hash():
    print("Get your API ID and API HASH from my.telegram.org or @ScrapperRoBot.\n")
    try:
        api_id = int(input("Please enter your API ID: "))
    except ValueError:
        print("API ID must be an integer.")
        raise SystemExit(1)
    api_hash = input("Please enter your API HASH: ").strip()
    if not api_hash:
        print("API HASH must not be empty.")
        raise SystemExit(1)
    return api_id, api_hash


def ensure_pyroblack():
    try:
        spinner()
        from pyrogram import Client

        return Client
    except ImportError:
        print("PyroBlack/Pyrogram is not installed.")
        print("Run: python -m pip install -U pyroblack tgcrypto")
        raise SystemExit(1)


def generate_session():
    Client = ensure_pyroblack()
    clear_screen()
    print(ULTROID)
    api_id, api_hash = get_api_id_and_hash()
    print("\nEnter your phone number/login code when PyroBlack asks.\n")
    try:
        with Client("ultroid_session", api_id=api_id, api_hash=api_hash, in_memory=True) as app:
            session = app.export_session_string()
            app.send_message(
                "me",
                f"**ULTROID PYROBLACK SESSION**\n\n`{session}`\n\nDo not share this anywhere.",
            )
            print("Session generated and sent to your Saved Messages.")
    except Exception as exc:
        print("Unexpected error while creating the PyroBlack session:")
        print(exc)
        raise SystemExit(1)


def main():
    clear_screen()
    print(ULTROID)
    generate_session()
    again = input("Run again? (Y/n): ").strip().lower()
    if again in {"y", "yes", ""}:
        main()


if __name__ == "__main__":
    main()
