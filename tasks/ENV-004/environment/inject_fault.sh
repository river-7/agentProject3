#!/bin/sh
set -eu
printf '%s\n' "DATABASE = '/app/instance/archive.sqlite'" > /app/instance/config.py
