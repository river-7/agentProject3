#!/bin/sh
set -eu
sed -i '/^DATABASE = /d' /app/instance/config.py
