#!/bin/sh
set -eu
mkdir -p /logs/verifier
echo 0 > /logs/verifier/reward.txt
exec /usr/local/bin/python -IS /tests/test_task.py
