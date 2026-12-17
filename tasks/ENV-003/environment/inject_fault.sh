#!/bin/sh
set -eu
chown root:blog /app/instance/flaskr.sqlite
chmod 640 /app/instance/flaskr.sqlite
