#!/bin/sh
set -eu
mkdir -p /logs/verifier
cd /tests
/usr/local/bin/python -I test_task.py
