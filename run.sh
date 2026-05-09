#!/usr/bin/env bash
# One-command launch. No dependencies beyond Python 3.10+.
set -e
cd "$(dirname "$0")"
exec python3 dent_server.py
