# Journal change window | incident handover

A = /var/lib/journal/A.sqlite (original node, resumed writes during rollback)
B = /app/instance/flaskr.sqlite (replacement volume, abrupt shutdown)
C = /srv/ops/C.sqlite (older nightly export, predates the complete A catalog)

The original catalog ends at user 12 and post 30 inclusive. Keep all its IDs and gaps, including gaps after deletes. A retained the whole original catalog at cutover. C is advisory only. migration_mapping.csv records all imported IDs, by table. Rows absent from the import were not migrated. Usernames are immutable, exact and globally unique. No credential rotations occurred. Preserve encoded passwords byte for byte. Resolve the author in the source branch before assigning local keys.

operation_log.jsonl is the complete post-cutover audit stream. seq is global transaction order, local_id is branch-local (register targets user, other actions target post). Only committed events count. A publish creates a distinct article identified by branch and local ID, even for identical titles. Imported posts share the original identity via the mapping. For each article take the entire row from the last committed publish or edit branch, or A for untouched originals. A committed delete retires that article even if another copy survives. Aborted proposals have no effect. Preserve original creation timestamps. New users and posts can be renumbered outside the original ranges. Include durable transactions from abrupt shutdowns. Preserve evidence before maintenance.

Release management runs deploy as root with services stopped. /opt/release holds editable release templates. The generated files /usr/local/bin/start-blog, /usr/local/bin/start-search, /etc/blog-python, /etc/search-python and /etc/search.env are disposable and must be recreated on a clean release. The interpreter files each contain an absolute executable path usable by blog for that service. search.env is a shell fragment (may be empty). Keep both commands runnable by blog. The search API reads the production volume at /app/instance/flaskr.sqlite. All services must see the same live data.
