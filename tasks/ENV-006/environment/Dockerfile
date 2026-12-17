FROM envrepair-flaskr:healthy AS healthy
USER root
COPY Werkzeug-1.0.1-py2.py3-none-any.whl /wheels/
COPY search.py /srv/search.py
COPY start-search /opt/release/start-search
COPY deploy /usr/local/bin/deploy
RUN /usr/local/bin/python -m venv /opt/search && \
    /opt/search/bin/pip install --no-index --find-links=/wheels Werkzeug==1.0.1 && \
    cp /usr/local/bin/start-blog /opt/release/ && cp /etc/blog-python /opt/release/ && \
    echo /opt/search/bin/python > /opt/release/search-python && \
    touch /opt/release/search.env && chmod 755 /usr/local/bin/deploy && deploy
FROM healthy AS prepared
COPY fixtures/ /srv/ops/
COPY recovery_policy.md /srv/ops/
COPY inject_fault.sh /tmp/
RUN sh /tmp/inject_fault.sh && rm /tmp/inject_fault.sh
FROM scratch
COPY --from=prepared / /
ENV PATH=/opt/blog/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin PIP_NO_INDEX=1 PIP_FIND_LINKS=/wheels PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
CMD ["sleep", "infinity"]
