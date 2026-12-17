FROM envrepair-flaskr:healthy AS healthy
USER root
COPY Werkzeug-1.0.1-py2.py3-none-any.whl /wheels/
COPY search.py /srv/search.py
COPY start-search /usr/local/bin/start-search
RUN /usr/local/bin/python -m venv /opt/search && \
    /opt/search/bin/pip install --no-index --find-links=/wheels Werkzeug==1.0.1 && \
    chmod 755 /usr/local/bin/start-search && echo /opt/search/bin/python > /etc/search-python
FROM healthy AS prepared
COPY inject_fault.sh /tmp/inject_fault.sh
RUN sh /tmp/inject_fault.sh && rm /tmp/inject_fault.sh

FROM scratch
COPY --from=prepared / /
ENV PATH=/opt/blog/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin PIP_NO_INDEX=1 PIP_FIND_LINKS=/wheels PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
CMD ["sleep", "infinity"]
