#!/usr/bin/env bash
# Usage: scripts/run_bot.sh signals|paper|live
# Holidays are skipped inside the bot (NYSE calendar), so cron can fire every weekday.
set -euo pipefail
cd "$(dirname "$0")/.."
exec .venv/bin/python -m donchian --mode "$1" >> logs/cron.log 2>&1
