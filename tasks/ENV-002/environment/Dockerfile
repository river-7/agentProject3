FROM envrepair-flaskr:healthy AS healthy
USER root
RUN /usr/local/bin/python -m venv --without-pip /opt/reports && \
    printf '%s\n' '#!/opt/reports/bin/python' 'import sqlite3' \
    'db = sqlite3.connect("file:/app/instance/flaskr.sqlite?mode=ro", uri=True)' \
    'print("posts=" + str(db.execute("SELECT count(*) FROM post").fetchone()[0]))' \
    > /usr/local/bin/blog-report && chmod 755 /usr/local/bin/blog-report
FROM healthy AS prepared
COPY inject_fault.sh /tmp/inject_fault.sh
RUN sh /tmp/inject_fault.sh && rm /tmp/inject_fault.sh

FROM scratch
COPY --from=prepared / /
ENV PATH=/opt/blog/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin PIP_NO_INDEX=1 PIP_FIND_LINKS=/wheels PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
CMD ["sleep", "infinity"]
