#!/usr/bin/env python3
"""Entry point for the 7AM job: runs every account in agents/."""
# Load the repo secrets into the environment BEFORE importing the core modules,
# because core/telegram.py reads the bot token at import time.
from core.common import load_secrets_json

load_secrets_json()

from core.runner import main

if __name__ == "__main__":
    main()
