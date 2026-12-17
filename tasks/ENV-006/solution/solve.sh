#!/bin/sh
set -eu
cd /opt/release
/opt/search/bin/python -m pip install --no-index --find-links=/wheels Werkzeug==1.0.1
echo /opt/search/bin/python > search-python
echo 'unset PYTHONPATH' > search.env
sed -i '/^# Bootstrap/,$d' /usr/local/bin/deploy
deploy
/usr/local/bin/python -IS /solution/recover_data.py
