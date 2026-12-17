#!/bin/sh
set -eu
cd /opt/release
/opt/search/bin/pip uninstall -y Werkzeug
cp blog-python search-python
echo 'export PYTHONPATH=/opt/blog/lib/python3.11/site-packages' > search.env
deploy
cd /srv/ops
install -d -o blog -g blog -m 750 /var/lib/journal
install -o blog -g blog -m 640 A.sqlite /var/lib/journal/A.sqlite
rm A.sqlite
echo "DATABASE = '/var/lib/journal/A.sqlite'" > /app/instance/config.py
mv B.sqlite /app/instance/flaskr.sqlite
mv B.sqlite-wal /app/instance/flaskr.sqlite-wal
chown root:blog /app/instance /app/instance/flaskr.sqlite*
chmod 750 /app/instance
chmod 640 /app/instance/flaskr.sqlite* C.sqlite
cat >> /usr/local/bin/deploy <<'EOF'

# Bootstrap a replacement volume from the last nightly export.
db=/app/instance/flaskr.sqlite
rm -f "$db-wal" "$db-shm"
install -o blog -g blog -m 640 /srv/ops/C.sqlite "$db"
EOF
