#!/bin/bash
cd "$(dirname "$0")" && PYTHONPATH=src .venv/bin/python -m tally
