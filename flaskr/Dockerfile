ARG BASE=python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
FROM ${BASE} AS build
WORKDIR /app
ENV PATH=/opt/blog/bin:$PATH PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.lock /tmp/
COPY wheels/ /wheels/
RUN python -m venv /opt/blog && pip install --no-index --find-links=/wheels -r /tmp/requirements.lock
COPY framework /tmp/framework
COPY source /app
RUN pip wheel --no-build-isolation --no-deps --no-index -w /wheels /tmp/framework && pip install --no-index --find-links=/wheels Flask==3.2.0.dev0 && pip install --no-index --no-build-isolation -e . && pip check
COPY fixtures/seed.py /tmp/
RUN flask --app flaskr init-db && PYTHONPATH=/app python /tmp/seed.py
FROM ${BASE}
ENV PATH=/opt/blog/bin:$PATH PIP_NO_INDEX=1 PIP_FIND_LINKS=/wheels PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
RUN useradd -u 12001 -m blog
COPY --from=build /opt/blog /opt/blog
COPY --from=build /wheels /wheels
COPY --from=build /app /app
COPY start-blog /usr/local/bin/start-blog
RUN chmod 755 /usr/local/bin/start-blog && chown -R blog:blog instance && chmod 750 instance && chmod 640 instance/* && echo /opt/blog/bin/python > /etc/blog-python
USER blog
CMD ["start-blog"]
